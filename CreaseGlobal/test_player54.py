"""Offline and disposable verification, including rights expiry and consumer isolation."""
import unittest, tempfile, hashlib, json, gzip
from datetime import datetime,timezone
from pathlib import Path
from unittest.mock import patch
import player54 as p, atlas54 as a, observed54 as o

class Profile(unittest.TestCase):
    def setUp(self):
        self.g=['2025-01-01','2025-01-04','T20','male','Domestic','BBL','2025','v','Perth','BBL','2025-01-01','AU']
        self.x=(self.g,'a','b',[[1,{'pos':1,'b':12,'r':23,'out':1},{},{}],[2,{'catch':1},{},{}]])
        self.v={'cut':'2026-01-01','boards':{'T20|male|Domestic|BBL|2025':[{'p':[1,7,44,33]},{}]},
            'ground':{'k':[45,8,7,8.7]},'start':{'k':[1200,0]},'credits':[{'url':'local'}]}

    def test_concurrent_read_is_coalesced(self):
        from concurrent.futures import ThreadPoolExecutor
        import time
        loads=[]
        @p.coalesced(2)
        def fetch(key):
            loads.append(key);time.sleep(.025);return key
        with ThreadPoolExecutor(max_workers=5)as pool:
            self.assertEqual(list(pool.map(fetch,['a']*5)),['a']*5)
        self.assertEqual(loads,['a'])
        self.assertEqual(fetch('b'),'b')
        self.assertEqual(fetch.cache_info().misses,2)

    def test_direct_splits_retain_phase(self):
        self.x[3][0][3].update({'Bz|opening':[4,3,4,4,2,0,0,0,0],'Bz|middle':[6,9,6,6,1,1,0,0,0]})
        def profile(pid,phase):
            return p.splits54([self.x],{id(self.g):'k'},self.v,'2026-01-01','p','B',pid,phase)['pairConditions']
        self.assertEqual(profile('z','middle')[0]['runs'],9)
        self.assertEqual(profile('z',None)[0]['legal'],10)
        self.assertFalse(profile('other',None))
    def test_cut(self):
        before=p.splits54([self.x],{id(self.g):'k'},self.v,'2025-04-20','p')
        self.assertNotIn('standing',before)
        self.assertEqual(before['credits'],[])
        labels={x['label'] for x in before['conditions']}
        self.assertEqual(labels,{'Ground · higher scoring','Innings 1'})
        after=p.splits54([self.x],{id(self.g):'k'},self.v,'2026-01-01','p')
        self.assertEqual(after['standing']['runs'][0],1)
        self.assertEqual(len(after['conditions']),3)
        self.assertEqual(after['credits'],['local'])
        self.assertEqual(p.splits54([self.x],{id(self.g):'k'},self.v,'2026-01-01','p','O')['conditions'],[])
    def test_venue_alias(self):
        prev=self.g.copy();prev[8]='Previous venue name'
        after=self.g.copy();after[1]='2027-01-01';after[8]='Future name'
        rows,ids=p.player_rows({'p':prev,'g':self.g,'z':after},[(i,'t','o',[])for i in ('z','g','p')],'2026-01-01')
        self.assertEqual(p.ranges(rows)['venue'],['Perth'])
        self.assertEqual(prev[8],'Previous venue name')
        self.assertEqual([ids[id(r[0])] for r in rows],['g','p'])
    def test_filter_identity(self):
        self.assertEqual(p.links('12345678','12345678','2025-01-01','T20','female','Domestic'),{})
        self.assertFalse(p.links('12345678','x','2025-01-01','T20','male','International'))
        self.assertEqual(p.years('2024-02-29',1),'2023-02-28')
        self.assertEqual(p.total([self.x])['outs'],1)
        self.assertIsNone(p.total([])['average'])
        self.assertEqual(p.total([self.x])['catches'],1)
    def test_integrity(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'roles.gz'
            packet=gzip.compress(json.dumps(dict(base=p.PIN,version=1)).encode())
            f.write_bytes(packet);pin=hashlib.sha256(packet).hexdigest()
            self.assertEqual(p.supplement(p.revision(f,pin))['base'],p.PIN)
            f.write_bytes(packet+b'changed')
            with self.assertRaises(ValueError):p.revision(f,pin)
    def test_denied(self):
        with patch.object(p.open_results40,'permit',return_value=False),patch.object(p,'revision',side_effect=AssertionError()):
            self.assertIsNone(p.answer(dict(action='find54',search='Kohli'),{}))
        with patch.object(p.open_results40,'permit',return_value=True),patch.object(p,'revision',side_effect=AssertionError()):
            self.assertIsNone(p.answer(dict(action='profile54',player='x',owner=True),{}))
    def test_worker_roles(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(a.refresh_laptop(Path(d),'Server')['state'],'Laptop only')
            self.assertIn('Existing',a.refresh_laptop(Path(d),'Laptop')['state'])
            self.assertEqual(list(Path(d).iterdir()),[])

class Conditional(unittest.TestCase):
    def setUp(self):
        self.grant={'t':{'from':'2025-01-01T00:00Z','until':'2026-12-30T00:00Z','kind':'ICC',
                    'display':True,'train':False,'retain':True,'reference':'synthetic-unit'}}
        self.r=dict(source='t',confirmed=True,published='2026-01-01T00:00Z',seen='2026-01-02T00:00Z',
            type='ICC',player='A',gender='female',category='Batting',rank=2,rating=710,format='T20',scope='International',receipt='1'*64)
        self.scope=['T20','female','International']
        self.when=datetime(2026,3,1,tzinfo=timezone.utc)
    def test_asof(self):
        def rank(*rows,scope=None,when=None,purpose='display'):
            return o.ranking(rows,self.grant,'A',scope or self.scope,self.when,when or self.when,purpose)
        self.assertFalse(rank(self.r,scope=['T20','female','Domestic']))
        self.assertFalse(rank(self.r,scope=['ODI','female','International']))
        self.assertFalse(rank(self.r,when=self.when.replace(year=2027)))
        self.assertFalse(rank(self.r,purpose='train'))
        self.assertFalse(rank(self.r|dict(seen='2026-03-01T00:00Z')))
        self.assertFalse(rank(self.r,self.r|dict(rank=1)))
        self.assertFalse(rank(self.r|dict(rank=0)))
        self.assertEqual(rank(self.r,self.r|dict(rank=1,published='2026-01-15T00:00Z',seen='2026-01-16T00:00Z'))[0]['change'],1)
        self.assertIsNone(rank(self.r|dict(rank=None,rating=None,unranked=True))[0]['rank'])
    def test_pitch(self):
        self.grant['t']['kind']='Pitch'
        r=self.r|dict(type='Pitch',venue='v',match='m',value='Hard')
        def check(*rows):return o.observed(rows,self.grant,'m','v',self.when,self.when)
        self.assertFalse(check(r|dict(match='z')))
        self.assertFalse(check(r|dict(venue='d')))
        self.assertFalse(check(r|dict(confirmed=False)))
        self.assertFalse(check(r,r|dict(value='Dry')))
        self.assertEqual(check(r),{'Pitch':'Hard'})

class RequestMeter(unittest.TestCase):
    def test_throttle(self):
        import launch43,hosting44
        from types import SimpleNamespace
        g=SimpleNamespace(beta_host='guest.invalid',accepts=lambda _:True)
        e=dict(HTTP_HOST=g.beta_host,HTTP_X_CREASE_PEER='192.0.2.10')
        cfg=dict(online=True,maintenance=False,primary=g.beta_host,rpm=2)
        status=[]
        def start(s,h):status.append((s,dict(h)))
        with patch.object(hosting44,'read',return_value={'policy':cfg}),patch.object(hosting44,'verified',return_value=True),patch.object(hosting44,'validate'),patch.object(hosting44,'key',return_value=hosting44.RUNNING),patch.object(hosting44,'RATES',{'minute':1,'192.0.2.10':2}),patch('time.time',return_value=66):
            launch43.run(g,e,start,lambda *a:self.fail('rate cap bypass'))
            self.assertEqual(status[0][0][:3],'429')
            self.assertEqual(status[0][1]['Retry-After'],'54')
            cfg['maintenance']=True
            launch43.run(g,e,start,lambda *a:self.fail('maintenance bypass'))
            self.assertEqual(status[1][0][:3],'503')


class TempoSafety(unittest.TestCase):
    def test_date_cutoff_pressure_and_roles(self):
        import player54 as mod
        from datetime import datetime, timezone
        from unittest.mock import patch
        def game(day,runs,until=None):
            g=[day,day,'T20','male','Domestic','T20','2025','ground','Place','',until or day]
            return (g,'A','B',[(2,{},dict(opening=dict(r=runs,b=12,c=7,l=6,w=2),
                     **{'RR/6 >9':dict(b=2,r=2,c=1,l=1)}),{})])
        rows=[game('2026-02-01',12),game('2026-03-01',1000),game('2026-01-01',99,'2026-03-01')]
        with patch.object(mod,'revision',side_effect=ValueError()):
            bat,bowl=[mod.tempo54(rows,r,'2026-03-01',None,datetime.now(timezone.utc)) for r in ('B','O')]
        self.assertEqual(bat['form']['rate'],100)
        self.assertEqual(bowl['form']['rate'],7)
        self.assertEqual(bat['pressure']['balls'],2)
        self.assertEqual(bat['form']['grade'],'Limited')
        self.assertEqual(bat['weight'],0)
        self.assertFalse(bat['style'])

    def test_own_reference_grade_reverses_by_role(self):
        import player54 as mod
        from datetime import datetime, timezone
        from unittest.mock import patch
        rows=[]
        for i in range(24):
            date='2025-09-%02d'%(i+1)
            g=[date,date,'T20','male','Domestic','Cup','2025','g','Park','',date]
            n=23+i%2 if i>=14 else 10+i%2
            rows.append((g,'A','B',[(1,{},dict(middle=dict(r=n,b=12,c=n,l=12)),{})]))
        with patch.object(mod,'revision',side_effect=ValueError()):
            a,b=[mod.tempo54(rows,r,'2026-03-01',None,datetime.now(timezone.utc)) for r in ('B','O')]
        self.assertEqual(a['form']['grade'],'Strong')
        self.assertEqual(b['form']['grade'],'Poor')
        self.assertEqual(b['venue']['grade'],'Limited')
class WarmProfile54(unittest.TestCase):
    def test_failed_pair_not_ready_retry_on_snapshot_change(self):
        from unittest.mock import patch
        import player54 as x
        f=dict(id=951,date=x.datetime.now(x.timezone.utc).date().isoformat(),teams=['A','B'],format='T20',gender='female')
        def schedule():
            x.stage_pairs(f,{'A':['12345678'],'B':['12345679']},'Domestic',None,'current',('12345678','12345679'))
        with patch.multiple(x,_pending54={},_working54={},_retry54={},_prepared54={},_busy54=True),patch('hosting44.read',return_value={'policy':{}}),patch.object(x.open_results40,'permit',return_value=True),patch.object(x,'_snapshot_token54',return_value=1) as snap,patch.object(x,'answer',return_value={'unavailable':'hold'}) as render:
            schedule()
            x._run_warm()
            self.assertFalse(x._prepared54)
            schedule()
            self.assertFalse(x._pending54)
            snap.return_value=2
            x._busy54=True
            schedule()
            render.return_value={'cross54':{'ready':True}}
            x._run_warm()
            self.assertTrue(x._prepared54)
            self.assertEqual(render.call_count,2)
            schedule()
            self.assertFalse(x._pending54)

    def test_partial_xi_preloads_off_request_path(self):
        from unittest.mock import patch
        import player54 as x
        day=x.datetime.now(x.timezone.utc).date().isoformat()
        f=dict(id=91,date=day,teams=['A','B'],xi_confirmed=True,format='T20',gender='female')
        with patch.object(x,'_pending54',{}),patch.object(x,'_prepared54',{}),patch.object(x,'_busy54',True),patch('hosting44.read',return_value={'policy':{}}),patch.object(x.open_results40,'permit',return_value=True),patch.object(x,'revision',return_value='pinned'),patch.object(x,'directory'),patch.object(x,'read_person',return_value=[1]) as book,patch.object(x,'answer') as forecast:
            for _ in range(2):x.stage_pairs(f,{'A':['12345678'],'B':[]},'International',None,'confirmed')
            self.assertEqual(len(x._pending54),1)
            book.assert_not_called()
            x._run_warm()
            book.assert_called_once_with('pinned',x.handle('12345678'))
            forecast.assert_not_called()
            x.stage_pairs(f,{'A':['12345678'],'B':[]},'International',None,'confirmed')
            self.assertFalse(x._pending54)
            x.stage_pairs(f,{'A':['12345678'],'B':['12345678']},'International',None,'confirmed')
            self.assertFalse(x._pending54)

    def test_candidate_pairs_never_assert_a_live_role(self):
        import player54 as x
        f=dict(format='T20',gender='male',league='Big Bash League',date='2026-12-26')
        a,b=('abcdef10','abcdef11'),('abcdef20','abcdef21')
        rows=x.warm_pair_requests(f,(a,b),'Domestic','w')
        self.assertEqual(len(rows),2)
        self.assertEqual(rows[0]['cohort'],'T20 / male / Domestic')
        self.assertTrue(all(r['action']=='profile54' and 'forecast' not in r for r in rows))
        self.assertFalse(x.warm_pair_requests(f,(a,b),'Unknown',None))
        self.assertFalse(x.warm_pair_requests(f,(a,a),'Domestic',None))
        self.assertFalse(x.warm_pair_requests(f,(a,b),'Domestic',None,a))
        self.assertFalse(x.warm_pair_requests(f,(a,('007',)),'Domestic',None))
        exact=x.warm_pair_requests(f,(a,b),'Domestic','w',(b[1],a[1]))
        self.assertEqual(exact[0]['player'],x.handle(b[1]))
        self.assertEqual(exact[0]['other'],x.handle(a[1]))

    def test_warming_checks_permission_before_lookup(self):
        from unittest.mock import patch
        import player54 as x
        with patch('hosting44.read',return_value={'policy':{}}),patch.object(x,'answer') as render,\
             patch.object(x,'_pending54',{'test':('rev',[{}])}),patch.object(x,'_prepared54',{}):
            x._run_warm()
            render.assert_not_called()
            self.assertFalse(x._prepared54)
