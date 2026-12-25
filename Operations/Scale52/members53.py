"""Loopback-only load driver. Never starts collection, billing, DNS or live worker threads."""
from pathlib import Path
import asyncio,collections,concurrent.futures,ctypes as ct,datetime,hashlib,http.client,json,math,os,platform,secrets,socket,statistics,subprocess,sys,threading,time
from contextlib import ExitStack,closing
app=Path(__file__).resolve().parent
if __name__!='__main__' or sys.argv[1:] not in (['--server'],['--smoke'],['--local-test']):
    raise SystemExit('Use --smoke or --local-test in an isolated staging copy. No provider requests.')
sys.path.insert(0,os.getcwd())
base=Path(os.environ.get('EV53',app/'capacity-results'))
base.mkdir(exist_ok=True)
sys.path.insert(0,str(app))
os.environ['CREASE_OFFLINE']='1'
import tempfile,atexit
empty=tempfile.TemporaryDirectory()
atexit.register(empty.cleanup)
os.environ['CREASE_DATA']=empty.name
from test_stream43 import Isolated,GAME
import server,stream43,core,major_live,major_research,membership,test_major_schedule as cards
def now():return time.perf_counter()
def cpu():
    class Memory(ct.Structure):
        _fields_=[('cb',ct.c_uint32),('errors',ct.c_uint32)]+[(k,ct.c_size_t)for k in ('peak','current','a','b','c','d','e','f','private')]
    st=Memory();st.cb=ct.sizeof(st)
    assert ct.windll.psapi.GetProcessMemoryInfo(ct.c_void_p(-1),ct.byref(st),ct.sizeof(st))
    return dict(rss=round(st.current/2**20,1),peak=round(st.peak/2**20,1),private=round(st.private/2**20,1),cpu=time.process_time())
