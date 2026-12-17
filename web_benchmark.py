"""Offline, serial WSGI measurements with a disposable local owner and database."""
import json,io,os,time,gzip,tempfile,hashlib,subprocess,sys
from pathlib import Path
from unittest.mock import patch
import core,server,benchmark,world
def measure():
    ram,memory=benchmark.win_memory()
    with tempfile.TemporaryDirectory() as d,patch.object(core,'DATA',Path(d)):
        core.init()
        token=core.vault.read(core.DATA/'owner.dpapi')
        def post(x):
            env=dict(PATH_INFO='/api',HTTP_HOST=server.HOST,HTTP_ORIGIN=server.ORIGIN,REQUEST_METHOD='POST',
                HTTP_AUTHORIZATION='Bearer '+token,HTTP_ACCEPT_ENCODING='gzip')
            env['wsgi.input']=io.BytesIO(json.dumps(x).encode())
            def start(status,headers):
                assert status=='200 OK',status
                env.update(headers)
            start_ns=time.perf_counter_ns()
            data=server.app(env,start)[0]
            elapsed=(time.perf_counter_ns()-start_ns)/1e6
            body=gzip.decompress(data) if env.get('Content-Encoding')=='gzip' else data
            return elapsed,len(data),len(body),json.loads(body)
        cold=post(dict(panel='Forecasts'))
        token=cold[3]['session']
        assert cold[3]['score']['runs']==107
        records={}
        for label,q,n in [('Forecasts',dict(panel='Forecasts'),60),('Intel',dict(panel='Intelligence'),25),
                        ('Conditions',dict(panel='Conditions'),15),('News',dict(panel='Sources'),25),('Full compatibility',{},25),('Directory',dict(op='directory',directory='Players',term='Kohli'),12),
                        ('Coverage',dict(op='coverage',page=0),15),('Archive',dict(op='search',page=1),15),
                        ('Engines',dict(panel='Engines'),20)]:
            warm=post(q)
            cpu=time.process_time()
            vals=[post(q)[0] for _ in range(n)]
            records[label]=dict(n=n,cpu_ms=round((time.process_time()-cpu)*1000,3),wall_ms=benchmark.profile(vals),
                  gzip_bytes=warm[1],json_bytes=warm[2],first_ms=round(warm[0],3))
        before=(core.DATA/'crease.db').stat().st_size
        start=time.perf_counter()
        for i in range(74,86):
            r=post(dict(panel='Forecasts',op='next',pos=i))
            assert r[3]['pos']==i+1
        disk=(core.DATA/'crease.db').stat().st_size
        perf=dict(cold_ms=round(cold[0],3),panels=records,advance_seconds=round(time.perf_counter()-start,3),advance_count=12,
              ledger_initial_bytes=before,ledger_bytes=disk,memory_bytes=memory(),ram_bytes=ram,cpus=os.cpu_count(),
              front_bytes={k:(core.ROOT/k).stat().st_size for k in ('index.html','style.css','app.js','Inter.ttf','stadium.jpg')})
        env=dict(os.environ,CREASE_DATA=d,CREASE_OFFLINE='1')
        start=time.perf_counter()
        result=json.loads(subprocess.check_output([sys.executable,'-B','maintenance.py','--due'],cwd=core.ROOT,env=env))
        perf.update(separate_training_seconds=round(time.perf_counter()-start,3),training=result['training'])
        assert result['training']['status']=='OK' and 'archive' not in result
        return perf
if __name__=='__main__':
    print(json.dumps(measure(),indent=2))