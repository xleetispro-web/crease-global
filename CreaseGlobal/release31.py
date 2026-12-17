"""Owner-authorized local code-only updates. No network fetch, uploaded code, SQL or shell input."""
from pathlib import Path
import hashlib,json,os,time,tempfile,sqlite3,shutil,sys,secrets,re,threading,hmac
from contextlib import closing
import bootstrap,vault,crypto40
ROOT=Path(__file__).resolve().parent
SEAL='approval31.dpapi'
SIGNER='release-signer40.dpapi'
LOCK=threading.RLock()
FIELDS=('id','source','previous','version','edits','schema','expires','notes','tables','direction')
BOOT={'bootstrap.py','install.py','supervisor.py','backup.py','vault.py','release31.py','tls_settings.py',
      'restore.py','crypto40.py','releasepack40.py'}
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
def changes(root,stage,old,new,reversing):
    edits=sorted(k for k in old.keys()|new.keys() if new.get(k)!=old.get(k))
    require(edits)
    for k in edits:
        require('/' not in k and k not in BOOT and (Path(k).suffix in ('.py','.js','.css','.html') or k=='release40.json'))
        if k not in new:
            require(reversing)
            continue
        if k not in old:
            require(not os.path.lexists(loc(root,k)) and re.fullmatch('[a-zA-Z][a-zA-Z0-9_-]*[.][a-z0-9]+',k))
        p=loc(stage,k)
        require(p.stat().st_size<=10_000_000 and digest(p)==new[k])
        if k.endswith('.py'):compile(p.read_bytes(),k,'exec')
    return edits
def migration(meta):
    require(type(meta)is dict and set(meta)<=set(('notes','tables')))
    tables=meta.get('tables',{})
    require(type(tables)is dict and len(tables)<=10)
    for name,cols in tables.items():
        require(re.fullmatch('cg_ext_[a-z0-9_]{1,40}',name) and type(cols)is dict and 1<=len(cols)<=32)
        for col,kind in cols.items():
            require(re.fullmatch('v_[a-z0-9_]{1,40}',col) and kind in ('INTEGER','TEXT','REAL','BLOB'))
    return tables
def migrate(root,tables,preview=False):
    # The online channel can only add namespaced side tables. A code rollback leaves their rows intact.
    if not tables:return
    migration(dict(tables=tables))
    path=root/'private'/'crease.db'
    with closing(sqlite3.connect(path.as_uri()+'?mode=rw',uri=True)) as c,c:
        c.execute('pragma trusted_schema=off')
        c.execute('begin immediate')
        for name,cols in tables.items():
            fields=','.join(k+' '+v for k,v in sorted(cols.items()))
            sql='create table '+name+' (id text primary key,'+fields+')'
            existing=c.execute("select sql from sqlite_master where name=?",(name,)).fetchone()
            if existing:require(existing[0].casefold()==sql.casefold())
            else:c.execute(sql)
        require(c.execute('pragma quick_check').fetchone()==('ok',))
        if preview:c.rollback()
def describe(root,expected,source='staging31',reversing=False):
    require(source=='staging31' or re.fullmatch('undo31-[0-9a-f]{32}',source))
    stage=loc(root,source)
    check=current(root)
    old=bootstrap.verify_app(root)
    require(current(stage)==expected and check!=expected)
    new=bootstrap.manifest(stage,'FILES.sha256')
    edits=changes(root,stage,old,new,reversing)
    meta={}
    if not reversing and 'release40.json' in edits:
        data=loc(stage,'release40.json').read_bytes()
        require(len(data)<=65536 and hashlib.sha256(data).hexdigest()==new['release40.json'])
        meta=json.loads(data)
    tables=migration(meta)
    notes=meta.get('notes','Restore previous code. Keep current databases.' if reversing else 'Reviewed local software update.')
    require(type(notes)is str and len(notes)<=2000 and notes.isprintable())
    schema=tablecheck(root)
    migrate(root,tables,True)
    return dict(previous=check,version=expected,edits=edits,schema=schema,source=source,
                notes=notes,tables=tables,direction='Rollback' if reversing else 'Install')
def material(s):
    return b'Crease/reviewed-code/40'+json.dumps({k:s[k]for k in FIELDS},sort_keys=True,separators=(',',':')).encode()
def sign(root,doc):
    # The approval is generated locally against an independently supplied release checksum.
    # The staging folder and web clients can never choose the signing identity.
    p=loc(root,SIGNER)
    if not os.path.lexists(p):
        require(not (root/'release-public40.sha256').exists())
        with p.open('xb') as f:f.write(vault.transform(secrets.token_bytes(32),True))
    require(p.stat().st_nlink==1 and p.stat().st_size<8192)
    pub,sig=crypto40.attest(vault.transform(p.read_bytes(),False),material(doc))
    trust=loc(root,'release-public40.sha256')
    fp=hashlib.sha256(pub).hexdigest()
    if not os.path.lexists(trust):
        with trust.open('x',encoding='ascii')as f:f.write(fp)
    doc=dict(doc,signer=pub.hex(),signature=sig.hex())
    validate(root,doc)
    return doc
def validate(root,s):
    require(all(k in s for k in (*FIELDS,'signer','signature')))
    require(re.fullmatch('[0-9a-f]{32}',s['id']))
    trust=loc(root,'release-public40.sha256')
    pub=bytes.fromhex(s['signer'])
    require(trust.stat().st_nlink==1 and trust.stat().st_size==64 and
        hmac.compare_digest(trust.read_text(encoding='ascii'),hashlib.sha256(pub).hexdigest()))
    crypto40.authenticate(pub,material(s),bytes.fromhex(s['signature']))
