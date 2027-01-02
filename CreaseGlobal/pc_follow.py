"""Paired PC release coordination. Exchange carries counters only. Never execute content from it."""
import base64,io,json,os,re,shutil,subprocess,sys,time,zipfile
from pathlib import Path
import bootstrap,core,crypto40,github44 as gh,release31 as rel,releasepack40 as pack,sync35 as wire,vault
from release31 import require
FILES=('model_archive.py','laptop_cycle.py','relay_learning.py','licensed_window.py','check_relay.py','check_laptop.py',
       'Connector.ps1','Enable-Laptop.ps1','network_watch47.py','Enable-WorkerWatch47.ps1','WORKERS47.md','PC-Workers47.proof.json')
STATE=('No update requested','Waiting for signed files','Backup or install held','Restart checks passed','Worker busy','Already current')
ASSET='CreaseGlobal-PC.json'
def catch_up(cfg,result,limit_seconds=240):
    """Drain authorized full tickets without opening provider connections or fitting on the VPS."""
    import relay38,auto37
    if cfg.get('role')!='Laptop' or not cfg.get('transfer') or result.get('roanuz')!='Checked':return 0
    end=time.monotonic()+limit_seconds
    done=set()
    while time.monotonic()<end and not auto37.disabled():
        receipt=wire.receive('receipt66',cfg)
        if not receipt or receipt[1].get('rows')!=512:return len(done)
        last=receipt[1]['ticket']
        deadline=min(end,time.monotonic()+40)
        while time.monotonic()<deadline:
            packet=wire.receive('roan66',cfg)
            if packet and packet[1].get('ticket')!=last:break
            time.sleep(3)
        else:break
        ticket=packet[1].get('ticket')
        if not ticket or ticket in done or wire.config()!=cfg or auto37.disabled():break
        if relay38.tick().get('roanuz')!='Checked':break
        received=wire.receive('receipt66',cfg)
        if not received or received[1].get('ticket')!=ticket:break
        done.add(ticket)
    return len(done)
def pref():return wire.local()/'follow.dpapi'
def opt(cfg):
    return cfg.get('role')=='Server' and cfg.get('transfer') and pref().is_file() and vault.read(pref())==wire.sha(bytes.fromhex(cfg['key']))
def enable(value):
    cfg=wire.config()
    require(type(value)==bool and cfg.get('role')=='Server' and cfg.get('transfer') and (core.DATA/'server35.flag').is_file())
    rel.write(pref(),vault.transform((wire.sha(bytes.fromhex(cfg['key'])) if value else 'off').encode(),True))
def stamp(cfg):
    major,minor=map(int,gh.VERSION.split('.'))
    d=dict(pcMajor=major,pcMinor=minor)
    if cfg['role']=='Server':
        if opt(cfg) and rel.state(core.ROOT).get('status')=='Healthy':d['pcFollow']=1
    else:
        state=read_state()
        if state:d.update(pcState=state['code'],pcTime=state['at'])
    return d
def peer(cfg):
    require(cfg.get('role') in ('Laptop','Server') and cfg['transfer'])
    kind='disk38-'+('Laptop' if cfg['role']=='Server' else 'Server')
    p=wire.exchange_path(cfg,kind)
    require(68<=p.stat().st_size<=8192)
    # Authenticated metadata only. All normal packets still require identical app pins.
    m,data=wire._frame(p,kind,cfg)
    now=time.time()
    require(0<m['stamp']<=now+60 and now<m['expires'] and re.fullmatch('[0-9a-f]{64}',m['app']))
    import zlib
    z=zlib.decompressobj()
    raw=z.decompress(data[32:],16384)
    require(z.eof and not z.unused_data)
    fields=json.loads(raw)
    require(type(fields)==dict and all(type(v)==int and 0<=v<2**121 for v in fields.values()))
    return m,fields
