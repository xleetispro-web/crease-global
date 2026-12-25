"""Clock alignment, source boundaries, dew labels and stale weather. No network."""
import unittest
import stadium53 as wx
from test_weather49 import GROUND,TS,frame,fixture,m

class Stadium(unittest.TestCase):
    def setUp(self):
        a,b,_=m.GROUNDS[GROUND]
        self.s=dict(venue=GROUND,lat=a,lon=b)
        self.f=fixture(TS+4*3600)
        self.rows=[dict(valid=TS+i*3600,kind='forecast',air_c=21,dew_c=20,wind_kmh=7,humidity=92,cloud_pct=5,
                        rain_probability_pct=20+i,rain_mm=0) for i in range(11)]
        self.rows.insert(0,dict(self.rows[0],valid=TS+900,kind='grid',humidity=96))
        self.sample=dict(matchHours=self.rows,received=TS+905,grid=[a,b])
    def packet(self,delta=920):
        return wx.private_card(self.sample,self.s,self.f,TS+delta)
    def test_now_and_match_hour(self):
        packet=self.packet()
        self.assertEqual(packet['weight'],0)
        n=packet['current53']
        self.assertEqual((n['humidity'],n['chance'],n['until'],n['fetched']),(96,21,TS+3600,TS+905))
        self.assertEqual(packet['hours'][0]['chance'],25)
        self.assertEqual(packet['hours'][1]['dew'],'High')
        self.assertEqual(packet['signal53'],dict(high=5,elevated=5,total=5))
        self.assertNotIn('dew_probability',n)
        self.assertEqual(self.packet(3700)['current53']['chance'],22)
    def test_partial_data_and_wetting(self):
        self.rows[2].pop('rain_probability_pct')
        self.rows[2].pop('rain_mm')
        n=self.packet()['current53']
        self.assertNotIn('chance',n)
        self.assertEqual(n['dew'],'Not enough evidence')
        self.rows[6]['rain_mm']=1
        self.assertIsNone(self.packet()['signal53'])
        self.assertEqual(self.packet()['hours'][0]['dew'],'Not enough evidence')
        self.assertIsNone(wx.signal([dict(slot=0,dew='High')],2))
        levels=['Moderate','Low','High','Low']
        self.assertEqual(wx.signal([dict(slot=i,dew=l) for i,l in enumerate(levels)],4),
            dict(high=1,elevated=2,total=4))
    def test_cross_midnight_delayed_start_and_dst(self):
        for when,ground in [('2026-12-24T18:00:00Z',GROUND),('2026-10-03T14:00:00Z','Sydney Cricket Ground, Sydney'),
                           ('2026-04-04T14:00:00Z','Sydney Cricket Ground, Sydney'),('2026-12-24T00:00:00Z',GROUND)]:
            clock=m.stamp(when)
            a,b,zone=m.GROUNDS[ground]
            station=dict(lat=a,lon=b)
            rows=[dict(v,valid=clock+v['valid']-TS)for v in self.rows]
            s=dict(received=clock+905,matchHours=rows,grid=[a,b])
            start=clock+3600
            def at(start):
                return wx.private_card(s,station,dict(self.f,start=start,venue=ground),clock+920)
            card=at(start)
            self.assertEqual(card['zone'],zone)
            self.assertEqual(card['hours'][0]['valid'],start)
            self.assertEqual(card['hours'][1]['chance'],at(start+3600)['hours'][0]['chance'])
            self.assertNotIn('dew_probability',card)
            self.assertIsNone(at(clock+172800+1000))
            self.assertIsNone(wx.private_card(s,station,dict(self.f,start=start,venue=ground,dateOnly=True),clock+920))
    def test_station_scope_and_expiry(self):
        self.assertIsNone(self.packet(900))
        self.assertIsNone(self.packet(4806))
        self.assertIsNone(wx.private_card(self.sample,self.s,dict(self.f,venue='other'),TS+920))
        self.assertIsNone(wx.private_card(self.sample,self.s,dict(self.f,status='Completed'),TS+920))
        self.sample['grid']=[0,0]
        self.assertIsNone(self.packet())
    def test_public_separate(self):
        d=m.project(frame(TS),self.f,GROUND,TS+905)
        self.assertEqual(d['current53']['end'],TS+3600)
        self.assertEqual(d['source'],'MET Norway')
        self.assertNotIn('personal53',d)
        self.assertNotIn('chance',d['current53'])
    def test_duplicates(self):
        self.rows.append(self.rows[2])
        self.assertIsNone(self.packet())

