"""Offline paired-profile test. Only synthetic commentary and temporary grants."""
import json, sys, time, unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import core, field32, relay38, test_relay38, licensed_window, relay_status


class Commentary(unittest.TestCase):
    def test_two_way_receipt(self):
        pair=test_relay38.Handoff('test_unpaired')
        self.addCleanup(pair.doCleanups)
        pair.setUp()
        now=time.time()
        end=now+8*86400
        rules,sm=relay38.rights(now)
        rules['words']={'sample':end}
        with closing(field32.conn(pair.server)) as c,c:
            for i in (0,1):
                c.execute('insert into observations values (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                    ('sample','sm-42',1,i+1,str(i+1),'1','2','3',now-5,now-4,'2020-01-01',
                     now-3,end,'private source','sample'+str(i),
                     json.dumps(dict(literal=['line/outside off','outcome/wicket'])),i,'sample'))
        with patch.object(relay38,'rights',return_value=(rules,sm)):
            self.assertEqual(pair.poll()['pending'],2)
            packet=pair.share/'move38-words.cg35'
            self.assertNotIn(b'outside off',packet.read_bytes())
            a=pair.poll(False)
            state={}
            self.assertTrue(relay_status.summarize(state,a,a,time.time()))
            self.assertIn('2 new verified rows',state['words'])
            self.assertIn('UTC',state['contact'])
            self.assertEqual(pair.poll(False)['received'],2)
            with patch.object(core,'DATA',pair.laptop):
                rows=list(relay38.as_of('words',time.time(),'commentary'))
                self.assertEqual(len(rows),1)
                self.assertNotIn('source',rows[0]['data'])
                scoped={('words','sample'):(end,{'sm-42'})}
                word,_=licensed_window.window(pair.laptop,scoped,time.time(),[('words',rows[0])])
                self.assertEqual(len(word),1)
                self.assertEqual(json.loads(word[0]['data']['features'])['literal'],['line/outside off'])
                self.assertEqual(licensed_window.window(pair.laptop,scoped,now+4*86400)[0],word)
            self.assertEqual(pair.poll()['acknowledged'],2)
            self.assertFalse(packet.exists())

    def test_prior_delivery_only(self):
        import relay_learning as study
        now=time.time()
        a=dict(id=1,innings=1,start=now-500,venue_id=2,gender='male',format='T20',target=None)
        rows=[(3,5,6,1,1,1,0,0,0),(4,5,6,1,1,1,0,0,0)]
        mapping=dict(id='fixture',start='synthetic',target=None,format='T20',gender='male',
             sportmonks=dict(fixture=1,venue=2,batters={'5':'a'},bowlers={'6':'b'}))
        def clock(i):
            t=now-100+30*i
            rec=dict(fixture='fixture',inning=1,seq=i,received=t+2,event=t,updated=t+1,until=None,sm=i+2,
                bat=1,runs=1,extra=None,wicket=0,scope='test',expires=now+50,batter=7,bowler=8,
                shot='drive',contact='play_miss',variation='slower',px=2,py=3)
            return dict(scope='test',expires=now+50,data=rec)
        packets=[clock(1),clock(2)]
        def joined():
            with patch.object(study.inc.p,'instant',return_value=now-500):
                return study.join(a,rows,mapping,{'a':7,'b':8},packets,[],{},now,True)
        prior=joined()
        self.assertEqual(list(prior),[1])
        self.assertEqual(prior[1][1],1)
        packets[1]['data']['contact']='inside_edge'
        self.assertEqual(prior,joined())
        packets[0]['data']['received']=packets[1]['data']['event']
        self.assertEqual(joined(),{})
        packets[0]=clock(1)
        packets[0]['data']['bat']=0
        self.assertEqual(joined(),{})
    def test_closed_card_transfers_before_stability(self):
        import relay_learning as study
        pair=test_relay38.Handoff('test_unpaired')
        self.addCleanup(pair.doCleanups)
        pair.setUp();pair.replay()
        g=study.inc.ip.BOX['fixtures'][pair.fixture]
        now=g['changed']
        g.update(status='Completed')
        self.assertEqual(pair.poll()['pending'],41)
        self.assertEqual(pair.poll(False)['received'],41)
        self.assertEqual(pair.poll()['acknowledged'],41)
        self.assertFalse((pair.server/'research31.db').exists())
        def evaluate(at,prev=None):
            with patch.object(core,'DATA',pair.laptop),patch.object(time,'time',return_value=at):
                return study.primary(core.DATA,prev or {},'fixture')
        self.assertEqual(evaluate(now+47*3600)['games'],0)
        import archive29
        with closing(archive29.connect(pair.laptop)):pass
        report=evaluate(now+48*3600)
        self.assertEqual((report['games'],report['rows']),(1,40))
        self.assertIsNone(report.get('evaluated_at'))
        self.assertFalse((pair.laptop/'research31.db').exists())
        with patch.object(study.inc,'rebuild',side_effect=AssertionError('Unchanged study')):
            self.assertEqual(evaluate(now+48*3600+2,report),report)
        with patch.object(time,'time',return_value=now+49*3600):
            g.update(rows={},changed=time.time(),time=time.time())
            pair.poll();pair.poll(False);pair.poll()
        self.assertEqual(evaluate(now+49*3600+1)['games'],0)

    def test_primary_without_commentary(self):
        import relay_learning as study
        pair=test_relay38.Handoff('test_unpaired')
        self.addCleanup(pair.doCleanups)
        pair.setUp();pair.replay()
        with patch.object(core,'DATA',pair.laptop):
            now=time.time()
            grant=study.inc.rights(core.DATA,now)
            game=study.inc.ip.BOX['fixtures'][pair.fixture]
            game.update(status='Completed',changed=now-172810,time=now-172810)
            for x,items in game['rows'].values():x['start']-=172810
            study.inc.buffer(core.DATA,{pair.fixture:game},grant,now)
            import archive29
            held=study.primary(core.DATA,{},'synthetic')
            self.assertEqual(held['state'],'Awaiting eligible local model archive')
            with closing(archive29.connect(pair.laptop)):pass
            with patch.object(study.inc.sx,'current',return_value=None):
                report=study.primary(core.DATA,{},'synthetic')
                self.assertEqual(report['rows'],40)
                self.assertFalse(report['evaluated_at'])
            with patch.object(study.inc,'rebuild',side_effect=AssertionError('Duplicate study')):
                self.assertEqual(study.primary(core.DATA,report,'synthetic'),report)
    def test_partial_transfer(self):
        state={}
        now=time.time()
        report=dict(peer=dict(role='Server',at=now-3600,pending=2))
        result=dict(channels=dict(words='Waiting',sr='Waiting',sm='Waiting'),status='Partial',
                    held={'weather transfer':'OSError'})
        self.assertTrue(relay_status.summarize(state,result,report,now))
        self.assertIn('stale',state['contact'])
        result['held']={'words transfer':'OSError'}
        self.assertFalse(relay_status.summarize(state,result,report,now))
        self.assertFalse(relay_status.summarize(state,dict(status='Checked'),{'damaged':['sr']},now))


if __name__=='__main__':unittest.main()
