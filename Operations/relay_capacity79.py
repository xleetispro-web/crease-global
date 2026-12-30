"""Isolated relay qualification. Loopback only. No provider or application settings changes.
Replay score/forecast frames from unexpired audit records. Production SSE protocol and
session/admission checks, synthetic principals and test-only projection data source.
Run in an offline process with the installed modules first on sys.path.
"""
import asyncio as a,collections as co,hashlib,json,os,secrets,sqlite3,threading,time,statistics,sys
from types import SimpleNamespace
from pathlib import Path
from contextlib import closing
import stream43 as st,membership,roanuz66 as r,core
from test_major_schedule import memory
mono=time.monotonic
LIMITS={'concurrent':500,'duration':1800,'p95ms':750,'p99ms':1500,'maxQueue':16,'mistakes':0,'errors':0,'abortRSSMiB':900,'abortStall':4,'abortCPUCores':1.5}
def safely(path,doc):
    tmp=path.with_suffix('.writing')
    tmp.write_text(json.dumps(doc,indent=2),encoding='utf8');tmp.replace(path)
def pct(vals):
    if not vals:return {}
    vals=sorted(vals)
    return {key:round(vals[int(q*(len(vals)-1))],2) for key,q in [('p50',.5),('p95',.95),('p99',.99),('max',1)]}
def records():
    data=co.defaultdict(list)
    with closing(sqlite3.connect((core.DATA/'roanuz66'/'research.sqlite').as_uri()+'?mode=ro',uri=True)) as db:
        for _,x,_,exp,_ in r.listing(db,'issue71:'):
            if exp>time.time()+4000:
                data[x['mid']].append((x['published'],x['state'],x['view']))
    sets=[sorted(rows,key=lambda j:j[0]) for rows in data.values() if len(rows)>=60][:2]
    assert len(sets)==2
    return {i+1:rows for i,rows in enumerate(sets)}
class FixtureHub(st.Hub):
    def limit_now(self):return 510
    def guest_access(self,env=None):
        if env is not None:st.valid(env.get('REMOTE_ADDR')=='127.0.0.1' and env.get('crease.match52') in ('1','2'))
        return self.bundle[0]
    def batch52(self,keys):
        return {k:self.bundle[1][int(k)] for k in keys}
    def prepare(self,keys):
        return self.accounts,self.bundle[2]
    def update(self,tick,source):
        now=time.time();m={};frames={}
        for k,records in source.items():
            _,state,forecast=records[tick%len(records)]
            f=dict(id=str(k),status='Live',received=now,sequence=tick,state=state,forecast=forecast,
                   testDigest=hashlib.sha256(st.pack((state,forecast))).hexdigest(),sent=mono())
            m[k]=dict(match=f,now=now,until=now+55)
            mark=(k,tick);blob=st.pack(f)
            frames[k]=(now+55,{True:(mark,blob),False:(mark,blob)})
        self.bundle=(tick,m,frames)
