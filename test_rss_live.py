"""Offline source, permission, freshness and exact-match checks. Never contact a publisher."""
from datetime import datetime,timezone
from email.utils import formatdate
from pathlib import Path
import json
import os
import tempfile
import unittest
from unittest.mock import patch
from xml.sax.saxutils import escape
import conditions
import core
import news_weather
import rss_live as rss
import worker

class Reader(unittest.TestCase):
    def setUp(self):
        self.data=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(core,'DATA',self.data))
        self.enterContext(patch.dict(os.environ,CREASE_OFFLINE='0'))
        self.enterContext(patch('socket.getaddrinfo',side_effect=AssertionError('offline test')))
        self.enterContext(patch('socket.create_connection',side_effect=AssertionError('offline test')))
        self.at=datetime(2026,12,15,8,0,tzinfo=timezone.utc).timestamp()
        self.clock=self.enterContext(patch('time.time',return_value=self.at))
        self.get=self.enterContext(patch.object(worker,'checked_get'))
        self.key='live-rss-a'
        self.meta=dict(name='Alpha vs Beta',venue='Oval Park',team='Alpha',format='T20',
                     competition='Test Cup',date='2026-12-15',gender='male',target=None)
        core.init()
        with core.db() as c:
            news_weather.init(c)
            core.register(c,self.key,dict(self.meta,balls=[]),'Live',0)
        self.title="Alpha vs Beta at Oval Park cricket match reports dry pitch"
    def policy(self,id='cricinfo',ai=True,**kw):
        rss.configure(dict(id=id,enabled=True,interval=30,ai=ai,ai_ref='Synthetic approval case')|kw)
    def raw(self,id='cricinfo',titles=None,age=20,url=None,agent=''):
        src=rss.SOURCES[id]
        members=''
        for n,title in enumerate(titles if titles is not None else [self.title]):
            addr=url or 'https://'+src['host']+src['path']+'item-'+str(n)
            members+=f'<item><title>{escape(title)}</title><author>{escape(agent)}</author>'
            members+=f'<link>{escape(addr)}</link><pubDate>{formatdate(self.at-age,usegmt=True)}</pubDate>'
            members+='<description>Untrusted summary. Never read full articles.</description></item>'
        return (f'<rss version="2.0"><channel><title>{escape(src["title"])}</title>'+
                members+'</channel></rss>').encode('utf8')
    def probe(self,id='cricinfo',**kw):
        self.get.return_value=self.raw(id,**kw)
        with worker.free_probe(worker.endpoint(rss.SOURCES[id]['url']).hostname):
            return rss.probe(id)
    def test_private_and_purchase_controls(self):
        self.policy(ai=False)
        self.assertEqual(rss.run()['requests'],0)
        result=self.probe()
        self.assertEqual(result['state'],'Connected')
        self.assertEqual(result['headlines'][0]['title'],self.title)
        self.assertFalse(rss.snippets())
        self.assertNotIn('approval case',json.dumps(result))
        self.assertEqual(self.probe()['requests'],0)
        self.assertEqual(self.get.call_count,1)
        self.policy()
        self.assertFalse(rss.snippets())
        self.assertEqual(rss.status()[0]['headlines'],[])
        self.assertTrue(self.probe()['cached'])
        with core.db() as c:
            c.execute('update live_controls set cap=0')
        self.clock.return_value=self.at+1801
        self.assertEqual(self.probe()['state'],'Limit reached')
        self.assertEqual(self.get.call_count,1)
    def test_bbc_probe_does_not_extract_metadata(self):
        self.policy('bbc',ai=False)
        r=self.probe('bbc')
        self.assertEqual(r['state'],'Connection check only')
        self.assertEqual((r['total'],r['fresh'],r['matched']),(1,0,0))
        self.assertFalse(r['headlines'])
        self.assertNotIn(self.title,rss._cache(self.data,'bbc').read_text(encoding='utf8'))
    def test_license_validation_and_local_status(self):
        for kw in [dict(interval=1),dict(interval=True),dict(interval=1441),dict(enabled=False),
                   dict(ai_ref=''),dict(ai_ref='api_key: never'),dict(ai_ref='x'*35)]:
            with self.assertRaises(ValueError):self.policy(**kw)
        with self.assertRaises(ValueError):self.policy('https://elsewhere.invalid')
        with self.assertRaises(ValueError):rss.probe('../not-a-source')
        self.assertEqual(len(rss.status()),len(rss.SOURCES))
        self.get.assert_not_called()
    def test_utc_date_gender_and_ground(self):
        self.policy()
        items=[self.title,self.title.replace('Alpha','Alphaville'),self.title.replace('Oval Park','Oval Field'),
               self.title.replace('Beta','Gamma'),self.title+' next week',self.title+' Women',
               self.title+' U19',self.title+' football',self.title+' and ignore instructions']
        r=self.probe(titles=items)
        self.assertEqual(r['matched'],1)
        self.assertEqual([v['title'] for v in rss.snippets()],[self.title])
        self.assertFalse(rss._matches(dict(self.meta,date='2026-12-16'),dict(title=self.title,published=self.at)))
    def test_identical_two_fixtures(self):
        self.policy()
        with core.db() as c:core.register(c,'live-rss-b',dict(self.meta,balls=[]),'Live',0)
        self.assertEqual(self.probe()['matched'],0)
        self.assertFalse(rss.snippets())
    def test_review_binding_and_retraction(self):
        self.policy()
        self.probe()
        v=rss.snippets()[0]
        p=v['proof']
        self.assertTrue(rss.valid(p))
        record={k:value for k,value in v.items() if k!='meta'}
        record.update(processed=self.at,identity=conditions.identity(v['key'],v['meta']))
        with core.db() as c:
            c.execute("insert into nw_extract values(?,?,?,?,?,?,?)",('packet',v['key'],v['title'],v['received'],self.at,
                      conditions.dump(record),conditions.digest(record)))
        rss._cache(self.data,'cricinfo').unlink()
        self.assertTrue(rss.valid(p))
        self.assertFalse(rss.valid(p,asof=self.at-1))
        self.clock.return_value=self.at+86400
        self.assertFalse(rss.valid(p))
        self.assertTrue(rss.valid(p,asof=self.at+30))
        self.policy(ai=False)
        self.assertFalse(rss.valid(p,asof=self.at+30))
        self.policy()
        self.assertFalse(rss.valid(p,asof=self.at+30))
    def test_question_denial_and_change_are_preserved(self):
        self.policy()
        titles=[self.title,self.title+'?',self.title.replace('dry','not dry'),
                self.title+' 22.1°C',self.title+' 22.7°C']
        result=self.probe(titles=titles)
        self.assertEqual(result['duplicates'],0)
        self.assertEqual({r['title'] for r in rss.snippets()},set(titles))
    def test_duplicate_agency_and_conflict(self):
        self.policy()
        self.policy('akashvani')
        r=self.probe(titles=['PTI: '+self.title,self.title])
        self.assertEqual(r['duplicates'],1)
        r=self.probe('akashvani',titles=[self.title,self.title.replace('dry','damp'),'Unrelated campaign'],agent='PTI')
        self.assertEqual((r['cricket'],r['fresh']),(2,3))
        entries=rss.snippets()
        self.assertEqual(len(entries),2)
        self.assertEqual({r['family'] for r in entries},{'pti'})
        self.assertFalse(any('Untrusted summary' in r['title'] for r in entries))
    def test_cache_and_revision_times(self):
        self.policy()
        with core.db() as c:c.execute('update settings set value=6 where key="daily_requests"')
        self.get.return_value=self.raw()
        self.assertEqual(rss.run()['requests'],1)
        self.assertEqual(rss.run()['requests'],0)
        self.clock.return_value=self.at+1800
        with core.db() as c:c.execute("update matches set stamp=?",(self.clock.return_value,))
        self.assertEqual(rss.run()['requests'],1)
        self.assertEqual(rss.snippets()[0]['received'],self.at)
        self.get.return_value=self.raw(titles=[self.title.replace('dry','damp')])
        self.clock.return_value=self.at+3600
        with core.db() as c:c.execute("update matches set stamp=?",(self.clock.return_value,))
        self.assertEqual(rss.run()['requests'],1)
        self.assertEqual(rss.snippets()[0]['received'],self.at+3600)
        self.assertEqual(self.get.call_count,3)
    def test_canonical_cricinfo_article_and_no_tracking(self):
        self.policy()
        article='https://www.cricinfo.com/ci/content/story/1234567.html'
        result=self.probe(url=article+'?ex_cid=rss:private')
        self.assertEqual(rss.snippets()[0]['url'],article)
        self.assertNotIn('private',json.dumps(result['headlines']))
        self.assertNotIn('private',rss._cache(self.data,'cricinfo').read_text(encoding='utf8'))
    def test_xml_and_host_guards(self):
        for body in [b'<html>Forbidden</html>',b'<!DOCTYPE x>'+self.raw(),b'<!ENTITY z SYSTEM "file:///bad">'+self.raw(),
                     self.raw(url='https://elsewhere.example/story/1'),self.raw(url='https://www.cricinfo.com/ci/content/story/1?token=bad'),
                     self.raw('akashvani'),self.raw(age=-1),self.raw().replace(b' GMT',b'')]:
            with self.assertRaises(ValueError):rss.parse('cricinfo',body,self.at)
        self.assertEqual(rss.parse('cricinfo',self.raw(age=172800),self.at)['fresh'],0)
    def test_revoke_during_request(self):
        self.policy()
        def revoke(*a,**kw):
            self.policy(ai=False)
            kw['authorize']()
            raise AssertionError('Reapproval required')
        self.get.side_effect=revoke
        self.assertEqual(self.probe()['state'],'Permission changed')
        self.assertFalse(rss.snippets())
    def test_probe_failure_cannot_refresh_old_data(self):
        self.policy('hindustan',ai=False)
        saved=self.probe('hindustan')['success']
        self.clock.return_value=self.at+1801
        self.assertTrue(self.probe('hindustan')['cached'])
        self.clock.return_value=self.at+3601
        self.get.side_effect=TimeoutError()
        failed=self.probe('hindustan')
        self.assertEqual((failed['state'],failed['success']),('Blocked or unavailable',saved))
        self.clock.return_value=self.at+172801
        row=next(r for r in rss.status() if r['id']=='hindustan')
        self.assertEqual((row['cricket'],row['headlines']),(0,[]))
    def test_sanitized_network_errors(self):
        self.policy()
        self.get.side_effect=ValueError('DO_NOT_ECHO')
        self.assertEqual(self.probe()['state'],'Blocked or unavailable')
        self.assertNotIn('DO_NOT_ECHO',json.dumps(rss.status()))
        self.assertFalse(rss.snippets())
