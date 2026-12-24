"""Run in disposable app with installed archive and networking disabled."""
import os,sys,time,json,statistics,hashlib
from pathlib import Path
sys.path.insert(0,os.getcwd())
import test_major_schedule as h,core,major_live,major_cache,version44
from unittest.mock import patch
d=Path(os.environ['EV52']) if 'EV52'in os.environ else Path.cwd()
def bins(arr):
 a=sorted(arr)
 return [round(a[round((len(a)-1)*p)],3)for p in (.5,.95,.99)] if a else None
def run():
 case=h.Scheduler();case.setUp()
 assert ver==version44.VERSION
 clock=time.perf_counter
 end=[];score=[];model=[];pub=[];results=[];cpu=[];size=[];balls=[];fields=[]
 import pipeline47
 stored=pipeline47.record
 def store(*args,**kw):
    if ver=='20.51':score.append((clock()-start)*1000)
    return stored(*args,**kw)
 case.enterContext(patch.object(pipeline47,'record',store))
 if ver!='20.51':
    import gateway52 as g
    before=g.stage
    def note(*a,**kw):
        v=before(*a,**kw)
        for k in v:
            assert g.style50.get(a[0],'fast52:'+str(k))['stage']=='delivery'
            score.append((clock()-start)*1000)
        return v
    case.enterContext(patch.object(g,'stage',note))
 try:
    for offset in range(-1,4):
        items=[h.recorded(k,n+offset,case.start) for k,n in zip(h.GAMES,h.WICKETS)]
        size.append(len(json.dumps(dict(data=items),separators=(',',':')).encode()))
        balls.extend((x['id'],b['id']) for x in items for b in x['balls'])
        fields.append(sum(sum(x.get(k)!=None for k in ['localteam','visitorteam','league','venue','runs','lineup','balls','batting','bowling','tosswon','scoreboards'])for x in items))
        begin=time.process_time();start=clock()
        case.poll(items)
        if ver!='20.51':g.drain()
        end.append(1000*(clock()-start));cpu.append(1000*(time.process_time()-begin))
    with core.db() as c:
        pub=[m for m, in c.execute('select calc from major_audit where calc is not null')]
        n=c.execute('select count(*) from sm_publication').fetchone()[0]
        legal=sum(json.loads(v[0])['legal'] for v in c.execute('select detail from major_fixtures'))
    print('counts',len(score),n)
    data=dict(version=ver,scope='Same IPL historical sequences, synthetic clocks and HTTP envelopes, no vendor requests',calls=case.fetch.call_count,fixtures=len(h.GAMES),new=len(set(balls)),legal=legal,transmitted=len(balls),mean_groups_per_call=statistics.mean(fields),bytes_per_call=statistics.mean(size),score_ms=bins(score),model_observe_ms=bins(pub),page_ms=bins(end),cpu_total_ms=round(sum(cpu),2),peak_mib=h.memory(),publications=n)
    if ver!='20.51':data.update(timing=g.stats(),measurement='after durable fast commit, including DB witness read')
    print(data);(d/('Baseline-'+ver+'.json')).write_text(json.dumps(data,indent=2))
    assert case.fetch.call_count==5 and n==15 and len(score)==15
 finally:case.doCleanups()
ver=sys.argv[1];run()
