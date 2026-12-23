"""Isolated scheduling and timing tests. All provider fixtures are simulated."""
from unittest.mock import patch
import unittest,json,sqlite3,datetime
import context39 as flow,intel38 as it,history39 as h,major_context,major_research,core
from test_major_research import fixture,START
from pulse_archive38 import digest

class Context(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(':memory:');self.addCleanup(self.c.close)
        self.c.executescript('create table major_fixtures(id integer primary key,start,status,summary,received,detail);create table major_watch(id,prepare,brief);')
        self.t=START-3600
        it.schema(self.c)
        self.f=fixture(now=self.t,status='Upcoming')
        self.enterContext(patch.object(major_context,'_news',return_value={}))
        self.enterContext(patch.object(it,'weather',return_value={}))
    def save(self,f,delta):
        fid=f['id'];now=self.t+delta
        f['received']=now
        raw=json.dumps(f)
        self.c.execute('insert or replace into major_fixtures values(?,?,?,?,?,?)',(fid,f['start'],f['status'],raw,now,raw))
        flow.notify(self.c,f,{},now)
        out=it.refresh(self.c,now,'pin',now-delta+300000)
        self.assertEqual(out['errors'],0)
        return it.get(self.c,fid,now)
    def test_toss_xi_score_correction(self):
        f=self.f
        a=self.save(f,0);self.assertEqual(a['lastCause'],['discovery'])
        f['toss']='India · bat';b=self.save(f,60)
        self.assertEqual(b['marks'],{'toss':self.t+60})
        self.assertEqual(self.save(f,61)['serial'],2)
        f.update(xi_confirmed=True,lineup=[dict(team_id=f['team_ids'][j//11],player_id=j+1,substitute=False) for j in range(22)])
        c=self.save(f,121);self.assertEqual(c['lastCause'],['xi'])
        f['lineup'].reverse()
        self.assertEqual(self.save(f,123)['revision'],c['revision'])
        f['score']='12/1';d=self.save(f,125)
        self.assertNotEqual(c['stateRevision'],d['stateRevision']);self.assertEqual(c['revision'],d['revision'])
        f['lineup'][0]['player_id']=501
        x=self.save(f,131)
        self.assertEqual(x['lastCause'],['xi corrected'])
        self.assertEqual(flow.coverage(self.c,[x],self.t+131)['postToss'],1)
        f['status']='Cancelled';self.assertFalse(self.save(f,145))
    def test_doubleheader_and_restart(self):
        a=self.save(self.f,0);b=self.save(dict(self.f,id=112),10)
        self.assertNotEqual(a['revision'],b['revision'])
        self.assertEqual(flow.coverage(self.c,[a,b],self.t+10)['accessible'],2)
        self.c.commit()
        db=sqlite3.connect(':memory:');self.addCleanup(db.close);self.c.backup(db)
        self.assertTrue(it.enabled(db));self.assertEqual(a['revision'],it.get(db,111)['revision'])
        self.assertEqual(it.refresh(db,self.t+30,'pin',self.t+300000)['unchanged'],2)
    def test_explicit_source_alignment(self):
        f=dict(self.f,source='Sportradar')
        self.assertRaises(ValueError,flow.canonical,f)
        f['binding39']=dict({k:f[k] for k in ('start','format','teams','venue_id','gender')},accepted=True,scope='synthetic',fixture=f['id'],external='sr:sport_event:81')
        self.assertEqual(flow.canonical(f)[1],'sr:sport_event:81')
        f['start']+=600;self.assertRaises(ValueError,flow.canonical,f)
    def test_grid_conflicts_and_clock(self):
        w=dict(issued=None,hours=[dict(valid=START,humidity_pct=87,air_c=26)])
        v=dict(effective=START,claims=[dict(field='Pitch',kind='report',value='dry',proof='a',quality='conflicting reports',available=START-1,expires=START+3)])
        fields,_=flow.features(v,START,w,None)
        self.assertEqual(fields,{'grid':w['hours'][0]})
        self.assertEqual(flow.features(v,START,dict(w,issued=START+1),None)[0],{})
    def test_publication_and_settlement(self):
        from contextlib import nullcontext
        f=fixture(11)
        self.enterContext(patch('socket.getaddrinfo',side_effect=AssertionError('Offline only')))
        clock=self.enterContext(patch.object(major_research.time,'time',return_value=f['received']))
        self.c.row_factory=sqlite3.Row
        self.enterContext(patch.object(it,'evidence',return_value={'ref':'verified-test','available':START,'vectorDigest':'features'}))
        def write(x):
            clock.return_value=x['received']
            major_research.observe(self.c,x,x['received']);self.c.commit()
            clock.return_value+=.1
            major_research.publish(self.c,x['id']);self.c.commit()
            return major_research.latest(self.c,x['id'],clock.return_value)
        first=write(f);p=first['forecast']['wicket']
        second=write(fixture(12,now=START+310))
        self.assertEqual(second['metrics']['scored'],1)
        record=second['metrics']['context39']['latest']
        self.assertLess(record['publication'],record['occurrence'])
        self.assertEqual(record['actual'],0);self.assertAlmostEqual(record['loss'],p*p)
        self.assertFalse(record['independent'])
        self.assertEqual(write(fixture(12,now=START+311))['metrics']['scored'],1)
        self.assertIsNone(flow.aligned({},0,100,99))
    def test_no_same_day_or_forthcoming_evidence(self):
        row=dict(id='7',day='2026-01-01',available='2026-01-01',end='2026-01-01',teams=['X','Y'],
            venue='g',players={'a':dict(side=1,balls=14,runs=34)},competition='C',revision=1)
        out=h.window([row,dict(row,id='8',available='2026-01-02')],'a','batter','2026-01-02','g')
        self.assertEqual(out['year']['runs'],34)
        self.assertEqual(out['lastFive'][0]['opponent'],'Y')
        self.assertEqual(out['sameGround']['games'],1)
    def test_real_unrelated_label_routed_out(self):
        import rss_live
        m=dict(name='India vs Sri Lanka',venue='Barabati Stadium',gender='male',competition='International',date='2026-12-24')
        # Public schedule label of a different actual fixture. No article content.
        title='Melbourne Renegades vs Hobart Hurricanes at Junction Oval'
        self.assertFalse(rss_live._matches(m,dict(title=title,published=datetime.datetime(2026,12,24,tzinfo=datetime.timezone.utc).timestamp())))
