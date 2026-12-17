"""Offline private snapshot with Windows user-bound encryption and transient access logs excluded."""
from contextlib import closing,contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib, json, os, re, secrets, sqlite3, stat, struct, subprocess, sys, time
import integrity, vault, tls_settings as tls

ROOT=Path(__file__).resolve().parent
MAGIC=b'CreaseGlobal-0.4-DPAPI\x00'
CHUNK=1024*1024
EPHEMERAL={'attempts35','logins40','beta_codes','requests'}

def check(ok,message='Invalid archive or mismatched protection.'):
    if not ok:raise ValueError(message)

def protect(folder):
    exe=Path(os.environ['SystemRoot'])/'System32'/'icacls.exe'
    user=os.environ['USERDOMAIN']+'\\'+os.environ['USERNAME']
    subprocess.run([str(exe),str(folder),'/inheritance:r','/grant:r',user+':(OI)(CI)F'],
                   check=True,stdout=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)

def pins(root):
    return {name:tls.sha(root/name) for name in ('FILES.sha256','DATA.sha256')}

def safe_name(name):
    check(isinstance(name,str) and 0<len(name)<32000 and '\\' not in name)
    for part in name.split('/'):
        check(part not in ('','.','..') and not os.path.isreserved(part)
              and part==part.rstrip(' .') and ':' not in part and '\x00' not in part)
    return name

def inventory(folder):
    result={}
    def visit(parent):
        check(parent.is_dir() and not parent.is_symlink() and not parent.is_junction(),'Invalid data folder.')
        for p in sorted(parent.iterdir()):
            name=safe_name(p.relative_to(folder).as_posix())
            if any(name.casefold()==base+tail for base in ('manager35/relay38.db','audience40.db')
                   for tail in ('','-wal','-shm','-journal')):continue
            check(not p.is_symlink() and not p.is_junction(),'Links are not permitted in a snapshot.')
            meta=p.stat()
            check(not meta.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT,'Unsupported reparse point.')
            if p.is_dir():
                result[name]=None
                visit(p)
            else:
                check(p.is_file() and meta.st_nlink==1,'Unsupported file type or hard link.')
                check(not name.endswith(('-journal','-wal','-shm')),'Stop writers and close database journals first.')
                result[name]=(meta.st_size,meta.st_mtime_ns,meta.st_ino)
    visit(folder)
    return result

def validate(folder):
    head=None
    for name in ('crease.db','library.db','learning28.db','six29.db','players33.db','research34.db','evolution35.db','training35.db','deep36.db','memory37.db','words32.db','observed32.db'):
        path=folder/name
        if name!='crease.db' and not path.exists():continue
        check(path.is_file(),'Missing private database.')
        with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro&immutable=1',uri=True)) as db:
            db.execute('PRAGMA trusted_schema=OFF')
            check(db.execute('PRAGMA integrity_check').fetchone()==('ok',),'Database failed integrity checks.')
            if name=='crease.db':
                check(db.execute('PRAGMA user_version').fetchone()[0]==2,'Database version differs.')
                head=integrity.verify(db)
                owner=vault.read(folder/'owner.dpapi')
                expected=hashlib.sha256(owner.encode()).hexdigest()
                check(db.execute("SELECT token FROM users WHERE role='owner'").fetchall()==[(expected,)],
                      'Owner key does not match this database.')
    return head

def encode(doc):
    return json.dumps(doc,allow_nan=False,separators=(',',':'),sort_keys=True).encode()

class Records:
    def __init__(self,stream,writing):
        self.stream=stream
        self.i=0
        if writing:
            self.id=secrets.token_bytes(16)
            stream.write(MAGIC+self.id)
        else:
            check(stream.read(len(MAGIC))==MAGIC)
            self.id=stream.read(16)
            check(len(self.id)==16)

    def prefix(self):
        self.i+=1
        return MAGIC+self.id+struct.pack('<Q',self.i)

    def write(self,data):
        raw=vault.transform(self.prefix()+data,True)
        check(0<len(raw)<CHUNK*2)
        self.stream.write(struct.pack('<I',len(raw))+raw)

    def read(self):
        n=self.stream.read(4)
        check(len(n)==4)
        length=struct.unpack('<I',n)[0]
        check(0<length<CHUNK*2)
        blob=self.stream.read(length)
        check(len(blob)==length)
        raw=vault.transform(blob,False)
        prefix=self.prefix()
        check(raw.startswith(prefix))
        return raw[len(prefix):]

