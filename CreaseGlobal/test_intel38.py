"""Isolated operational checks. No real grant, dispatch or live outcome."""
import unittest,sqlite3,json,datetime as dt,tempfile
from unittest.mock import patch
import intel38 as it,evolution38 as evo,tools38,meteo_live as met,desk40,forecast34,major_context as ctx

class Horizon(unittest.TestCase):
    def setUp(self):
        c=self.c=sqlite3.connect(':memory:');self.addCleanup(c.close)
        c.executescript('create table major_fixtures(id,start,status,summary,received,detail); create table major_watch(id,prepare,brief);')
        it.schema(c)
        self.t=1780000000
        self.f=dict(id=23,status='Upcoming',start=self.t+172800,received=self.t,teams=['A','B'],league='Competition',
                    venue='Barabati Stadium',venue_id=800,city='Cuttack',country_id=153732,gender='female',format='ODI')
        self.enterContext(patch.object(ctx,'_news',return_value={}))
        self.addCleanup(patch.stopall)
    def refresh(self,t):
        self.c.execute('delete from major_fixtures')
        f=self.f;self.c.execute('insert into major_fixtures values(?,?,?,?,?,null)',(23,f['start'],f['status'],json.dumps(f),f['received']))
        return it.refresh(self.c,t,'test',self.t+300000)
    def test_boundary_change_cancel(self):
        self.assertEqual(self.refresh(self.t-1)['count'],0)
        self.assertEqual(self.refresh(self.t)['changed'],1)
        v=it.get(self.c,23);self.assertEqual(v['first'],self.t)
        self.assertEqual(self.refresh(self.t+60)['unchanged'],1)
        self.assertEqual(v['due'],it.get(self.c,23)['due'])
        self.f.update(start=self.t+3800,received=self.t+120,city='Unknown')
        self.assertEqual(self.refresh(self.t+120)['changed'],1)
        x=it.get(self.c,23);self.assertEqual(x['due'],self.t+200)
        self.assertEqual(x['versions'][0]['id'],v['revision']);self.assertEqual(x['serial'],2)
        self.f['xi_confirmed']=True
        self.assertEqual(self.refresh(self.t+145)['changed'],1)
        self.f['status']='Cancelled'
        self.assertEqual(self.refresh(self.t+160)['count'],0);self.assertFalse(it.get(self.c,23))
    def test_ingestion_restart(self):
        self.refresh(self.t);self.c.commit()
        c=sqlite3.connect(':memory:');self.addCleanup(c.close);self.c.backup(c)
        self.assertEqual(it.refresh(c,self.t+60,'test',self.t+300000)['unchanged'],1)
        it.toggle(c,False);self.assertFalse(it.enabled(c))
        self.assertRaises(ValueError,it.toggle,c,'true')
    def test_reauth(self):
        with patch.object(desk40.acct,'reauth',side_effect=ValueError):
            self.assertRaises(ValueError,desk40.dispatch,self.c,dict(op='auto38',enabled=False,current='dummy',confirm=True),{},None)
        self.assertTrue(it.enabled(self.c))
    def test_tools_bound(self):
        self.refresh(self.t);v=it.get(self.c,23);a=dict(fixture=23,revision=v['revision'])
        self.assertEqual(tools38.resolve('get_match_context',a,v,self.t)['format'],'ODI')
        for bad in (dict(a,fixture=99),dict(a,url='file:'),dict(a,revision='new')):
            self.assertRaises(ValueError,tools38.resolve,'get_match_context',bad,v,self.t)
        self.assertRaises(ValueError,tools38.resolve,'get_match_context',a,v,self.t-1)
        self.assertRaises(ValueError,tools38.resolve,'run',a,v,self.t)
        self.assertIsNone(tools38.resolve('get_venue_forecast',a,v,self.t))
        self.assertEqual(tools38.resolve('get_source_evidence',a,v,self.t)['reference'],'fixtures/23')
    def test_tools_no_fabricated_capability(self):
        out=tools38.select([dict(name='models/gemini-fake',supportedGenerationMethods=['embedContent']),
                            dict(name='models/gemini-2.5-pro',supportedGenerationMethods=['generateContent'])],'gemini-fake')
        self.assertIsNone(out['routine']);self.assertEqual(out['review'],['gemini-2.5-pro'])
    def test_future_weather_units(self):
        import atmos25
        t=dt.datetime(2026,12,23,tzinfo=dt.timezone.utc).timestamp()
        grid=dict(hourly=dict(time=['2026-12-25T01:00'],temperature_2m=[28.1],relative_humidity_2m=[79]),
                  hourly_units=dict(time='iso8601',temperature_2m='°C',relative_humidity_2m='%'))
        self.assertFalse(atmos25.parse(grid,t)['rows'])
        s=atmos25.parse(grid,t,60);self.assertEqual(s['rows'][0]['air_c'],28.1);self.assertIsNone(s['issued'])
        grid['hourly_units']['temperature_2m']='°F';self.assertNotIn('air_c',atmos25.parse(grid,t,60)['rows'][0])
    def test_rolling(self):
        self.assertEqual(evo.boundary('2024-02-29'),'2022-02-28')
        dates=['2022-02-27','2022-02-28','2024-02-29']
        rows=[dict(day=t,id=i,revision=1,available=t,sha='',pairs={'a:b':dict(attempts=2,runs=4,legal=1,dots=0,boundaries=1,dismissals=0)}) for i,t in enumerate(dates)]
        x=evo.matchup(rows,'a','b','2024-02-29')
        self.assertEqual(x['recent']['dates'],['2022-02-28']);self.assertEqual(x['older']['dates'],['2022-02-27'])
        self.assertEqual(x['recent']['dismissals'],0)
        for item in rows:item.update(players={'a':dict(balls=0,deliveries=4,taken=1)})
        self.assertEqual(evo.form(rows,'a',False)['series'][0]['count'],0)
        self.assertEqual(evo.form(rows,'a',True)['series'][0]['count'],3)
    def test_bad_rss_does_not_block(self):
        with patch.object(ctx,'_news',side_effect=ValueError()):
            self.assertEqual(self.refresh(self.t)['count'],1)
            self.assertIn('unavailable',it.get(self.c,23)['news']['News'])
    def test_scope_and_expiration(self):
        self.refresh(self.t)
        self.assertFalse(it.get(self.c,23,self.t+172800))
        self.assertEqual(it.refresh(self.c,self.t+50,'different',self.t+300000)['changed'],1)
        self.assertEqual(it.get(self.c,23)['first'],self.t+50)
    def test_ground(self):
        x=dict(self.f,city='St Kilda, Melbourne, Victoria',venue='Junction Oval',country_id=98)
        self.assertEqual(ctx.site(x)['lat'],-37.85583)
        self.assertIsNone(ctx.site(dict(x,country_id=146)))
        self.assertIsNone(ctx.site(dict(x,city='Sydney')))
        self.assertIsNone(ctx.site(dict(x,venue_id=11)))
        ts=dt.datetime(2026,12,24,8,15,tzinfo=dt.timezone.utc).timestamp()
        self.assertIn('19:15:00+11:00',it.venue_time(x,ts))
    def test_incomplete_revision(self):
        self.refresh(self.t)
        self.f.update(received=self.t+600)
        self.assertEqual(self.refresh(self.t+120)['errors'],1)
        self.assertFalse(it.get(self.c,23))
    def test_revision_link(self):
        from contextlib import nullcontext
        self.refresh(self.t)
        day=dt.datetime.fromtimestamp(self.f['start'],dt.timezone.utc).date().isoformat()
        doc=dict(cutoff=self.t+1,state=dict(fixture=23,format='ODI',teams=['A','B'],venue=self.f['venue'],
                  competition='Competition',date=day,category='female'))
        with patch.object(it.core,'db',return_value=nullcontext(self.c)),patch.object(it,'access',return_value=('test',self.t+300000)),patch.object(it.time,'time',return_value=self.t+2):
            ref=it.evidence(doc)
            self.assertEqual(ref['weight'],0)
            self.assertIn('get_match_context',ref['inputs'])
            self.assertIsNone(it.evidence(dict(doc,cutoff=self.t-1)))
            self.f.update(toss='B',received=self.t+2)
            self.refresh(self.t+2)
            self.assertIsNone(it.evidence(doc))
            self.assertNotEqual(ref['ref'],it.get(self.c,23)['revision'])