def delivery(c,now):
    # Provider receipts have their own retention window. Never treat generic
    # connector counters as an acknowledgement of these rows.
    import roanuz66 as rz
    if not c.execute("select 1 from sqlite_master where type='table' and name='cg_ext_roanuz66'").fetchone():return {}
    row=c.execute("select v_count,v_at from cg_ext_roanuz66 where id='count:acked'").fetchone()
    count=c.execute("select count(*) from cg_ext_roanuz66 where id glob 'batch:*' and v_end>?",(now,)).fetchone()[0]
    expiry=c.execute("select v_end from cg_ext_roanuz66 where id='receipt'").fetchone()
    report=rz.get(c,'receipt',{}) if expiry and expiry[0]>now else {}
    if not row and not count and not report:return {}
    return dict(accepted=row[0] if row else 0,at=row[1] if row else 0,pending=count,
        eligible=report.get('eligible'),state=report.get('training'),why=report.get('reason'))
def report():
    cfg=wire.config()
    out=dict(enabled=bool(opt(cfg)),server=gh.VERSION,status='No verified contact. Check direct transport and clocks.')
    try:
        m,d=peer(cfg)
        out.update(at=m['stamp'],status='Offline. Last signed contact is stale.')
        if time.time()-m['stamp']>1800:return out
        if 'pcMajor' in d and 'pcMinor' in d:out['laptop']=str(d['pcMajor'])+'.'+str(d['pcMinor'])
        same=m['app']==rel.current(core.ROOT)
        out['status']='Matching signed version' if same else 'Different build. Waiting for the paired update.'
        if 'pcState' in d and d['pcState']<len(STATE):
            out.update(last=STATE[d['pcState']],lastAt=d.get('pcTime'))
    except (OSError,ValueError,KeyError,TypeError):pass
    return out
def state_path():return wire.local()/'pc-status.json'
def read_state():
    try:return json.loads(state_path().read_bytes())
    except (OSError,ValueError):return {}
def state(code,target):
    rel.write(state_path(),wire.enc(dict(at=int(time.time()),code=code,target=target)))
def requested(m,d,now):
    if d.get('pcFollow')!=1 or not now-900<m['stamp']<=now+60 or now>=m['expires']:return
    require(all(type(d[k])==int and 0<=d[k]<=99999 for k in ('pcMajor','pcMinor')))
    version=d['pcMajor'],d['pcMinor']
    if version<=tuple(map(int,gh.VERSION.split('.'))):return
    return 'v%d.%d'%version
def material(data):return b'Crease/paired-companion/1\0'+wire.enc(data)
def validate_assets(data,archive,tag,target,root):
    hdr=json.loads(data)
    body=hdr['metadata']
    pub=bytes.fromhex(hdr['publisher'])
    require(wire.sha(pub)==gh.PIN)
    crypto40.authenticate(pub,material(body),bytes.fromhex(hdr['signature']))
    require(body['base']==rel.current(root) and body['target']==target and body['version']==tag and
            body['archive']==wire.sha(archive) and set(body['files'])==set(hdr['data'])==set(FILES))
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        require(z.getinfo(pack.PROOF).file_size<4096)
        proof=z.read(pack.PROOF); p=json.loads(proof)
    require(p['key']==hdr['publisher'] and (p['tree'],p['base'],p['target'])==(body['tree'],body['base'],target))
    crypto40.authenticate(pub,pack.proof(p['tree'],p['base'],target),bytes.fromhex(p['sig']))
    blobs={}
    for name in FILES:
        blob=base64.b64decode(hdr['data'][name],validate=True)
        require(wire.sha(blob)==body['files'][name])
        if name.endswith('.py'):compile(blob,name,'exec')
        blobs[name]=blob
    info=json.loads(blobs['PC-Workers47.proof.json'])
    control=info['details']
    require(control['target']==target and control['tree']==body['tree'] and control['version']==tag[1:])
    crypto40.authenticate(pub,('Crease/PC-Workers/'+tag[1:]+'\0').encode()+wire.enc(control),bytes.fromhex(info['signature']))
    require(set(control['files'])=={'network_watch47.py','Enable-WorkerWatch47.ps1','WORKERS47.md'})
    require(all(wire.sha(blobs[k])==v for k,v in control['files'].items()))
    require(target.encode() in blobs['model_archive.py'] and target.encode() in blobs['Enable-Laptop.ps1'])
    blobs['public-release-proof.json']=proof
    return blobs
