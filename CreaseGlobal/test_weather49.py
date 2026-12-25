"""No network. Weather is an estimate, never a measured surface or a win probability."""
import json,os,time,unittest,tempfile
from datetime import datetime,timezone
from unittest.mock import patch
from pathlib import Path
import core,channels44 as ch,guest44,open_match43 as diary,match_weather49 as m
import test_major_context as old

GROUND='Barabati Stadium, Cuttack'
TS=m.stamp('2026-12-24T09:00:00Z')
def fixture(t,site=GROUND):
    return dict(venue=site,origin='tour',start=t,status='Upcoming',format='T20')
def grid(t,site=GROUND):
    lat,lon,_=m.GROUNDS[site]
    def when(t):return datetime.fromtimestamp(t,timezone.utc).isoformat()
    def block(at):
        details=dict(air_temperature=19,relative_humidity=91,dew_point_temperature=18,
            cloud_area_fraction=21,wind_speed=1)
        return dict(time=when(at),data=dict(instant=dict(details=details),next_1_hours=dict(details=dict(precipitation_amount=0))))
    return json.dumps(dict(geometry=dict(coordinates=[lon,lat]),properties=dict(
        meta=dict(updated_at=when(t-7200),units=dict(air_temperature='celsius',dew_point_temperature='celsius',
            wind_speed='m/s',relative_humidity='%',cloud_area_fraction='%',precipitation_amount='mm')),
        timeseries=[block(t+i*3600) for i in range(-2,61)]))).encode()
def frame(t,site=GROUND):
    return dict(checked=t,history=[m.parse(grid(t,site),site,t)])

class Card(unittest.TestCase):
    def test_hours(self):
        f=fixture(TS+4.5*3600)
        d=frame(TS)
        slots=m.project(d,f,GROUND,TS)['hours']
        self.assertEqual(len(slots),6)
        self.assertEqual(slots[0]['valid'],TS+5*3600)
        self.assertEqual(slots[0]['wind'],3.6)
        self.assertNotIn('chance',slots[0])
        self.assertEqual(slots[0]['dew'],'High')
        morning=m.project(d,fixture(TS+16*3600),GROUND,TS)['hours'][0]
        self.assertTrue(morning['dawn'])
        self.assertEqual(morning['dew'],'High')
        for changes,level in ((dict(point=11),'Low'),(dict(cloud=95),'Moderate'),(dict(rain=1),'Not enough evidence')):
            self.assertEqual(m.dew(dict(morning,**changes))[0],level)
        del morning['point']
        self.assertEqual(m.dew(morning)[0],'Not enough evidence')
        self.assertIsNone(m.project(d,f,GROUND,TS+5000))
        self.assertIsNone(m.project(d,f,GROUND,TS-1))
        self.assertIsNone(m.project(d,dict(f,status='Completed'),GROUND,TS))
        self.assertIsNone(m.location(dict(f,venue='Cuttack')))
        self.assertIsNone(m.location(dict(f,origin='provider')))
        self.assertEqual(m.project(d,dict(f,start=f['start']+3600),GROUND,TS)['hours'][0]['valid'],slots[1]['valid'])
        self.assertEqual(m.project(d,fixture(TS-1200),GROUND,TS)['hours'][0]['slot'],1)
        self.assertEqual(m.project(d,fixture(TS+4*3600),GROUND,TS)['observations'],[])
        self.assertEqual([m.interval(TS+i*3600,TS) for i in (48,6,0)], [21600,3600,3600])
    def test_dst_grid(self):
        site='Sydney Cricket Ground, Sydney'
        for date in ('2026-10-03','2026-04-04'):
            t=m.stamp(date+'T12:00:00Z')
            view=m.project(frame(t,site),fixture(t+3600,site),site,t)
            self.assertEqual(view['zone'],'Australia/Sydney')
            self.assertEqual([h['valid'] for h in view['hours']],[t+n*3600 for n in range(1,7)])
    def test_invalid_payload(self):
        with self.assertRaises(ValueError):m.parse(grid(TS),'The Gabba, Brisbane',TS)
        with self.assertRaises(ValueError):m.parse(grid(TS),GROUND,TS+90000)
        payload=json.loads(grid(TS))
        payload['properties']['meta']['units']['wind_speed']='mph'
        self.assertNotIn('wind',m.parse(json.dumps(payload),GROUND,TS)['rows'][0])
        payload['properties']['timeseries'][1]=payload['properties']['timeseries'][0]
        with self.assertRaises(ValueError):m.parse(json.dumps(payload),GROUND,TS)

class Accountant(unittest.TestCase):
    setUp=old.Conditions.setUp
    tick=old.Conditions.tick
    store=old.Conditions.store
    raw=old.Conditions.raw
    policy=old.Conditions.policy
    def test_independent_openmeteo(self):
        import major_context,collector34
        collector34.set_daily('sportmonks',1)
        from contextlib import closing
        with closing(ch.ledger()) as db,db:
            db.execute('insert or replace into meter values(?,?,?,?,?,0)',('api_sportmonks',int(self.at//86400),1,self.at,self.at))
        collector34.transport('sportmonks',429,'3600')
        self.assertEqual(collector34.snapshot('sportmonks',self.at)['remaining'],0)
        self.assertEqual(major_context.refresh()['fresh'],1)
        self.assertEqual(major_context.refresh()['requests'],0)
        self.assertEqual(self.fetch.call_count,1)
        self.assertEqual(collector34.snapshot('sportmonks',self.at)['used'],1)

class Fanout(unittest.TestCase):
    def test_public_path(self):
        self.enterContext(patch('socket.getaddrinfo',side_effect=AssertionError('offline')))
        self.enterContext(patch.object(core,'DATA',Path(self.enterContext(tempfile.TemporaryDirectory()))))
        self.enterContext(patch.object(time,'time',return_value=TS))
        self.enterContext(patch.object(m,'allowed',return_value=True))
        self.enterContext(patch.object(m,'permit',return_value=True))
        core.init()
        def dispatch(site,d):
            d.update(frame(TS),floor=TS+2000)
        f=fixture(TS+7200)
        with patch.object(m,'request',side_effect=dispatch) as req:
            self.assertTrue(m.update(GROUND,[f,dict(f,start=TS+10800)],TS))
            self.assertFalse(m.update(GROUND,[dict(f,toss=True)],TS+1900))
            with core.db() as db:
                for i in range(500):
                    v=m.attach(db,f,TS+30)
                    self.assertEqual(v['weather49']['hours'][0]['slot'],0)
                    self.assertEqual(v['weather49']['weight'],0)
                    self.assertNotIn('weather49',f)
                self.assertNotIn('weather49',m.attach(db,f,TS+4600))
            self.assertEqual(req.call_count,1)
            print('Weather replay: 2 fixtures, 500 projections, 1 scheduled upstream request, 0 reader calls.')
