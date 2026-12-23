"""Side-by-side deployment only. The installer provisions an empty, ACL-protected root."""
from pathlib import Path
import hashlib, hmac, json, os, secrets, sqlite3, time
from contextlib import closing
ROOT=Path(__file__).resolve().parent
CONTROL=ROOT.parent/'Owner'
NAME='CreasePrivate30'
PIN='2622e239c79df700b0eb92cbd950d1edee365e155a7859f358f0e55f002df591'

def separate():
    return ROOT.name==NAME and ROOT.parent.name=='CreaseGlobal30' and (CONTROL/'instance.v1').is_file()

def ports():
    if not separate():return
    import tls_settings as t,stream43
    os.environ['SSL_CERT_FILE']=str(CONTROL/'server.pem')
    t.INTERNAL,t.EXTERNAL,stream43.PORT=9765,9443,9766
    t.CADDYFILE=t.CADDYFILE.replace('https://:8443','https://:9443').replace('127.0.0.1:8765','127.0.0.1:9765')

def service_identity(name):
    # The backup utility grants access to the current process account by its SAM name.
    import ctypes
    api=ctypes.windll.advapi32
    token=ctypes.c_void_p()
    check(api.OpenProcessToken(ctypes.c_void_p(-1),8,ctypes.byref(token)))
    try:
        user=ctypes.create_string_buffer(1024)
        need=ctypes.c_ulong()
        check(api.GetTokenInformation(token,1,user,len(user),ctypes.byref(need)))
        sid=ctypes.create_string_buffer(128)
        n=ctypes.c_ulong(len(sid))
        domain=ctypes.create_unicode_buffer(512)
        length=ctypes.c_ulong(len(domain))
        kind=ctypes.c_ulong()
        check(api.LookupAccountNameW(None,'NT SERVICE\\'+name,sid,ctypes.byref(n),domain,
                                     ctypes.byref(length),ctypes.byref(kind)))
        check(api.EqualSid(ctypes.c_void_p.from_buffer(user),sid))
    finally:ctypes.windll.kernel32.CloseHandle(token)
    os.environ.update(USERDOMAIN='NT SERVICE',USERNAME=name)

def check(value):
    if not value:raise ValueError('Private installation check failed')

def initialize():
    import core, bootstrap, vault, owner_password as pw, tls_settings as t
    ports()
    base=core.DATA
    check(separate() and base==ROOT/'private')
    if (base/'owner.dpapi').exists():
        check((base/'instance49.dpapi').is_file())
        return
    check((CONTROL/'provision').is_file() and not (base/pw.FILE).exists())
    # Never bootstrap against an existing profile. A failed bootstrap needs a reviewed fresh root.
    check(not base.exists())
    import releasepack40 as pack, crypto40, release31 as rel
    proof=json.loads((CONTROL/'proof.json').read_bytes())
    pub=bytes.fromhex(proof['key'])
    check(hashlib.sha256(pub).hexdigest()=='accac75eae436d08fa2fbb16f8e9fa29a06588966b2203895b799ae0f682d80a')
    check(proof['target']==rel.current(ROOT))
    crypto40.authenticate(pub,pack.proof(proof['tree'],proof['base'],proof['target']),bytes.fromhex(proof['sig']))
    bootstrap.prepare()
    files={name:CONTROL/item for name,item in [('proxy','caddy.exe'),('cert','server.pem'),('key','server.key')]}
    check(t.sha(files['proxy'])==PIN)
    profile=dict(files={n:[str(f),t.sha(f)] for n,f in files.items()},leaf=t.memory_handshake(files['cert'],files['key']))
    t.Gateway(profile).validate()
    check(vault.transform(vault.transform(b'profile-check',True),False)==b'profile-check')
    # A source profile is never imported as an authentication database.
    core.init()
    (base/'server35.flag').write_bytes(b'inference-only')
    with core.db() as db:
        owner=pw.owner(db,base)
        check(db.execute('pragma integrity_check').fetchone()[0]=='ok')
        check(tuple(db.execute('select cap,alert from live_controls').fetchone())==(9000,80))
        import live_costs
        check(live_costs.limits(db)==(9000,500))
        sample=core.prediction(db,'ipl24')
        check(bool(sample))
    report=dict(manifest=proof['target'],replay='ipl24',fields=sorted(sample),tables={},models={})
    for filename in ['world.db','deliveries.sqlite','formats_replay.sqlite','pitch-profiles.sqlite']:
        p=ROOT/filename
        check(p.is_file())
        with closing(sqlite3.connect(p.as_uri()+'?mode=ro&immutable=1',uri=True))as db:
            db.execute('pragma trusted_schema=off')
            check(db.execute('pragma integrity_check').fetchone()==('ok',))
            names=[v[0] for v in db.execute("select name from sqlite_master where type='table' and name not like 'sqlite_%'")]
            report['tables'][filename]={n:db.execute('select count(*) from "'+n.replace('"','""')+'"').fetchone()[0] for n in names}
    report['models']={k:v for k,v in bootstrap.manifest(ROOT,'FILES.sha256').items() if k.endswith(('.gz','fit.json'))}
    rel.write(base/'verified49.json',json.dumps(report).encode())
    vault.write(base/t.CONFIG,json.dumps(profile))
    vault.write(base/'instance49.dpapi',json.dumps(dict(owner=owner,fresh=True)))

