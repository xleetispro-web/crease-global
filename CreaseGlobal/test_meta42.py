"""Offline coordinator tests. The receipt fixtures stay in a disposable data directory."""
import unittest,tempfile,io,json,sqlite3,time,os,secrets
from pathlib import Path
from unittest.mock import patch
import core,test_activation,server,meta42 as m,arena42 as a,forward42 as f,reward42 as rw
class Meta(unittest.TestCase):
    send=test_activation.OwnerSetup.send
    sign=test_activation.OwnerSetup.sign
    def setUp(self):
        test_activation.OwnerSetup.setUp(self)
        (self.root/'manager35').mkdir(exist_ok=True)
        (self.root/'manager35'/'auto').write_text('on')
    def test_guard(self):
        dest='/api/arena'
        self.send(dict(op='status'),403,path=dest)
        host='localhost:'+str(server.gateway.port)
        self.send(dict(op='status'),401,path=dest,HTTP_HOST=host,HTTP_ORIGIN='http://'+host)
        self.send(dict(op='status'),403,self.owner,dest,HTTP_SEC_FETCH_SITE='cross-site')
        self.send(dict(op='record',score=100),403,self.owner,dest)
        self.send(dict(op='control',name='emergency',value=True,confirm=True,current=''),403,self.owner,dest)
        doc=self.send(dict(op='status'),200,self.owner,dest)
        self.assertEqual(len(doc['workers']),18)
        self.assertTrue(all(w['score']is None for w in doc['workers']))
        self.assertFalse(doc['controls']['emergency'])
        self.send(b'{"op":"control","op":"status"}',403,self.owner,dest)
        self.send(dict(op='control',name='deployment',value=True),403,self.owner,dest)
        self.assertFalse(a.allowed_deployment())
    def test_controls(self):
        import owner_password as pw
        password=secrets.token_urlsafe(24);salt=secrets.token_hex(16)
        with core.db()as c:
            pw.save(self.root,dict(v=1,binding=pw.owner(c,self.root),password=dict(digest=pw.derive(password,salt),salt=salt)))
        for key,v in [('optimization',False),('optimization',True),('training',False),('training',True),('emergency',True)]:
            doc=self.send(dict(op='control',name=key,value=v,confirm=True,current=password),200,self.owner,'/api/arena')
            self.assertEqual(doc['controls'][key],v)
            self.assertEqual(m.stopped(),key=='emergency' or not v)
        self.assertFalse(a.allowed_deployment())
    def add(self,c,n,t):
        c.execute("insert into work(id,src,lead,created,status,config) values(?,?,?,?,'Queued','{}')",(str(n),str(n),n,t))
    def test_restart_and_limits(self):
        t=time.time()
        with m.db()as c:
            self.add(c,2,t-5);self.add(c,1,t-1)
            self.assertEqual(m.pick(c,t,{1:{'allocation':3}})['lead'],1)
        with m.db()as c:
            m.recover(c,t+181)
            self.assertEqual(m.pick(c,t+182,{})['lead'],2)
            c.execute("update work set status='Evaluated'where lead=2")
            for step in (600,1300):
                self.assertEqual(m.pick(c,t+step,{})['lead'],1)
                m.recover(c,t+step+181)
            self.assertIsNone(m.pick(c,t+3600,{}))
            self.assertEqual(c.execute("select status from work where lead=1").fetchone()[0],'Held')
            self.assertRaises(sqlite3.IntegrityError,c.execute,'delete from journal')
    def test_fair(self):
        with m.db()as c:
            for j in range(4):self.add(c,j+1,100+j)
            for i in (4,3,2):
                v=m.pick(c,150,{i:{'allocation':3}})
                self.assertEqual(v['lead'],1 if i==2 else i)
    def test_clock(self):
        t=time.time()
        for offset in (0,10,180,86400,259200,604800):
            with m.db()as c:m.maintenance(c,{},t+offset,dict(live=0))
        with m.db()as c:
            self.assertEqual(dict(c.execute('select kind,count(*)from reviews group by kind')),dict(Health=5,Daily=4,Rewards=3,Weekly=2))
            self.assertEqual(c.execute("select count(*) from advice where kind='forward'").fetchone()[0],1)
            a.change(c,'paused',True)
        self.assertTrue(m.stopped())
        with m.db()as c:
            a.change(c,'paused',False)
            self.add(c,2,t)
            m.suggest(c,'experiment',dict(worker='test',evidence='lab'),'2')
            task=c.execute("select id from advice where job='2'").fetchone()[0]
            a.action(c,task,'approve')
        self.assertIn('Prioritized',a.prioritize())
        self.assertIn('No approved',a.prioritize())
        with m.db()as c:self.assertEqual(c.execute('select priority from work').fetchone()[0],1)
    def test_shadow(self):
        now=time.time();t=now-300000
        arm=dict(coef=[[.02]*32]*6,cal=[[0,1]]*6)
        with patch.object(f.time,'time',return_value=t):
            v=f.measure(arm,[.1]*32,[-3.]*6,[1/6]*6)
        self.assertEqual(v['weight'],0)
        row=dict(key='live-example',pos=1,authorization='test',game='trial',final=True,issued=t+1,event=t+2,settled=t+200,actual=dict(wicket=0))
        candidate=dict(version='fixture',built=t-1,weight=0,ablation42=v)
        p=dict(token='test',training_and_retention=True,matches=['live-example'])
        def collect(r=row,n=1):return f.collect({'trial':[(r,candidate)]},{'trial':n},now,p)
        self.assertRaises(ValueError,collect)
        with patch.object(f.condition_ledger,'_policy',return_value=p):
            self.assertEqual(collect(dict(row,issued=t+2))['added'],0)
            self.assertEqual(collect(n=2)['added'],0)
            self.assertEqual(collect()['added'],len(f.BLOCKS))
            self.assertEqual(collect()['added'],0)
        with m.db()as c:
            self.assertTrue(all(not v['score']for v in rw.review(c,now).values()))
    def test_no_effect_no_credit(self):
        now=time.time();t=now-300000
        arm=dict(coef=[[0.]*32]*6,cal=[[0,1]]*6)
        with patch.object(f.time,'time',return_value=t):v=f.measure(arm,[.2]*32,[-3.]*6,[1/6]*6)
        row=dict(key='live-example',pos=1,authorization='test',game='trial',final=True,issued=t+1,event=t+2,settled=t+200,actual=dict(wicket=1))
        arm=dict(version='fixture',built=t-1,weight=0,ablation42=v)
        self.assertIsNone(f.receipt((7,),'trial',[(row,arm)],now,'test'))
    def test_render_ack(self):
        import timing42 as t
        jsondata=dict(major=dict(detail=dict(status='Live',review=dict(published=100,replay=False),valid_until=122,access=dict(unlocked=True))))
        with patch.object(t,'_samples',{}),patch.object(t,'_pending',{}),patch.object(t,'_publications',{}),patch.object(t.time,'time',return_value=102):
            t.offer('s',jsondata)
            ref=jsondata['deliveryRef']
            t.acknowledge('other',ref)
            self.assertFalse(any(r['n']for r in t.report()))
            t.acknowledge('s',ref)
            t.acknowledge('s',ref)
            self.assertEqual(sum(r['n']for r in t.report()),1)
            t.witness(100,97)
            t.offer('s',jsondata)
            t.acknowledge('s',jsondata['deliveryRef'])
            self.assertEqual(t.report()[-1]['p50'],5000)
    def test_date_rejection(self):
        rows=[dict(game=i,day=i,end=i,part=1 if i<5 else 2,n=100) for i in range(10)]
        self.assertTrue(m.lab.parts(rows))
        rows[4]['end']=5
        with self.assertRaises((ValueError,AssertionError)):m.lab.parts(rows)
    def test_memory(self):
        with m.db()as c:self.assertEqual(len(c.execute('select * from registry').fetchall()),18)
        (self.root/'server35.flag').touch()
        self.assertEqual(m.run(None),'Paused')
        self.assertFalse(a.allowed_deployment())
