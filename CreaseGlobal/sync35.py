"""Paired machine transport. The shared directory is untrusted, never executable."""
import base64,ctypes as ct,hashlib,hmac,json,os,re,secrets,time,tempfile,zlib
from contextlib import closing
from pathlib import Path
import core,vault,features29 as features

LIMIT=96*1024**2
def check(v,reason='Incompatible or untrusted data'):
    if not v:raise ValueError(reason)
def sha(b):return hashlib.sha256(b).hexdigest()
def enc(obj):return json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def local():
    p=core.DATA/'manager35'
    check(not p.is_symlink() and not p.is_junction())
    p.mkdir(parents=True,exist_ok=True)
    return p
def save(p,b):
    tmp=None
    try:
        relay=re.fullmatch(r'(?:move|ack)38-(?:sm|sr|words|weather|eval)\.cg35|closed\.cg35',p.name)
        opts=dict(prefix='.'+p.name+'.',suffix='.partial54') if relay else {}
        with tempfile.NamedTemporaryFile(dir=p.parent,delete=False,**opts)as f:
            tmp=Path(f.name)
            f.write(b);f.flush();os.fsync(f.fileno())
        os.replace(tmp,p)
        tmp=None
    finally:
        if tmp is not None:tmp.unlink(missing_ok=True)
def cipher(data,key,iv,encrypt):
    # OpenSSL 3 from the bundled Windows runtime. Authenticate ciphertext before CBC decrypt.
    lib=ct.CDLL(str(core.ROOT/'runtime'/'libcrypto-3.dll'))
    ptr=ct.c_void_p
    def fn(name,result,*args):
        f=getattr(lib,'EVP_'+name)
        f.restype=result;f.argtypes=list(args)
        return f
    c=fn('CIPHER_CTX_new',ptr)()
    check(c)
    try:
        algo=fn('aes_256_cbc',ptr)()
        check(algo and fn('CipherInit_ex',ct.c_int,ptr,ptr,ptr,ptr,ptr,ct.c_int)(c,algo,None,key,iv,int(encrypt))==1)
        out=ct.create_string_buffer(len(data)+32);n=ct.c_int();m=ct.c_int()
        check(fn('CipherUpdate',ct.c_int,ptr,ptr,ptr,ptr,ct.c_int)(c,out,ct.byref(n),data,len(data))==1)
        check(fn('CipherFinal_ex',ct.c_int,ptr,ptr,ptr)(c,ct.byref(out,n.value),ct.byref(m))==1)
        return out.raw[:n.value+m.value]
    finally:fn('CIPHER_CTX_free',None,ptr)(c)

def seal(payload,key):
    check(len(payload)<=LIMIT and len(key)==32)
    iv=secrets.token_bytes(16)
    data=b'CG35'+iv+cipher(payload,hmac.digest(key,b'encrypt','sha256'),iv,True)
    return data+hmac.digest(hmac.digest(key,b'authenticate','sha256'),data,'sha256')
def unseal(raw,key):
    check(68<=len(raw)<=LIMIT+68 and raw[:4]==b'CG35' and len(key)==32)
    check(hmac.compare_digest(raw[-32:],hmac.digest(hmac.digest(key,b'authenticate','sha256'),raw[:-32],'sha256')))
    return cipher(raw[20:-32],hmac.digest(key,b'encrypt','sha256'),raw[4:20],False)
def unpack(data):
    z=zlib.decompressobj()
    decoded=z.decompress(data,LIMIT)
    check(z.eof and not z.unused_data)
    return json.loads(decoded)
def configure(folder,role,secret,transfer):
    check(role in ('Laptop','Server') and re.fullmatch('[a-fA-F0-9]{64}',secret))
    key=bytes.fromhex(secret)
    check(len(set(key))>12,'Use the Generate pairing key button')
    path=Path(folder)
    check(path.is_absolute() and path.is_dir() and not path.is_symlink() and not path.is_junction())
    check(core.DATA.resolve() not in [path.resolve(),*path.resolve().parents] and path.resolve() not in core.DATA.resolve().parents)
    flag=core.DATA/'server35.flag'
    check(not flag.is_symlink() and not flag.is_junction() and (not flag.exists() or flag.read_bytes()==b'inference-only'))
    cfg=dict(folder=str(path),role=role,key=key.hex(),transfer=bool(transfer))
    vault.write(local()/'pair.dpapi',enc(cfg).decode())
    if role=='Server':save(flag,b'inference-only')
    elif flag.exists():flag.unlink()
def config():
    p=local()/'pair.dpapi'
    if not p.exists():return {}
    return json.loads(vault.read(p))
def channel(kind):
    return kind in ('closed','research','pinned','memory','roan66','receipt66','disk38-Server','disk38-Laptop','roster53','profiles53','receipt53') or bool(re.fullmatch(r'(?:move|ack)38-(?:sm|sr|weather|words|eval)',kind))
