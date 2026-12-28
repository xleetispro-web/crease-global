"""Opt-in off-site recovery via an owner-authorized synchronized Windows directory.
A generation is independent. Every daily manifest references all its objects directly.
Only encrypted objects and anonymous IDs leave private storage. Never mirror deletes.
"""
import hashlib,hmac,io,json,msvcrt,os,re,secrets,shutil,sqlite3,stat,sys,tempfile,time,zlib
from pathlib import Path
from contextlib import closing,contextmanager
import backup,bootstrap,core,integrity,sync35,vault
from backup import check,safe_name

ROOT=core.ROOT
MB=1024**2
DAY=86400
CONFIG='offsite38.dpapi'
STATUS='offsite38-status.dpapi'
LOCK='.offsite38.lock'
DUE='offsite40.due'
# Never export the rolling relay, temporary grants, recaptured restricted feeds or caches.
DURABLE={'meta42.db','crease.db','library.db','cycle31.db','provider-quota.db','learning28.db','six29.db',
 'players33.db','research34.db','evolution35.db','training35.db','deep36.db','memory37.db',
 'words32.db','observed32.db','manager35/experiments.db'}
APPEND_ONLY_CACHE=frozenset({'live_receipts','live_issues','sm_shadow','sm_publication',
 'nw_extract','nw_decisions','news','news_research','ground_observations'})
CACHE={'major_fixtures','major_leagues','major_results','major_pages','major_poll','major_recovery',
 'major_backfill','major_watch','major_queue','major_windows','major_audit','sm_cursor','sm_highwater',
 'gemini_pending22','ground_refresh','pitch_scan','situation_log','situation_issue',
 'beta_codes'} | backup.EPHEMERAL | APPEND_ONLY_CACHE
def path_ok(p,folder=False):
    meta=p.lstat()
    check(not meta.st_file_attributes&stat.FILE_ATTRIBUTE_REPARSE_POINT)
    check(p.is_dir() if folder else (p.is_file() and meta.st_nlink==1))
    return p
def outside(p):
    check(p.is_absolute() and re.match(r'^[A-Za-z]:[\\/]',str(p)) and '..' not in p.parts)
    for q in [*reversed(p.parents),p]:
        path_ok(q,True)
        check(not (q/'.git').exists() and not q.name.casefold()=='.git')
    for here in (ROOT,core.DATA):
        check(not p.resolve().is_relative_to(here.resolve()) and not here.resolve().is_relative_to(p.resolve()))
    return p
def read(p,limit=MB):
    check(path_ok(p).stat().st_size<=limit)
    with p.open('rb')as f:value=f.read(limit+1)
    check(len(value)<=limit)
    return value
def save(name,obj):
    sync35.save(core.DATA/name,vault.transform(backup.encode(obj),True))
def config(name=CONFIG):
    p=core.DATA/name
    return json.loads(vault.transform(read(p),False)) if os.path.lexists(p) else {}
@contextmanager
def lock():
    p=core.DATA/LOCK
    if os.path.lexists(p):path_ok(p)
    with p.open('a+b')as f:
        f.seek(0)
        msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        try:yield
        finally:f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
def derive(phrase,salt):
    check(len(salt)==32)
    return hashlib.scrypt(phrase.encode(),salt=salt,n=2**16,r=8,p=1,maxmem=128*MB,dklen=32)
def configure(location,phrase,approved):
    check(approved is True and len(phrase)>=24 and len(set(phrase))>=10)
    with lock():
        place=outside(Path(location))
        check(not any(place.iterdir()),'Use a dedicated empty synchronized folder.')
        salt=secrets.token_bytes(32)
        key=derive(phrase,salt)
        with (place/'cg38.id').open('xb')as f:
            f.write(salt+sync35.seal(b'cg38-backup-v1',key))
        save(STATUS,{})
        save(CONFIG,dict(root=str(place),key=key.hex(),salt=salt.hex(),enabled=True,approved=time.time()))