def emit(v):print(json.dumps(v,separators=(',',':')),flush=True)
def child():
    from waitress import create_server
    with ExitStack()as stack:
        f=Isolated(stack,10000)
        # No outgoing socket other than the driver's own local sign-in and read tests.
        def audit(kind,args):
            if kind=='socket.connect' and args[1][0]!='127.0.0.1':raise PermissionError()
        sys.addaudithook(audit)
        def req(path,q,token=''):
            with closing(http.client.HTTPConnection('127.0.0.1',18765,timeout=15))as c:
                c.request('POST',path,json.dumps(q),{'Origin':server.gateway.origin,'Host':server.gateway.host,
                    'X-Crease-Client':'web','Content-Type':'application/json','Cookie':token,'Sec-Fetch-Site':'same-origin'})
                resp=c.getresponse()
                body=json.loads(resp.read())
                assert resp.status==200,(path,resp.status)
                return body,(resp.getheader('Set-Cookie')or '').split(';')[0]
        service=create_server(server.app,host='127.0.0.1',port=18765,threads=6)
        threading.Thread(target=service.run,daemon=True).start()
        stream43.start(server)
        for _ in range(200):
            if stream43.GLOBAL:break
            time.sleep(.03)
        assert stream43.GLOBAL
        with server.lock:
            sessions=[server.new_session('b:%d:1'%i,time.monotonic())for i in range(1,10001)]
        # Compact driver-only session cookies go to the parent through a private pipe, never the report.
        emit(sessions)
        # Replayed source times advance only on the new synthetic frame.
        seq=40
        first=cards.recorded(GAME,seq,f.started)
        stamps=[b['updated_at']for b in first['balls']]
        def step():
            nonlocal seq
            seq+=1
            item=cards.recorded(GAME,seq,f.started)
            stamps.append(cards.iso(time.time()-.1))
            for i,b in enumerate(item['balls']):b['updated_at']=stamps[i]
            f.fetch.return_value=[item],dict(ms=0,pages=1)
            with core.db()as c:c.execute("update major_ctl set next_live=0")
            assert major_live.tick()
            with core.db()as c:
                v=major_research.latest(c,GAME,time.time())
                assert v['forecast'] and not v['independent'],(seq,v.get('reason'))
                return dict(seq=seq,issued=v['issued'])
        try:
            for line in sys.stdin:
                cmd=json.loads(line)
                if cmd=='stop':break
                if cmd=='step':result=step()
                elif cmd=='status':
                    result=dict(cpu=cpu(),hub=stream43.status(),calls=f.fetch.call_count)
                    with core.db()as c:
                        result['issued']=c.execute('select count(*)from sm_publication').fetchone()[0]
                        result['live']=c.execute('select count(*)from live_receipts').fetchone()[0]
                elif cmd in ('limit','recover'):
                    # Exercise the normal refresh path, avoiding a racing write to its cache.
                    cap=0 if cmd=='limit'else stream43.MAX
                    stream43.GLOBAL.limit_now=lambda:cap
                    deadline=now()+8
                    while stream43.GLOBAL.limit!=cap:
                        if now()>deadline:raise RuntimeError('Admission refresh stalled')
                        time.sleep(.05)
                    result=True
                elif cmd=='revoke':
                    with core.db()as c:c.execute("update beta_accounts set state='Suspended' where id=1")
                    result=True
                elif isinstance(cmd,dict) and 'read' in cmd:
                    values=[]
                    for i in cmd['read']:
                        st=now()
                        d,_=req('/api/matches',dict(action='matchCentre',fixture=GAME,page=1,filter='Live'),'crease_local='+sessions[i])
                        assert ('review'in d['major']['detail'])==((i+1)%4!=3)
                        values.append(now()-st)
                    result=values
                elif cmd=='login':
                    st=now()
                    _,sid=req('/api/beta',dict(op='login',email='test4@example.invalid',password=f.pwd))
                    elapsed=now()-st
                    assert sid
                    st=now()
                    d,_=req('/api/matches',dict(action='matchCentre',fixture=GAME,page=1,filter='Live'),sid)
                    result=dict(login=round(elapsed*1000,1),detail=round((now()-st)*1000,1))
                    assert 'review'in d['major']['detail']
                    req('/api',dict(op='logout'),sid)
                else:raise ValueError()
                emit(result)
        finally:
            # No logging of raw provider payloads.
            hub=stream43.GLOBAL
            asyncio.run_coroutine_threadsafe(hub.close(),hub.timer.get_loop()).result(timeout=8)
            service.task_dispatcher.shutdown();service.close()
def quant(xs):
    ys=sorted(xs)
    return {str(k):round(ys[math.ceil(k/100*len(ys))-1]*1000,2)if ys else None for k in (50,95,99)}
def command(cmd):
    proc.stdin.write(json.dumps(cmd)+'\n');proc.stdin.flush()
    r=proc.stdout.readline()
    if not r:raise RuntimeError('Server ended, consult isolated log')
    return json.loads(r)
class Client:
    __slots__=('i','key','reader','writer')
    def __init__(self,i,key):self.i=i;self.key=key;self.reader=self.writer=None
    async def read(self):
        while True:
            line=await self.reader.readuntil(b'\n\n')
            if line.startswith(b':'):continue
            assert line.startswith(b'data: ') and b'"batting":'in line and b'"bowling":'in line and b'"score":'in line
            grant=self.i%4!=3
            if b'"eligible":false' in line and b'"review":'not in line:
                # Intermediate held scores are never counted as a delivered forecast.
                continue
            if (b'"review":'in line)!=grant or (b'"unlocked":true'in line)!=grant or b'"proof":'in line:raise PermissionError(('Projection mismatch',self.i,grant,json.loads(line[6:])['detail'].get('access'),json.loads(line[6:])['detail'].get('reason'),b'"review":'in line))
            if self.i<5:
                frame=json.loads(line[6:]);detail=frame['detail']
                assert detail['id']==GAME
                if grant:assert detail['review']['rows']['ball']and not detail['review']['replay']
            return now(),len(line)
    async def start(self):
        st=now()
        self.reader,self.writer=await asyncio.open_connection('127.0.0.1',18766,limit=262144)
        self.writer.write((f'GET /api/stream/{GAME} HTTP/1.1\r\nHost: 127.0.0.1:18766\r\nOrigin: {server.gateway.origin}\r\nAccept: text/event-stream\r\nCookie: crease_local={self.key}\r\n\r\n').encode())
        hd=await self.reader.readuntil(b'\r\n\r\n')
        if not hd.startswith(b'HTTP/1.1 200'):raise RuntimeError('Refused')
        end,n=await self.read()
        return end-st,n
    def close(self):
        if self.writer:self.writer.close()
