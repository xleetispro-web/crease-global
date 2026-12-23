"""Isolated PC replay. No real rights, vendor calls or live test credit."""
import os,time,unittest,sqlite3,json,tempfile
from unittest.mock import patch
from pathlib import Path
import core,evaluation34 as ev,major_research as mr,relay38 as relay
from test_major_research import fixture,START
from version44 import VERSION
class Agreement(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(core,'DATA',self.root))
        self.clock=self.enterContext(patch('time.time',return_value=START+300))
        self.enterContext(patch('socket.getaddrinfo',side_effect=AssertionError('offline only')))
    def test_live_publication_adapter(self):
        c=sqlite3.connect(self.root/'crease.db')
        self.addCleanup(c.close);c.row_factory=sqlite3.Row
        for j in [8,9]:
            t=START+300+(j-8)*15
            self.clock.return_value=t
            mr.observe(c,fixture(j,now=t,event_times=[None]*j),t);c.commit()
            self.clock.return_value+=.2;mr.publish(c,111);c.commit()
        now=time.time()
        self.assertFalse(ev.approval(now))
        p={'from':START,'through':START+3600,'delete_by':START+7200,'fixtures':[111],'source':'sportmonks','owner':True,'evaluate':True,'retain':True,'training':False,'transfer':True,'reference':'isolated test'}
        (self.root/'evaluation34.json').write_text(json.dumps(p))
        g=ev.approval(now)
        self.assertFalse(ev.approval(START+7300))
        packets=list(ev.export({g['scope']:p['delete_by']},now))
        self.assertEqual(len(packets),2)
        r=ev.summary(packets)
        self.assertEqual(r['category']['n'],1,r)
        self.assertEqual(r['independently_verified'],0)
        self.assertNotIn('Batter A',str(packets))
        self.assertEqual(ev.summary(packets+packets)['category']['n'],1)
        import sync35 as wire
        other=Path(self.enterContext(tempfile.TemporaryDirectory()))
        laptop=other/'Laptop'
        exchange=other/'Exchange'
        exchange.mkdir()
        key=os.urandom(32).hex()
        c.execute('create table live_controls(paused integer)')
        c.execute('insert into live_controls values(0)')
        c.commit()
        for role,path in [('Server',self.root),('Laptop',laptop)]:
            with patch.object(core,'DATA',path):
                wire.configure(exchange,role,key,True)
                (wire.local()/'auto').write_bytes(b'on')
                (path/'evaluation34.json').write_text(json.dumps(p))
        result=relay.tick()
        self.assertTrue((exchange/'move38-eval.cg35').is_file(),result)
        with patch.object(core,'DATA',laptop):
            state=relay.tick()
            self.assertIn('evaluation34',state,state)
            self.assertEqual(state['evaluation34']['category']['n'],1,state)
            self.assertEqual(relay.tick()['evaluation34']['category']['n'],1)
        self.assertTrue((exchange/'ack38-eval.cg35').is_file())
        relay.tick()
        self.assertEqual(relay.report()['acknowledged'],2)
        packets[0]['data']['episode']+=1
        self.assertEqual(ev.summary(packets)['category']['n'],0)
    def test_windows(self):
        def row(i):
            return dict(data=dict(episode=1,pos=i,inning=2,fixture=12,seen=i*5,built=i*5+.1,
                published=i*5+.2,expires=i*5+22,model='test',app=VERSION,state=i,previous=i-1,revision=0,unit=6,
                limit=120,target=33,terminal=i==33,clock=dict(score=i,legal=i-(i>=2)-(i>=5),lost=0),
                baseline='1',forecast={'ball':dict.fromkeys(ev.BINS,1/7),'5':32,'innings':33,'next':6,'chase':.8}))
        x=[row(i) for i in range(1,34)]
        r=ev.summary(x)
        # The first wide leaves another complete 30-legal-ball opportunity.
        self.assertEqual(r['runs']['5']['within_5'],2)
        self.assertEqual(r['runs']['5']['mae'],.5)
        self.assertEqual(r['runs']['next']['mae'],0)
        self.assertEqual(r['runs']['innings']['mae'],0)
        self.assertAlmostEqual(r['probabilities']['chase']['model']['brier'],.04)
        del x[2]
        self.assertEqual(ev.summary(x)['counts']['missed_between_receipts'],1)
        self.assertNotIn('5',ev.summary(x)['runs'])
        self.assertEqual(ev.summary(x+[dict(data=dict(fixture=12,withdraw=True))])['category']['n'],0)
