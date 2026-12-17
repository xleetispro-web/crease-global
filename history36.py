"""Per-competition, player and phase priors. Inputs use only strictly earlier completed matches."""
import core,world,make_data,features29 as f,engine_rules as er,archive29 as ar
import sqlite3,time,datetime as dt,math,collections,hashlib
from contextlib import closing
from functools import lru_cache
CUT='2025-12-31'
REV='clock36a'
def connect(ro=False):
    p=core.DATA/'deep36.db'
    if p.is_symlink() or p.is_junction() or (p.exists() and (not p.is_file() or p.stat().st_nlink!=1)):raise ValueError('Storage')
    c=sqlite3.connect(p.as_uri()+('?mode=ro'if ro else '?mode=rwc'),uri=True,timeout=10)
    c.execute('pragma trusted_schema=off')
    if not ro:c.executescript("""
    create table if not exists priors(g primary key,signature,stamp,n,sha,body);
    create table if not exists events(game,schema,day,end,g,stamp,n,sha,body,primary key(game,schema));
    create table if not exists jobs(g primary key,stamp,state);
    create table if not exists models(id primary key,g,signature,stamp,through,model,report);
    create table if not exists shadow(g primary key,id,prior);
    create table if not exists gates(g,day,id,decision,stamp,primary key(g,day,id));
    create table if not exists ledger(id,game,n,sha,body,primary key(id,game));
    create table if not exists horizons(id primary key,stamp,body);
    """)
    return c
def stamp(day):return dt.date.fromisoformat(day).toordinal()
def sign(obj):return ar.digest(ar.pack(obj))
def source(db,g):
    if ar.read(db,'blocked') or ar.read(db,'protocol')!=f.REV or not (ar.read(db,'progress')or{}).get('complete'):raise ValueError('Archive held')
    return [list(z)for z in db.execute("select game,day,end,ground,competition,sha,attempts from audited where excluded='' and cohort=? order by end,game",(g,))]
def source_id(g,rows):return sign([REV,g,[r for r in rows if r[2]<=CUT]])
def basis(event):
    t=event.get('extras',{});a=event['runs']['batter'];y=event['runs']['total']
    w=int(any(z['kind']!='retired hurt'for z in event.get('wickets',())))
    return int(not(t.get('wides')or t.get('noballs'))),y,w,int(a in (4,6) and not event['runs'].get('non_boundary')),int(y==0)
def aggregate(row,obj,fmt):
    # One sufficient-statistic update per key per match. Pairs, batting and bowling are role specific.
    k,day,end,ground,comp,sha,attempts=row
    info=obj['info'];ids=info['registry']['people'];cfg=f.config(fmt)
    total=0;local={}
    for inning,inn in enumerate(obj['innings'],1):
        side=inn['team'];n=0;other=next(a for a in info['teams']if a!=side)
        for over in inn.get('overs',[]):
            for delivery in over['deliveries']:
                ph=er.phase(n,cfg)if cfg else 'new'if n<120 else 'set' if n<480 else 'long'
                a=ids[delivery['batter']];b=ids[delivery['bowler']]
                ok,r,w,bound,dot=basis(delivery);n+=ok;total+=1
                suffix='/'+str(inning)+'/'+ph
                for key in ('*'+ph,'a'+a,'b'+b,'p'+a+'/'+b,'g'+ground+suffix,'c'+comp+suffix,
                            't'+side+suffix,'d'+other+suffix,'v'+a+'/'+ph,'u'+b+'/'+ph):
                    v=local.get(key)
                    if v is None:local[key]=[1,w,r,bound,dot]
                    else:v[0]+=1;v[1]+=w;v[2]+=r;v[3]+=bound;v[4]+=dot
    if total!=attempts:raise ValueError('Count')
    return local
@lru_cache(6000)
def decay(days):return 2**(-days/240.)
def update(bank,local,when):
    for k,v in local.items():
        old=bank.get(k)
        if not old:bank[k]=[when,*v,0.+v[0],0.+v[1],0.+v[2]]
        else:
            if old[0]>when:raise ValueError('Chronology')
            w=decay(when-old[0])
            old[0]=when
            for i in range(5):old[i+1]+=v[i]
            for i in range(3):old[i+6]=old[i+6]*w+v[i]
def get(src,pin,row):
    h,obj=ar.source(src,pin,row[0])
    if h!=row[5]:raise ValueError('Source changed')
    return obj
def prior(c,src,pin,g,rows):
    sig=source_id(g,rows)
    old=c.execute('select sha,body,n from priors where g=? and signature=?',(g,sig)).fetchone()
    if old and ar.digest(old[1])==old[0]:return ar.unpack(old[1]),sig,old[2]
    bank={};n=0
    for row in rows:
        if row[2]>CUT:continue
        update(bank,aggregate(row,get(src,pin,row),g.split('/')[0]),stamp(row[2]))
        n+=row[6]
    if not n:raise ValueError('No earlier records')
    raw=ar.pack(bank)
    with c:c.execute('insert or replace into priors values(?,?,?,?,?,?)',(g,sig,time.time(),n,ar.digest(raw),raw))
    return bank,sig,n
def setup():
    with closing(connect())as c,closing(ar.connect(core.DATA,True))as db,world.database()as src,make_data.database()as pin:
        for g, in db.execute('select distinct cohort from shards order by cohort'):
            bank,sig,n=prior(c,src,pin,g,source(db,g))
            print(g,n,len(bank),flush=True)
            del bank
