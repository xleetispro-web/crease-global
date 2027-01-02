"""Local store and fanout stress test with synthetic participants. No external server, session or credentials."""
import os,sys,ctypes,time,concurrent.futures as futures,math,tempfile,json,threading
assert os.environ.get('CREASE_OFFLINE')=='1'
sys.path.insert(0,os.getcwd())
from pathlib import Path
lab=tempfile.TemporaryDirectory()
os.environ['CREASE_DATA']=lab.name
import playdb as db,test_play,playroute,guest44
p=Path(lab.name)/'play.db'
test_play.setup(p)
def counters():
    if os.name!='nt':return [0]*3
    import ctypes as ct
    kernel=ct.windll.kernel32
    proc=ct.c_void_p(-1)
    v=(ct.c_ulonglong*6)()
    class PM(ct.Structure):
        _fields_=[('cb',ct.c_uint32),('faults',ct.c_uint32),('sizes',ct.c_size_t*9)]
    mem=PM();mem.cb=ct.sizeof(mem)
    assert ct.windll.psapi.GetProcessMemoryInfo(proc,ct.byref(mem),mem.cb)
    assert kernel.GetProcessIoCounters(proc,ct.byref(v))
    return [mem.sizes[0],v[3],v[4]]
def report(a):
    a=sorted(a)
    return dict(n=len(a),**{'p'+str(k)+'ms':round(a[math.ceil(k*len(a)/100)-1]*1000,3) for k in (50,95,99)})
def cmd(u,op,**kw):
    return db.dispatch(p,u,u,dict(op=op,**kw))
def setup(n):
    who='writer'+str(n)
    cmd(who,'enrol',adult=True,consent=True)
    i=cmd(who,'fixture',**test_play.fixture(start=int(time.time()),ground='City Ground '+str(n)))['id']
    a,b=cmd(who,'record',id=i)['match']['squads']
    epoch=cmd(who,'acquire',id=i)['epoch']
    cmd(who,'commit',id=i,rev=0,epoch=epoch,key=db.uid(),type='start',data=dict(toss=0,decision='bat',striker=a[0],partner=a[1],bowler=b[0]))
    return who,i,epoch,b
def room(n):
    a,b='from'+str(n),'to'+str(n)
    cmd(a,'enrol',adult=True,consent=True)
    r=cmd(a,'dm',id=cmd(b,'enrol',adult=True,consent=True)['user'])['ref']
    cmd(b,'decide',ref=r,status='approved')
    return a,b,r
def render():
    return guest44.render('',lambda status,body,kind:body.decode(),False,True,False)
def timed(f,*args,**kw):
    t=time.perf_counter()
    r=f(*args,**kw)
    return r,time.perf_counter()-t
def workload(n,viewers,chat):
    rooms=[room(j+n*100) for j in range(chat//2)]
    matches=[setup(n*100+j) for j in range(n)]
    writer=[];fans=[];polls=[];chat_times=[];pro=[];queue=[];total=0
    def send(a,b,r,k):
        sent,elapsed=timed(cmd,a,'send',id=r,body='Practice game '+str(k))
        delivered,read=timed(cmd,b,'messages',id=r)
        assert delivered['items'][-1]['body']=='Practice game '+str(k)
        return elapsed,read
    def score(m,k):
        u,i,e,b=m
        snap,elapsed=timed(cmd,u,'commit',id=i,type='ball',rev=k,key=db.uid(),epoch=e,data=dict(runs=2,bowler=b[(k-1)//6%2]))
        return time.perf_counter(),snap,elapsed
    def read(i,k,start,state,queued):
        wait=time.perf_counter()-queued
        r,lat=timed(playroute.anonymous.query,p,dict(op='revision',id=i),encoded=True)
        assert json.loads(r)['rev']==k+1
        raw=playroute.anonymous.query(p,dict(op='record',id=i),encoded=True)
        result=json.loads(raw)
        assert result['state']==state and result['rev']==k+1
        return time.perf_counter()-start,lat,wait,len(raw)
    def pro_batch():
        return [timed(render)[1] for j in range(20)]
    start=time.perf_counter();cpu=time.process_time();io=counters();hits=playroute.anonymous.hits
    with futures.ThreadPoolExecutor(10) as scorers,futures.ThreadPoolExecutor(4) as chats,futures.ThreadPoolExecutor(10) as readers,futures.ThreadPoolExecutor(1) as prof:
        for k in range(1,7):
            messages=[chats.submit(send,*r,k) for r in rooms]
            writes=[scorers.submit(score,m,k) for m in matches]
            svc=prof.submit(pro_batch)
            reads=[]
            for job in futures.as_completed(writes):
                tick,snap,elapsed=job.result()
                writer.append(elapsed)
                reads.extend(readers.submit(read,snap['id'],k,tick,snap['state'],time.perf_counter()) for j in range(viewers))
            for job in reads:
                t,lat,w,size=job.result()
                fans.append(t);polls.append(lat);queue.append(w);total+=size
            for job in messages:chat_times.extend(job.result())
            pro.extend(svc.result())
    end=counters()
    result=dict(matches=n,logicalViewers=n*viewers,chatActors=chat,rounds=6,seconds=round(time.perf_counter()-start,3),
        processCPUSeconds=round(time.process_time()-cpu,3),peakProcessMiB=round(end[0]/1048576,1),
        readBytes=end[1]-io[1],writeBytes=end[2]-io[2],bodyBytes=total,cacheHits=playroute.anonymous.hits-hits,
        score=report(writer),revision=report(polls),deliveryIncludingQueue=report(fans),queue=report(queue),
        chat=report(chat_times),professionalRender=report(pro),errors=0)
    print(json.dumps(result),flush=True)
try:
    for load in [(1,10,4),(4,50,20),(10,100,100)]:workload(*load)
finally:
    playroute.anonymous.close()
    lab.cleanup()
