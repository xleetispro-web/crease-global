"""Private GitHub releases. Only releasepack40 may authorize a candidate."""
import hashlib
import json
import re
import tempfile
import threading
import time
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

import release31 as rel
import releasepack40 as pack
import vault
import retry51

from version44 import VERSION
API = 'https://api.github.com/repos/xleetispro-web/crease-global'
ASSET = 'CreaseGlobal-update.zip'
PIN = 'accac75eae436d08fa2fbb16f8e9fa29a06588966b2203895b799ae0f682d80a'
ROOT = rel.ROOT
CONFIG = ROOT / 'github44.dpapi'
LOCK = threading.RLock()
BUSY = False
PROGRESS = 'Idle'


def config():
    if CONFIG.exists():
        return json.loads(vault.read(CONFIG))
    return dict(auto=False, schedule=None, events=[])


def save(data):
    rel.write(CONFIG, vault.transform(json.dumps(data).encode(), True))


def report():
    with LOCK:
        data = config()
        if data.get('latest') and tuple(map(int,data['latest'][1:].split('.')))<=tuple(map(int,VERSION.split('.'))):
            data=dict(data,compatible=False)
        # Evaluate freshness using the server clock, independent of browser clock skew.
        check_ready=time.time()-max(data.get('checked') or 0,data.get('lastCheckRequest') or 0)>=30
        return dict(version=VERSION, configured=True, reader=bool(data.get('app')), busy=BUSY,checkReady=check_ready,
                    progress=PROGRESS, digest=(data.get("asset") or [None])[-1], **{k:data.get(k) for k in
                    ('auto','schedule','events','latest','notes','checked','compatible','published53')})


def event(message):
    with LOCK:
        data = config()
        data['events'] = (data['events'] + [dict(at=time.time(), message=message)])[-25:]
        save(data)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def fetch(token, path, limit, binary=False):
    import urllib.error
    global PROGRESS
    opener = urllib.request.build_opener(NoRedirect)
    request = urllib.request.Request(API + path, headers={
        **({'Authorization':'Bearer ' + token} if token else {}),
        'Accept':'application/octet-stream' if binary else 'application/vnd.github+json',
        'Cache-Control':'no-cache',
        'User-Agent':'CreaseGlobal-Updater'})
    try:
        response = opener.open(request, timeout=30)
    except urllib.error.HTTPError as error:
        with error:
            location = error.headers.get('Location','')
            url = urllib.parse.urlsplit(location)
            if not (binary and error.code == 302 and url.scheme == 'https' and
                    url.netloc in ('release-assets.githubusercontent.com','objects.githubusercontent.com')):
                raise
        response = opener.open(location, timeout=45)
    with response:
        rel.require(response.status == 200)
        result = bytearray()
        while chunk := response.read(131072):
            result.extend(chunk)
            rel.require(len(result) <= limit)
            if binary:
                PROGRESS = f'Downloading {len(result)*100//limit}%'
        return bytes(result)


def latest(token):
    release = json.loads(fetch(token, '/releases/latest', 2000000))
    tag = release['tag_name']
    rel.require(not release['draft'] and not release['prerelease'])
    rel.require(re.fullmatch(r'v\d{1,5}\.\d{1,5}',tag))
    # Selection metadata can only narrow the candidates. stage() authenticates
    # the publisher, exact installed base, target manifest and file contents.
    notes=release.get('body') or ''
    rows=re.findall(r'^CreaseBase ([a-f0-9]{64}) ([A-Za-z0-9_.-]+\.zip)\s*$',notes,re.M)
    match=[asset for sha,asset in rows if sha==rel.current(ROOT)]
    label=ASSET if not rows else match[0] if len(match)==1 else None
    assets = [a for a in release['assets'] if label and a['name']==label]
    candidate = tuple(map(int,tag[1:].split('.'))) > tuple(map(int,VERSION.split('.')))
    result = dict(latest=tag, published53=release.get('published_at'), notes=(release.get('body') or '')[:4000],
                  compatible=False, checked=time.time(), asset=None)
    if candidate and len(assets)==1:
        asset = assets[0]
        rel.require(type(asset['id']) is int and 0 < asset['size'] <= 68000000)
        rel.require(re.fullmatch('sha256:[a-f0-9]{64}',asset['digest']))
        result.update(compatible=True,asset=[asset['id'],asset['size'],asset['digest'][7:]])
    return result


def stage(root, archive, tag, *, automatic_retry=False):
    import io
    with tempfile.TemporaryDirectory(dir=root) as temp, zipfile.ZipFile(io.BytesIO(archive)) as z:
        folder = Path(temp)
        members = z.infolist()
        rel.require(len(members)<=2002 and sum(i.file_size for i in members)<=66000000)
        for item in members:
            name = item.filename
            rel.require(re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]*\.[A-Za-z0-9]+',name))
            rel.require(item.file_size<=10000000)
            with rel.loc(folder,name).open('xb') as f:
                f.write(z.read(item))
        meta = json.loads((folder/pack.PROOF).read_bytes())
        rel.require((folder/'version44.py').read_text('ascii').strip()==f"VERSION = '{tag[1:]}'")
        verify_delta(root,folder,meta)
        snapshot_assets(root)
        # A previous completed install leaves its original staging folder in place.
        # Fully check the new archive before moving an old, locally sealed attempt.
        retry51.retire(root, rel.state(root))
        target = pack.receive(root,folder,meta['tree'],PIN)
        if automatic_retry:
            retry51.arm(root,meta,PIN)
        return target


