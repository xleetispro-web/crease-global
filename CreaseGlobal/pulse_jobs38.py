"""Bounded laptop continuation. No listener, provider network, model import or promotion."""
import json,time,os
from contextlib import closing
from pathlib import Path
import core,world,archive29,pulse_archive38 as ar,pulse_learning38 as study,pulse_audit38 as audit,pulse_model38 as model

def partition(rows):
    days=sorted(set(r['day'] for r in rows))
    if len(days)<8:return
    cal=days[len(days)*3//5];test=days[len(days)*4//5]
    a=[r for r in rows if r['available']<cal]
    b=[r for r in rows if cal<=r['day'] and r['available']<test]
    c=[r for r in rows if r['day']>=test]
    if all(len(set(v['game'] for v in s))>=n for s,n in zip((a,b,c),(40,10,10))):return a,b,c

def batch(db,ver,folder):
    old=db.execute("select info from checkpoints where step='last-shadow'").fetchone()
    last=json.loads(old[0])['through'] if old else ''
    entries=db.execute("""select s.id,t.packet,s.day from source s join active using(id,sha) join snapshots t using(id,sha)
                       where s.ver=? and t.ver=? and s.reason='' order by s.day,s.id""",(ar.REV,ver)).fetchall()
    add=sum(day>last and bool(archive29.unpack(p)['rows']) for _,p,day in entries)
    if add<75:return f'{add}/75 later games before next shadow review'
    rows=[v for _,p,_ in entries for v in archive29.unpack(p)['rows']]
    fits={}
    for fmt in ('T20','ODI'):
        parts=partition([r for r in rows if r['fmt']==fmt])
        if not parts:continue
        train,valid,test=parts
        if test[0]['day']<=last:continue
        fit=model.train(train,valid)
        for r in test:r['pred']=model.predict(r,fit)
        result=audit.summary(test,True)
        fits[fmt]=dict(model=fit,train=len(train),cal=len(valid),test=result,
            drift=result['metrics']['both+sense']['brier']>result['metrics']['champion']['brier'])
    if not fits:return 'Await fresh chronological 40/10/10 train/cal/test matches per format'
    data=dict(parent=ver,through=entries[-1][2],results=fits,weight=0,decision='Independent review required')
    file=folder/('shadow-'+ar.digest(data)+'.json')
    if not file.exists():
        tmp=file.with_suffix('.tmp');tmp.write_text(json.dumps(data,allow_nan=False));os.replace(tmp,file)
    if ar.digest(json.loads(file.read_bytes()))!=ar.digest(data):raise ValueError('Checkpoint mismatch')
    ar.log(db,'last-shadow',dict(through=data['through'],file=file.name))
    return 'Shadow evaluated. Champion retained.'

def tick(folder):
    if (core.DATA/'server35.flag').exists():raise ValueError('Laptop only')
    if any(p.is_symlink() or p.is_junction() for p in (folder,folder.parent)):raise ValueError('Untrusted location')
    if not (folder/'pulse38.sqlite').is_file():return 'Await local study'
    with closing(ar.open_db(folder)) as db:
        info={k:json.loads(v) for k,v in db.execute('select step,info from checkpoints')}
        base=info['protocol']
        if info['evaluation']['version']!=base['revision']:return 'Base review pending'
        if 'freeze' not in info:
            ids=[tuple(r) for r in db.execute("select id,sha from source join active using(id,sha) where ver=? and reason='' order by id",(ar.REV,))]
            if ar.digest(ids)!=base['archive']:return 'Check frozen archive'
            db.execute('create table if not exists frozen(id text primary key,sha text)')
            db.executemany('insert into frozen values(?,?)',ids)
            ar.log(db,'freeze',dict(n=len(ids),revision=base['revision']))
    markers=[world.library(),Path(str(world.library())+'-wal'),core.ROOT/'world.db',core.ROOT/'deliveries.sqlite']
    change=[[p.name,p.stat().st_size,p.stat().st_mtime_ns] for p in markers if p.exists()]
    stamp=info.get('checked',{}) if 'reviewed' in info.get('archive',{}) else {}
    if stamp.get('files')==change and time.time()-stamp.get('at',0)<86400:return stamp['status']
    if ar.scan(folder,limit=100) is None:return 'Resuming archive scan'
    with closing(ar.open_db(folder)) as db:
        import history39
        recent=history39.update(db)
        ar.log(db,'profiles40',dict(at=time.time(),**recent))
        if db.execute("""select 1 from frozen f where not exists (select 1 from active a join source s using(id,sha)
            where a.id=f.id and (a.sha=f.sha or exists(select 1 from reviewed46 r
            where r.id=f.id and r.original=f.sha and r.corrected=a.sha)) and s.ver=? and reason='') limit 1""",(ar.REV,)).fetchone():
            held=db.execute("select count(*),coalesce(sum(n),0) from source join active using(id,sha) where reason='' and ver=? and id not in (select id from frozen) and day>(select max(day) from source join frozen using(id,sha) where ver=?)",(ar.REV,ar.REV)).fetchone()
            result=f'Revision detected. Prior snapshots preserved for reconciliation. {held[0]} later games ({held[1]} attempts) indexed. Training held.'
            ar.log(db,'checked',dict(at=time.time(),files=change,status=result))
            return result
        cutoff=db.execute("select max(day) from source join frozen using(id,sha) where ver=?",(ar.REV,)).fetchone()[0]
        first=db.execute("""select min(day) from source join active using(id,sha) where reason='' and ver=?
             and id not in (select id from frozen) and id not in (select id from snapshots where ver=?)""",
             (ar.REV,'next-'+base['revision'])).fetchone()[0]
        previous=db.execute("select max(day) from source join snapshots using(id,sha) where source.ver=? and snapshots.ver=?",
            (ar.REV,'next-'+base['revision'])).fetchone()[0]
        if db.execute("""select 1 from snapshots t where ver=? and not exists (select 1 from active a join source s using(id,sha)
              where a.id=t.id and a.sha=t.sha and s.ver=? and reason='') limit 1""",('next-'+base['revision'],ar.REV)).fetchone():
            return 'Later source corrected. Reconciliation required.'
        if first and (first<=cutoff or previous and first<previous):return 'Backdated records held for as-of replay'
    ver=study.extract(folder,limit=40,extension=base) if first else 'next-'+base['revision']
    with closing(ar.open_db(folder)) as db:
        if first:
            progress=json.loads(db.execute("select info from checkpoints where step='extension'").fetchone()[0])
            if progress['done']!=progress['total']:return 'Resuming later archive checkpoints'
        result=batch(db,ver,folder)
        ar.log(db,'checked',dict(at=time.time(),files=change,status=result))
        return result