def exchange_path(cfg,kind):
    root=Path(cfg['folder'])
    check(channel(kind) and root.is_absolute() and root.is_dir() and '..' not in root.parts)
    check(not root.is_junction() and not root.is_symlink())
    p=root/(kind+'.cg35')
    check(not p.is_junction() and not p.is_symlink() and
          (not p.exists() or p.is_file() and p.stat().st_nlink==1))
    return p
def authorized_closed(payload,scope,expires):
    import incremental31 as inc
    grant=inc.rights(core.DATA,time.time())
    return bool(grant.get('transfer') and scope==grant['token'] and expires<=grant['end'] and
                all(type(row)==list and len(row)==11 and row[0] in grant['ids'] for row in payload))
def release(kind,payload,cfg,until,scope=None):
    key=bytes.fromhex(cfg['key'])
    check(cfg['transfer'] and channel(kind) and until>time.time())
    if kind=='closed' and payload:check(authorized_closed(payload,scope,until))
    if kind=='memory':check(scope)
    raw=enc(payload)
    check(len(raw)<=LIMIT)
    blob=zlib.compress(raw)
    manifest=dict(kind=kind,protocol=35,features=features.REV,sha=sha(blob),stamp=time.time(),expires=until,
                  app=sha((core.ROOT/'FILES.sha256').read_bytes()))
    if scope:
        check(kind in ('closed','memory','roster53','profiles53','receipt53') and re.fullmatch(r'[a-f0-9]{64}',scope))
        manifest['scope']=scope
    signature=hmac.digest(hmac.digest(key,b'manifest','sha256'),enc(manifest),'sha256')
    save(exchange_path(cfg,kind),seal(enc(manifest)+b'\n'+signature+blob,key))
def _frame(p,kind,cfg):
    key=bytes.fromhex(cfg['key'])
    check(not p.is_junction() and not p.is_symlink() and p.stat().st_size<=LIMIT+68)
    with p.open('rb')as f:data=unseal(f.read(LIMIT+69),key)
    header,body=data.split(b'\n',1)
    check(hmac.compare_digest(body[:32],hmac.digest(hmac.digest(key,b'manifest','sha256'),header,'sha256')))
    m=json.loads(header)
    check(m['kind']==kind and m['protocol']==35 and m['sha']==sha(body[32:]))
    return m,body

def expired_transport(kind,cfg,now):
    # Cleanup must work after a version change. Only accept the original
    # authenticated channel and lease. Never return a payload to a caller.
    p=exchange_path(cfg,kind)
    if not p.exists():return False
    check(kind=='closed' or kind.startswith(('move38-','ack38-')))
    before=p.stat()
    m,body=_frame(p,kind,cfg)
    due=min(m['expires'],m['stamp']+48*3600)
    if kind.startswith('move38-') and due>now and m['expires']>m['stamp']+48*3600:
        # Migrate pre-54 72-hour frames using the earliest enclosed receipt.
        items=unpack(body[32:])['packet']
        due=min(due,min(row[2]['received'] for row in items)+48*3600)
    if now<due:return False
    after=p.stat()
    if (before.st_ino,before.st_mtime_ns)!=(after.st_ino,after.st_mtime_ns):return False
    p.unlink()
    return True

def receive(kind,cfg):
    check(cfg['transfer'] and channel(kind))
    p=exchange_path(cfg,kind)
    if not p.exists():return None
    m,body=_frame(p,kind,cfg)
    check(m['features']==features.REV)
    check(m['app']==sha((core.ROOT/'FILES.sha256').read_bytes()),'Both installations must use identical application manifests')
    check(0<m['stamp']<=time.time()+60 and m['stamp']<m['expires'])
    if kind=='closed' and time.time()>=m['expires']:return None
    check(time.time()<m['expires'])
    payload=unpack(body[32:])
    if kind=='closed' and payload and not authorized_closed(payload,m.get('scope'),m['expires']):return None
    return m,payload

def export_closed(cfg):
    # Source retention and training gates plus separate owner pairing/transfer approval.
    import incremental31 as inc
    now=time.time()
    grant=inc.rights(core.DATA,now)
    records=[]
    until=min(grant.get('end',now+86400),now+86400)
    if grant.get('transfer') and (core.DATA/'research31.db').exists():
        eligible=inc.authorized(inc.buffer(core.DATA,{},grant,now),grant,now)
        with inc.ip.LOCK:seen=inc.ip.BOX['fixtures'].copy()
        for gid,g in eligible.items():
            # The legacy channel must not extend a closed card's transport life.
            if g['changed']+48*3600<=now:continue
            if gid in seen and seen[gid]['changed']!=g['changed']:continue
            until=min(until,g['changed']+48*3600)
            for n,(x,items) in g['rows'].items():
                if not all(a and b for _,a,b,*_ in items):continue
                for j,(_,a,b,bat,y,legal,w,wide,nb) in enumerate(items,1):
                    records.append([gid,x['date'],x['format'],x['gender'],n,j,a,b,y,w,legal])
    release('closed',records,cfg,until,grant.get('token'))
    return len(records)

