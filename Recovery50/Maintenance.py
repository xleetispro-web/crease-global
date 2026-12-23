"""Supervised, offline recovery of a previously requested, signed 20.30 to 20.31 update."""
import os,sys,hashlib,json,time,subprocess,traceback,sqlite3
from pathlib import Path
from contextlib import closing
import service43,bootstrap,instance49,release31 as rel,releasepack40 as pack,crypto40
from release31 import require
BASE='a085660e02b7dc4dc6629d740ce5b1f84e23ae911fa6b3d4b4f5a1445c503de9'
NEXT='ad95db4dd85c36ebd8c5c8dab3ec1e2f9116f71eb4c4ddcca002839b18c72752'
TREE='e64f72827ded11f18afca0814efe1202095769e8'
PIN='accac75eae436d08fa2fbb16f8e9fa29a06588966b2203895b799ae0f682d80a'
step='environment'
def authorize(root,proof):
    global step
    step='publisher'
    pub=bytes.fromhex(proof['key'])
    require(hashlib.sha256(pub).hexdigest()==PIN)
    require((proof['base'],proof['target'],proof['tree'])==(BASE,NEXT,TREE))
    crypto40.authenticate(pub,pack.proof(TREE,BASE,NEXT),bytes.fromhex(proof['sig']))
    step='installed files'
    require(rel.current(root)==BASE and rel.current(root/'staging31')==NEXT)
    bootstrap.verify_app(root)
    step='previous owner approval'
    data=rel.state(root)
    require(data['status']=='Blocked before deployment' and data['version']==NEXT and data['previous']==BASE)
    require(data['source']=='staging31' and data['direction']=='Install')
    rel.matches(root,data)
    require(not (root/('undo31-'+data['id'])).exists())
    # Open only fixed application databases for normal SQLite crash recovery.
    # Never unlink sidecars or accept a dirty inventory.
    step='SQLite recovery'
    for name in ('crease.db','shield41.db','library.db','learning28.db','six29.db','players33.db','research34.db','evolution35.db','training35.db','deep36.db','memory37.db','words32.db','observed32.db'):
        f=rel.loc(root/'private',name)
        if not f.is_file():continue
        require(f.stat().st_nlink==1)
        for suffix in ('-journal','-shm','-wal'):
            side=rel.loc(root/'private',name+suffix)
            if side.exists():require(side.is_file() and side.stat().st_nlink==1)
        with closing(sqlite3.connect(f.as_uri()+'?mode=rw',uri=True,timeout=3)) as db:
            db.execute('pragma trusted_schema=off')
            db.execute('select count(*) from sqlite_master').fetchone()
    step='private inventory'
    import backup
    backup.inventory(root/'private')
    step='private database integrity'
    backup.validate(root/'private')
    step='offline backup'
    path,digest,_=backup.create(root)
    step='backup verification'
    backup.unpack(root,path,digest)
    step='approval recheck'
    rel.matches(root,data)
    require(rel.state(root)==data)
    # The earlier approval remains mandatory. Use the standard local signing,
    # request and migration path, including its own final private backup.
    rel.authorize(root,NEXT)
    rel.request(root,rel.report(root)['approval'])
    step='transaction'
    require(rel.apply(root))
    require(rel.current(root)==NEXT and rel.state(root)['status']=='Verifying')
def health(root,gateway):
    global step
    import tls_settings as tls
    step='signed startup'
    bootstrap.verify_app(root)
    require(gateway.secure and tls.EXTERNAL==9443)
    tls.free_port(tls.INTERNAL);tls.free_port(tls.EXTERNAL)
    gateway.validate()
    child=subprocess.Popen([str(root/'runtime/python.exe'),'-B','server.py','--silent'],cwd=root,
                      creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        with tls.job(child):
            # Match the supervisor's three successful probes, separated by ten seconds.
            step='private HTTPS health'
            good=0
            for _ in range(12):
                time.sleep(10)
                require(child.poll() is None)
                good=good+1 if gateway.ready(timeout=4) else 0
                if good==3:
                    require(child.poll() is None)
                    step='confirm'
                    rel.confirm(root)
                    return
            raise TimeoutError()
    finally:
        if child.poll() is None:child.terminate()
        child.wait(timeout=12)
def main():
    global step
    root=service43.ROOT
    require(root==Path.cwd() and instance49.separate() and (root/'private/server35.flag').read_bytes()==b'inference-only')
    require(Path(__file__).resolve().parent==instance49.CONTROL)
    require(__debug__ and sys.flags.isolated and not os.environ.get('CREASE_DATA'))
    step='service identity and HTTPS'
    instance49.service_identity(service43.NAME)
    supervisor,gateway=service43.prepare()
    with supervisor.exclusive():
        try:
            authorize(root,json.loads((instance49.CONTROL/'transition51.json').read_bytes()))
            health(root,gateway)
        except Exception:
            rel.recover(root)
            raise
if __name__=='__main__':
    try:
        main()
        print('Confirmed 20.31, encrypted backup and three HTTPS health probes.',flush=True)
    except Exception as exc:
        frames=traceback.extract_tb(exc.__traceback__)
        line=next((f for f in reversed(frames) if Path(f.filename).name in ('backup.py','instance49.py','release31.py','service43.py','integrity.py') and f.name not in ('check','require')),frames[-1])
        # Never include secrets, exception arguments, private filenames or database rows.
        print('Stopped at',step,type(exc).__name__,Path(line.filename).name,line.lineno,
              getattr(exc,'winerror',None) or getattr(exc,'sqlite_errorcode',None) or getattr(exc,'returncode',None) or '-',flush=True)
        raise SystemExit(1)