def verify_root(place,key,salt=None):
    marker=read(outside(place)/'cg38.id',256)
    if salt is not None:check(hmac.compare_digest(marker[:32],bytes.fromhex(salt)))
    check(sync35.unseal(marker[32:],key)==b'cg38-backup-v1')
def generation_key(key,name):
    check(re.fullmatch('week-[0-9a-f]{32}',name))
    return hmac.digest(key,b'CG38/generation/'+name.encode(),'sha256')
def object_path(folder,key,digest):
    check(re.fullmatch('[0-9a-f]{64}',digest))
    return folder/(hmac.digest(key,b'CG38/object/'+bytes.fromhex(digest),'sha256').hex()+'.enc')
def publish(path,data):
    check(not os.path.lexists(path))
    temp=None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent,delete=False,suffix='.tmp')as f:
            temp=Path(f.name)
            f.write(data);f.flush();os.fsync(f.fileno())
        # Non-overwriting on Windows. Only final authenticated manifests are visible to recovery.
        temp.rename(path)
        temp=None
    finally:
        if temp is not None:temp.unlink(missing_ok=True)
def tree(folder):
    for f in sorted(path_ok(folder,True).iterdir()):
        if f.name.endswith(('-journal','-wal','-shm','.tmp','.new','.lock')):continue
        if f.is_dir():yield from tree(f)
        else:yield path_ok(f)
def compact_pins():
    # These optional, immutable profiles are provisioned after installation.
    # Accept only the exact assets pinned in the signed player reader.
    import player54
    return {'open54.sqlite':player54.PIN,'context54.json.gz':player54.EXTRA_PIN,
            'style54.json':player54.STYLE_PIN}

def compact_ok(path,digest):
    check(not any(os.path.lexists(str(path)+s) for s in ('-wal','-shm','-journal')))
    check(backup.tls.sha(path_ok(path))==digest)

def files():
    check(not (core.DATA/backup.tls.REVIEW).exists())
    path_ok(core.DATA,True)
    assets=bootstrap.manifest(ROOT,'FILES.sha256')
    for name,digest in sorted(assets.items()):
        if (name.lower().endswith(('.gz','.json','.sql','.csv','.sqlite','.sha256')) or
            re.fullmatch(r'(?!test_)[a-z][a-z0-9_]*(?:39|40)\.py',name) or name in (
          'features29.py','memory37.py','learn37.py','history36.py','evolution35.py','train29.py',
          'timeline38.py','adjust38.py','horizon38.py','cycle38.py','auto37.py','govern37.py',
          'relay38.py','sync35.py','offsite38.py','streams37.py','diagnose37.py')):
            yield 'assets/'+name,path_ok(bootstrap.member(ROOT,name)),digest
    yield 'assets/FILES.sha256',path_ok(ROOT/'FILES.sha256'),None
    for name,digest in bootstrap.data_manifest(ROOT).items():
        p=bootstrap.member(ROOT,name)
        if p.exists():yield 'assets/'+name,path_ok(p),digest
    for name,digest in compact_pins().items():
        p=ROOT/name
        if os.path.lexists(p):
            compact_ok(p,digest)
            yield 'assets/'+name,p,digest
    for p in sorted(core.DATA.iterdir()):
        if p.name.casefold() in (CONFIG,STATUS,LOCK,DUE,'firebase40.dpapi','firebase40-status.dpapi',
                 'release-signer40.dpapi','backups','inbox','imports','pending-bbl-29','sources','bulletins'):continue
        if p.is_dir():
            if p.name not in ('providers','models','manager35'):continue
            for f in tree(p):
                name=f.relative_to(core.DATA).as_posix()
                if p.name=='manager35' and name not in ('manager35/experiments.db','manager35/auto','manager35/pause','manager35/pair.dpapi'):continue
                if p.name=='providers' and f.suffix!='.dpapi':continue
                yield 'private/'+safe_name(name),f,None
        elif p.name in DURABLE or (p.suffix in ('.flag','.json','.dpapi') and not p.name.startswith(
           ('before','reader-cache','monitor','news-weather.before','trial-cache'))) or p.name=='provider-policy29':
            yield 'private/'+safe_name(p.name),path_ok(p),None
