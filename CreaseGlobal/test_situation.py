"""Controlled state tests and real historical IPL prefixes with mock transport. No egress."""
from unittest.mock import patch
import unittest,time,datetime,json
import test_major_schedule as replay
import core,major_live as live,major_research as sm,activation,situation as lab,situation_state as state
import test_situation_model as sample
class Integrated(unittest.TestCase):
    setUp=replay.Scheduler.setUp
    read=replay.Scheduler.read
    poll=replay.Scheduler.poll
    def test_provenance_revision_does_not_reissue_baseline(self):
        i,j=replay.GAMES[:2]
        self.enterContext(patch('worker.offline',return_value=False))
        self.poll([replay.recorded(x,40,self.start) for x in (i,j)])
        with core.db() as c:
            a=live.status(c,fixture=i)['detail']
            s=a['evidence']
            self.assertEqual(a['situation']['status'],'Experimental')
            tip=lab._last(c,i);p=lab.valid(tip);self.assertEqual(tip[3],1)
            self.assertEqual(p['state_id'],sm._valid(sm._row(c,i))['state_id'])
            raw=self.read(i)
            with self.assertRaises(ValueError):
                state.bind(sm._frame(raw),raw['events'][::-1],state.capture(raw))
            t=time.time()
            q=dict(action='situationEvidence',op='add',fixture=i,binding=s['binding'],position=s['count'],
                anchor=s['anchor'],category='Curator interview',publisher='Synthetic station',reference='Clip 3',
                speaker='Ground curator',field='pitch',value='dry',player=0,excerpt='Dry pitch.',claimed=t-30,
                published=t-15,minutes=15,rights=True,safe=True)
        receipt=activation.process(q,{})
        self.assertTrue(receipt['ok'])
        with core.db() as c:
            z=lab._last(c,i);data=lab.valid(z)
            self.assertEqual(z[3],2)
            self.assertEqual(z[8],tip[9])
            self.assertEqual(data['conditions'],{'pitch':'dry'})
            self.assertEqual(data['baseline'],p['baseline'])
            self.assertEqual(data['model']['wicket'],p['model']['wicket'])
            self.assertEqual(data['added'],[receipt['proof']])
            self.assertEqual(lab._last(c,j)[3],1)
            self.assertEqual(c.execute('select count(*) from sm_publication').fetchone()[0],2)
            self.assertEqual(c.execute('select count(*) from live_receipts').fetchone()[0],0)
            self.assertEqual(c.execute('select payload from situation_log where id=?',(tip[0],)).fetchone()[0],tip[7])
            self.assertEqual(lab.inspect(c,self.read(i),time.time()+100)['status'],'Waiting for a fresh internally checked forecast')
        self.assertTrue(activation.process(q,{})['duplicate'])
        activation.process(dict(action='situationEvidence',fixture=i,op='revoke',proof=receipt['proof'],confirm=True),{})
        with core.db() as c:
            z=lab._last(c,i)
            self.assertEqual(z[3],3)
            self.assertFalse(lab.valid(z)['conditions'])
            self.assertEqual(lab.valid(z)['paths']['trials'],160)
            jnt=lab.valid(z)['joint']
            self.assertAlmostEqual(sum(r[-1] for r in jnt['support']),1)
            self.assertAlmostEqual(sum(r[-1] for r in jnt['support'] if r[3]),jnt['marginals']['wicket'])
            self.assertEqual(lab.valid(tip)['state_id'],lab.valid(z)['state_id'])
            with self.assertRaises(ValueError):lab.valid(list(z[:7])+['{}']+list(z[8:]))
    def test_chase_and_revision(self):
        for fmt,n,rr in [('T20',30,18.2),('ODI',210,2.6)]:
            m,b=sample.scenario(fmt);f=dict(m,events=b,innings=2,teams=['A','B'],batting_team='A',status='Live')
            x=state.capture(f)
            self.assertEqual((x['remaining'],x['required'],x['wickets']),(n,91,2))
            self.assertAlmostEqual(x['required_rate'],rr)
            req=lab.model.features(m,b)
            self.assertEqual(req['remaining'],n)
            self.assertAlmostEqual(req['required_rate'],rr)
            z=state.capture(dict(f,revised=True,rpc_target=116,rpc_overs=18))
            self.assertEqual((z['remaining'],z['required']),(18,26))
            self.assertEqual(lab.model.features(dict(m,limit=108),b)['status'],'Unavailable')
        self.assertEqual(state.overs('19.5'),119)
        self.assertIsNone(state.overs('19.6'))
        self.assertEqual(state.overs('19.4',5),99)
        b=sample.scenario('T20')[1]
        f=dict(format='T20',events=b+[b[0]]*29)
        illegal=dict(runs=1,extras=1,bat=0,legal=False,wicket=False)
        f['events']+=[dict(illegal,noball=1),dict(illegal,wide=1)]
        x=state.capture(f);self.assertTrue(x['free_hit']);self.assertEqual(x['remaining'],1)
        f['events'].append(b[0])
        self.assertTrue(state.capture(f)['terminal'])
        x=state.capture(dict(format='Test',teams=['A','B'],batting_team='A',follow_on=True,periods=[
            dict(innings=1,team='B',runs=390),dict(innings=2,team='A',runs=140),dict(innings=3,team='A',runs=88)]))
        self.assertEqual(x['lead'],-162);self.assertIsNone(x['remaining'])
    def test_scenario(self):
        def run(**vals):
            v=dict(pitch=0,wet=0,combined=0,onset=7,duration=20,chance=100);v.update(vals)
            return activation.process(dict(action='conditionScenario',fixture=0,state='replay',values=v),{})['stress']
        a=run()
        self.assertEqual(a['scenario'],a['reference'])
        b=run(pitch=10,wet=25,combined=-15)
        self.assertEqual(b,run(pitch=10,wet=25,combined=-15))
        self.assertGreater(b['wet_steps'],0);self.assertLess(b['wet_steps'],b['steps'])
        self.assertEqual(run(chance=0)['wet_steps'],0)
        self.assertNotEqual(b['scenario']['innings'],b['reference']['innings'])
        with self.assertRaises(activation.Problem):run(chance=101)
    def test_ist_filters(self):
        k=replay.GAMES[0];self.poll([replay.recorded(k,40,self.start)])
        f=self.read(k)
        day=datetime.datetime.fromtimestamp(self.start,live.IST).date().isoformat()
        with core.db() as c:
            eligible=live.status(c,criteria={'day':day,'gender':f['gender'],'text':f['teams'][0],'format':'T20','league':f['league']})
            self.assertEqual(eligible['total'],1)
            self.assertEqual(live.status(c,criteria={'text':"anything' or 1=1"})['total'],0)
            self.assertEqual(live.status(c,criteria={'day':'2003-01-01'})['total'],0)
            with self.assertRaises(activation.Problem):live.status(c,criteria={'bogus':'x'})
    def test_resources_have_auditable_exposure(self):
        m,b=sample.scenario()
        xi=['%08x'%i for i in range(11)]
        opp=['%08x'%i for i in range(11,22)]
        for i,t in enumerate(b):
            t.update(batter_id=xi[0 if i<11 else 2 if i<30 else 3],non_striker_id=xi[1],bowler_id=opp[(i//6)%5])
        def profile(pid,*args):
            if not pid or pid.endswith('e'):return None
            return dict(weighted_bat=50,weighted_bowl=30,bat_balls=40,bowled=30,bat_form=.02,bat_pace=.04,bowl_form=.1,bowl_pace=.2)
        with patch.object(lab.model,'_form',side_effect=profile):
            a=dict(m,xi_confirmed=True,batting_xi=xi,bowling_xi=opp)
            x=lab.model.features(a,b)
            self.assertEqual((x['depth'],x['bowling_options']),(7,10))
            altered=lab.model.features(dict(a,batting_xi=xi[:-1]+['7777777e'],bowling_xi=opp[:-1]+['7777778e']),b)
            self.assertEqual((altered['depth'],altered['bowling_options']),(6,9))
            self.assertNotEqual(x['x']['depth'],altered['x']['depth'])
            self.assertEqual(lab.model.predict(x,.05)['effects']['lineups'],0)
            b[0]['batter_id']=None
            self.assertIsNone(lab.model.features(a,b)['depth'])
