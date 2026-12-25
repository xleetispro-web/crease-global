"""No network, no installed state. Synthetic fixtures, grids and licensed RSS snippets."""
from datetime import datetime,timezone
import json
import os
import time
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs,urlsplit

import core
import evidence
import major_context as ctx
import major_http as net
import rss_live as rss
import test_rss_live as seeds
import test_meteo_live as wx
import worker


class Conditions(unittest.TestCase):
    raw=seeds.Reader.raw
    policy=seeds.Reader.policy

    def setUp(self):
        seeds.Reader.setUp(self)
        self.fakepin=self.enterContext(patch.object(net,'pin',return_value='dummy-approval'))
        self.fetch=self.enterContext(patch.object(evidence,'fetch'))
        self.enterContext(patch.object(evidence,'now',side_effect=lambda:datetime.fromtimestamp(time.time(),timezone.utc)))
        self.f=dict(id=42,source='Sportmonks',status='Live',start=self.at-1200,received=self.at,
                    teams=['West Indies','England'],title='West Indies vs England',venue='Windsor Park',
                    venue_id=116,country_id=380155,city='Roseau',format='T20',gender='male',league='Test Cup',
                    league_id=11,date='2026-12-15')
        self.title='West Indies vs England at Windsor Park cricket reports dry pitch'
        with core.db() as c:
            net.init(c)
            c.execute("insert into major_ctl values(1,?,?,1,NULL,'',0,0,0,?,'Major')",
                      (net.pin(core.DATA),net.STOP,self.at))
        self.tick(0)

    def tick(self,elapsed,**kw):
        now=self.at+elapsed
        self.clock.return_value=now
        self.f.update(received=now,**kw)
        self.packet=dict(wx.payload(now),latitude=15.30,longitude=-61.38)
        self.fetch.return_value=json.dumps(self.packet)
        self.store(self.f)
        with core.db() as c:
            c.execute('update major_ctl set last_live=?',(now,))

    def store(self,f):
        with core.db() as c:
            c.execute('insert or replace into major_fixtures values(?,?,?,?,?,?,?)',
                      (f['id'],f['start'],f['status'],f['league'],f['received'],json.dumps(f),json.dumps(f)))

    def view(self):
        with core.db() as c:
            return ctx.context(c,self.f,time.time())

    def news(self,*titles,age=20):
        self.policy()
        cfg=rss._cfg(core.DATA,'cricinfo')
        parsed=rss.parse('cricinfo',self.raw(titles=titles or [self.title],age=age),self.at)
        rss._save(core.DATA,'cricinfo',dict(parsed,id='cricinfo',success=self.at,grant=cfg['grant']))

    def test_grid_is_private_approved_and_shared(self):
        self.store(dict(self.f,id=44))
        self.assertNotIn('Weather',self.view())
        self.assertEqual(ctx.refresh(),dict(requests=1,fresh=1,blocked=0))
        self.assertIn('Open-Meteo',self.view()['Weather'])
        self.assertIn('28 °C',self.view()['Weather'])
        self.assertIn('forecast',self.view()['Weather'])
        self.assertIn('unknown',self.view()['Weather'])
        self.fetch.assert_called_once()
        url=self.fetch.call_args.args[0]
        self.assertEqual(urlsplit(url).netloc,'api.open-meteo.com')
        self.assertTrue(url.startswith('https://api.open-meteo.com/v1/forecast?'))
        self.assertAlmostEqual(float(parse_qs(urlsplit(url).query)['longitude'][0]),-61.384194)
        self.assertNotIn('dummy-approval',url)
        self.assertNotIn('apikey',url)
        self.get.assert_not_called()
        self.tick(899)
        self.assertFalse(ctx.refresh()['requests'])
        self.tick(900)
        self.assertFalse(ctx.refresh()['requests'])
        self.tick(3599)
        self.assertFalse(ctx.refresh()['requests'])
        self.tick(3600)
        self.assertEqual(ctx.refresh()['fresh'],1)
        self.tick(7501)
        self.assertNotIn('Weather',self.view())
        with core.db() as c:
            self.assertEqual(worker.setting(c),0)
            self.assertEqual(worker.usage(c)['calls'],2)
            self.assertEqual(c.execute("select calls,milli_inr from call_costs where service='openmeteo'").fetchone()[:],(2,0))

    def test_unknown_and_conflicting_venue_or_clock(self):
        for kw in [dict(venue='Windsor'),dict(city='London'),dict(country='Dominican Republic'),
                   dict(country_id=0),dict(venue_id=115),dict(country_id=None),dict(city=''),
                   dict(venue_id=116.0),dict(country_id=True),dict(status='Upcoming'),dict(start=self.at+1),
                   dict(source='Unknown'),dict(date='2026-12-13')]:
            self.store(dict(self.f,**kw))
            self.assertFalse(ctx.refresh()['requests'],kw)
        self.fetch.assert_not_called()

    def test_all_confirmed_venue_tuples_reject_partial_or_changed_records(self):
        known = [(11,'Melbourne Cricket Ground','Jolimont,  Melbourne, Victoria',98,'Melbourne Cricket Ground'),
                 (34,"Lord's",'London',462,"Lord's"),
                 (46,'Wankhede Stadium','Mumbai',153732,'Wankhede Stadium, Mumbai'),
                 (64,'Eden Gardens','Kolkata',153732,'Eden Gardens, Kolkata'),
                 (116,'Windsor Park','Roseau',380155,'Windsor Park, Roseau, Dominica')]
        for vid,name,city,cid,catalog in known:
            f=dict(self.f,venue=name,venue_id=vid,country_id=cid,city=city)
            self.assertEqual(ctx.site(f)['venue'],catalog)
            for change in (dict(venue_id=vid+1),dict(country_id=cid+1),dict(city='Melbourne'),
                           dict(country='Unknown'),dict(venue=name+'1'),dict(country_id=float(cid))):
                self.assertIsNone(ctx.site(dict(f,**change)))

    def test_paused_expired_changed_key_offline_and_stale(self):
        with patch.dict(os.environ,CREASE_OFFLINE='1'):
            self.assertFalse(ctx.refresh()['requests'])
            self.assertEqual(self.view(),{})
        with patch.object(net,'pin',return_value='rotated'):
            self.assertFalse(ctx.refresh()['requests'])
        with patch.object(net,'STOP',self.at):
            self.assertFalse(ctx.refresh()['requests'])
        with patch.object(self.clock,'return_value',self.at+91):
            self.assertFalse(ctx.refresh()['requests'])
        with core.db() as c:c.execute('update major_ctl set enabled=0')
        self.assertFalse(ctx.refresh()['requests'])
        self.fetch.assert_not_called()

    def test_revocation_during_read_cannot_fill_cache(self):
        def cancel(*args,**kwargs):
            with core.db() as c:c.execute('update major_ctl set enabled=0')
            return json.dumps(self.packet)
        self.fetch.side_effect=cancel
        self.assertEqual(ctx.refresh(),dict(requests=1,fresh=0,blocked=1))
        with core.db() as c:c.execute('update major_ctl set enabled=1')
        self.assertNotIn('Weather',self.view())

    def test_budget_cadence_and_host_caps(self):
        with core.db() as c:
            c.execute("update settings set value=1 where key='daily_requests'")
            c.execute("insert into usage values(?,?,?,?)",(worker.day(),net.HOST,0,self.at))
        self.assertFalse(ctx.refresh()['requests'])
        with core.db() as c:
            c.execute("update settings set value=0 where key='daily_requests'")
            c.executemany("insert into usage values(?,?,?,?)",[(worker.day(),worker.WEATHER,0,self.at)]*96)
        self.assertFalse(ctx.refresh()['requests'])
        self.fetch.assert_not_called()

    def test_paid_rate_and_budget_stops(self):
        for rate,level in [(1,'OK'),(0,'Review'),(0,'Stop')]:
            b=dict(level=level,services=[dict(key='openmeteo',per_thousand=rate)])
            with patch.object(ctx.live_costs,'budget',return_value=b):
                self.assertFalse(ctx.refresh()['requests'])
        self.fetch.assert_not_called()

    def test_bad_grid_units_or_cache(self):
        self.fetch.return_value=json.dumps(wx.payload(self.at))
        self.assertEqual(ctx.refresh(),dict(requests=1,fresh=0,blocked=1))
        self.assertFalse(ctx.refresh()['requests'])
        self.tick(900)
        self.packet['current_units']['rain']='inch'
        self.fetch.return_value=json.dumps(self.packet)
        self.assertEqual(ctx.refresh(),dict(requests=1,fresh=0,blocked=1))
        self.assertNotIn('Weather',self.view())
        self.tick(1800)
        self.assertEqual(ctx.refresh()['fresh'],1)
        with core.db() as c:c.execute("update weather_location set proof='corrupt'")
        self.assertNotIn('Weather',self.view())

    def test_licensed_topics_keep_opinion_separate(self):
        self.news(self.title,self.title.replace('reports dry pitch','former cricketer predicts batting'),
                  self.title.replace('dry pitch','an injury'))
        output=self.view()
        self.assertEqual(set(output),{'News','Pitch','Experts'})
        self.assertIn('Injury',output['News'])
        self.assertIn('Former player',output['Experts'])
        self.assertIn('dry',output['Pitch'])
        self.assertNotIn(self.title,str(output))
        self.fetch.assert_not_called()
        self.get.assert_not_called()
        self.news(self.title,self.title.replace('dry','damp'))
        self.assertIn('conflicting',self.view()['Pitch'])

    def test_private_only_freshness_and_ambiguous_match(self):
        self.news()
        self.policy(ai=False)
        with patch.object(rss,'_read',side_effect=AssertionError('private reading only')):
            self.assertNotIn('Pitch',self.view())
        self.news(age=90000)
        self.assertNotIn('Pitch',self.view())
        self.news(self.title.replace('Windsor Park','Other Park'))
        self.assertNotIn('Pitch',self.view())
        self.news()
        self.store(dict(self.f,id=43))
        self.assertNotIn('Pitch',self.view())


if __name__=='__main__':
    unittest.main()