@contextmanager
def snapshot(p,scratch):
    """One consistent SQLite database at a time, with an explicit capture clock."""
    if p.suffix!='.db' or p.name in bootstrap.DATABASES:
        yield p
        return
    tmp=scratch/'copy.db'
    check(shutil.disk_usage(scratch).free>p.stat().st_size*2+512*MB)
    deadline=time.monotonic()+600
    def monitor(code,left,total):
        if time.monotonic()>deadline:raise TimeoutError()
    with closing(sqlite3.connect(p.as_uri()+'?mode=ro',uri=True))as old,closing(sqlite3.connect(tmp))as new:
        old.execute('pragma trusted_schema=off')
        old.backup(new,pages=256,progress=monitor,sleep=.1)
        new.execute('pragma trusted_schema=off')
        new.execute('pragma journal_mode=delete')
        if p.name=='crease.db':
            new.execute('pragma secure_delete=on')
            tables={q[0].lower() for q in new.execute("select name from sqlite_master where type='table'")} & CACHE
            with new:
                for tab in sorted(tables):
                    if tab not in APPEND_ONLY_CACHE:
                        new.execute('delete from '+tab)
                        continue
                    if not new.execute('select 1 from '+tab+' limit 1').fetchone():continue
                    # Only the scratch connection and this one cache DELETE.
                    # Trigger definitions stay intact in the recovered database.
                    option=sqlite3.SQLITE_DBCONFIG_ENABLE_TRIGGER
                    check(new.getconfig(option))
                    new.setconfig(option,False)
                    try:new.execute('delete from '+tab)
                    finally:new.setconfig(option,True)
                    check(new.getconfig(option))
                for tab in tables:check(not new.execute('select 1 from '+tab+' limit 1').fetchone())
            # Repack only the copy to drop old pages and restricted data.
            new.execute('vacuum')
            integrity.verify(new)
            check(new.execute('pragma user_version').fetchone()[0]==2)
            expected=sync35.sha(vault.transform(read(core.DATA/'owner.dpapi'),False))
            check(new.execute("select token from users where role='owner'").fetchall()==[(expected,)])
        elif p.name=='observed32.db':
            new.execute('pragma secure_delete=on')
            with new:
                new.execute("delete from observations where expires is not null or feed is not 'Wikinews'")
            new.execute('vacuum')
        check(new.execute('pragma quick_check').fetchone()==('ok',))
    yield tmp
    tmp.unlink()
def object_data(folder,key,digest):
    p=object_path(folder,key,digest)
    encrypted=read(p,MB+4096)
    payload=sync35.unseal(encrypted,key)
    if payload[:1]==b'z':
        z=zlib.decompressobj()
        data=z.decompress(payload[1:],MB+1)
        check(z.eof and not z.unused_data)
    else:
        check(payload[:1]==b'r')
        data=payload[1:]
    check(0<len(data)<=MB and sync35.sha(data)==digest)
    return data,len(encrypted)
def put(folder,key,source):
    n=added=0;ids=[];sha=hashlib.sha256()
    while data:=source.read(MB):
        sha.update(data);n+=len(data)
        digest=sync35.sha(data)
        ids.append(digest)
        p=object_path(folder,key,digest)
        if not os.path.lexists(p):
            packed=zlib.compress(data,1)
            value=sync35.seal(b'z'+packed if len(packed)<len(data) else b'r'+data,key)
            publish(p,value);added+=len(value)
    return dict(objects=ids,size=n,sha=sha.hexdigest()),added
def blocks(folder,key,record,write):
    h=hashlib.sha256();length=total=0
    for digest in record['objects']:
        block,count=object_data(folder,key,digest)
        total+=count
        if write:write(block)
        h.update(block);length+=len(block)
    check(length==record['size'] and h.hexdigest()==record['sha'])
    return total
