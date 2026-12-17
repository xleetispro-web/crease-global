"""Operator-only aggregate counters in the existing quota DB. No raw payloads."""
import sqlite3,math
from pathlib import Path
from contextlib import closing
WINDOW=168
TYPES=('sportradar','sportmonks','pair')
BINS=(100,250,500,1000,2000,5000,10000,30000)
OUTCOMES=('ok','unavailable','stale','rejected','disagreement')
def record(db,stamp,source,state,seconds,age=None):
    if source not in TYPES or state not in OUTCOMES:raise ValueError('Unknown source observation')
    slot=int(stamp//3600)
    latency=max(0,int(1000*seconds))
    bucket=next((v for v in BINS if latency<=v),-1)
    age=None if age is None or not math.isfinite(age) else round(max(0,age),3)
    try:
        with db:
            db.execute("""create table if not exists reliability(slot integer,source text,state text,bucket integer,n integer,total_ms integer,
                       age real,ages integer,primary key(slot,source,state,bucket)) without rowid""")
            db.execute('delete from reliability where slot<=?',(slot-WINDOW,))
            db.execute("""insert into reliability values(?,?,?,?,1,?,?,?)
                        on conflict(slot,source,state,bucket) do update set n=n+1,total_ms=total_ms+excluded.total_ms,
                        age=age+excluded.age,ages=ages+excluded.ages""",
                       (slot,source,state,bucket,latency,age or 0,int(age is not None)))
        return True
    except sqlite3.Error:
        return False
def report(data,now):
    path=Path(data)/'provider-quota.db'
    if not path.is_file() or path.is_symlink():return []
    slot=int(now//3600)
    try:
        with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True,timeout=.25)) as c:
            c.execute('PRAGMA trusted_schema=OFF')
            rows=c.execute("""select source,state,bucket,sum(n),sum(total_ms),sum(age),sum(ages) from reliability
                      where slot>? and slot<=? group by source,state,bucket order by bucket=-1,bucket""",(slot-WINDOW,slot)).fetchall()
    except sqlite3.Error:return []
    out=[]
    for source in TYPES:
        sub=[r for r in rows if r[0]==source]
        if not sub:continue
        total=sum(r[3] for r in sub)
        accepted=sum(r[3] for r in sub if r[1]=='ok')
        count=0
        for r in sub:
            count+=r[3]
            if count*100>=total*95:break
        age_n=sum(x[6] for x in sub)
        out.append([source,total,accepted,sum(x[3] for x in sub if x[1]=='disagreement'),
                    sum(x[3] for x in sub if x[1]=='stale'),round(sum(x[4] for x in sub)/total,1),
                    ('≤'+str(r[2]) if r[2]>=0 else '>30000'),
                    round(sum(x[5] for x in sub)/age_n,1) if age_n else None])
    return out
