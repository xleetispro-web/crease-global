"""Owner-authorized local code-only updates. No network fetch, uploaded code, SQL or shell input."""
from pathlib import Path
import hashlib,json,os,time,tempfile,sqlite3,shutil,sys,secrets
from contextlib import closing
import bootstrap,vault
ROOT=Path(__file__).resolve().parent
SEAL='approval31.dpapi'
def require(x):
    if not x:raise ValueError('Release precondition failed')
def digest(p):
    require(not p.is_symlink() and p.is_file() and p.stat().st_nlink==1)
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def loc(root,name):return bootstrap.member(root,name)
def write(p,content):
    require(not p.is_symlink() and not p.is_junction())
    with tempfile.NamedTemporaryFile(dir=p.parent,delete=False)as tmp:
        tmp.write(content);tmp.flush();os.fsync(tmp.fileno())
    os.replace(tmp.name,p)
def state(root):
    f=loc(root,SEAL)
    if not f.exists():return {}
    require(f.stat().st_nlink==1 and f.stat().st_size<2_000_000)
    msg=json.loads(vault.read(f))
    require(msg['root']==str(root.resolve()))
    return msg
def save(root,obj):
    write(loc(root,SEAL),vault.transform(json.dumps(dict(obj,root=str(root.resolve()))).encode(),True))
def current(root):return digest(loc(root,'FILES.sha256'))
def tablecheck(root):
    p=root/'private'/'crease.db'
    require(p.is_file() and not p.is_symlink() and not p.parent.is_junction() and not p.parent.is_symlink())
    with closing(sqlite3.connect(p.as_uri()+'?mode=ro',uri=True))as db:
        db.execute('begin')
        require(db.execute('pragma quick_check').fetchone()==('ok',))
        require(db.execute("select count(*) from users where role='owner'").fetchone()[0]==1)
        return hashlib.sha256(repr(db.execute('select name,sql from sqlite_master where sql is not null order by name').fetchall()).encode()).hexdigest()
def describe(root,expected):
    stage=loc(root,'staging31')
    check=current(root)
    old=bootstrap.verify_app(root)
    require(current(stage)==expected and check!=expected)
    new=bootstrap.manifest(stage,'FILES.sha256')
    # Keep runtime, boot path and schema immutable on the online update channel.
    require(new.keys()==old.keys())
    edits=[k for k in new if old[k]!=new[k]]
    require(bool(edits))
    for k in edits:
        require('/' not in k and Path(k).suffix in ('.py','.js','.json','.html','.css','.gz') and k not in
          ('bootstrap.py','install.py','supervisor.py','backup.py','vault.py','release31.py','tls_settings.py','restore.py'))
        p=loc(stage,k)
        require(p.stat().st_size<=10_000_000 and digest(p)==new[k])
        if k.endswith('.py'):compile(p.read_bytes(),k,'exec')
    return dict(previous=check,version=expected,edits=edits,schema=tablecheck(root))
def authorize(root,expected):
    require(state(root).get('status') not in ('Requested','Switching','Verifying'))
    d=describe(root,expected)
    save(root,dict(d,status='Approved',expires=time.time()+86400,at=time.time(),id=secrets.token_hex(16)))
def request(root,key):
    s=state(root)
    require(s.get('status')=='Approved' and time.time()<s['expires'] and key==s['id'])
    require(all(s[k]==v for k,v in describe(root,s['version']).items()))
    save(root,dict(s,status='Requested',at=time.time()))
def pending(root):
    try:return state(root).get('status')=='Requested'
    except Exception:return False
def replace(src,dst,sha):
    require(digest(src)==sha)
    raw=src.read_bytes();require(hashlib.sha256(raw).hexdigest()==sha)
    write(dst,raw);require(digest(dst)==sha)
def rollback(root,s):
    old=loc(root,'undo31-'+s['id'])
    require(current(old)==s['previous'])
    prev=bootstrap.manifest(old,'FILES.sha256')
    for k in s['edits']:replace(loc(old,k),loc(root,k),prev[k])
    replace(loc(old,'FILES.sha256'),loc(root,'FILES.sha256'),s['previous'])
    bootstrap.verify_app(root)
    save(root,dict(s,status='Rolled back',at=time.time()))
def apply(root):
    import backup
    s=state(root)
    require(s.get('status')=='Requested')
    try:
        require(time.time()<s['expires'] and all(s[k]==v for k,v in describe(root,s['version']).items()))
        path,sha,_=backup.create(root);backup.unpack(root,path,sha)
        old=loc(root,'undo31-'+s['id']);old.mkdir()
        previous=bootstrap.manifest(root,'FILES.sha256')
        for k in s['edits']:replace(loc(root,k),loc(old,k),previous[k])
        replace(loc(root,'FILES.sha256'),loc(old,'FILES.sha256'),s['previous'])
        s=dict(s,status='Switching',backup=path.name,backup_hash=sha,at=time.time())
        save(root,s)
    except Exception:
        save(root,dict(s,status='Blocked before deployment',at=time.time()))
        return False
    try:
        stage=loc(root,'staging31')
        require(current(stage)==s['version'])
        new=bootstrap.manifest(stage,'FILES.sha256')
        for k in s['edits']:replace(loc(stage,k),loc(root,k),new[k])
        replace(loc(stage,'FILES.sha256'),loc(root,'FILES.sha256'),s['version'])
        bootstrap.verify_app(root)
        require(tablecheck(root)==s['schema'])
        save(root,dict(s,status='Verifying',at=time.time()))
        return True
    except Exception:
        rollback(root,s);return False
def confirm(root):
    s=state(root)
    require(s['status']=='Verifying' and current(root)==s['version'] and tablecheck(root)==s['schema'])
    bootstrap.verify_app(root)
    save(root,dict(s,status='Healthy',at=time.time()))
def recover(root):
    s=state(root)
    if s.get('status') in ('Switching','Verifying'):rollback(root,s)
def report(root):
    s=state(root)
    try:
        bootstrap.verify_app(root);ok=True
    except Exception:ok=False
    d=dict(status=s.get('status','No approved release'),version=current(root),ok=ok,
        schema=tablecheck(root)[:14],at=s.get('at'),changes=len(s.get('edits',[])),
        candidate=s.get('version'),expires=s.get('expires'),free=shutil.disk_usage(root).free//1048576)
    if ok and s.get('status')=='Approved' and time.time()<s['expires']:d['approval']=s['id']
    return d
if __name__=='__main__':
    require(len(sys.argv)==3 and sys.argv[1]=='approve')
    authorize(ROOT,sys.argv[2])
    print('Reviewed local package queued for owner approval in /admin/updates')