def inspect(folder,key,blob,name,dest=None):
    manifest=json.loads(sync35.unseal(blob,key))
    check(manifest['version']==1 and manifest['name']==name and manifest['generation']==folder.name)
    names=set();size=len(blob)
    for entry in manifest['entries']:
        k=safe_name(entry['path'])
        check(k.startswith(('private/','assets/')) and k.casefold() not in names)
        names.add(k.casefold())
        rec=entry['raw']
        size+=blocks(folder,key,rec,None)
        if 'portable'in entry:
            check(k.endswith('.dpapi') and entry['portable']['size']<=sync35.LIMIT)
            size+=blocks(folder,key,entry['portable'],None)
        if dest:
            target=dest/k
            target.parent.mkdir(parents=True,exist_ok=True)
            with target.open('xb')as f:
                blocks(folder,key,rec,f.write)
                f.flush();os.fsync(f.fileno())
            check(backup.tls.sha(target)==rec['sha'])
            if 'portable'in entry:
                # Preserve original machine pins where possible. Re-protect only on account migration.
                fallback=io.BytesIO()
                blocks(folder,key,entry['portable'],fallback.write)
                try:value=vault.transform(target.read_bytes(),False)
                except OSError:
                    sync35.save(target,vault.transform(fallback.getvalue(),True))
                    value=vault.transform(target.read_bytes(),False)
                check(hmac.compare_digest(value,fallback.getvalue()))
    check({'private/crease.db','private/owner.dpapi','assets/files.sha256','assets/data.sha256'}<=names)
    return manifest,size
def capture(cfg,now,state):
    place=Path(cfg['root']);k=bytes.fromhex(cfg['key'])
    verify_root(place,k,cfg['salt'])
    full=not state.get('full') or now-state['full']>=7*DAY or state.get('restart_full')
    gen='week-'+secrets.token_hex(16) if full else state['generation']
    key=generation_key(k,gen);folder=place/gen
    if full:folder.mkdir()
    path_ok(folder,True)
    name=str(int(now))+'-'+secrets.token_hex(8)+'.cg38'
    path=folder/name
    kind='Full' if full else 'Incremental'
    doc=dict(version=1,name=name,generation=gen,kind=kind,start=now,entries=[],pins=backup.pins(ROOT))
    owner=sync35.sha(read(core.DATA/'owner.dpapi'))
    added=0
    with tempfile.TemporaryDirectory(dir=ROOT,prefix='snapshot38-')as t:
        scratch=Path(t);backup.protect(scratch)
        for title,p,digest in files():
            with snapshot(p,scratch)as src:
                captured=time.time();meta=src.stat()
                with src.open('rb')as f:rec,extra=put(folder,key,f)
                added+=extra
                if digest:check(digest==rec['sha'])
                item=dict(path=title,raw=rec,captured=captured)
                if p.suffix=='.dpapi':
                    raw=read(p,sync35.LIMIT)
                    check(rec['sha']==sync35.sha(raw))
                    item['portable'],extra=put(folder,key,io.BytesIO(vault.transform(raw,False)))
                    added+=extra
                check(meta.st_size==rec['size'] and meta.st_mtime_ns==src.stat().st_mtime_ns)
                doc['entries'].append(item)
    check(backup.pins(ROOT)==doc['pins'] and owner==sync35.sha(read(core.DATA/'owner.dpapi')))
    blob=sync35.seal(backup.encode(doc),key)
    # Verify complete reachability and authentication before publishing the manifest.
    inspect(folder,key,blob,name)
    unique={digest for item in doc['entries']for variant in ('raw','portable')
            for digest in item.get(variant,{}).get('objects',[])}
    stored=sum(object_path(folder,key,x).stat().st_size for x in unique)
    publish(path,blob)
    check(read(path,sync35.LIMIT+68)==blob)
    stamp=time.time()
    return dict(state='Verified in synchronized folder',at=stamp,verified=stamp,kind=kind,
        full=now if full else state['full'],generation=gen,location=str(path),sha=sync35.sha(blob),
        files=len(doc['entries']),bytes=added+len(blob),manifest_bytes=len(blob),stored_bytes=stored+len(blob),
        logical_bytes=sum(q['raw']['size']for q in doc['entries']),next=now+DAY,recovery=state.get('recovery'))
