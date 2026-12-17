"""Immutable Cricsheet sources to resumable, additive training shards. No credential access."""
import sys,time,hashlib,json,sqlite3,zlib,os,math
from contextlib import closing
from pathlib import Path
from datetime import datetime,timezone
import features29 as f,world,core,make_data
REV=f.REV
CUTS=('2024-12-31','2025-06-30','2025-12-31','2026-06-30','2026-12-31')
def pack(obj):return zlib.compress(json.dumps(obj,separators=(',',':'),allow_nan=False).encode(),2)
def unpack(b):return json.loads(zlib.decompress(b))
def digest(b):return hashlib.sha256(b).hexdigest()
def connect(data,read=False):
    path=data/'six29.db'
    if path.is_symlink() or path.is_junction() or (path.exists() and (not path.is_file() or path.stat().st_nlink!=1)):raise ValueError('Unsafe path')
    db=sqlite3.connect(path.as_uri()+'?mode=ro' if read else str(path),uri=read,timeout=4)
    db.row_factory=sqlite3.Row;db.execute('pragma trusted_schema=off')
    if not read:
        db.executescript("""
          create table if not exists shards(id integer primary key,cohort text,cut text,stamp real,rows int,hash text,data blob);
          create table if not exists audited(game text primary key,sha text,semantic text,day text,end text,cohort text,competition text,
            scope text,ground text,attempts int,parsed int,quality text,excluded text,gaps int,unknown int,shard int,stamp real);
          create index if not exists sig29 on audited(semantic);
          create index if not exists seg29 on audited(cohort,day,end);
          create index if not exists trained29 on audited(shard);
          create table if not exists state(k text primary key,v blob);
          create table if not exists models(cohort text,fold text,version text primary key,stamp real,trained int,cal int,test int,data blob,report blob);
          create table if not exists league(game text,version text,score blob,primary key(game,version));
          create table if not exists validation29(game text,version text,score blob,primary key(game,version));
          create table if not exists lifecycle(at real,cohort text,version text,decision text);
        """)
    return db
def save(db,k,v):db.execute('insert or replace into state values(?,?)',(k,pack(v)))
def read(db,k):
    row=db.execute('select v from state where k=?',(k,)).fetchone()
    return unpack(row[0]) if row else None
def source(src,pinned,game):
    r=pinned.execute('select sha,body from records where id=?',(game,)).fetchone()
    if not r:r=src.execute('select sha,body from additions where id=?',(game,)).fetchone()
    if not r:raise ValueError('missing source')
    sha,body=r;return sha,json.loads(make_data.decode(sha,body))

def examine(g,obj):
    info=obj['info']
    if (g['date']!=info['dates'][0] or g['end']!=info['dates'][-1] or g['gender']!=info['gender']
            or sorted(info['teams'])!=sorted((g['team1'],g['team2']))):raise ValueError('metadata')
    parts=list(f.events(obj));ds=[x[0] for x in parts]
    if ds!=json.loads(g['innings']) or sum(len(x[1]) for x in parts)!=g['attempts']:raise ValueError('index mismatch')
    sig=digest(json.dumps([g['date'],g['format'],g['gender'],sorted(info['teams']),ds],ensure_ascii=False).encode())
    gaps=sum(x[2] for x in parts)
    missing=sum(not (b['batter_id'] and b['non_striker_id'] and b['bowler_id']) for _,balls,_ in parts for b in balls)
    why=g['reason']
    if why=='Multi-day' and g['format'] in ('First-class','Test'):why=''
    if not why:
        if gaps:why='over irregularity'
        if any(t[4] or t[2]>10 or any(b['wicket']>1 for b in balls) for t,balls,_ in parts):why='irregular dismissals or innings'
        if info['balls_per_over']!=(5 if g['format']=='Hundred' else 6):why='nonstandard over'
        if not parts or not g['attempts']:why='no attempts'
        if any(g['date']<=day<g['end'] for day in CUTS):why='crosses split'
    return parts,sig,gaps,missing,why
