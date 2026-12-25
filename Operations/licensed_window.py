"""Private PC-only expiry ledger. Keep technical tags and linkage fields, never the prose."""
from pathlib import Path
from contextlib import closing
import sqlite3,hashlib,json
import vault,field32

def canonical(data):return json.dumps(data,allow_nan=False,sort_keys=True,separators=(',',':')).encode()
def digest(data):return hashlib.sha256(canonical(data)).hexdigest()
def require(valid):
    if not valid:raise ValueError('Training window held')

def compact(src,row,until):
    require(row['received']<=row['available']<=until and row['scope'] and row['proof'])
    body=row['data']
    if src=='words':
        require(body['training']==1)
        tags=json.loads(body['features'])
        if tags.get('conflicts'):return
        allowed={g+'/'+v for g,values in field32.lang.GROUPS.items() for v in values if g!='outcome'}
        safe={k:body[k]for k in ('feed','attempt','batter','bowler','ground','observed','published','proof','training')}
        safe['features']=json.dumps(dict(literal=sorted({v for v in tags['literal'] if v in allowed})))
    else:
        require(src=='sr' and row['kind']=='obs')
        safe={k:body[k]for k in ('scope','expires','fixture','inning','seq','received','until','sm','runs','bat','wicket','extra','batter','bowler','event')}
        # Only normalized numeric/enum fields under an aligned research lease.
        # Keep absent fields missing. No prose or reconstructed pitch zones.
        for k in ('updated','shot','contact','variation','px','py'):
            if k in body:safe[k]=body[k]
    doc={k:row[k]for k in ('scope','received','available','expires','key','proof')}
    doc.update(data=safe,channel=src,until=until)
    return doc

def store(data):
    # The installed private directory is included in rollback packages. Keep
    # expiring derivatives beside the existing licensed archive, outside it.
    root=Path(data)
    require(root.is_absolute() and not root.is_symlink() and not root.is_junction())
    parent=root.parent if root.name.casefold()=='private' else root
    folder=parent/'LicensedArchive50'
    require(not folder.is_symlink() and not folder.is_junction())
    return folder/'eligible-window.db'

def regular(p):
    require(not p.is_symlink() and not p.is_junction() and not p.parent.is_symlink()
            and not p.parent.is_junction() and (not p.exists() or p.is_file() and p.stat().st_nlink==1))

def window(data,scopes,at,rows=()):
    # Separate from the two-day transfer queue. Expiry is the earliest eligible licence deadline.
    file=store(data)
    old=Path(data)/'manager35'/'eligible-window.db'
    regular(file);regular(old)
    if not file.exists() and not old.exists() and not scopes and not file.parent.exists():return [],[]
    file.parent.mkdir(exist_ok=True)
    if old.exists():
        # Recover and prune an interrupted pre-upgrade cache before moving it.
        # Never overwrite an existing current window with a restored snapshot.
        _window(old,scopes,at,(),False)
        if not file.exists():
            require(not any(Path(str(old)+tail).exists() for tail in ('-journal','-wal','-shm')))
            old.rename(file)
        else:
            # A restored duplicate is not input. Quarantine still-valid encrypted
            # records outside backups, without replacing another active database.
            with old.open('rb') as src:tag=hashlib.file_digest(src,'sha256').hexdigest()
            dst=file.parent/('retired-window-'+tag+'.db')
            regular(dst)
            require(not dst.exists() and not any(Path(str(old)+tail).exists() for tail in ('-journal','-wal','-shm')))
            old.rename(dst)
    for prior in file.parent.glob('retired-window-*.db'):
        regular(prior)
        _window(prior,scopes,at,(),False)
    if not file.exists() and not scopes:return [],[]
    return _window(file,scopes,at,rows,True)

def _window(file,scopes,at,rows,enabled):
    out={'words':[],'sr':[]}
    with closing(sqlite3.connect(file,timeout=5)) as db,db:
        db.execute('pragma trusted_schema=off');db.execute('pragma secure_delete=on')
        db.execute('create table if not exists observations(id text primary key,src text,scope text,expiry real,packet blob)')
        db.execute('delete from observations where expiry<=?',(at,))
        for src,scope in db.execute('select distinct src,scope from observations').fetchall():
            rights=scopes.get((src,scope))
            if not rights or rights[0]<=at:
                db.execute('delete from observations where src=? and scope=?',(src,scope))
            else:
                db.execute('delete from observations where src=? and scope=? and expiry>?',(src,scope,rights[0]))
        db.commit()
        if not enabled:return
        for src,row in rows:
            rights=scopes.get((src,row['scope']))
            if not rights:continue
            until,ids=rights
            if not (at<until<=row['expires'] and row['key'][0] in ids and row['available']<=at):continue
            key=digest([src,row['scope'],row['proof']])
            if db.execute('select 1 from observations where id=?',(key,)).fetchone():continue
            doc=compact(src,row,until)
            if doc:db.execute('insert into observations values(?,?,?,?,?)',(key,src,row['scope'],until,vault.transform(canonical(doc),True)))
        db.commit()
        for key,src,scope,until,packet in db.execute('select * from observations'):
            doc=json.loads(vault.transform(packet,False))
            require(key==digest([src,scope,doc['proof']]) and (doc['channel'],doc['scope'],doc['until'])==(src,scope,until))
            require(doc['key'][0] in scopes[src,scope][1] and doc['available']<=at<until)
            out[src].append(doc)
    return out['words'],out['sr']

def limits(sm,cfg,grants,inc,at):
    if not sm or not cfg:return {}
    end=min(sm['end'],inc.obs.grant(cfg,at))
    rules={}
    for r in grants.values():
        if sm.get('transfer') is True and r.get('transfer') is True and r['fit'] and r['end']>at:
            rules['words',r['scope']]=(min(end,r['end']),{'sm-'+str(i) for i in r['ids'] if i in sm['ids']})
    if sm.get('transfer') and cfg['observations26'].get('private_transfer') is True:
        games={f['id']for f in cfg['fixtures'] if f['sportmonks']['fixture'] in sm['ids']}
        if games:rules['sr',inc.obs.digest(cfg)]=(end,games)
    return rules
