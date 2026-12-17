import unittest,pitch23,research24,sqlite3,time,live_costs,tempfile
from pathlib import Path
class Integration(unittest.TestCase):
    def test_rain(self):
        w=dict(kind='estimate',model='Open-Meteo default grid',available=9000,valid=8999,proof='fixture',values=dict(liquid_rain_mm=.1))
        e=dict(weather=[w],cut24=9100)
        h=pitch23.hypothesis
        self.assertEqual(h(e),'grid rain scenario')
        for k,v in [('valid',9101),('available',200),('proof',''),('kind','forecast'),('values',{})]:
            self.assertIsNone(h(dict(e,weather=[w|{k:v}])))
        self.assertIsNone(h(dict(e,conflicts=['pitch'])))
        self.assertEqual(h(dict(e,values={'pitch':'dry'})),'persistent')
    def test_unique(self):
        m=dict(name='India vs Australia',venue='Manuka Oval',date='1970-01-01',gender='male',competition='T20')
        item=dict(title='India vs Australia at Manuka Oval pitch and injury report',published=123)
        self.assertEqual(research24.classify([(1,m)],item),(1,['pitch','injury / fitness']))
        self.assertIsNone(research24.classify([(1,m),(2,m)],item))
    def test_budget(self):
        import test_live_lab,core
        test_live_lab.Budget.setUp(self)
        c=self.enterContext(core.db())
        def fixed():return live_costs.budget(c,Path('.'),time.time(),'2030-03')['fixed']
        start=fixed()
        for month,amount in [('2030-01',320),('2030-02',0)]:
            c.execute("insert into cost_records(month,service,committed,actual,per_thousand,recorded) values(?,'sportradar',?,0,0,0)",(month,amount))
            self.assertEqual(fixed(),start+amount)