async def run(path,seconds):
    assert os.environ['CREASE_OFFLINE']=='1'
    start=mono();cpu=time.process_time();done=a.Event();raw=records()
    report=dict(scope='Isolated loopback SSE. Real session parser, admission, publish, ping and deltas. Synthetic principals, replay cache and clock. No RDP, TLS edge, signup or provider traffic.',limits=LIMITS,started=time.time(),upstream=0,stages=[],qualified=False)
    stats=co.Counter();tms=[];ttfb=[];slow=[];errors=[];visits=co.Counter()
    def permit(env):return env['REMOTE_ADDR']=='127.0.0.1' and env['HTTP_HOST']=='localhost' and env.get('HTTP_X_CREASE_PEER')=='127.0.0.1'
    srv=SimpleNamespace(gateway=SimpleNamespace(secure=True,managed44=False,beta_host='localhost',accepts=permit),
                        lock=threading.Lock(),sessions={},active_until={})
    h=FixtureHub(srv);h.limit=h.limit_now();h.update(0,raw)
    users={};tokens={};ready=set()
    for i in range(5,501):
        tok=tokens[i]=secrets.token_urlsafe(32);sid=core.digest(tok)
        srv.sessions[sid]=(f'b:{i}:1',start+3200);srv.active_until[sid]=start+3200;users[i]=(1,time.time()+3200)
    h.accounts=(users,{},set(),{'live':True},3)
    server=await a.start_server(h.accept,'127.0.0.1',0,backlog=128)
    port=server.sockets[0].getsockname()[1];pump=a.create_task(h.pump())
    def save():
        span=mono()-start
        report.update(elapsed=round(span,2),rssPeakMiB=memory(),cpuSeconds=round(time.process_time()-cpu,2),
            cpuCores=round((time.process_time()-cpu)/span,3),client=stats,hub=dict(h.stats),errors=errors[:8],
            current=len(ready),latencyMS=pct(tms),slowMS=pct(slow),connectMS=pct(ttfb),framesPerSecond=round(stats['frames']/span,2))
        safely(path,report)
    async def session(i):
        w=None;guest=i<5;delayed=i%50==0
        try:
            key=i%2+1;switches=0
            while not done.is_set():
                t0=mono();rr,w=await a.open_connection('127.0.0.1',port)
                route=f'/guest/events?match={key}' if guest else f'/api/stream/{key}'
                extra='' if guest else 'Cookie: '+membership.cookie_name(True,False)+'='+tokens[i]+'\r\n'
                if switches:extra+='Last-Event-ID: 1\r\n'
                w.write((f'GET {route} HTTP/1.1\r\nHost: localhost\r\nOrigin: https://localhost\r\nAccept: text/event-stream\r\nX-Crease-Peer: 127.0.0.1\r\n'+extra+'\r\n').encode())
                header=await a.wait_for(rr.readuntil(b'\r\n\r\n'),6)
                if b'200 OK' not in header:raise RuntimeError('Denied')
                previous=None;last=None;first=True
                while not done.is_set():
                    b=await a.wait_for(rr.readuntil(b'\n\n'),28)
                    if b.startswith(b':') or b.startswith(b'retry'):continue
                    stats['payloadBytes']+=len(b)
                    if delayed:await a.sleep(.35)
                    q=json.loads(b.split(b'data: ',1)[1])
                    if guest:
                        if 'snapshot'in q:f=q['snapshot']
                        else:
                            assert previous is not None and q['base']==last
                            f=previous|q['set']
                            for name in q['drop']:f.pop(name,None)
                        previous,last=f,q['cursor']
                    else:
                        assert q['plan']['premium'];f=q['detail']
                    assert int(f['id'])==key
                    assert hashlib.sha256(st.pack((f['state'],f['forecast']))).hexdigest()==f['testDigest']
                    stats['frames']+=1;visits[i]+=1
                    if first:
                        ttfb.append((mono()-t0)*1000);ready.add(i);first=False
                        stats['guest' if guest else 'member']+=1
                    else:(slow if delayed else tms).append((mono()-f['sent'])*1000)
                    if not switches and i in (1,18,70,155,361) and f['sequence']>=3:
                        key=3-key;switches+=1;stats['switches']+=1;ready.discard(i)
                        w.close();await w.wait_closed();await a.sleep(.3);break
        except Exception as ex:
            if not done.is_set():errors.append((i,type(ex).__name__,str(ex)[:54]));done.set()
        finally:
            ready.discard(i)
            if w:w.close()
    clients=[];tick=0;last=mono();held=None;checkpoint=last;save()
    try:
        for n in (10,50,100,250,500):
            end=mono()+min(80,seconds+40)
            while len(clients)<n and not done.is_set():
                for i in range(len(clients)+1,min(len(clients)+10,n)+1):clients.append(a.create_task(session(i)))
                await a.sleep(.16)
            settled=None
            while not done.is_set():
                ts=mono()
                if ts-last>= (1 if seconds<60 else 5):
                    tick+=1;h.update(tick,raw);last=ts;stats['projections']+=2
                if ts-checkpoint>=15:save();checkpoint=ts
                c=len(h.peers)+len(h.visitors)
                stats['peak']=max(c,stats['peak']);stats['queue']=max(stats['queue'],h.pending)
                if ts-start>15 and ((time.process_time()-cpu)/(ts-start)>LIMITS['abortCPUCores'] or (memory() or 0)>LIMITS['abortRSSMiB']):raise RuntimeError('resource abort')
                if c==n==len(ready):
                    if settled is None:settled=ts
                    if n==500:held=settled;report['heldSeconds']=round(ts-held,2)
                    if ts-settled>=(seconds if n==500 else (2 if seconds<60 else 11)):
                        report['stages'].append([n,round(ts-settled,2)]);save();break
                else:
                    if held:raise RuntimeError('lost a session at final load')
                    settled=None
                    if ts>end:raise RuntimeError('ramp timeout')
                await a.sleep(.25)
                if mono()-ts>LIMITS['abortStall']:raise RuntimeError('event loop stall')
            if done.is_set():break
        report['minimumFramesPerUser']=min(visits.values(),default=0)
        report['qualified']=bool(seconds>=1800 and report.get('heldSeconds',0)>=1800 and not errors and len(ready)==500
            and not h.stats['errors'] and pct(tms)['p95']<=750 and pct(tms)['p99']<=1500 and stats['queue']<=16)
    except Exception as exc:errors.append(('test',type(exc).__name__,str(exc)[:80]))
    finally:
        report['end']=time.time();save();done.set()
        for task in clients+[pump]:task.cancel()
        await a.gather(*clients,pump,return_exceptions=True)
        server.close();await server.wait_closed();h.pool.shutdown()
    print(report['stages'],report['errors'],report['latencyMS'])
if __name__=='__main__':a.run(run(Path(sys.argv[1]),int(sys.argv[2])))
