"""No provider or payment calls. All data synthetic and all files temporary."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import datetime,unittest,sqlite3,time,hashlib,json
import test_major_match as tm,major_match as mm,intake31 as ip,incremental31 as inc
import trial31 as tr,providers,test_providers,release31 as rel,observation26 as obs
from contextlib import closing

class TestPrimary(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.now=time.time()
        self.raw=tm.fixture()
        self.f=mm.normalize(self.raw,self.now)
        self.f['received']=self.now-4*86400
        b=patch.object(ip,'BOX',ip.empty());b.start();self.addCleanup(b.stop)
    def test_players_dedup_correction_withdrawal(self):
        f=self.f
        for i in range(3):ip.observe(dict(f,received=f['received']+i),self.raw)
        d=ip.BOX['fixtures']
        b,l,v=ip.profiles(d)
        self.assertEqual([sum(t['attempts']for t in g.values()) for g in (b,l,v)],[3,3,3])
        self.assertEqual(sum(t['runs']for t in b.values()),5)
        self.assertEqual(ip.BOX['counts']['same'],6)
        r=dict(f,events=[*f['events'][:-1],dict(f['events'][-1],runs=2,bat=2)],periods=[dict(f['periods'][0],runs=7)],received=f['received']+5)
        ip.observe(r,self.raw);ip.observe(f,self.raw)
        self.assertEqual(ip.BOX['counts']['changed'],1)
        self.assertEqual(sum(t['runs']for t in ip.profiles(d)[2].values()),7)
        ip.observe(dict(f,consistent=False,received=r['received']+1))
        self.assertFalse(ip.profiles(d)[0])
        self.assertEqual(ip.BOX['counts']['withdrawn'],3)
    def test_purpose_expiry_encryption(self):
        d=self.root;t=self.now
        ip.observe(dict(self.f,status='Completed'),self.raw)
        games=ip.BOX['fixtures']
        self.assertEqual(inc.buffer(d,games,{},t),{})
        self.assertFalse((d/'research31.db').exists())
        grant=dict(owner_approved=True,retention=True,internal_model_training=True,commercial_use=False,
            written_basis='test only',fixtures=[321],start=tm.iso(tm.NOW-800),delete_by=tm.iso(t+120))
        (d/'sportmonks-research31.json').write_text(json.dumps(grant))
        rights=inc.rights(d,t)
        self.assertTrue(rights)
        self.assertFalse(inc.authorized(games,rights,t-3*86400))
        for _ in range(2):bank=inc.buffer(d,games,rights,t)
        self.assertEqual(len(bank[321]['rows'][1][1]),3)
        self.assertNotIn(b'Red Ground',(d/'research31.db').read_bytes())
        self.assertFalse(inc.rights(d,t+121))
        self.assertFalse(inc.buffer(d,{},rights,t+121))
        self.assertFalse(inc.buffer(d,{}, {},t+121))
        self.assertFalse(inc.buffer(d,{},rights,t))
    def test_no_probe_publication(self):
        ip.response('fixtures',self.raw,True)
        self.assertEqual(ip.BOX['counts']['probe_validated'],3)
        self.assertEqual(ip.BOX['fixtures'],{})
    def test_inclusive_extra_and_clock(self):
        cfg,sr,sm=test_providers.sample(self.now)
        g=cfg['fixtures'][0];e=sr['timeline']
        e[1]['batting_params']['runs_scored']=1;e[1]['display_score']='1/0'
        e[2]['type']='boundary'
        a,b=providers.sportradar(g,sr),providers.sportmonks(g,sm)
        self.assertEqual(a['balls'],b['balls'])
        self.assertEqual(len(a['event_times']),3)
        self.assertNotIn('event_times',b)
        self.assertEqual(len(obs.align(g,sr,sm,[a,b],self.now)['rows']),3)
        e[1]['display_score']='3/0'
        with self.assertRaises(ValueError):providers.sportradar(g,sr)
    def test_quota(self):
        with closing(sqlite3.connect(':memory:')) as db:
            db.execute("create table meter31(opened,expires,pin,balance,ceiling,baseline)")
            db.execute("insert into meter31 values(100,600,'x',994,800,6)")
            with patch.object(tr.old,'used',side_effect=lambda db,after:800 if after else 806),patch.object(tr.r,'_pin',return_value='x'):
                with self.assertRaises(ValueError):tr.gate(db,140)
                self.assertEqual(tr.remaining(db,140)['remaining'],194)
    def test_prior_only_features(self):
        a=inc.advanced([dict(contact='play_miss',shot=None,variation=None,px=0,py=3)])
        self.assertEqual(a[1],1.)
        self.assertIsNone(inc.advanced([dict(contact=None,shot=None,variation=None,px=None,py=None)]))
    def test_six_calibration_chronology(self):
        rows=[((datetime.date(2024,1,1)+datetime.timedelta(days=i//45)).isoformat(),i//20,
            int(i%19==0),[.05+j/200 for j in range(6)],[0.]*9,[float(i%4==0)]) for i in range(3000)]
        for mode in (False,True):
            out=inc.compare(rows,mode)
            self.assertEqual(out['used']+out['test'],3000)
            self.assertEqual(len(out['engines']),7)
            self.assertTrue(all(a[-1]=='Keep incumbent' for a in out['engines']))
            self.assertLess(out['split'][0],out['split'][1])
            self.assertAlmostEqual(sum(out['weights']),1)
        self.assertEqual(inc.compare(rows[:100],False)['used'],0)
    def test_update_approval_interruption_and_rollback(self):
        d=self.root
        (d/'runtime').mkdir();(d/'private').mkdir()
        with closing(sqlite3.connect(d/'private'/'crease.db')) as c,c:
            c.execute('create table users(role text)');c.execute("insert into users values('owner')")
        to=d/'staging31';to.mkdir()
        for dest in [d,to]:
            rows=[]
            for file in ('Start.cmd','bootstrap.py','install.py','DATA.sha256','server.py','runtime/python.exe','backup.py','restore.py','supervisor.py','tls_settings.py','app.js'):
                p=d/file
                if file=='app.js':p=dest/file
                p.write_bytes(b'next' if dest==to and file=='app.js' else b'old')
                rows.append(rel.digest(p)+'  '+file)
            (dest/'FILES.sha256').write_text('\n'.join(rows))
        with patch('backup.create',return_value=(d/'test','test',0)),patch('backup.unpack'):
            rel.authorize(d,rel.current(to))
            with self.assertRaises(ValueError):rel.request(d,'incorrect')
            (to/'app.js').write_bytes(b'unapproved')
            with self.assertRaises(ValueError):rel.request(d,rel.state(d)['id'])
            (to/'app.js').write_bytes(b'next')
            for i in range(2):
                if i:rel.authorize(d,rel.current(to))
                rel.request(d,rel.state(d)['id'])
                self.assertTrue(rel.apply(d))
                if i:rel.confirm(d)
                rel.recover(d)
                self.assertEqual((d/'app.js').read_bytes(),b'next' if i else b'old')

    def test_same_delivery_advanced_no_future_join(self):
        cfg,sr,sm=test_providers.sample(self.now);g=cfg['fixtures'][0]
        cfg['observations26']=dict(registry={'Alpha':'abcdef12','Beta':'abcdef34'},retention=True,
            model_research=True,written_basis='test',delete_by=tm.iso(self.now+90))
        sr['timeline'][2]['batting_params']['connect']='outside_edge'
        pair=[providers.sportradar(g,sr),providers.sportmonks(g,sm)]
        packet=obs.align(g,sr,sm,pair,self.now)
        t=packet['rows'][2]['event']
        x=dict(id=123,venue_id=13,target=None,format='T20',gender='female',start=providers.instant(g['start']),innings=1)
        attempts=[(b['sm'],3,4,b['bat'],b['runs'],int(b['extra']!='wide'),int(b['wicket']),int(b['extra']=='wide'),0) for b in packet['rows']]
        with patch.object(providers,'configuration',return_value=cfg),patch.object(providers,'approved_credentials'):
            obs.capture(self.root,cfg,g,dict(packet,rows=packet['rows'][:2]),t-2)
            obs.capture(self.root,cfg,g,packet,t+2)
            result=inc.enrichment(self.root,cfg,x,attempts,self.now)
            self.assertEqual(set(result),{2})
            self.assertEqual(result[2][2],1)
            packet['rows'][1]['contact']='play_miss'
            obs.capture(self.root,cfg,g,packet,t+4)
            self.assertEqual(inc.enrichment(self.root,cfg,x,attempts,self.now),{})
            self.assertEqual(inc.enrichment(self.root,cfg,dict(x,venue_id=15),attempts,self.now),{})

    def test_before_ball_and_no_future_profile(self):
        ip.observe(dict(self.f,status='Completed'),self.raw)
        d=ip.BOX['fixtures']
        def calc(m,obs,s,site):
            before.append((s.n,s.score));return [.1]*6,.1
        class Any:
            def __contains__(self,phase):return True
        model=dict(through='2024-10-01',dist=Any(),coeff=[[0,1]]*6)
        before=[]
        with patch.object(inc.sx,'current',return_value=('v1',model,None,0)),patch.object(inc.sx,'raw',side_effect=calc):
            output,errors=inc.examples(self.root,d,{},self.now)
        self.assertEqual(errors,0)
        self.assertEqual(before,[(0,1),(1,5)])
        self.assertTrue(all(not any(r[4]) for rows in output.values() for r in rows))