def history(s):
    prev=list(s.get('history',[]))
    if s.get('status'):prev.append({k:s.get(k)for k in ('status','version','at','backup')})
    return prev[-20:]
def stage_plan(root,s,expected,source='staging31',reversing=False):
    d=describe(root,expected,source,reversing)
    return sign(root,dict(d,status='Approved',expires=time.time()+86400,at=time.time(),
                          id=secrets.token_hex(16),history=history(s)))
def authorize(root,expected):
    s=state(root)
    require(s.get('status') not in ('Requested','Switching','Verifying'))
    save(root,stage_plan(root,s,expected))
def matches(root,s):
    validate(root,s)
    require(time.time()<s['expires'])
    details=describe(root,s['version'],s['source'],s['direction']=='Rollback')
    require(all(s[k]==v for k,v in details.items()))
def request(root,key):
    with LOCK:
        s=state(root)
        require(type(key)is str and re.fullmatch('[0-9a-f]{32}',key))
        if s.get('status')=='Healthy':
            validate(root,s)
            require(key==s.get('reverse') and s['version']==current(root))
            s=stage_plan(root,s,s['previous'],'undo31-'+s['id'],True)
        else:require(s.get('status')=='Approved' and key==s['id'])
        matches(root,s)
        save(root,dict(s,status='Requested',at=time.time()))
def pending(root):
    try:return state(root).get('status')=='Requested'
    except Exception:return False
def replace(src,dst,sha):
    require(digest(src)==sha)
    raw=src.read_bytes();require(hashlib.sha256(raw).hexdigest()==sha)
    write(dst,raw);require(digest(dst)==sha)
def rollback(root,s):
    validate(root,s)
    old=loc(root,'undo31-'+s['id'])
    require(current(old)==s['previous'])
    prev=bootstrap.manifest(old,'FILES.sha256')
    for k in s['edits']:
        if k in prev:replace(loc(old,k),loc(root,k),prev[k])
        else:
            file=loc(root,k)
            if os.path.lexists(file):
                require(digest(file)==s['additions'][k])
                file.unlink()
    replace(loc(old,'FILES.sha256'),loc(root,'FILES.sha256'),s['previous'])
    bootstrap.verify_app(root)
    save(root,dict(s,status='Rolled back',at=time.time()))
def apply(root):
    import backup
    s=state(root)
    require(s.get('status')=='Requested')
    try:
        matches(root,s)
        path,sha,_=backup.create(root);backup.unpack(root,path,sha)
        old=loc(root,'undo31-'+s['id']);old.mkdir()
        previous=bootstrap.manifest(root,'FILES.sha256')
        for k in s['edits']:
            if k in previous:replace(loc(root,k),loc(old,k),previous[k])
        replace(loc(root,'FILES.sha256'),loc(old,'FILES.sha256'),s['previous'])
        stage=loc(root,s['source'])
        new=bootstrap.manifest(stage,'FILES.sha256')
        require(current(stage)==s['version'])
        s=dict(s,status='Switching',backup=path.name,backup_hash=sha,at=time.time(),
            additions={k:new[k]for k in s['edits']if k not in previous})
        save(root,s)
    except Exception:
        save(root,dict(s,status='Blocked before deployment',at=time.time()))
        return False
    try:
        for k in s['edits']:
            if k in new:
                if k not in previous:require(not os.path.lexists(loc(root,k)))
                replace(loc(stage,k),loc(root,k),new[k])
            else:
                require(s['direction']=='Rollback' and digest(loc(root,k))==previous[k])
                loc(root,k).unlink()
        replace(loc(stage,'FILES.sha256'),loc(root,'FILES.sha256'),s['version'])
        bootstrap.verify_app(root)
        require(tablecheck(root)==s['schema'])
        migrate(root,s['tables'])
        save(root,dict(s,status='Verifying',expected_schema=tablecheck(root),at=time.time()))
        return True
    except Exception:
        rollback(root,s);return False
def confirm(root):
    s=state(root)
    validate(root,s)
    require(s['status']=='Verifying' and current(root)==s['version'] and tablecheck(root)==s['expected_schema'])
    bootstrap.verify_app(root)
    save(root,dict(s,status='Healthy',at=time.time(),reverse=secrets.token_hex(16)))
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
    d.update(installed=d['version'],available=None,notes=s.get('notes'),compatible=False,
             backup=s.get('backup'),history=s.get('history',[]),signature=None)
    if ok and s.get('status') in ('Approved','Healthy'):
        try:
            validate(root,s)
            d['signature']='Ed25519 · local release approval'
            if s['status']=='Approved':
                d['available']=s['version']
                matches(root,s)
                d.update(approval=s['id'],compatible=True)
            elif s.get('reverse') and d['version']==s['version']:
                describe(root,s['previous'],'undo31-'+s['id'],True)
                d.update(rollback=s['reverse'],compatible=True,previous=s['previous'])
        except Exception:d['status']='Review expired or incompatible release'
    return d
if __name__=='__main__':
    require(len(sys.argv)==3 and sys.argv[1]=='approve')
    authorize(ROOT,sys.argv[2])
    print('Reviewed local package queued for owner approval in /admin/updates')