def verify_delta(root,folder,meta):
    import bootstrap
    import crypto40
    pub=bytes.fromhex(meta['key'])
    rel.require(hashlib.sha256(pub).hexdigest()==PIN)
    target=rel.current(folder)
    rel.require(meta['base']==rel.current(root) and meta['target']==target)
    crypto40.authenticate(pub,pack.proof(meta['tree'],meta['base'],target),bytes.fromhex(meta['sig']))
    new=bootstrap.manifest(folder,'FILES.sha256')
    edits=rel.changes(root,folder,bootstrap.verify_app(root),new,False)
    rel.require({p.name for p in folder.iterdir()}=={*edits,'FILES.sha256',pack.PROOF})


def snapshot_assets(root):
    """Keep immutable release and history objects by digest alongside the encrypted private backup."""
    import bootstrap
    import shutil
    global PROGRESS
    PROGRESS='Backing up installed files, models and history'
    store=rel.loc(root,'protected-backups')
    store.mkdir(exist_ok=True)
    objects=rel.loc(store,'objects44')
    objects.mkdir(exist_ok=True)
    files=bootstrap.verify_app(root)
    files.update(bootstrap.data_manifest(root))
    for name in ('FILES.sha256','pitch-profiles.sqlite','github44.dpapi'):
        if name!='github44.dpapi' or (root/name).exists():files[name]=rel.digest(rel.loc(root,name))
    for name,digest in files.items():
        target=rel.loc(objects,digest)
        if not target.exists():
            with tempfile.TemporaryDirectory(dir=objects) as temp:
                copy=Path(temp)/'snapshot'
                shutil.copyfile(rel.loc(root,name),copy)
                rel.require(rel.digest(copy)==digest)
                copy.rename(target)
        else:
            rel.require(rel.digest(target)==digest)
    record=rel.loc(store,'assets44-'+str(time.time_ns())+'.dpapi')
    rel.write(record,vault.transform(json.dumps(files).encode(),True))


def run(approved):
    global BUSY, PROGRESS
    import urllib.error
    try:
        data = config()
        token = None
        try:
            info=latest(None)
        except urllib.error.HTTPError as exc:
            exc.close()
            if not data.get('app') or exc.code not in (401,403,404,429):raise
            token=installation_token(data['app'])
            info=latest(token)
        with LOCK:
            save(dict(config(),**info))
        if approved:
            rel.require(info['compatible'] and approved==[info['latest'],info['asset']])
            ident,size,digest = info['asset']
            try:
                raw = fetch(token,f'/releases/assets/{ident}',size,True)
            except urllib.error.HTTPError as error:
                error.close()
                if error.code!=401 or 'app' not in data:
                    raise
                raw = fetch(installation_token(data['app']),f'/releases/assets/{ident}',size,True)
            PROGRESS = 'Verifying package and schema'
            rel.require(len(raw)==size and hashlib.sha256(raw).hexdigest()==digest)
            with rel.LOCK:
                rel.require(rel.state(ROOT).get('status') not in ('Requested','Switching','Verifying','Approved'))
                import history53
                history53.capture(ROOT)
                stage(ROOT,raw,info['latest'],automatic_retry=True)
                history53.capture(ROOT)
                result = rel.report(ROOT)
                rel.require(result.get('compatible') and result.get('approval'))
                rel.request(ROOT,result['approval'])
                history53.capture(ROOT)
                event('Verified '+info['latest']+' and requested installation')
            PROGRESS = 'Waiting for supervisor backup and restart'
        else:
            PROGRESS = 'Checked '+info['latest']
            event(PROGRESS)
    except Exception as exc:
        reason = 'HTTP '+str(exc.code) if isinstance(exc,urllib.error.HTTPError) else type(exc).__name__
        PROGRESS = 'Stopped during '+PROGRESS+' ('+reason+')'
        if isinstance(exc,urllib.error.HTTPError):
            PROGRESS+=' · '+{401:'Renew reader access',403:'Check GitHub rate limits or repository permissions',404:'Release unavailable or private. Check reader access.',429:'GitHub request limit reached. Try later.'}.get(exc.code,'Retry after checking GitHub availability')
        elif isinstance(exc,ValueError):PROGRESS+=' · Check base, package signature, backup space and pending updates'
        else:PROGRESS+=' · Check connectivity and available disk space'
        event(PROGRESS)
    finally:
        with LOCK:
            BUSY = False


def start(approved=None):
    global BUSY, PROGRESS
    rel.require(not BUSY)
    BUSY = True
    PROGRESS = 'Checking GitHub'
    threading.Thread(target=run,args=(approved,),daemon=True).start()