class Automatic(unittest.TestCase):
    from test_major_context import Conditions
    setUp=Conditions.setUp
    store=Conditions.store
    tick=Conditions.tick
    def test_two_venues_one_request_and_isolated_grid_rejection(self):
        import core,major_context as ctx,open_match43 as diary,hosting44,json,worker
        from unittest.mock import patch
        from urllib.parse import urlsplit,parse_qs
        (core.DATA/'server35.flag').touch()
        policy=dict(online=True,guests=True,until=self.at+10000)
        self.enterContext(patch.object(hosting44,'read',return_value={'policy':policy}))
        self.enterContext(patch.object(diary.archive,'permit',return_value=True))
        games={str(i):dict(fixture(self.at+7200,k),origin='bbl',id=str(i))
            for i,k in enumerate(['Perth Stadium, Perth','Sydney Cricket Ground, Sydney','Perth Stadium, Perth'])}
        with core.db() as c:
            diary.init(c)
            c.execute('delete from major_fixtures')
            diary.put(c,'bbl',dict(source='bbl',cards=games,at=self.at-1),self.at+9000)
        def fetch(url,**kwargs):
            kwargs['authorize']()
            q=parse_qs(urlsplit(url).query)
            return json.dumps([dict(self.packet,latitude=float(a),longitude=float(b),location_id=i)
                for i,(a,b) in enumerate(zip(q['latitude'][0].split(','),q['longitude'][0].split(',')))])
        self.fetch.side_effect=fetch
        result=ctx.refresh()
        self.assertEqual(result,dict(fresh=2,locationsReserved=2,requests=1,blocked=0))
        self.assertEqual(ctx.refresh()['requests'],0)
        self.assertEqual(self.fetch.call_count,1)
        with core.db() as c:
            self.assertEqual(c.execute('select count(*) from usage where host=?',(worker.WEATHER,)).fetchone()[0],2)
        sites=[dict(lat=-33.89,lon=151.2),dict(lat=-33.84,lon=151.1)]
        self.fetch.side_effect=None
        packet=dict(self.packet,latitude=-33.85,longitude=151.2)
        self.fetch.return_value=json.dumps([packet,dict(packet,location_id=0)])
        a,b=ctx.met._batch(sites,lambda:None)
        self.assertTrue(a);self.assertIsNone(b)
        self.fetch.return_value=json.dumps([packet])
        self.assertRaises(ValueError,ctx.met._batch,sites,lambda:None)
    def test_open_venue_queue_and_revoke(self):
        import core,major_context as ctx,open_match43 as diary,hosting44,json
        from unittest.mock import patch
        (core.DATA/'server35.flag').touch()
        policy=dict(online=True,guests=True,until=self.at+10000)
        self.enterContext(patch.object(hosting44,'read',return_value={'policy':policy}))
        self.enterContext(patch.object(diary.archive,'permit',return_value=True))
        game=dict(fixture(self.at+7200,'Perth Stadium, Perth'),origin='bbl',id='calendar')
        with core.db() as c:
            diary.init(c)
            c.execute('delete from major_fixtures')
            diary.put(c,'bbl',dict(source='bbl',cards={'a':game,'b':dict(game,start=self.at+10800,id='later')},at=self.at),self.at+9000)
            self.assertEqual(len(wx.calendar(c,self.at)),2)
        for elapsed,due in [(0,1),(1,0),(3599,0),(3600,1)]:
            self.tick(elapsed)
            with core.db() as c:c.execute('delete from major_fixtures')
            self.packet.update(latitude=-31.95,longitude=115.89)
            self.fetch.return_value=json.dumps(self.packet)
            self.assertEqual(ctx.refresh()['fresh'],due)
        self.assertEqual(self.fetch.call_count,2)
        with core.db() as c:
            self.assertEqual(len(wx.owner(c,self.at+3600)),2)
            policy.update(maintenance=True)
            self.assertEqual(wx.owner(c,self.at+3600),[])
        self.assertEqual(self.fetch.call_count,2)