@contextmanager
def durable(folder,name,meta):
    src=folder/name
    if name=='shield41.db':
        # Local backups only. Never restore a spent desktop code, TOTP seed or recovery kit.
        # A freshly recovered Windows profile must re-enrol its authenticator before public use.
        with TemporaryDirectory(dir=folder.parent,prefix='shield-copy-')as tmp:
            stage=Path(tmp);protect(stage)
            clean=stage/name
            with closing(sqlite3.connect(src.resolve().as_uri()+'?mode=ro',uri=True))as old,closing(sqlite3.connect(clean))as db:
                old.backup(db)
                db.execute('pragma trusted_schema=off')
                db.execute('pragma journal_mode=delete')
                db.execute('pragma secure_delete=on')
                import shield41
                data=shield41.decode(db.execute('select seal from state where id=1').fetchone()[0])
                data.update(mode='windows',recovery=[],last=-1)
                data.pop('seed',None)
                with db:
                    db.execute('delete from windows')
                    shield41.save(db,data)
                    shield41.note(db,'Windows','owner','Recovery copy · enrol a fresh authenticator',1)
                db.execute('vacuum')
                check(db.execute('pragma quick_check').fetchone()==('ok',))
            yield clean,clean.stat().st_size
        return
    if name!='crease.db':
        yield src,meta[0]
        return
    with closing(sqlite3.connect(src.resolve().as_uri()+'?mode=ro&immutable=1',uri=True))as old:
        old.execute('pragma trusted_schema=off')
        tabs={q[0].casefold()for q in old.execute("select name from sqlite_master where type='table'")}&EPHEMERAL
        if not any(old.execute('select 1 from '+t+' limit 1').fetchone()for t in tabs):
            yield src,meta[0]
            return
        with TemporaryDirectory(dir=folder.parent,prefix='durable40-')as tmp:
            stage=Path(tmp);protect(stage)
            clean=stage/'crease.db'
            with closing(sqlite3.connect(clean))as db:
                old.backup(db)
                db.execute('pragma trusted_schema=off')
                db.execute('pragma journal_mode=delete')
                db.execute('pragma secure_delete=on')
                with db:
                    for table in sorted(tabs):db.execute('delete from '+table)
                db.execute('vacuum')
                check(db.execute('pragma quick_check').fetchone()==('ok',))
                check(integrity.verify(old)==integrity.verify(db))
            yield clean,clean.stat().st_size
def create(root=ROOT):
    folder=root/'private'
    check(not (folder/tls.REVIEW).exists(),'Finish the previous recovery review first.')
    entries=inventory(folder)
    head=validate(folder)
    dest=root/'protected-backups'
    dest.mkdir(exist_ok=True)
    check(not dest.is_symlink() and not dest.is_junction(),'Invalid backup directory.')
    output=dest/f'crease-{time.strftime("%Y%m%d-%H%M%S")}-{secrets.token_hex(4)}.cgb'
    stage=output.with_suffix('.partial')
    try:
        with stage.open('xb') as stream:
            records=Records(stream,True)
            records.write(encode(dict(manifests=pins(root),ledger=head,count=len(entries))))
            for name,meta in entries.items():
                if meta is None:
                    records.write(encode(dict(name=name,size=None)))
                    continue
                digest=hashlib.sha256()
                with durable(folder,name,meta)as (source,remaining),source.open('rb') as src:
                    records.write(encode(dict(name=name,size=remaining)))
                    while remaining:
                        block=src.read(min(remaining,CHUNK))
                        check(block,'A file changed while copying.')
                        digest.update(block)
                        remaining-=len(block)
                        records.write(block)
                    check(not src.read(1),'A file grew while copying.')
                records.write(digest.digest())
            records.write(b'COMPLETE')
            stream.flush()
            os.fsync(stream.fileno())
        check(entries==inventory(folder),'Data changed during backup. Stop all writers and retry.')
        digest=tls.sha(stage)
        unpack(root,stage,digest)
        stage.rename(output)
        return output,digest,head
    finally:stage.unlink(missing_ok=True)