def period(day):
    return next((k for k in CUTS if day<=k),day[:4]+('-06-30' if day[5:7]<='06' else '-12-31'))
def permission(src,db):
    # A conflicting source revision invalidates the containing aggregate. Rebuild that shard on the next pass.
    bad={x[0] for x in src.execute('select distinct id from revisions')}
    impacted=set(x[1] for x in db.execute('select game,shard from audited where shard is not null') if x[0] in bad)
    if impacted:
        for k in impacted:
            db.execute('delete from audited where shard=?',(k,));db.execute('delete from shards where id=?',(k,))
        save(db,'blocked','Source revision. Withdrawn pending fresh fit.')
    return bad
def scan(data,budget=1600,verbose=False):
    if core.DATA!=data:raise ValueError('Profile')
    from feedback28 import memory
    start=time.time();cpu=time.process_time();stamp=int(start)
    with closing(connect(data)) as db,world.database() as src,make_data.database() as frozen:
        src.execute('begin')
        with db:
            ver=read(db,'protocol')
            if ver and ver!=REV:raise ValueError('Feature revision')
            save(db,'protocol',REV)
            bad=permission(src,db)
        today=datetime.fromtimestamp(start,timezone.utc).date().isoformat()
        games=list(src.execute('select * from games where end<? order by format,gender,end,id',(today,)))
        prior=set(x[0] for x in db.execute('select game from audited'))
        plan=[g for g in games if g['id'] not in prior]
        total=sum(g['attempts'] for g in games)
        rows=total-sum(g['attempts'] for g in plan)
        last=read(db,'progress') or {}
        if not plan and last.get('complete') and last.get('total')==total:return last
        existing=set(x[0] for x in db.execute("select semantic from audited where semantic<>''"))
        hashes=set(x[0] for x in db.execute("select sha from audited where sha<>''"))
        i=0
        while i<len(plan):
            g=plan[i];group=f.key(g['format'],g['gender']);cut=period(g['end'])
            tables=f.empty();batch=[];use=0;count=0
            while i<len(plan) and count<90000:
                g=plan[i]
                if (group,cut)!=(f.key(g['format'],g['gender']),period(g['end'])):break
                i+=1;game=g['id'];count+=g['attempts']
                sig=sha=error=why='';unknown=gaps=n=0
                try:
                    sha,obj=source(src,frozen,game)
                    parts,sig,gaps,unknown,why=examine(g,obj)
                    if sha in hashes or sig in existing:why='possible duplicate'
                    if game in bad:why='conflicting revision'
                    if g['date']>g['end']:why='date error'
                    hashes.add(sha);existing.add(sig)
                    n=g['attempts']
                except (ValueError,TypeError,KeyError,IndexError,zlib.error,OverflowError) as e:
                    error=type(e).__name__+' '+str(e)[:65];why='integrity failed'
                if not why:
                    toss=obj['info'].get('toss',{}).get('winner')
                    f.learn(tables,(group,game,g['venue'],g['competition'],toss),parts)
                    use+=n
                batch.append((game,sha,sig,g['date'],g['end'],group,g['competition'],g['scope'],g['venue'],g['attempts'],n,error,why,gaps,unknown))
            with db:
                t=time.time();shard=None
                if use:
                    buf=pack(tables)
                    shard=db.execute('insert into shards(cohort,cut,stamp,rows,hash,data) values(?,?,?,?,?,?)',(group,cut,t,use,digest(buf),buf)).lastrowid
                db.executemany('insert into audited values(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',[(*r,shard if not r[12] else None,t) for r in batch])
                rows+=count
                progress=dict(total=total,processed=rows,remaining=total-rows,games=len(games),done=len(prior)+i,complete=i==len(plan),
                    asof=t,elapsed=round(t-start,2),cpu=round(time.process_time()-cpu,2),peak=memory())
                save(db,'progress',progress)
            if verbose:print(group,cut,rows,progress['elapsed'],flush=True)
            if time.time()-start>=budget:break
        return progress
if __name__=='__main__':
    if sys.argv[1:]!=['--batch']:raise SystemExit(2)
    print(scan(core.DATA,verbose=True))