def save():
    p=base/(label+'.json')
    tmp=p.with_suffix('.tmp')
    tmp.write_text(json.dumps(result,indent=2),encoding='utf8');os.replace(tmp,p)
async def timed(coro):
    return await asyncio.wait_for(coro,12)
async def load():
    clients=[]
    for target in levels:
        rounds,period=(60,30) if target==500 and not trial else (3,4)
        begin=now();opens=[];errors=collections.Counter();mbytes=0
        orig=command('status')
        for start in range(len(clients),target,100):
            batch=[Client(i+1,keys[i])for i in range(start,min(start+100,target))]
            calls=await asyncio.gather(*(timed(x.start())for x in batch),return_exceptions=True)
            for usr,v in zip(batch,calls):
                if isinstance(v,Exception):
                    if isinstance(v,(AssertionError,PermissionError)):raise v
                    errors[type(v).__name__]+=1;usr.close()
                else:
                    clients.append(usr)
                    opens.append(v[0]);mbytes+=v[1]
            if sum(errors.values())>=max(1,target*.01) or now()-begin>43:break
            if cpu()['rss']>2800:break
        ramp=now()-begin
        st=now();lat=[];issued=[];batches=[];requests=target-len(clients)+len(opens);ok=len(clients)==target
        access=await asyncio.to_thread(command,'login')if ok else {}
        baseline=command('status')
        telemetry=[];reads=[];max_gap=0.;previous=None
        for i in range(rounds if ok else 0):
            at=now()
            if previous is not None:max_gap=max(max_gap,at-previous)
            previous=at
            val=await asyncio.to_thread(command,'step')
            calls=await asyncio.gather(*(timed(x.read())for x in clients),return_exceptions=True)
            durations=[]
            for v in calls:
                if isinstance(v,Exception):
                    if isinstance(v,(AssertionError,PermissionError)):raise v
                    errors[type(v).__name__]+=1
                else:durations.append(v[0]-at);mbytes+=v[1]
            requests+=target
            lat.extend(durations);batches.append(round(now()-at,3))
            sample=command('status')
            telemetry.append([sample['hub']['active'],sample['cpu']['rss'],sample['cpu']['cpu'],sample['hub']['stats'].get('slow',0),len(durations),quant(durations)])
            if errors or sample['cpu']['rss']>2600 or sample['hub']['active']!=target or sample['hub']['stats'].get('errors') or now()-at>10:
                ok=False;break
            if i%5==0:
                print('stage',target,'frames',i+1,'connections',sample['hub']['active'],'rss',sample['cpu']['rss'],'p95',quant(durations)['95'],flush=True)
            # Each active member opens a real match detail during the soak. No idle or expiry exemptions.
            if target==500 and (trial or 10<=i<35):
                first=(i if trial else i-10)*20
                reads.extend(await asyncio.to_thread(command,{'read':list(range(first,first+20))}))
            await asyncio.sleep(max(.1,period-(now()-at)))
        end=command('status')
        elapsed=now()-st
        failure=len(clients)!=target or len(lat)!=target*rounds
        ok=ok and not failure and end['hub']['active']==target and end['calls']-baseline['calls']==rounds and end['issued']-baseline['issued']==rounds and end['live']==0
        v=dict(observations=telemetry,match_reads=len(reads),read_ms=quant(reads),max_gap_s=round(max_gap,3),users=target,connections=len(clients),open_ms=quant(opens),ramp_s=round(ramp,2),sustained_seconds=round(elapsed,2),
            auth_ms=access,update_ms=quant(lat),requests=requests,delivered=len(lat),updates_per_s=round(len(lat)/elapsed,1),
            peak_fanout_per_s=round(target/min(batches),1)if batches else None,bursts_s=batches,
            failure_rate=sum(errors.values())/max(1,requests),errors=dict(errors),received_MB=round(mbytes/1e6,2),
            server_cpu_percent=round(100*(end['cpu']['cpu']-baseline['cpu']['cpu'])/(os.cpu_count()*elapsed),2),
            server=end['cpu'],driver=cpu(),stats=end['hub'],feed_calls=end['calls']-baseline['calls'],forecast_publications=end['issued']-baseline['issued'],
            verified=bool(ok and elapsed>=1800 and target==500 and rounds>=60))
        result['stages'].append(v)
        if v['verified']:result['verified']=target
        save()
        print(target,len(clients),v['verified'],v['update_ms'],v['server_cpu_percent'],end['cpu']['rss'],dict(errors),flush=True)
        if not ok:break
    if clients:
        if clients[0].i==1:
            # The server sends SSE heartbeats every ten seconds. Require EOF, even
            # with a previously queued heartbeat. Any data or truncated event fails.
            if trial:await asyncio.sleep(11)
            result['revocation_heartbeats']=0
            async def closed(reader):
                while True:
                    try:frame=await reader.readuntil(b'\n\n')
                    except asyncio.IncompleteReadError as e:return not e.partial
                    if frame!=b': heartbeat\n\n':
                        result['unexpected_frame']='data' if frame.startswith(b'data:') else 'other'
                        return False
                    result['revocation_heartbeats']+=1
            command('revoke')
            at=now()
            try:result['revocation_closed']=await asyncio.wait_for(closed(clients[0].reader),4)
            except (TimeoutError,ConnectionError):result['revocation_closed']=False
            result['revocation_ms']=round(1000*(now()-at),2)
        for cl in clients:cl.close()
        for _ in range(40):
            if command('status')['hub']['active']==0:break
            await asyncio.sleep(.15)
        result['drained']=command('status')['hub']['active']
        if result['drained']==0:
            # Probe throttling and recovery in this disposable process only.
            probe=Client(2,keys[1])
            command('limit')
            try:
                try:await timed(probe.start());result['refused']=False
                except (RuntimeError,ConnectionError,asyncio.IncompleteReadError):result['refused']=True
            finally:command('recover');probe.close()
            probe=Client(2,keys[1])
            result['recovery_ms']=round(1000*(await timed(probe.start()))[0],2)
            probe.close()
        result['access_recovery']=bool(result.get('revocation_closed') and result.get('refused')
            and result.get('drained')==0 and result.get('recovery_ms') is not None)
        if not result['access_recovery']:result['verified']=0
        save()