def unpack(root,path,pin,destination=None):
    check(re.fullmatch(r'[0-9a-f]{64}',pin),'Enter the complete SHA-256 saved independently at backup time.')
    with path.open('rb') as stream:
        check(secrets.compare_digest(hashlib.file_digest(stream,'sha256').hexdigest(),pin),'Backup SHA-256 mismatch.')
        stream.seek(0)
        r=Records(stream,False)
        header=json.loads(r.read())
        check(header['manifests']==pins(root),'Use the exact same release and data pack as the backup.')
        check(type(header['count']) is int and 0<=header['count']<=path.stat().st_size//4)
        seen=set()
        for _ in range(header['count']):
            item=json.loads(r.read())
            name=safe_name(item['name'])
            check(name.casefold() not in seen)
            seen.add(name.casefold())
            remaining=item['size']
            p=destination/name if destination is not None else None
            if remaining is None:
                if p:p.mkdir()
                continue
            check(type(remaining) is int and remaining>=0)
            digest=hashlib.sha256()
            out=p.open('xb') if p else None
            try:
                while remaining:
                    block=r.read()
                    check(0<len(block)<=min(remaining,CHUNK))
                    remaining-=len(block)
                    if out:out.write(block)
                    digest.update(block)
                check(secrets.compare_digest(digest.digest(),r.read()),'Restored content checksum mismatch.')
            finally:
                if out:out.close()
            if p:check(tls.sha(p)==digest.hexdigest(),'Restored file does not match its digest.')
        check(r.read()==b'COMPLETE' and not stream.read(1))
        return header

def restore(root,path,pin):
    dest=root/'private'
    check(not dest.exists() and not dest.is_symlink() and not dest.is_junction(),
          'Recovery requires a fresh matching application folder without a private directory.')
    with TemporaryDirectory(dir=root,prefix='restore-') as t:
        stage=Path(t)/'private'
        stage.mkdir()
        protect(stage)
        header=unpack(root,path,pin,stage)
        check(validate(stage)==header['ledger'],'Recovered ledger does not match.')
        with (stage/tls.REVIEW).open('x') as notice:notice.write(pin+'\n')
        stage.rename(dest)  # Windows refuses replacement of any existing private directory.
        return header

def review(root):
    data=root/'private'
    flag=data/tls.REVIEW
    check(flag.is_file(),'No pending full recovery.')
    inventory(data)
    head=validate(data)
    print('Recovered ledger',head)
    print('Check against your independent ledger record. Restored users, provider permissions,')
    print('outbox, inbox and scheduled sources may be stale. Review them offline first.')
    if (data/'shield41.db').exists():
        import shield41,core
        check(core.DATA.resolve()==data.resolve(),'Review from the matching installed Windows account.')
        with shield41.store()as (_,d):
            check(d.get('mode')=='totp','Link a new authenticator with Owner security.cmd setup before accepting this recovery.')
    if input('Type REVIEWED to allow startup with these restored settings. ')=='REVIEWED':
        flag.unlink()
        print('Review recorded. No programs or scheduled jobs were started.')

def main(action):
    import bootstrap
    bootstrap.prepare(ROOT)
    tls.free_port(tls.INTERNAL)
    tls.free_port(tls.EXTERNAL)
    if action=='review':
        review(ROOT)
        return
    print('Stop Crease, the logon monitor, Telegram, feed adapters and all writers first.')
    if action=='create':
        if input('Type BACKUP to create a same-account encrypted snapshot. ')!='BACKUP':return
        path,pin,head=create()
        print('Encrypted snapshot',path)
        print('Save these independently before moving the backup.')
        print('SHA-256',pin)
        print('Ledger',head)
    elif action=='restore':
        path=tls.safe_file(input('Full path to the encrypted .cgb file: ').strip().strip('"'),template=False)
        pin=input('Expected SHA-256 retained at backup time: ').strip().lower()
        if input('Type RESTORE NEW to restore into this fresh copy. ')!='RESTORE NEW':return
        result=restore(ROOT,path,pin)
        print('Recovered',result['count'],'entries. Compare the ledger',result['ledger'])
        print('Review settings offline, then run Review restore.cmd.')
    else:raise ValueError('Unknown operation.')

if __name__=='__main__':
    import supervisor
    try:
        with supervisor.exclusive():main(sys.argv[1])
    except Exception as exc:
        print('Snapshot operation stopped.',str(exc) if type(exc) is ValueError else type(exc).__name__)
        raise SystemExit(1)
