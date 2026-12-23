"""MatchPulse boundaries. Offline fixtures exercise publication and settlement, never live claims."""
import unittest, tempfile, json, time
from pathlib import Path
from unittest.mock import patch
from collections import defaultdict
import core,pulse38 as p,pulse_runtime38 as rt,pulse_profiles38 as pf,pulse_model38 as model
import pulse_archive38 as db,pulse_learning38 as study,test_view34

def ball(r=1,**kw):
    return dict(legal=1,runs=r,bat=r,wide=0,noball=0,wicket=False,batter_id='a',non_striker_id='z',
                bowler_id='b',batter='A',bowler='B',non_striker='Z')|kw
M=dict(team='A',teams=['A','Z'],format='T20',number=1,target=None,gender='male',date='2026-09-01',competition='International')
REF=dict(low=130,high=180,par=150)
def data(fmt='T20',day='2026-03-01',name='First'):
    return dict(fmt=fmt,id=day,day=day,gender='male',available=day,end=day,names={'a':name},players={'a':dict(runs=71,balls=36)},
        pairs={},sha='x',revision=1)

class Contract(unittest.TestCase):
    def test_asof(self):
        b=[ball(2)]*61
        s=p.prefix(M,b,REF)
        self.assertEqual(s,p.prefix(dict(M,result='won',news='choker',future=[ball(6)]),b,REF))
        def get(key):
            return [data(),data(day='2026-05-01',name='Second')] if key[-1]=='a' else []
        x=pf.profiles(M,s,get)
        y=pf.profiles(dict(M,news='chase master'),s,lambda k:get(k)+[data(day=M['date']),data(day='2027-01-01'),data('ODI')])
        self.assertEqual(x,y)
        self.assertEqual(x['cards'][0]['aliases'],['First','Second'])
        self.assertEqual(x['cards'][2]['matches'],0)
        self.assertEqual(x['cards'][0]['stats']['runs'],142)
        self.assertIn('No style',x['limitations'])
    def test_confirmed_XI(self):
        ids=['%08x'%x for x in range(11)]
        f=dict(lineup=[dict(team='A',player_id=i,substitute=False,player='name'+x) for i,x in enumerate(ids)],batting_team='A')
        roster={str(i):('name'+x,x) for i,x in enumerate(ids)}
        self.assertFalse(rt.lineup(f,roster))
        self.assertEqual(rt.lineup(dict(f,xi_confirmed=True),roster),ids)
        s=p.prefix(M,[ball(2)]*61,REF)
        def get(k):
            return [dict(data(),players={k[-1]:dict(runs=52,balls=35)})] if k[-1] in ids else []
        self.assertGreater(pf.profiles(M,s,get,ids)['values'][-1],0)
        self.assertEqual(pf.profiles(M,s,get,ids[:9])['values'][-1],0)
    def test_observed_burst_only(self):
        b=[ball()]*60
        self.assertNotIn('P06',p.prefix(M,b,REF)['tags'])
        self.assertIn('P06',p.prefix(M,b+[ball(0,wicket=True)]*2,REF)['tags'])
        self.assertTrue(study.label(b+[ball(1,wicket=True)],60,60,60,120,'defense',[100],[80,10,75])['wicket'])
        self.assertEqual(len(set(x['id'] for x in p.registry())),24)
    def test_rules(self):
        b=[ball(1,bat=0,legal=0,wide=1),ball(3,bat=2,legal=0,noball=1),ball(1)]
        s=p.prefix(M,b,REF)
        self.assertEqual((s['n'],s['score'],s['pair'],s['quota']),(1,5,['z','a','b'],23))
        self.assertEqual(p.prefix(M,[ball()]*6,REF)['pair'],['a','z',None])
        self.assertIsNone(p.prefix(M,[ball(non_striker_id=None)],REF)['share'])
        with self.assertRaises(ValueError):p.prefix(dict(M,number=2,target=1),b,REF)
        with self.assertRaises(ValueError):p.prefix(M,[ball(wicket=True)]*11,REF)
        with self.assertRaises(ValueError):p.prefix(M,[ball(1,legal=0)],REF)
        for x in [dict(terminal=True),dict(super_over=True),dict(rules=dict(revised=True))]:
            self.assertIn('held',rt.build(M,b,{},None,dict(complete=True)|x))
    def test_220_and_joint(self):
        m=dict(M,number=2,target=221)
        self.assertIn('P10',p.prefix(m,[ball(2)]*62,REF)['tags'])
        self.assertNotIn('P10',p.prefix(dict(m,format='ODI'),[ball(2)]*62,dict(low=210,high=285,par=245))['tags'])
        packets=[dict(fmt='T20',gender='male',stages=[dict(end=[220]),dict(end=[110,k])]) for k in (9,10)]
        self.assertEqual(p.joint_query(packets,'T20','male')['joint'],1)
        r=dict(n=63,fmt='T20',r=80,w=5,i=2,target=221,group='T20/male',scope='Domestic',ref=REF,pattern=[-.2]*7,game='0',day=M['date'])
        def donor(i):
            return (model.point(r),str(i),'2026-06-01',('defense','early','tie','last')[i%4],220,21,True,[[12,1]]*3,'Domestic')
        bank={model.group(r):[donor(i) for i in range(40)]}
        x=model.joint(r,bank)
        self.assertAlmostEqual(sum(x['partition'].values()),1)
        self.assertLessEqual(x['joint']['highDefense'],x['partition']['defense'])
        self.assertLessEqual(x['joint']['recovery'],x['win'])
        self.assertEqual(x['n'],39)
        self.assertIsNone(model.joint(dict(r,day='2026-06-01'),bank))
    def test_restart(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            c=db.open_db(root);db.log(c,'test',p.registry());c.close()
            c=db.open_db(root);self.assertEqual(json.loads(c.execute("select info from checkpoints where step='test'").fetchone()[0]),p.registry());c.close()
    def test_publication(self):
        g=test_view34.Guest()
        self.addCleanup(g.doCleanups);g.setUp()
        self.enterContext(patch.object(pf,'fetch',return_value=[]))
        self.enterContext(patch.object(p,'reference',return_value=REF))
        g.store(15)
        f=g.show()['match']['forecast']
        self.assertIn('pulse',f)
        self.assertEqual(f['id'],f['pulse']['id'])
        self.assertIn('profiles',f['pulse'])
        self.assertNotIn('profiles',g.show(history=False)['match']['forecast']['pulse'])
        self.assertNotIn('shadow',f['pulse'])
        self.assertNotIn('forecast',g.show(forecasts=False)['match'])
    def test_issued_and_immutable(self):
        a=dict(id='a',state='1',built=12.,cutoff=10,weight=0,shadow={'profiles':.05})
        a['seal']=db.digest(a);doc=dict(forecast_id='a',state={'id':'1'},cutoff=10)
        self.assertTrue(rt.valid(a,doc,13))
        self.assertFalse(rt.valid(a,doc,None))
        labels=defaultdict(list);v=dict(execution={'pulse38':a},forecast=dict(review_id='a'),state_id='1')
        rt.paired(v,1,labels,11)
        self.assertFalse(labels)
        rt.paired(v,1,labels,13)
        self.assertEqual(labels['Pulse shadow profiles'],[(.05,1)])
        a['shadow']['profiles']=.06
        self.assertFalse(rt.valid(a,doc,13))