def recover(path,phrase,pin,activate=False):
    """Independent verification or restore into a fresh copy of the same release only."""
    path=Path(path)
    check(re.fullmatch(r'[0-9]{10}-[0-9a-f]{16}\.cg38',path.name))
    folder=outside(path.parent);place=outside(folder.parent)
    key=derive(phrase,read(place/'cg38.id',256)[:32])
    verify_root(place,key)
    blob=read(path,sync35.LIMIT+68)
    check(hmac.compare_digest(sync35.sha(blob),pin.lower()))
    target=ROOT/'private'
    check(not activate or (core.DATA==target and not os.path.lexists(target)))
    with tempfile.TemporaryDirectory(dir=ROOT,prefix='recover38-')as d:
        temp=Path(d);backup.protect(temp)
        doc,_=inspect(folder,generation_key(key,folder.name),blob,path.name,temp)
        check(doc['pins']==backup.pins(ROOT))
        restored=temp/'private'
        ledger=backup.validate(restored)
        for p in restored.rglob('*.db'):
            with closing(sqlite3.connect(p.as_uri()+'?mode=ro&immutable=1',uri=True))as db:
                db.execute('pragma trusted_schema=off')
                check(db.execute('pragma quick_check').fetchone()==('ok',))
        assets=temp/'assets'
        check(backup.pins(assets)==doc['pins'])
        missing=[]
        pins={**bootstrap.data_manifest(ROOT),**compact_pins()}
        for p in assets.rglob('*'):
            if not p.is_file():continue
            name=p.relative_to(assets).as_posix()
            appfile=bootstrap.member(ROOT,name)
            if name in pins:
                compact_ok(p,pins[name])
                if os.path.lexists(appfile):compact_ok(appfile,pins[name])
                else:check(not any(os.path.lexists(str(appfile)+s) for s in ('-wal','-shm','-journal')))
            if name in pins and not os.path.lexists(appfile):
                missing.append((p,appfile))
            else:check(backup.tls.sha(p)==backup.tls.sha(appfile))
        if activate:
            backup.protect(restored)
            (restored/backup.tls.REVIEW).write_text(pin+'\n')
            published=[]
            try:
                for p,appfile in missing:
                    p.rename(appfile)
                    published.append((p,appfile))
                restored.rename(target)
            except BaseException:
                # Return only files this operation supplied. Never move an
                # unrelated replacement into the temporary recovery directory.
                for p,appfile in reversed(published):
                    if not os.path.lexists(p) and backup.tls.sha(path_ok(appfile))==pins[appfile.name]:
                        appfile.rename(p)
                raise
        result=dict(at=time.time(),sha=sync35.sha(blob),files=len(doc['entries']),ledger=ledger['n'],activated=activate)
        if core.DATA.is_dir():
            with lock():
                state=config(STATUS)
                state.update(recovery=result)
                save(STATUS,state)
        return result
def report():
    try:
        import firebase40
        cfg=config()
        state=config(STATUS)
        cloud=firebase40.report(cfg,state)
        return dict(state,configured=bool(cfg),enabled=bool(cfg.get('enabled')),folder=cfg.get('root'),
                    state=state.get('state','Awaiting first backup' if cfg else 'Needs authorized off-site folder'),
                    remote_confirmed=cloud.get('remote_confirmed',False),firebase=cloud)
    except Exception:return dict(state='Backup settings unavailable',enabled=False)
def notify(reason='model deployment'):
    """A missed worker interval or restart cannot consume an unprocessed request."""
    sync35.save(core.DATA/DUE,secrets.token_bytes(32))
def revision():
    # Detect successful file replacements on either the training laptop or production host.
    paths=[ROOT/'FILES.sha256',core.DATA/DUE,*ROOT.glob('*model*.gz')]
    folder=core.DATA/'models'
    if folder.exists():paths.extend(tree(folder))
    stamp=hashlib.sha256()
    for p in sorted(paths):
        if p.is_file():
            s=path_ok(p).stat()
            stamp.update(backup.encode([p.name,s.st_mtime_ns,s.st_size,s.st_ino]))
    return stamp.hexdigest()