def validate_models(rows):
    import research34 as r,six29
    check(0<len(rows)<=len(r.GROUPS))
    for group,item in rows.items():
        check(group in r.GROUPS and set(item)=={'ver','blob','summary'})
        raw=base64.b64decode(item['blob'],validate=True)
        check(sha(raw)==item['ver'])
        obj=unpack(raw);s=item['summary'];m=obj['model']
        check(m['group']==s['group']==group and s['version']==item['ver'] and obj['cut']==s['split'][-1])
        check(obj['signature'] and s['trained']==m['total'] and s['test']>0)
        check(len(m['weights'])==6 and abs(sum(m['weights'])-1)<1e-8 and all(0<=w<=1 for w in m['weights']))
        state=features.State(group.split('/')[0],1)
        obs=state.features()
        pred=six29.adjust(six29.raw(m,obs,state,six29.context('','','',1))[0],m['coeff'])
        x=r.inputs(m,obs,state,six29.context('','','',1),[[],[]])
        p=r.predict(x,pred,obj['form'])
        check(len(p)==6 and all(0<v<1 for v in p))
    return rows
def export_models(cfg):
    import research34
    rows={}
    with closing(research34.connect(True))as c:
        for g,v,raw,summary in c.execute('select g,ver,model,summary from selected join results using(g,ver)'):
            s=json.loads(summary)
            rows[g]=dict(ver=v,blob=base64.b64encode(raw).decode(),summary={k:s[k]for k in ('group','version','trained','test','split','metrics')})
    validate_models(rows)
    release('research',rows,cfg,time.time()+86400)
    return len(rows)

def stage(cfg):
    packet=receive('research',cfg)
    if not packet:return 'No model package received'
    m,rows=packet
    validate_models(rows)
    target=local()/'stage.dpapi'
    if target.exists():
        old=json.loads(vault.read(target))
        check(old['manifest']['stamp']<=m['stamp'],'Older package refused')
        if old['manifest']['sha']==m['sha']:return 'Existing staging package unchanged.'
    commit_verified(target,local()/'prior.dpapi',dict(manifest=m,rows=rows))
    return str(len(rows))+' groups verified in shadow staging. No production promotion.'

def commit_verified(target,prior,document):
    """Never acknowledge a model slot before a durable, readable DPAPI round trip."""
    for path in (target,prior):
        check(not path.is_symlink() and not path.is_junction() and
              (not path.exists() or path.is_file() and path.stat().st_nlink==1))
    raw=enc(document)
    protected=vault.transform(raw,True)
    check(hmac.compare_digest(vault.transform(protected,False),raw))
    previous=target.read_bytes() if target.exists() else None
    if previous is not None:
        save(prior,previous)
        check(prior.read_bytes()==previous)
    save(target,protected)
    try:
        check(hmac.compare_digest(vault.transform(target.read_bytes(),False),raw))
    except BaseException:
        if previous is None:target.unlink(missing_ok=True)
        else:save(target,previous)
        raise

def champions():
    import bootstrap
    return {k:h for k,h in bootstrap.manifest(core.ROOT,'FILES.sha256').items() if
            k in ('engine_models.json.gz','formats_models.json.gz','match_models.json.gz','wicket_review.json','pitch_fit.json')
            or re.fullmatch(r'horizon_[A-Za-z]+_(male|female)\.json\.gz',k)}
def deploy(cfg):
    """Repair only an exact pinned champion. Reject all unreviewed digest changes."""
    import gzip,bootstrap,supervisor
    files=champions()
    check('engine_models.json.gz' in files)
    if cfg['role']=='Laptop':
        pkg={}
        for name,h in files.items():
            data=bootstrap.member(core.ROOT,name).read_bytes()
            check(sha(data)==h)
            pkg[name]=base64.b64encode(data).decode()
        release('pinned',pkg,cfg,time.time()+86400)
        return 'Pinned champion sent. Run Deploy on Server to verify.'
    packet=receive('pinned',cfg)
    check(packet,'No matching application package')
    _,pkg=packet
    check(set(files)==set(pkg))
    dirty=[]
    for name,h in files.items():
        data=base64.b64decode(pkg[name],validate=True)
        check(sha(data)==h)
        check(json.loads(gzip.decompress(data) if name.endswith('.gz') else data))
        p=bootstrap.member(core.ROOT,name)
        if not p.is_file() or sha(p.read_bytes())!=h:dirty.append((p,h,data))
    if not dirty:return 'Verified current pinned champion. No qualified replacement.'
    check(len(dirty)==1,'Several files differ. Use full application rollback.')
    p,h,data=dirty[0]
    with supervisor.exclusive(core.ROOT):
        prev=p.read_bytes() if p.exists() else None
        try:
            save(p,data)
            bootstrap.verify_app(core.ROOT)
            check(sha(p.read_bytes())==h)
        except BaseException:
            if prev is not None:save(p,prev)
            elif p.exists() and sha(p.read_bytes())==h:p.unlink()
            raise
    import offsite38
    offsite38.notify('model deployment')
    return 'Pinned model repaired atomically. Run the server health check.'
