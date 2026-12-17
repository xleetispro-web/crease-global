"""Windows loopback test. Uses an empty private store and a temporary Waitress endpoint."""
import time,threading,http.client,os,json,tempfile,hashlib,gzip
from pathlib import Path
import concurrent.futures
from unittest.mock import patch
import benchmark,core,server,web_benchmark
from waitress.server import create_server
def run():
    ram,memory=benchmark.win_memory()
    assert not server.gateway.secure
    with tempfile.TemporaryDirectory() as tmp,patch.object(core,'DATA',Path(tmp)):
        core.init()
        key=core.vault.read(core.DATA/'owner.dpapi')
        gateway=create_server(server.app,host='127.0.0.1',port=0,threads=4,max_request_body_size=4096)
        thread=threading.Thread(target=gateway.run,daemon=True)
        thread.start()
        def client():
            return http.client.HTTPConnection('127.0.0.1',int(gateway.effective_port),timeout=30)
        def post(c,auth,q):
            h={'Content-Type':'application/json','Host':server.HOST,'Origin':server.ORIGIN,'Authorization':'Bearer '+auth,'Accept-Encoding':'gzip'}
            start=time.perf_counter()
            c.request('POST','/api',json.dumps(q),h)
            r=c.getresponse();blob=r.read()
            if r.getheader('Content-Encoding')=='gzip':blob=gzip.decompress(blob)
            payload=json.loads(blob)
            assert r.status==200,r.status
            return payload,(time.perf_counter()-start)*1000
        counts=8
        try:
            from contextlib import closing
            with closing(client()) as init:
                tokens=[post(init,key,dict(panel='Forecasts'))[0]['session'] for _ in range(counts)]
            fence=threading.Barrier(counts)
            def load(i):
                sample=[]
                c=client()
                try:
                    fence.wait(10)
                    for j in range(24):
                        writer=i==0 and j%3==0
                        page=['Forecasts','Forecasts','Intelligence','Forecasts','Engines','Sources'][(i+j)%6]
                        q=dict(op='next',panel='Forecasts',pos=74+j//3) if writer else dict(panel=page)
                        f,delay=post(c,tokens[i],q)
                        assert f['forecast']['verified']
                        if writer:assert f['pos']==q['pos']+1
                        sample.append(('write' if writer else 'read',delay))
                    return sample
                finally:c.close()
            with concurrent.futures.ThreadPoolExecutor(max_workers=counts) as pool:
                start=time.perf_counter();cpu=time.process_time()
                done=list(pool.map(load,range(counts)))
                elapsed=time.perf_counter()-start
                report=dict(clients=counts,seconds=elapsed,cpu_seconds=time.process_time()-cpu,bytes=memory())
                for field in ('write','read'):
                    times=[t for batch in done for k,t in batch if k==field]
                    report[field]=dict(n=len(times),**benchmark.profile(times))
                return report
        finally:
            gateway.close();thread.join(3)
if __name__=='__main__':
    doc=web_benchmark.measure()
    doc['loopback']=run()
    doc['disk_bytes']={k:(core.ROOT/k).stat().st_size for k in ['world.db','deliveries.sqlite','formats_replay.sqlite']}
    doc['checksums']={k:hashlib.sha256((core.ROOT/k).read_bytes()).hexdigest() for k in ('app.js','core.py','server.py','style.css','web_benchmark.py','bench_http05.py')}
    (core.ROOT/'web_benchmark05.json').write_text(json.dumps(doc,indent=2),encoding='utf8')
    print(doc['loopback'])
