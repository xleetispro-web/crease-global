"""Offline projected package benchmark. No provider or live server access."""
import sys,os,json,time,tempfile,math,concurrent.futures
from pathlib import Path
from statistics import median
assert os.environ.get('CREASE_OFFLINE')=='1'
sys.path.insert(0,os.getcwd())
work=tempfile.TemporaryDirectory()
os.environ['CREASE_DATA']=work.name
import guest44,core
def run(fn,n,threads):
    def task(j):
        t=time.perf_counter()
        size=len(json.dumps(fn(j)))
        return ((time.perf_counter()-t)*1e3,size)
    start=time.perf_counter()
    cpu=time.process_time()
    with concurrent.futures.ThreadPoolExecutor(max_workers=threads) as pool:
        result=list(pool.map(task,range(n)))
    elapsed=time.perf_counter()-start
    times=sorted(k for k,_ in result)
    return dict(n=n,threads=threads,seconds=round(elapsed,3),cpuSeconds=round(time.process_time()-cpu,3),perSecond=round(n/elapsed,1),
        bytes=sum(x[1] for x in result),**{'p'+str(p)+'ms':round(times[math.ceil(n*p/100)-1],4) for p in (50,95,99)})
def render(j):
    return guest44.render('',lambda status,body,kind:body.decode(),False,True,False)
render(0)
print('pro HTML generation only, Play off',json.dumps(run(render,1000,1)),flush=True)
if 'after' in Path.cwd().parts:
    import playdb as db,test_play
    path=core.DATA/'play.db'
    test_play.setup(path)
    t=int(time.time())
    def call(op,**kw):return db.dispatch(path,'qa','session',dict(op=op,**kw),now=t)
    call('enrol',consent=True,adult=True)
    games=[]
    for n in range(3):
        i=call('fixture',**test_play.fixture(start=t,overlap=True))['id'];games.append(i)
        a,b=call('record',id=i)['match']['squads']
        r=call('acquire',id=i)
        call('commit',id=i,type='start',data=dict(toss=1,decision='field',striker=a[0],partner=a[1],bowler=b[0]),key=db.uid(),rev=0,epoch=r['epoch'])
    def score(j):
        over=j//6
        return call('commit',id=i,type='ball',key=db.uid(),rev=j+1,epoch=r['epoch'],data=dict(runs=2,bowler=b[over%2]))
    print('score writes',json.dumps(run(score,90,1)),flush=True)
    print('pro HTML generation only, Play on',json.dumps(run(render,1000,1)),flush=True)
    for op,n in [('revision',480),('record',120)]:
        print(op,json.dumps(run(lambda j:db.dispatch(path,'','',dict(op=op,id=games[j%3])),n,8)),flush=True)
    print('Integrity',call('history',id=i),'Bytes on disk',path.stat().st_size,flush=True)