def command(q):
    with LOCK:
        data = config()
        action = q['action']
        rel.require(not BUSY)
        if action=='check':
            now=time.time()
            if now-data.get('lastCheckRequest',0)>=30:
                save(dict(data,lastCheckRequest=now))
                start()
        elif action=='configure':
            rel.require(type(q['auto']) is bool)
            save(dict(data,auto=q['auto']))
        elif action=='cancel':
            save(dict(data,schedule=None))
        else:
            rel.require(data.get('compatible') and data['latest']==q['tag']
                        and data['asset'][2]==q['digest'] and not data.get('schedule'))
            approved=[data['latest'],data['asset']]
            if action=='install':
                start(approved)
            else:
                rel.require(action=='schedule' and time.time()<q['at']<time.time()+86400)
                save(dict(data,schedule=dict(at=q['at'],approved=approved)))
        return report()


def app_authorization(app):
    import base64
    import crypto40

    def encode(raw):
        return base64.urlsafe_b64encode(raw).rstrip(b'=')

    now = int(time.time())
    payload = json.dumps(dict(iat=now-60, exp=now+480, iss=app['id'])).encode()
    message = encode(b'{"alg":"RS256","typ":"JWT"}') + b'.' + encode(payload)
    signature = crypto40.rs256(app['pem'].encode('ascii'), message)
    jwt = (message + b'.' + encode(signature)).decode('ascii')
    return {'Authorization':'Bearer '+jwt, 'Content-Type':'application/json',
            'User-Agent':'CreaseGlobal-Updater'}


def installation_token(app):
    headers = app_authorization(app)
    ident = app['installation']
    rel.require(type(ident) is int and ident>0)
    url = f'https://api.github.com/app/installations/{ident}/access_tokens'
    scope = dict(repositories=['crease-global'],permissions=dict(contents='read'))
    opener = urllib.request.build_opener(NoRedirect)
    check = urllib.request.Request(API+'/installation',headers=headers)
    with opener.open(check,timeout=25) as response:
        installed = json.loads(response.read(100000))
    rel.require(installed['id']==ident and installed['app_id']==app['id']
                and installed['repository_selection']=='selected'
                and installed['permissions']=={'contents':'read','metadata':'read'})
    request = urllib.request.Request(url, data=json.dumps(scope).encode(), headers=headers)
    with opener.open(request,timeout=25) as response:
        result = json.loads(response.read(100000))
    rel.require(result['permissions'].get('contents')=='read')
    rel.require(all(k in ('contents','metadata') and v=='read'
                    for k,v in result['permissions'].items()))
    rel.require([r['full_name'] for r in result['repositories']]==['xleetispro-web/crease-global'])
    return result['token']


def before_workers():
    import history53
    history53.capture(ROOT)
    global PROGRESS
    message = retry51.resume(ROOT,PIN)
    if message:
        PROGRESS = message
        try:event(message)
        except Exception:pass
    return rel.pending(ROOT)


def verify_startup():
    if rel.state(ROOT).get('status')!='Verifying':
        return
    import core
    import owner_password
    import sqlite3
    from contextlib import closing
    with closing(sqlite3.connect((core.DATA/'crease.db').as_uri()+'?mode=ro', uri=True)) as db:
        db.execute('pragma trusted_schema=off')
        rel.require(db.execute('pragma quick_check').fetchone()==('ok',))
        owner_password.owner(db,core.DATA)
        db.execute('select id,pos from predictions limit 1')
    for name in ('signin41.html','index.html','desk40.js','customer41.html'):
        rel.require((ROOT/name).stat().st_size>0)


def monitor():
    import history53
    history53.capture(ROOT)
    while True:
        time.sleep(30)
        try:
            with LOCK:
                if BUSY:
                    continue
                data=config()
                plan=data['schedule']
                if plan and plan['at']<=time.time():
                    save(dict(data,schedule=None))
                    if time.time()-plan['at']<300:
                        start(plan['approved'])
                    else:
                        event('Installation window missed')
                elif data['auto'] and time.time()-data.get('attempt',0)>86400:
                    save(dict(data,attempt=time.time()))
                    start()
        except Exception:
            time.sleep(300)


if __name__=='__main__':
    # Local provisioning only. The repository and granted permissions are fixed.
    import getpass
    import bootstrap
    import owner_password
    import core
    bootstrap.verify_app()
    with core.db() as db:
        owner_password.owner(db,core.DATA)
    app_id = int(input('Release reader App ID > '))
    installation = int(input('Installation ID > '))
    path = Path(getpass.getpass('Protected reader PKCS#8 PEM file path > '))
    owner_password.regular(path)
    rel.require(path.stat().st_size<16384)
    app = dict(id=app_id, installation=installation, pem=path.read_text('ascii'))
    latest(installation_token(app))
    save(dict(app=app,auto=False,schedule=None,events=config()['events']))
    print('Release reader verified. Checks and schedules are off.')