if __name__=='__main__':
    if sys.argv[1:] == ['--server']:
        if not sys.stdin or sys.stdin.isatty():raise SystemExit(2)
        child()
    else:
        trial=sys.argv[1:]==['--smoke']
        label='probe43' if trial else 'load43'
        levels=[25,50,100,250,500]
        rounds=3;period=3
        from version44 import VERSION
        label='Members-smoke' if trial else 'Members-soak'
        # Request system availability only for this foreground test. Screen lock and all power settings are untouched.
        awake=ct.windll.kernel32.SetThreadExecutionState
        if not awake(0x80000001):raise OSError('Availability request failed')
        atexit.register(awake,0x80000000)
        result=dict(machine='same-laptop',mode='isolated-local',version=VERSION,cores=os.cpu_count(),sessions=10000,verified=0,stages=[])
        with (base/(label+'server.log')).open('w')as err:
            proc=subprocess.Popen([sys.executable,'-B',__file__,'--server'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                stderr=err,text=True,creationflags=subprocess.CREATE_NO_WINDOW)
            try:
                keys=json.loads(proc.stdout.readline());assert len(set(keys))==10000
                asyncio.run(load())
            finally:
                if proc.poll()is None:
                    try:proc.stdin.write('"stop"\n');proc.stdin.flush()
                    except OSError:pass
                    try:proc.wait(timeout=10)
                    except subprocess.TimeoutExpired:proc.terminate()
