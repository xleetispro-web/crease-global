import unittest,json,time
import atmos25 as a,test_major_context as t,major_context as ctx,core,pitch23
class Flow(unittest.TestCase):
    setUp=t.Conditions.setUp
    tick=t.Conditions.tick
    store=t.Conditions.store
    def test_refresh(self):
        for elapsed,temp in [(0,26),(3601,30)]:
            self.tick(elapsed,innings=1)
            self.packet['hourly'].update(temperature_2m=[temp],surface_pressure=[999],wind_direction_10m=[250])
            self.packet['hourly_units'].update(surface_pressure='hPa',wind_direction_10m='°')
            self.fetch.return_value=json.dumps(self.packet)
            self.assertEqual(ctx.refresh()['fresh'],1)
            with core.db() as c:
                data=a.display(c,self.f,time.time(),{'wet_ball':True})
                import situation_evidence
                grid=situation_evidence._weather(c,self.f,time.time())
                self.assertEqual(pitch23.hypothesis(dict(weather=grid,cut24=time.time())),'grid rain scenario')
            self.assertEqual(data['rows'][1]['pressure'],999)
            self.assertEqual(data['zone'],'America/Dominica')
            self.assertEqual(data['trend'].startswith('Cooling and'),temp==26)
            self.assertTrue(data['reports']['wet_ball'])
            self.assertEqual(data['weight'],0)
            self.assertEqual(ctx.refresh()['requests'],0)
    def test_upcoming(self):
        self.tick(0,status='Upcoming',start=self.at+600,provider_status='NS')
        self.assertEqual(ctx.refresh()['fresh'],1)
        with core.db() as c:
            self.assertEqual(a.display(c,self.f,time.time(),{})['innings'],'pre-match')
        self.tick(300,status='Upcoming')
        self.assertEqual(ctx.refresh()['requests'],0)
    def test_no_probability(self):
        self.assertIn('uncertain',a.assess([{'humidity':100}],{})['trend'])