def tick():
    import worker,firebase40
    if worker.offline():return dict(state='Offline')
    try:
        cfg=config()
        if not cfg.get('enabled'):return dict(state='No scheduled destination')
        with lock():
            cfg=config();state=config(STATUS);now=time.time()
            if not cfg.get('enabled'):return dict(state='Waiting')
            current=revision()
            if now<state.get('next',0) and (current==state.get('revision')or state.get('state','').startswith('Retry')):
                firebase40.tick(cfg,state)
                return dict(state='Waiting')
            try:
                save(STATUS,dict(state,state='Checking backup'))
                state=dict(capture(cfg,now,state),revision=current)
            except Exception as exc:
                state=dict(state,state='Retry · '+type(exc).__name__,next=now+3600,restart_full=isinstance(exc,ValueError))
            save(STATUS,state)
            firebase40.tick(cfg,state)
            return dict(state=state['state'])
    except Exception:return dict(state='Busy or unavailable')
def main():
    from getpass import getpass
    check(sys.stdin.isatty() and sys.stdout.isatty())
    bootstrap.verify_app(ROOT)
    print('Independent backup for one device per authorized synchronized folder.')
    print('1  Configure    2  Verify recovery    3  Restore to fresh installation    4  Pause    5  Status    6  Resume')
    print('7  Firebase setup    8  Download and verify from Firebase    9  Pause Firebase')
    choice=input('Select a number > ').strip()
    if choice=='1':
        check(core.DATA.is_dir())
        print('Choose an EMPTY, local, always-available synchronized folder outside the installation and source repository.')
        print('Confirm permission to back up all durable data and recover credentials under a separate passphrase.')
        print('Keep that passphrase and the displayed manifest checksum independently. The owner must manage retention.')
        print('For Firebase use a dedicated private local folder and then choose 7. Third-party sync must be verified independently.')
        loc=input('Absolute local folder > ').strip().strip('"')
        check(input('Type AUTHORIZED to confirm storage, retention and recovery rights > ')=='AUTHORIZED')
        phrase=getpass('Unique recovery phrase of 24+ characters > ')
        check(phrase==getpass('Repeat recovery phrase > '))
        configure(loc,phrase,True)
        print('Enabled. The running service checks the schedule automatically.')
    elif choice in ('2','3'):
        path=input('Full local path of the .cg38 manifest > ').strip().strip('"')
        pin=input('Independently saved SHA-256 > ').strip()
        if choice=='3':
            check(input('Type RESTORE NEW to restore into an uninitialized matching app copy > ')=='RESTORE NEW')
        result=recover(path,getpass('Recovery phrase > '),pin,choice=='3')
        print('Validated',result['files'],'files.')
        if choice=='3':print('Review provider settings, account permissions, machine-specific pins and logins offline before Review restore.cmd.')
    elif choice=='4':
        with lock():
            cfg=config();check(cfg);cfg['enabled']=False;save(CONFIG,cfg)
        print('Automatic backup paused.')
    elif choice=='5':
        state=report()
        if state.get('at'):state['last_success_local']=time.strftime('%Y-%m-%d %H:%M:%S %z',time.localtime(state['at']))
        print(json.dumps(state,indent=2))
    elif choice=='6':
        with lock():
            cfg=config();check(cfg)
            verify_root(Path(cfg['root']),bytes.fromhex(cfg['key']),cfg['salt'])
            cfg['enabled']=True;save(CONFIG,cfg)
        print('Scheduled backups enabled again.')
    elif choice in ('7','8','9'):
        import firebase40
        firebase40.cli(choice)
    else:raise ValueError()
if __name__=='__main__':
    try:main()
    except Exception as err:
        print('Operation stopped.',type(err).__name__,'Check authorization, the selected folder, release and recovery details.')
        raise SystemExit(1)
