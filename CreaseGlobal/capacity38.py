"""Opt-in synthetic public guest capacity exercise. Loopback, isolated keys, no external traffic."""
import sys,os,time,threading,asyncio,statistics,json,ctypes,collections
from unittest.mock import patch
from contextlib import ExitStack
from pathlib import Path
def measure():
    class Mem(ctypes.Structure):
        _fields_=[('cb',ctypes.c_uint32),('faults',ctypes.c_uint32)]+[(k,ctypes.c_size_t)for k in ('peak','rss','a','b','c','d','e','f','private')]
    x=Mem();x.cb=ctypes.sizeof(x)
    assert ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(-1),ctypes.byref(x),x.cb)
    return round(x.peak/1048576,2)
def run(total,cycles,period=5):
    if os.environ.get('CREASE_OFFLINE')!='1':raise ValueError('Isolated staging only')
    import server,socket
    resolve=socket.getaddrinfo
    from waitress import create_server
    import core,test_view34 as cases,test_viewer_edge34 as edge,guest44,hosting44 as h,launch43
    if (core.DATA/'server35.flag').exists():raise ValueError('Laptop only')
    def audit(event,args):
        if event=='socket.connect' and args[1][0]!='127.0.0.1':raise PermissionError()
    sys.addaudithook(audit)
    with ExitStack() as stack:
        game=cases.Guest();stack.callback(game.doCleanups);game.setUp();fixtureRoot=core.DATA
        owner=edge.Viewer();stack.callback(owner.doCleanups);owner.setUp()
        # Reuse the temp match store. Keep both the web policy and trial identity synthetic.
        import shutil
        temp=core.DATA
        for f in fixtureRoot.glob('crease.db*'):shutil.copy2(f,temp/f.name)
        game.store()
        import audience40
        with core.db() as c:
            audience40.init(c)
            c.execute('update major_ctl set next_live=?',(time.time()+period,))
        owner.g.port=9443
        stack.enter_context(patch.object(server,'gateway',owner.g))
        p=h.manage(owner.g,dict(owner.q,fixtures=True,scores=True,forecasts=True,history=True,rights=True,reference='isolated load test'))['policy']
        h.attach(owner.g,p);stack.enter_context(patch.object(h,'RUNNING',h.key(p)))
        assert guest44.read(dict(p,sources34=['sportmonks']),'111','',time.time())['match']['forecast']
        # A unique viewer label simulates the anonymized trusted proxy address. Only on loopback.
        # Fixed simulated event clock with no accumulating mock-call history.
        at=time.time();stack.enter_context(patch('time.time',lambda:at))
        import logging
        logging.getLogger('waitress.queue').setLevel(logging.ERROR)
        def local(env,start):
            n=int(env['HTTP_X_TEST_VIEWER'])
            env.update(HTTP_HOST=owner.g.beta_host,HTTP_X_CREASE_PEER='10.0.'+str(n//250)+'.'+str(1+n%250))
            return launch43.run(owner.g,env,start,server.serve_request)
        with patch.object(socket,'getaddrinfo',resolve):
            service=create_server(local,host='127.0.0.1',port=0,threads=6)
        t=threading.Thread(target=service.run,daemon=True);t.start()
        port=int(service.effective_port)
        try:
            from concurrent.futures import ProcessPoolExecutor
            cpu=time.process_time()
            with ProcessPoolExecutor(1) as pool:
                result=pool.submit(_driver,port,total,cycles,period).result(timeout=240)
            return dict(result,serverPeakMiB=measure(),serverCpuSec=round(time.process_time()-cpu,2),httpAdmission=p['capacity'])
        finally:
            service.close();t.join(3)
def _driver(port,total,cycles,period):
    async def session():
        start=time.perf_counter();cpu=time.process_time();rows=[];states=collections.Counter();size=0;bad=0
        async def reader(index):
            nonlocal size,bad
            r,w=await asyncio.open_connection('127.0.0.1',port)
            try:
                for j in range(index,total*cycles,48):
                    due=start+j*period/total
                    await asyncio.sleep(max(0,due-time.perf_counter()))
                    before=time.perf_counter();n=j%total;path='/guest/feed/111' if n%5 else '/guest/feed'
                    w.write(('GET '+path+' HTTP/1.1\r\nHost: 127.0.0.1\r\nX-Test-Viewer: '+str(n)+'\r\n\r\n').encode())
                    await w.drain()
                    header=await r.readuntil(b'\r\n\r\n');status=int(header.split()[1])
                    length=int(header.lower().split(b'content-length: ')[1].split(b'\r')[0])
                    body=await r.readexactly(length);size+=length;states[status]+=1
                    if status!=200 or (n%5 and b'"forecast":' not in body) or b'confidential' in body:bad+=1
                    rows.append(((time.perf_counter()-before)*1000,(time.perf_counter()-due)*1000))
            finally:w.close()
        await asyncio.gather(*(reader(i) for i in range(48)))
        elapsed=time.perf_counter()-start
        def metrics(v):
            v.sort();return [round(v[int((len(v)-1)*x)],1) for x in (.5,.95,.99,1.)]
        return dict(viewers=total,cycles=cycles,period=period,requests=len(rows),status=dict(states),invalid=bad,bodyBytes=size,
            actualRps=round(len(rows)/elapsed,1),seconds=round(elapsed,2),latency=metrics([v[0] for v in rows]),
            scheduledLag=metrics([v[1] for v in rows]),clientPeakMiB=measure(),clientCpuSec=round(time.process_time()-cpu,2),
            upstream=0,profile='synthetic 80% detail 20% list; 48 pooled connections, one issued score, fixed match clock; no TLS, internet, SSE or real clients')
    return asyncio.run(session())
if __name__=='__main__':
    print(json.dumps(run(5000,3,15) if sys.argv[1:]==['--stage-5000'] else run(200,1)))
