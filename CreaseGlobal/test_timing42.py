"""Run offline against the shipped historical corpus, never the installed private profile."""
import hashlib,json,time,tempfile,os,unittest
from pathlib import Path
from unittest.mock import patch
import timing42 as t

def replay():
    import benchmark as bench,core,world,review17,engine_global as eg,engine_rules as er,collections
    counts=collections.Counter();digest=hashlib.sha256();total=0;accepted=0
    with tempfile.TemporaryDirectory()as tmp,patch.object(core,'DATA',Path(tmp)),patch.dict(os.environ,CREASE_OFFLINE='1'),\
         patch('socket.getaddrinfo',side_effect=AssertionError('No requests allowed')),t.capture('replay'),patch.object(bench,'GAMES',2):
        for group,ids in sorted(bench.choose().items()):
            for key in ids:
                for innings in (1,2):
                    game=world.replay(key,innings)
                    m={k:game[k]for k in ('format','gender','date','team','target','teams','scope','competition','venue','number')}
                    m['origin']='Replay'
                    for pct in (12,39,61,84):
                        n=bench.index_at(game['balls'],er.rules(m['format'])[0]*pct//100)
                        if n is None or n>=len(game['balls']):continue
                        balls=game['balls'][:n]
                        trace={}
                        with t.span('Internal inference'):
                            result,probe=review17.run(m,balls,False,trace)
                        t.engine_trace(trace)
                        total+=1
                        digest.update(json.dumps([key,innings,n,result,probe.get('slots'),probe.get('five')],
                            sort_keys=True,separators=(',',':'),allow_nan=False).encode())
                        if result:
                            accepted+=1
                            primary,extra=result
                            for block in (primary['expanded'],extra):
                                for k,r in block['horizons'].items():
                                    if r.get('status')=='Enabled':counts[k]+=1
                            if primary.get('match',{}).get('status')=='Enabled':counts['match']+=1
    return dict(scope='Historical archive, no live input',engine=eg.VERSION,checked=total,approved=accepted,
                horizons=counts,digest=digest.hexdigest(),timing=t.report('replay'))

def pipeline():
    """Re-encode genuine score prefixes. No claim of provider timing or actual independent verification."""
    import core,major_cache as cache,major_research as research,test_major_schedule as cards
    counters={'published':0,'visible':0,'repeats':0,'held_gap':0}
    with tempfile.TemporaryDirectory()as tmp,patch.object(core,'DATA',Path(tmp)),patch.dict(os.environ,CREASE_OFFLINE='1'),\
         patch('socket.getaddrinfo',side_effect=AssertionError('No requests allowed')),t.capture('fixture'):
        core.init()
        start=int(time.time())-1471
        with core.db()as c:
            for delta in range(-1,5):
                items=[cards.recorded(key,idx+delta,start)for key,idx in zip(cards.GAMES,cards.WICKETS)]
                received=time.time()
                for item in items:
                    key=item['id']
                    cache.store(c,item,received,True)
                    v=research.latest(c,key,time.time())
                    if v['forecast']:
                        counters['visible']+=1
                        assert v['independent'] is False and v['credit']==0
            for item in items:
                key=item['id']
                prior=research.latest(c,key,time.time())
                cache.store(c,item,time.time(),True)
                now=research.latest(c,key,time.time())
                if prior.get('issued') and now.get('issued')==prior['issued']:counters['repeats']+=1
            bad=items[0]
            del bad['balls'][8]
            cache.store(c,bad,time.time(),True)
            if not research.latest(c,bad['id'],time.time())['forecast']:counters['held_gap']+=1
            counters['published']=c.execute('select count(*) from sm_publication').fetchone()[0]
            counters['independent']=c.execute('select count(*) from live_receipts').fetchone()[0]
    return dict(scope='Recorded IPL events, shifted clocks and fixture IDs. No external API.',**counters,timing=t.report('fixture'))

class Timing(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(t,'_samples',{}))
    def test_timing_redaction_quantiles_and_scopes(self):
        for n in range(100):t.record('Simulation',n+1,'replay')
        p=next(x for x in t.report('replay')if x['stage']=='Simulation')
        self.assertEqual([p[k]for k in ('n','p50','p95','p99')],[100,50,95,99])
        for bad in (-1,float('inf'),float('nan'),'private',None):
            t.record('Simulation',bad)
        t.record('external name',25)
        self.assertTrue(all(v['p50']is None for v in t.report()))
        with self.assertRaises(ValueError),t.span('Customer API service',scope='server'):raise ValueError()
        self.assertTrue(all(not v['n']for v in t.report()))
        with t.span('Customer API service',scope='server'):pass
        self.assertEqual(sum(x['n']for x in t.report()),1)
    def test_update_timestamp_is_not_delivery(self):
        t.publication(dict(stamp=time.time()-2,received=time.time(),events=[{}],event_times=[None]),time.perf_counter_ns())
        rows={x['stage']:x for x in t.report()}
        self.assertEqual(rows['Provider feed delay']['n'],0)
        self.assertEqual(rows['Receipt to publication']['n'],1)
        self.assertEqual(rows['End to end']['n'],0)
    def test_clock_eligible_bias_stays_provisional(self):
        b=t.ErrorBook()
        row=dict(forecast=dict(wicket=.1,phase='Middle · 5 remaining'),
                 execution=dict(engines=[{},dict(inputs=dict(players=['personA',None,'personB']))],version='version'),
                 context=dict(present=['weather_air','pitch']),segments42=dict(venue=t.group_id('ground')))
        b.wicket(row,1)
        report=b.report()
        self.assertEqual(report['groups']['horizon']['next wicket']['mse'],.81)
        self.assertEqual(report['groups']['model']['version']['bias'],-.9)
        self.assertFalse(report['independent']or report['training'])
        self.assertNotIn('person',json.dumps(report))
    def test_recorded_pipeline(self):
        out=pipeline()
        self.assertTrue(out['published'] and out['visible']==out['published'])
        self.assertEqual(out['repeats'],3)
        self.assertEqual(out['held_gap'],1)
        self.assertEqual(out['independent'],0)
        counts={x['stage']:x['n']for x in out['timing']}
        self.assertEqual(counts['Publication delay'],out['published'])
        self.assertEqual(counts['Provider feed delay'],0)
        self.assertTrue(all(counts[k]for k in t.ENGINES))
        self.assertTrue(all(not x['n']for x in t.report()))

if __name__=='__main__':
    import sys
    if sys.argv[1:]==['--replay']:print(json.dumps(replay()))
    elif sys.argv[1:]==['--pipeline']:print(json.dumps(pipeline()))
    else:unittest.main()