def initial():
    import core,vault,owner_password as pw
    if not separate() or (core.DATA/pw.FILE).exists() or core.DATA!=ROOT/'private':return False
    path=core.DATA/'instance49.dpapi'
    if not path.exists():return False
    with core.db() as db:
        return json.loads(vault.read(path))==dict(owner=pw.owner(db,core.DATA),fresh=True)

def windows_code(c,d,code,*,unlink=False):
    # An elevated setup operator can issue Windows factors for this new service only.
    # The one-use mark lives in the protected shield, never in a web response.
    import shield41 as g
    if not separate() or d['mode']!=('totp' if unlink else 'windows'):return False
    path=CONTROL/'factor.sha256'
    if not path.is_file() or path.is_symlink() or path.stat().st_size>160:return False
    raw=path.read_text('ascii').strip().split('|')
    if len(raw)!=3 or not 0<=time.time()-int(raw[0])<180 or d.get('factor49')==raw[1]:return False
    if unlink and int(raw[0])<=d.get('enrolled50',0):return False
    if not hmac.compare_digest(hashlib.sha256((raw[1]+'|'+code).encode()).hexdigest(),raw[2]):return False
    d['factor49']=raw[1]
    g.save(c,d)
    return True

def onboard(env,q):
    import core,owner_password as pw,shield41 as g,browser48 as b
    import re
    check(b.local(env) and initial() and set(q)=={'op','current','factor','publicKey','days','confirm'})
    check(q['confirm'] is True and type(q['current']) is str and type(q['factor']) is str)
    check(type(q['days']) is int and q['days'] in b.DAYS)
    check(re.fullmatch('[0-9a-f]{64}',q['publicKey']))
    value=pw.normalize(q['current'])
    check(15<=len(value)<=128 and value.strip() and all(ord(ch)>=32 for ch in value))
    with g.store() as (c,d),core.db() as db:
        check(initial() and g.matches(d,g.peer(env)) and d['mode']=='windows')
        check(windows_code(c,d,q['factor']))
        owner=pw.owner(db,core.DATA)
        salt=secrets.token_hex(16)
        doc=dict(v=1,binding=owner,password=dict(salt=salt,digest=pw.derive(value,salt)))
        d.update(local_password=True,idle_off=False)
        d['browser']=b.grant(q,env,core.digest(owner+':'+salt))
        g.note(c,'Local','owner','Fresh owner and private browser enrolled by Windows operator',1)
        g.save(c,d)
        pw.save(core.DATA,doc)
    import vault
    vault.write(core.DATA/'instance49.dpapi',json.dumps(dict(owner=owner,fresh=False)))
