"""Owner orchestration and an evidence index. No writes to official forecast ledgers."""
import time,sqlite3,logging
from contextlib import closing
import channels44 as ch,core

WORK=('major','providers','discovery','live_validation')
def running(cfg,now):
    a,b=cfg.get('hours',[0,0])
    hour=time.gmtime(now).tm_hour
    return a==b or a<=hour<b or (a>b and (hour>=a or hour<b))

def tables(db):
    db.execute('create table if not exists pulse47(name text primary key,at real,state text)')
    db.execute('''create table if not exists capture47(
        fixture integer,inning integer,pos integer,revision integer,received real,
        last real,gaps integer,corrections integer,complete integer,reason text,
        primary key(fixture,inning))''')
    db.execute('''create table if not exists observed47(
        fixture integer,seq integer primary key,generated real,issued real,seen real,event real,
        recorded real,digest text,disputed integer default 0)''')
    db.execute('create index if not exists obs47_fixture on observed47(fixture,seq)')
    db.execute('create table if not exists retry47(fixture integer primary key,tries integer,at real)')

def pulse(name,state):
    try:
        with closing(ch.ledger()) as db,db:
            tables(db)
            db.execute('insert or replace into pulse47 values(?,?,?)',(name,time.time(),state))
    except (sqlite3.Error,OSError):logging.warning('Worker heartbeat unavailable')

def pair(policy,marker):
    sources=marker.get('sources',[])
    if (marker.get('decision')!='Eligible' or type(sources)!=list or len(sources)!=2
            or not all(type(s)==str and s for s in sources)):return False
    groups=[policy.get('sources',{}).get(s) for s in sources]
    return all(type(g)==str and g.strip() for g in groups) and len({g.strip().casefold() for g in groups})==2

def record(c,row,now):
    """Index only newly observed successors of committed publications. No clock from edits.
    Store hashes, not delivery payloads. Prior gaps and replaced prefixes never earn credit."""
    import major_research as sm
    fid=row['id'];balls=row.get('events') or [];ids=row.get('delivery_ids') or []
    innings=row.get('innings') or 0
    if row['status'] not in ('Live','Completed'):return
    complete=bool(row.get('consistent') and not row['gaps'] and len(ids)==len(balls) and balls)
    with closing(ch.ledger()) as db,db:
        tables(db)
        db.execute('begin immediate')
        prev=db.execute('select pos,revision,received from capture47 where fixture=? and inning=?',(fid,innings)).fetchone()
        if prev and now<prev[2]:return
        n=len(balls)
        rev=row.get('revision') or 0
        gap=max(0,n-prev[0]-1) if prev else max(0,n-1)
        reason=(f"{row['gaps']} missing legal deliveries" if row['gaps'] else 'Score and deliveries disagree') if not complete else ('Missed live positions' if gap else '')
        if row.get('format')=='Test':reason='Test targets unavailable'
        db.execute('''insert into capture47 values(?,?,?,?,?,?,?,?,?,?)
             on conflict(fixture,inning) do update set pos=excluded.pos,revision=excluded.revision,
             received=excluded.received,last=coalesce(excluded.last,last),gaps=gaps+excluded.gaps,
             corrections=corrections+excluded.corrections,complete=excluded.complete,reason=excluded.reason''',
             (fid,innings,n,rev,now,now if complete else None,gap,int(bool(prev and rev!=prev[1])),int(complete),reason))
        if prev and (rev!=prev[1] or n<prev[0]):
            db.execute('update observed47 set disputed=1 where fixture=?',(fid,))
        if complete and prev and n>prev[0] and prev[1]==rev:
            for r in c.execute('''select s.seq,s.fixture,s.episode,s.inning,s.pos,s.received,s.built,
                  s.valid_until,s.body,s.proof,p.issued,p.witness from sm_shadow s join sm_publication p using(seq)
                  where s.fixture=? and s.inning=? and s.pos=? order by s.seq desc limit 1''',(fid,innings,prev[0])):
                v=sm._valid(r)
                pos=r[4]
                if not (r[10]<now<r[7] and v['prefix']==sm._digest([ids[:pos],balls[:pos]]) and v['revision']==rev):continue
                db.execute('insert or ignore into observed47 values(?,?,?,?,?,?,?,?,0)',
                    (fid,r[0],r[6],r[10],now,None,time.time(),sm._digest([ids[pos],balls[pos]])))
        cutoff=now-30*86400
        if not prev or row['status']=='Completed':
            for t,k in (('capture47','received'),('observed47','recorded'),('retry47','at')):
                db.execute('delete from '+t+' where '+k+'<?',(cutoff,))

def repair(c,now,fixture=None):
    """Bounded final-detail reconciliation. Existing quotas apply in major_live.tick."""
    rows=c.execute("""select f.id from major_fixtures f join major_watch w using(id)
      where f.status='Completed' and f.start>=? and w.due is null and
        (f.detail is null or coalesce(json_extract(f.detail,'$.consistent'),0)=0)
        and (? is null or f.id=?) order by f.start desc limit 128""",(now-30*86400,fixture,fixture)).fetchall()
    count=0
    with closing(ch.ledger()) as db,db:
        tables(db)
        db.execute('begin immediate')
        for (key,) in rows:
            old=db.execute('select tries,at from retry47 where fixture=?',(key,)).fetchone()
            if old and (old[0]>=3 or now-old[1]<900*2**old[0]):continue
            if c.execute("update major_watch set due=?,reason='Recover incomplete result' where id=? and due is null",(now,key)).rowcount:
                db.execute('insert or replace into retry47 values(?,?,?)',(key,old[0]+1 if old else 1,now))
                count+=1
            if count>=3:break
    return count

def status(c,now):
    import major_live
    cfg=ch.settings()
    state,on=major_live._view(c,now)
    active=c.execute("select count(*) from major_fixtures where status='Live'").fetchone()[0]
    with closing(ch.ledger()) as db:
        tables(db)
        beats={k:dict(at=t,state=s) for k,t,s in db.execute('select * from pulse47')}
        if cfg.get('pauseCalls'):state='All API calls paused'
        elif 'major' in cfg.get('disabled',[]):state='Stopped'
        elif 'major' in cfg['paused']:state='Paused'
        elif ch.blocked(cfg,'api_sportmonks'):state='Sportmonks paused'
        elif not running(cfg,now):state='Scheduled · outside UTC hours'
        elif on and now-beats.get('major',{}).get('at',0)>90:state='Check worker heartbeat'
        elif state=='Connected' and (not active or not c.execute("select 1 from major_fixtures where status='Live' and json_extract(detail,'$.eligible')=1 and received>=? limit 1",(now-90,)).fetchone()):state='Waiting for eligible match'
        samples=db.execute('select fixture,inning,pos,received,last,gaps,corrections,reason from capture47 order by received desc limit 20').fetchall()
        return dict(state=state,hours=cfg.get('hours',[0,0]),pulse=beats,samples=samples,
                    observed=db.execute('select count(*) from observed47 where disputed=0').fetchone()[0],
                    disputed=db.execute('select count(*) from observed47 where disputed=1').fetchone()[0],
                    pending=c.execute('select count(*) from major_watch where due is not null and due<=?',(now,)).fetchone()[0],
                    published=c.execute('select count(*) from sm_publication').fetchone()[0])
