import unittest,sqlite3,json
from unittest.mock import patch
import audit56 as a,major_research as r


class Ledger(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        r.init(self.db)

    def save(self,pos,runs=0,lost=0,legal=None,issue=True,event=None,seq=1,tag='',prev='',bad=False,
             final=False,p=.3,inning=1,app=None,roles=None):
        c=self.db
        at=1000.+c.execute('select count(*) from sm_shadow').fetchone()[0]*15.
        v=dict(identity='context',team='A',target=None,unit=6,limit=120,revision=seq,
               event=at+event if event!=None else None,terminal=final,model='demo',scope56=['T20','male'],
               prefix=str(pos)+tag,prev34=str(pos-1)+prev,banked=1+runs,clock=dict(score=runs,lost=lost,legal=pos if legal==None else legal),
               forecast=dict(wicket=p,engines=[dict(name='Bayesian',wicket=0.1)],
                             ball={k:float(k=='1') for k in a.BINS},
                             horizons={k:dict(unit='runs',value=3) for k in ('current','current_total','next','innings','checkpoint_1','5')}))
        if app:v['app34']=app
        if roles is not None:v['roles']=roles
        values=(1,seq,inning,pos,at,at+1,at+60,r._json(v))
        proof='x' if bad else r._digest(values)
        n=c.execute('insert into sm_shadow values(null,?,?,?,?,?,?,?,?,?)',(*values,proof)).lastrowid
        if issue:c.execute('insert into sm_publication values(?,?,?)',(n,at+2,r._digest([n,proof,at+2])))

    def test_same_targets_and_untimed_extras(self):
        self.save(5)
        self.save(6,1,legal=5)
        self.save(7,2,1,legal=6,issue=False,event=-3,final=True)
        z=a.read(self.db,0)
        self.assertEqual(z['raw'],2)
        self.assertEqual(z['entries'][0]['legal'],0)
        self.assertIsNone(z['independent'])
        self.assertAlmostEqual(z['timed']['champion']['brier'],.49)
        self.assertAlmostEqual(z['observed']['champion']['brier'],.09)
        self.assertAlmostEqual(z['timed']['engines']['Bayesian']['sameChampion']['brier'],.49)
        self.assertEqual(z['horizons']['observed ball']['brier'],0)
        self.assertEqual(z['horizons']['current_total']['ae'],0)
        self.assertNotIn('next',z['horizons'])
        # Both total forecasts are 3 against a final 2. Only the rolling window
        # subtracts the single already scored on the second issue.
        self.assertEqual(z['horizons']['innings']['ae'],1)
        self.assertEqual(z['horizons']['5']['ae'],1.5)
        self.assertEqual(a.read(self.db,1,1)['unique'],1)
        self.assertEqual(a.read(self.db,1,0,1)['entries'],z['entries'][1:])
        self.assertEqual(a.read(self.db,1),z)

    def test_first_only_and_conflict(self):
        self.save(5)
        self.save(6,1,issue=False)
        self.save(5,seq=2,p=.01)
        self.save(6,1,seq=2,issue=False)
        self.assertAlmostEqual(a.read(self.db,1)['observed']['champion']['brier'],.09)
        self.save(6,0,1,seq=3,tag='revision',issue=False)
        z=a.read(self.db,1)
        self.assertIsNone(z['observed']['champion']['brier'])
        self.assertEqual(z['unique'],1)
        self.assertEqual(sum(z['excluded'].values()),2)

    def test_gaps_no_event_replay_and_proof(self):
        self.save(1)
        self.save(3)
        self.save(4,event=-14)
        self.save(5,bad=True)
        self.save(6)
        z=a.read(self.db,1)
        self.assertEqual(sum(z['excluded'].values()),5)
        self.assertEqual(z['excluded']['Late or expired'],1)
        self.assertEqual(z['excluded']['Target skipped or revised'],1)
        self.assertEqual(z['excluded']['Invalid issue witness'],1)
        self.assertIsNone(z['timed']['champion']['brier'])
        self.assertFalse(z['horizons'])

    def test_one_snapshot_owns_all_pages(self):
        import activation,core
        for i in range(1,23):
            self.save(i,app='old' if i<=12 else 'new',roles=dict(batter_id='a',bowler_id='b') if i<6 else None)
        self.save(22,seq=2,p=.99,app='new')
        self.db.commit()
        q=dict(action='snapshot57',fixture=1,first=0,offset=0)
        with patch.object(core,'db',return_value=self.db):
            self.assertEqual(activation.process(dict(action='auditFixtures57'),None),dict(fixtures=[dict(fixture=1,count=23)]))
            z=activation.process(q,None)
            self.assertEqual(self.db.execute('pragma query_only').fetchone()[0],1)
        self.assertEqual(z['raw'],23)
        self.assertEqual(z['unique'],22)
        self.assertEqual(z['roleCounts'],dict(recorded=5,pair=5,partner=0))
        self.assertEqual(z['entries'],[d for off in (0,10,20) for d in a.read(self.db,1,0,off)['entries']])
        self.assertEqual([v['chosen'] for v in z['editions']],[12,10])
        self.assertEqual(sum(v['observed']['champion']['n'] for v in z['editions']),21)
        self.assertEqual(z['entries'][-1]['excluded'],'Repeat or revised target')
        self.assertIsNone(z['independent'])
        self.assertEqual(z['snapshotId'],a.read(self.db,1,snapshot=True)['snapshotId'])
        for args in ((0,0,0),(1,0,10),(1,1,0)):
            with self.assertRaises(ValueError):a.read(self.db,*args,snapshot=True)

    def test_read_only_route(self):
        import activation,core
        self.save(1)
        self.db.commit()
        with patch.object(core,'db',return_value=self.db):
            q=dict(action='audit56',fixture=1,first=0,offset=0)
            self.assertEqual(activation.process(q,None)['unique'],1)
            self.assertEqual(self.db.execute('pragma query_only').fetchone()[0],1)
            with self.assertRaises(ValueError):a.read(self.db,True)
            with self.assertRaises(ValueError):a.read(self.db,1,-1)
            with self.assertRaises(ValueError):a.read(self.db,1,0,'1')
