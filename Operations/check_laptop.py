"""Run offline in the official training runtime. Only temporary peer fixtures are written."""
import sys,json,secrets,tempfile,unittest,time
from unittest.mock import patch
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import core,sync35,relay_learning as study,relay38,field32,manager35
class Integration(unittest.TestCase):
    def test_synthetic_comparison(self):
        # Numerical pipeline test only. These are synthetic model scores and labels.
        import datetime,random
        rng=random.Random(44);rows=[]
        for i in range(60):
            day=(datetime.date(2023,1,1)+datetime.timedelta(days=i)).isoformat()
            for game in range(3):
                for j in range(24):
                    y=int(rng.random()<0.062)
                    rows.append((day,3*i+game,y,[.025+.07*rng.random() for _ in range(6)],[j/24],[rng.random()]))
        self.assertEqual(study.inc.compare(rows[:24],True)['used'],0)
        report=study.inc.compare(rows,True)
        self.assertEqual((report['trained'],report['blend'],report['test']),(2592,864,864))
        self.assertEqual(len(report['engines']),7)
        self.assertIn(report['decision'],('Keep incumbent','Shadow challenger'))
    def test_licensed_history(self):
        import licensed_window as history
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/'manager35').mkdir()
            until=800000
            row=dict(scope='licensed',proof='sample',key=['sm-42',1,1],received=100,available=120,expires=until,
                data=dict(training=1,feed='sample',attempt=1,batter=1,bowler=2,ground='3',observed=99,published=99,
                    proof='sample',features=json.dumps(dict(literal=['line/outside off','outcome/wicket','unknown/private'])),text='not retained'))
            scopes={('words','licensed'):(until,{'sm-42'})}
            a,_=history.window(root,scopes,130,[('words',row),('words',row)])
            self.assertEqual(len(a),1)
            self.assertNotIn('text',a[0]['data'])
            self.assertNotIn('outcome/',a[0]['data']['features'])
            self.assertNotIn('unknown/',a[0]['data']['features'])
            pending=history.store(root)
            raw=pending.read_bytes()
            old=root/'manager35/eligible-window.db'
            pending.rename(old)
            self.assertEqual(history.window(root,scopes,150)[0],a)
            self.assertFalse(old.exists())
            self.assertTrue(pending.exists())
            self.assertNotIn(b'outside off',raw)
            self.assertEqual(history.window(root,scopes,4*86400)[0],a)
            self.assertEqual(history.window(root,scopes,until)[0],[])
            old.write_bytes(raw)
            self.assertEqual(history.window(root,scopes,until+1),([],[]))
            self.assertFalse(old.exists())
            self.assertEqual(len(list(pending.parent.glob('retired-window-*.db'))),1)
            history.window(root,scopes,130,[('words',row)])
            self.assertEqual(history.window(root,{},200),([],[]))
            self.assertEqual(history.window(root,scopes,201),([],[]))
    def test_staged_models(self):
        with tempfile.TemporaryDirectory()as tmp:
            root=Path(tmp)
            exchange=root/'exchange';exchange.mkdir()
            cfg=dict(role='Laptop',transfer=True,folder=str(exchange),key=secrets.token_hex(32))
            self.assertEqual(sync35.export_models(cfg),4)
            server=root/'server';server.mkdir()
            with patch.object(core,'DATA',server):
                sync35.configure(str(exchange),'Server',cfg['key'],True)
                self.assertRaises(ValueError,manager35.train,'Incremental Training')
                self.assertIn('4 groups verified',sync35.stage(sync35.config()))
                self.assertIn('unchanged',sync35.stage(sync35.config()))
                packet=exchange/'research.cg35';raw=packet.read_bytes()
                packet.write_bytes(raw[:-1]+bytes([raw[-1]^1]))
                self.assertRaises(ValueError,sync35.stage,sync35.config())
    def test_causal_alignment(self):
        x=dict(id=7,venue_id=3,format='T20',gender='female',innings=1,target=None,start=1704067200)
        a=x['start']
        attempts=[(100+i,1,2,0,0,1,0,0,0) for i in range(3)]
        mapping=dict(id=12,start='2024-01-01T00:00:00Z',format='T20',gender='female',target=None,
                     sportmonks=dict(fixture=7,venue=3,batters={'1':'x'},bowlers={'2':'y'}))
        registry={'x':5,'y':6}
        clocks=[dict(scope='sr',expires=a+500,data=dict(seq=i+1,fixture=12,inning=1,sm=100+i,expires=a+500,scope='sr',
               runs=0,bat=0,wicket=0,extra='',batter=5,bowler=6,event=a+10+20*i,received=a+11+20*i)) for i in range(3)]
        grants={'example':dict(fit=True,ids={7},start=a,end=a+500,scope='ok')}
        tags=json.dumps(dict(literal=['line/'+next(iter(field32.lang.GROUPS['line']))]))
        row=dict(feed='example',attempt=1,ground='3',batter=1,bowler=2,proof='abc',training=1,observed=a+10,published=a+11,features=tags)
        msg=dict(key=['sm-7',1,100],scope='ok',data=row,received=a+12,expires=a+500)
        def joined():return study.join(x,attempts,mapping,registry,clocks,[msg],grants,a+100)
        self.assertEqual(list(joined()),[1,2])
        self.assertGreater(sum(joined()[1]),0)
        msg['received']=a+30
        self.assertEqual(list(joined()),[2])
        msg['received']=a+50
        self.assertEqual(joined(),{})
        msg['received']=a+12;grants['example']['fit']=False
        self.assertEqual(joined(),{})
        grants['example']['fit']=True;registry['x']=9
        self.assertEqual(joined(),{})
        registry['x']=5;clocks[1]['data']['runs']=2
        self.assertEqual(joined(),{})
if __name__=='__main__':unittest.main()