def fetch(tag,target):
    release=json.loads(gh.fetch('','/releases/tags/'+tag,2000000))
    require(release['tag_name']==tag and not release['draft'] and not release['prerelease'])
    def get(name,limit):
        a,=[a for a in release['assets'] if a['name']==name]
        require(type(a['id'])==int and a['id']>0 and 0<a['size']<=limit)
        raw=gh.fetch('','/releases/assets/'+str(a['id']),a['size'],True)
        require(len(raw)==a['size'] and 'sha256:'+wire.sha(raw)==a['digest'])
        return raw
    archive=get(gh.ASSET,68000000)
    return archive,validate_assets(get(ASSET,4000000),archive,tag,target,core.ROOT)
def install(ops,tag,target,archive,blobs):
    import manager35
    root=core.ROOT
    require(root.name=='Training' and ops==root.parent/'Operations' and not ops.is_junction() and not ops.is_symlink())
    require(not manager35.status()['active'] and shutil.disk_usage(root).free>8*1024**3)
    require(rel.state(root)['status'] in ('Healthy','Rolled back','Blocked before deployment'))
    original=rel.current(root)
    folder=root.parent/'Operations history'
    folder.mkdir(exist_ok=True)
    require(not folder.is_junction() and not folder.is_symlink())
    old=folder/('paired-'+str(time.time_ns()))
    old.mkdir()
    def history():
        paths=[core.DATA/k for k in ('owner.dpapi','manager35/pair.dpapi','manager35/auto','six29.db','memory37.db')]
        paths+=[root/k for k in ('world.db','deliveries.sqlite','formats_replay.sqlite','pitch-profiles.sqlite')]
        return {p.name:rel.digest(p) for p in paths if p.is_file()}
    with manager35.guard(wait_seconds=3):
        baseline=history()
        require({'pair.dpapi','memory37.db','six29.db','world.db','deliveries.sqlite','formats_replay.sqlite','pitch-profiles.sqlite'}<=baseline.keys())
        for name in blobs:
            p=rel.loc(ops,name)
            require(p.is_file() and p.stat().st_nlink==1)
            shutil.copyfile(p,old/name)
            require(rel.digest(p)==rel.digest(old/name))
        require(gh.stage(root,archive,tag)==target)
        report=rel.report(root)
        require(report['compatible'])
        rel.request(root,report['approval'])
    require(not manager35.status()['active'])
    rel.validate(root,rel.state(root))
    require(rel.apply(root))
    try:
        require(rel.current(root)==target and baseline==history())
        for k,raw in blobs.items():
            rel.write(ops/k,raw)
            require(rel.digest(ops/k)==wire.sha(raw))
        subprocess.run([sys.executable,'-B','-c',"""import github44,bootstrap,runtime47,core,sys
github44.verify_startup()
runtime47.verify()
bootstrap.verify_app()
sys.path.insert(0,str(core.ROOT.parent/'Operations'))
import model_archive,relay_learning,licensed_window,release31,sync35
release31.require(model_archive.PIN==release31.current(core.ROOT) and sync35.config()['role']=='Laptop')
"""],cwd=root,check=True,timeout=120)
        rel.confirm(root)
    except Exception:
        if rel.state(root)['status']=='Verifying':rel.recover(root)
        if rel.current(root)==original:
            for k in blobs:rel.write(ops/k,(old/k).read_bytes())
        raise
def follow(ops):
    # Missing transport or unreadable metadata must not stop ordinary offline training.
    try:return _follow(ops)
    except (OSError,ValueError,KeyError,TypeError):return False
def _follow(ops):
    import auto37
    if os.getenv('CREASE_OFFLINE')=='1' or (core.DATA/'server35.flag').exists() or auto37.disabled():return False
    cfg=wire.config()
    if cfg.get('role')!='Laptop' or not cfg.get('transfer'):return False
    try:
        m,d=peer(cfg)
        tag=requested(m,d,time.time())
        if not tag:return False
    except (KeyError,ValueError,TypeError,OSError):return False
    target=m['app']
    last=read_state()
    if last.get('target')==target and time.time()-last['at']<3600:return False
    code=1
    try:
        bootstrap.verify_app(core.ROOT)
        archive,blobs=fetch(tag,target)
        # Cancel if the owner turned it off or the signed heartbeat expired during fetch.
        m,d=peer(wire.config())
        require(requested(m,d,time.time())==tag and m['app']==target)
        code=2
        install(ops,tag,target,archive,blobs)
        state(3,target)
        return True
    except Exception:
        try:state(code,target)
        except (OSError,ValueError):pass
        return code==2
