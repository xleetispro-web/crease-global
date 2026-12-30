"""Isolated protocol and projection checks. No provider access."""
import time,unittest,json
from unittest.mock import patch
import evidence79 as ec,test_hooks72 as h,roanuz66 as r,rz_collector66 as co,rz_live66 as live,rz_match69 as mx,rz_push72 as wh

class Rotation(unittest.TestCase):
    def test_verify_without_inventing(self):
        m=dict(last='e',striker='a',partner='b',bowler='z')
        b=dict(id='e',batter='a',partner='b',bowler='z',runs=1,legal=True)
        swap=['striker','non_striker']
        self.assertEqual(ec.roles(m,b,5),swap)
        self.assertEqual(ec.roles(dict(m,striker='b',partner='a'),b,5),[])
        self.assertEqual(ec.roles(m,b,6),['bowler'])
        self.assertEqual(ec.roles(dict(m,bowler='y'),b,6),[])
        self.assertEqual(ec.roles(m,dict(b,runs=0),6),['bowler',*swap])
        self.assertEqual(ec.roles(m,dict(b,runs=4,boundary=True),5),[])
        for name in ('wide','noball'):
            self.assertEqual(ec.roles(m,dict(b,legal=False,**{name:1}),6),[])
            self.assertEqual(ec.roles(m,dict(b,runs=2,legal=False,**{name:1}),6),swap)
        self.assertEqual(ec.roles(dict(m,last='another'),b,5),[])
        self.assertEqual(ec.issue(dict(m,format='T20',gender='female'),swap)['roles'],{'bowler':'rz:z'})
    def test_cause(self):
        m=dict(phase='in_play',received=2,current='a_1')
        self.assertEqual(ec.gap(m,{},80,None),'Stale receipt')
        self.assertEqual(ec.gap(m,{},2,None),'Opening delivery')
        self.assertEqual(ec.gap(dict(m,reduced=True),{},2,None),'Revised conditions')
        self.assertEqual(ec.gap(m,{},2,'No support'),'No support')
    def test_classify(self):
        for msg,reason in [('not subscribed','permission'),('rankings not found','table absent'),('PROJECT','unspecified 404')]:
            self.assertEqual(ec.rank_error(msg.encode()),reason)

class Delivery(unittest.TestCase):
    setUp=h.Hooks.setUp
    sample_pull=h.Hooks.sample_pull
    send=h.Hooks.send
    subscribe=h.Hooks.subscribe
    def test_status_only(self):
        self.assertEqual(self.send(),200)
        self.assertIsNone(r.get(self.c,'hook79:abc'))
    def test_authenticated_only(self):
        self.s.update(transfer=True,keep=self.t+7199)
        with self.c:r.put(self.c,'scope',self.s)
        self.assertEqual(self.send(),200)
        self.assertEqual(self.send(),200)
        self.assertTrue(wh.apply_one(self.c,self.s,self.t+1))
        self.assertFalse(wh.apply_one(self.c,self.s,self.t+1))
        value=r.get(self.c,'hook79:abc')
        self.assertEqual([value.get(k) for k in ('accepted','duplicates','full')],[1,1,1])
        v=ec.transfer(self.c,self.t+3)
        self.assertEqual(v[co.ev.ident('abc')]['hook'],value)
        self.assertNotIn('pin',json.dumps(v))
    def test_distinct_role_release(self):
        at=self.t-600;mid=co.ev.summary(self.d)
        k='test'
        role='bowler'
        for j,(pid,fmt) in enumerate([('A','t20'),('B','t20'),('A','oneday')]):
            r.put(self.c,'rankings:'+k+str(j),dict(role=role,gender=mid['gender'],format=fmt,
                release_date=min(at,mid['start'])-10+j,ranks=[{'player':{'key':pid},'rank':12}]),at+900)
        self.assertEqual(set(mx.associations(self.c,mid,self.t)),{'B'})
    def test_first_receipt_survives_metadata_revision(self):
        import rz_live66 as live
        self.d['play']['overs_per_innings']=[20,0]
        self.d['play']['live'].update(striker_key='B',non_striker_key='A')
        self.assertEqual(self.send(),200)
        self.assertTrue(wh.apply_one(self.c,self.s,self.t+1))
        with patch.object(live,'model',side_effect=lambda *a:dict(
                 view=dict(expires=self.t+50,wicket=.1),elapsedMs=1,sixth='Shadow',version='test')):
            live.infer(self.c,'abc')
            first=r.get(self.c,'pending:abc')
            m=r.get(self.c,'summary:abc')
            self.assertTrue(first)
            self.assertEqual(r.get(self.c,'audit:'+first['rev'])['receipt79']['roles']['striker'],'rz:B')
            m['revision']='2'
            seq=co.ev.reconcile(m,[p for _,p,*_ in r.listing(self.c,'over:abc:')])
            with self.c:
                r.put(self.c,'summary:abc',m)
                r.put(self.c,'complete:abc',r.digest([m['revision'],seq]))
            live.infer(self.c,'abc')
            self.assertEqual(first,r.get(self.c,'pending:abc'))
            self.assertEqual(len(list(r.listing(self.c,'audit:'))),2)
    def test_table_hold(self):
        args=['test','female','bowler']
        with patch.object(r,'http',return_value=(404,{},b'{"error":"rankings not found"}',30)):
            with self.assertRaises(r.Hold):r.request(self.c,self.s,'rankings',args,'test')
        self.assertTrue(co.denied73(self.c,'rankings',args,self.t+1))
        r.remove(self.c,'rankMiss73:'+r.digest(args))
        self.assertTrue(co.denied73(self.c,'rankings',args,self.t+86400))
        self.assertFalse(co.denied73(self.c,'rankings',['t20','female','bowler'],self.t+1))
        self.assertEqual(r.get(self.c,'rankFail79:'+r.digest(args))['why'],'table absent')
