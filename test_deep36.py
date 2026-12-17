import unittest,math,time,json
from unittest.mock import patch
import history36 as h,deep36 as d,windows36 as win,extract36 as ext,weather36 as met,features29 as f
from collections import defaultdict
class TestDated(unittest.TestCase):
    def test_purge(self):
        self.assertEqual(d.split('2026-06-30','2026-07-01','T20/male'),'purge')
        self.assertEqual(d.split('2026-10-31','2026-11-01','Test/male'),'purge')
        self.assertEqual(d.split('2026-07-01','2026-07-01','T20/female'),'cal')
        self.assertEqual(d.split('2026-06-01','2026-06-02','First-class/male'),'cal')
        self.assertEqual(d.split('2026-12-17','2026-12-17','ODI/male'),'future')
    def test_clock(self):
        t={};h.update(t,{'a':[10,1,2,1,2]},12)
        with self.assertRaises(ValueError):h.update(t,{'a':[1,0,0,0,1]},11)
        h.update(t,{'a':[3,0,0,0,3]},252)
        self.assertEqual(t['a'],[252,13,1,2,1,5,8,.5,1])
    def test_prefix(self):
        s=f.State('T20',2,110);p=d.Seen()
        b=dict(runs=4,bat=4,legal=True,batter_id='B',non_striker_id='C',bowler_id='Z',wicket=0)
        p.add(b);s.update(b)
        self.assertEqual(p.a['B'][4],1)
        x=d.covariates(p,{}.get,101,s,'early','ground','comp','bat','bowl')
        self.assertEqual(len(x),61)
        b['bat']=0
        self.assertEqual(d.covariates(p,{}.get,101,s,'early','ground','comp','bat','bowl'),x)
        p.add(dict(b,runs=1,legal=False,wide=1))
        self.assertEqual(p.a['B'][0],1)
    def test_exclude(self):
        w=d.coeff([[3.,1.],[1.,3.]],[[2.,1.]],1.,{0})
        self.assertEqual(w,[[0.,.25]])
    def test_early(self):
        vote=dict(state='a',weight=0,version='v',trained=1,built=2,cut='1',day='2',p=[.25]*6,weights=[1]+[0]*5,blend=.25)
        t=dict(vote,probabilities=vote['p'],independent=False,scope='Prospective shadow',deep36=dict(vote,raw=vote))
        payload=dict(execution={'six29':t},state_id='a');labels=defaultdict(list)
        d.sx.paired(payload,1,labels,1.9);self.assertFalse(labels)
        d.sx.paired(payload,1,labels,2.1);self.assertEqual(len(labels),21)
        self.assertEqual(sum(k.startswith(('Selected36 ','Residual36 ')) for k in labels),14)
        labels.clear();t['weight']=1
        d.sx.paired(payload,1,labels,4);self.assertFalse(labels)
    def test_window(self):
        row=['day','x',[1,0],[.2,.8],1]
        t=dict(prior=1.,beta=[[1.,2.],[0.,1.]])
        self.assertAlmostEqual(sum(win.infer('match',t,row,1)),1.)
        self.assertEqual(win.infer('match',t,row,0),row[-2])
        self.assertEqual(win.infer('5',dict(prior={},beta=[[-6.,2.]]),['','',[2.,1.],2.,3],1),0.)
    def test_evidence(self):
        self.assertTrue(len(ext.packet())<=4096)
        self.assertEqual(ext.reviewed(['grip','dew'],{'pitch/grip'}),{'pitch/grip'})
        self.assertRaises(ValueError,ext.reviewed,['unrecognized'],{'pitch/grip'})
        self.assertRaises(ValueError,ext.parse,json.dumps(dict(candidates=[])))
    def test_forecast_first(self):
        day='2027-01-03';v=met.midnight(day)
        site=dict(lat=10,lon=10,venue='A')
        data={k:[10.]*24 for k in met.FIELDS}
        data['time']=[day+f'T{i:02d}:00'for i in range(24)]
        doc=dict(latitude=10,longitude=10,utc_offset_seconds=0,hourly=data,hourly_units={k:u for k,(u,*_)in met.FIELDS.items()})
        self.assertEqual(len(met.parse(doc,site,day,v-86400)['x']),7)
        self.assertRaises(ValueError,met.parse,doc,site,day,v-13*3600)
        doc['hourly']['time'].pop()
        self.assertRaises(ValueError,met.parse,doc,site,day,v-86400)
    def test_private(self):
        with patch.object(met.worker,'offline',return_value=True):
            self.assertRaises(ValueError,met.allow)
