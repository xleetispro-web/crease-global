"""Read only from embedded resources. The host has verified the existing code and chosen an exact base."""
from pathlib import Path
import base64,hashlib,io,json,os,sqlite3,sys,tempfile,time,zipfile
from contextlib import closing
import bootstrap,release31 as rel,releasepack40 as pack,owner_password,crypto40,tls_settings,core
PIN='accac75eae436d08fa2fbb16f8e9fa29a06588966b2203895b799ae0f682d80a'
root=Path.cwd()
def snapshot_assets(root):
    """Keep immutable release and history objects by digest alongside the encrypted private backup."""
    import bootstrap
    import shutil
    import vault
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


def install():
    rel.require(root==rel.ROOT and core.DATA==root/'private' and rel.current(root)==BASE)
    bootstrap.verify_app()
    owner_password.regular(core.DATA,True)
    with closing(sqlite3.connect((core.DATA/'crease.db').as_uri()+'?mode=ro',uri=True)) as db:
        db.execute('pragma trusted_schema=off')
        owner_password.owner(db,core.DATA)
    gateway=tls_settings.load(core.DATA)
    rel.require(gateway.ready(timeout=5))
    monitor=core.DATA/'monitor.json'
    def heartbeat():
        tick=json.loads(monitor.read_bytes())
        rel.require(tick['state']=='alive' and -2<=time.time()-tick['utc']<65 and not tick['misses'])
        return tick['pid']
    old_pid=heartbeat()
    state=rel.state(root)
    rel.require(state.get('status') in (None,'Healthy','Rolled back'))
    raw=base64.b64decode(PAYLOAD,validate=True)
    with tempfile.TemporaryDirectory(dir=root) as td,zipfile.ZipFile(io.BytesIO(raw)) as z:
        folder=Path(td)
        rel.require(len(z.infolist())<=2002 and sum(i.file_size for i in z.infolist())<=66000000)
        for i in z.infolist():
            rel.require(i.file_size<=10000000 and Path(i.filename).name==i.filename)
            with rel.loc(folder,i.filename).open('xb') as f:f.write(z.read(i))
        proof=json.loads((folder/pack.PROOF).read_bytes())
        pub=bytes.fromhex(proof['key'])
        rel.require(hashlib.sha256(pub).hexdigest()==PIN and proof['base']==BASE and proof['target']==TARGET)
        crypto40.authenticate(pub,pack.proof(proof['tree'],BASE,TARGET),bytes.fromhex(proof['sig']))
        rel.require(rel.current(folder)==TARGET and (folder/'version44.py').read_text().strip()=="VERSION = '20.27'")
        edits=rel.changes(root,folder,bootstrap.verify_app(),bootstrap.manifest(folder,'FILES.sha256'),False)
        rel.require(set(z.namelist())=={*edits,'FILES.sha256',pack.PROOF})
        # Older snapshots assumed a reader credential always existed.
        snapshot_assets(root)
        rel.require(heartbeat()==old_pid and rel.state(root)==state and rel.current(root)==BASE)
        stage=root/'staging31'
        if stage.exists():
            rel.require(state.get('status') in ('Healthy','Rolled back') and
                        rel.current(stage) in (state.get('previous'),state.get('version')))
            stage.rename(rel.loc(root,'installed44-'+state['id']))
        rel.require(pack.receive(root,folder,proof['tree'],PIN)==TARGET)
    report=rel.report(root)
    rel.require(report.get('compatible') and report.get('approval') and report.get('candidate')==TARGET)
    rel.request(root,report['approval'])
    # Only the existing Windows supervisor may stop the child, verify a backup and apply.
    for _ in range(300):
        time.sleep(2)
        state=rel.state(root)
        if state.get('status') in ('Rolled back','Failed','Blocked before deployment'):return 4
        if state.get('status')=='Healthy' and state.get('version')==TARGET:
            rel.require(rel.current(root)==TARGET and state.get('backup') and heartbeat()!=old_pid)
            bootstrap.verify_app()
            rel.require(gateway.ready(timeout=5))
            import http.client
            connection=(http.client.HTTPSConnection if gateway.secure else http.client.HTTPConnection)(tls_settings.LOOPBACK,gateway.port,timeout=5)
            with closing(connection):
                connection.request('GET','/health')
                response=connection.getresponse()
                h=json.loads(response.read(512))
                rel.require(response.status==200 and h.get('up') and h.get('manifest')==TARGET and h.get('version')=='20.27')
            return 0
    return 3
sys.exit(install())
