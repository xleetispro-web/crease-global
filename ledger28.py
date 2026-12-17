"""Private Cricsheet replay ledger. No network, no provider payloads, no writes to the archive."""
import sqlite3,json,math,time,zlib,hashlib
from datetime import date, timedelta
from pathlib import Path
from contextlib import closing
import world,engine_global as eg,engine_rules as er,horizons as h,over_forecast as over,review17,phase27

VERSION='cg28.replay.1'
RIGHTS={
 'Cricsheet':['Archive + statistics','ODC-By with attribution','Allowed with attribution','Attribution required'],
 'Sportradar trial':['Private field checks','No raw retention','Blocked','Blocked'],
 'Sportmonks':['Primary live feed','Scoped research ledger','See provider learning','Blocked'],
 'Paired deliveries':['Signed source scope','Only until delete-by','Written grant required','Blocked'],
 'Open-Meteo':['Private conditions','Scoped evidence only','As-of + licence required','Blocked'],
 'News / Gemini':['Permission per source','Permitted facts only','Separate grant required','Blocked'],
 'Owner evidence':['Attested source','Scoped facts only','Separate grant required','Blocked']}
def encode(obj):return json.dumps(obj,sort_keys=True,allow_nan=False,separators=(',',':'))
def digest(obj):return hashlib.sha256(encode(obj).encode()).hexdigest()
def pack(obj):return zlib.compress(encode(obj).encode(),3)
def unpack(raw):return json.loads(zlib.decompress(raw))
def path(data):return data/'learning28.db'
def connect(data,readonly=False):
    p=path(data)
    if p.is_symlink() or p.is_junction() or (p.exists() and (not p.is_file() or p.stat().st_nlink!=1)):raise ValueError('Unsafe path')
    db=sqlite3.connect(p.as_uri()+'?mode=ro' if readonly else str(p),uri=readonly,timeout=3)
    db.row_factory=sqlite3.Row
    db.execute('pragma trusted_schema=off')
    if not readonly:
        db.executescript("""
        create table if not exists games(id text primary key,sha text,day text,cohort text,venue text,feed text,received real,loaded real,
            version text,total int,blocked text,diagnostic text);
        create table if not exists events(game text,inn int,pos int,batter text,bowler text,runs int,bat int,legal int,y int,actual blob,
            primary key(game,inn,pos)) without rowid;
        create index if not exists matchups on events(batter,bowler);
        create table if not exists scores(game text,inn int,pos int,phase text,seq text,striker text,arm text,free int,base real,prior real,
            v0 real,v1 real,v2 real,v3 real,v4 real,detail blob,primary key(game,inn,pos)) without rowid;
        create table if not exists windows(game text,inn int,pos int,target text,expected real,actual real,loss real,ref text,cover int,detail blob,
            primary key(game,inn,pos,target)) without rowid;
        create table if not exists profiles(kind text,cohort text,label text,n int,runs int,outs int,through text,primary key(kind,cohort,label));
        create table if not exists cycles(stamp real primary key,summary blob);
        create table if not exists fits(version text primary key,stamp real,data blob,decision blob);
        create table if not exists reports(month text primary key,stamp real,summary blob);
        create table if not exists rights(source text primary key,scope text,storage text,training text,display text);
        create table if not exists alerts(game text primary key,stamp real,reason text);
        create table if not exists jobs(name text primary key,stamp real,state text,detail text);
        create table if not exists actions(stamp real primary key,model text,action text);
        """)
        with db:db.executemany('insert or ignore into rights values(?,?,?,?,?)',[(k,*v) for k,v in RIGHTS.items()])
    return db

def settle(balls,s,current):
    # Count extras on illegal attempts, stop on the first reaching delivery. No inferred runs.
    u=s.unit;n=s.n;stop=n+u-n%u
    total=s.score;lost=s.lost;check={};count=n
    for b in balls:
        total+=b['runs'];lost+=int(b['wicket'])
        if b['legal']:count+=1;check[count]=total
    ended=count==s.limit or lost==10 or (s.target and total>=s.target)
    if count>s.limit or lost>10:raise ValueError('Invalid final state')
    def reached(i):return check.get(i,total if ended else None)
    out={'ball':h.INDEX.get(balls[0]['runs'],6)}
    if ended:
        out['innings']=total
        if s.target:out['chase']=int(total>=s.target)
    end=reached(stop)
    if end is not None:
        out.update(current=end-s.score,current_total=current+end-s.score)
        if reached(stop+u)!=None:out['next']=reached(stop+u)-end
    for k in (2,3,5,6,10,12,15,20):
        if n+k*u<=s.limit and reached(n+k*u)!=None:out[str(k)]=reached(n+k*u)-s.score
    return out

def cost(k,v,y):
    if k=='ball':return sum((p-(i==y))**2 for i,p in enumerate(v))
    if k=='chase':return (v-y)**2
    return abs(v-y)

def windows(db,m,pre,tail,p,status):
    s=h.State(m)
    for b in pre:s.add((b['runs'],int(b['legal']),int(b['wicket']),int(bool(b.get('noball')))))
    if s.complete:return
    p['clock']=dict(score=s.score,legal=s.n,lost=s.lost)
    p['expanded']=g=h.forecast(m,pre)
    import oversight
    oversight.inspect(p,m,pre)
    extra=over.forecast(m,pre,p)
    review17.guard_chase(m,p,extra,{'banked':status[4]},{'mix':{}})
    votes=g['horizons']|extra['horizons']
    if not any(x['status']=='Enabled' for x in votes.values()):return
    model=h.load(h.group(m))
    _,base,stage=h.candidates(s,model,h.context_estimate(m,model))
    simple=h.simple(s,base,stage)
    refs={k:h.values(s,simple,i,span) for i,(k,span) in enumerate(zip(h.HORIZONS,s.spans())) if span}
    refs['current_total']=[a+status[4] for a in refs['current']]
    refs['innings']=[a+s.score for a in refs['innings']]
    if extra['status']=='Enabled':
        om,_=over.load(h.group(m))
        for name,span,_,pool,phase in over.estimates(s,om,h.context_estimate(m,om)):
            cap=s.target-s.score+6 if s.target else 10*span
            refs[name]=[max(0,min(cap,a)) for a in [pool,phase,span*simple[2][7],span*simple[3][7]]]
    outcomes=settle(tail,s,status[4])
    for k,r in votes.items():
        if r['status']!='Enabled' or k not in outcomes:continue
        if k in extra['horizons'] and not oversight.check_row(k,r,s.score,m['target']):continue
        y=outcomes[k];v=r['value']
        if k=='ball':
            v=[v[b] for b in h.BINS]
            if not math.isclose(sum(v),1) or min(v)<0:raise ValueError('Invalid probabilities')
        cover=None if r['low']==None else int(r['low']<=y<=r['high'])
        payload={a:r.get(a) for a in ('value','weights','prior_weight','candidates','low','high')}
        payload.update(model=g['version'] if k in g['horizons'] else extra['version'],names=h.NAMES,baselines=refs[k])
        db.execute('insert into windows values(?,?,?,?,?,?,?,?,?,?)',(m['match_id'],m['number'],len(pre)+1,k,
            v[y] if k=='ball' else v,y,cost(k,v,y),encode([cost(k,a,y) for a in refs[k]]),cover,pack(payload)))

def ingest(db,row,now,version):
    key,feed=row['id'],row['feed']
    if feed not in ('Cricsheet update','Cricsheet pinned') or row['reason'] or row['date']!=row['end']:raise ValueError('Scope')
    if db.execute('select 1 from games where id=?',(key,)).fetchone():return False
    total=0;diag={}
    for num in (1,2):
        m=world.replay(key,num)
        balls=m.pop('balls')
        if m['date']!=row['date'] or m['match_id']!=key:raise ValueError('Identity')
        # Store only observed outcomes. Prefix computation cannot read the event being predicted.
        for j,b in enumerate(balls):
            total+=1
            db.execute('insert into events values(?,?,?,?,?,?,?,?,?,?)',(key,num,j+1,b['batter_id'],b['bowler_id'],b['runs'],b['bat'],int(b['legal']),int(b['wicket']),pack(b)))
            if feed=='Cricsheet pinned' and j%5:continue
            trace=[];token=er.observer.set(trace)
            try:t=eg.prepare(balls[:j],m['format'],m['target'],None,*[m[k] for k in ('gender','date','competition','venue','team')],prospective=True)
            finally:er.observer.reset(token)
            if not isinstance(t,tuple):
                reason=(t or {}).get('warning','Complete')
                diag[reason]=diag.get(reason,0)+1
                continue
            p,status,cfg,pair,model=t[:5]
            votes=p['engines']
            if not p['verified'] or not model or len(trace)!=5 or [x['name'] for x in votes]!=list(eg.NAMES):raise ValueError('Vote integrity')
            if any(x['error'] or x['value']!=v['wicket'] for x,v in zip(trace,votes)):raise ValueError('Trace mismatch')
            ph=er.phase(status[1],cfg)
            prior=er.smooth(model['stats'],ph,model['rate'],200)
            info=dict(votes=votes,trace=trace,method=p['wicket_method'],state=status,target=m['target'],fit=model['n'],probs=p['probs'])
            db.execute('insert into scores values(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',(key,num,j+1,ph,status[6],pair[0],pair[2],int(status[5]),
                p['probs']['wicket'],prior,*[v['wicket'] for v in votes],pack(info)))
            if feed=='Cricsheet update' and j%24==0:windows(db,m,balls[:j],balls[j:],p,status)
    if total!=row['attempts']:raise ValueError('Attempt mismatch')
    db.execute('insert into games values(?,?,?,?,?,?,?,?,?,?,?,?)',(key,row['sha'],row['date'],row['format']+'/'+row['gender'],row['venue'],feed,row['added'],now,version,total,'',encode(diag)))
    return True

def refresh(db,now,today):
    import make_data
    version=VERSION+'/'+eg.VERSION+'/'+phase27.fingerprint()
    with world.database() as src:
        pending=[dict(x,feed='Cricsheet update') for x in src.execute("""select g.*,a.sha,a.added from games g join additions a using(id)
          where reason='' and date=end and date>? and end<? order by date,id""",(h.THROUGH,today))]
        revisions=set(x[0] for x in src.execute('select distinct id from revisions'))
        if not pending:
            with db:db.executemany("update games set blocked='Conflicting revision' where id=?",[(k,) for k in revisions])
            return dict(added=0,waiting=0)
        # Fixed, reproducible reference panel. Reused each week. Never select on outcome.
        ref=[]
        with make_data.database() as frozen:
            for fmt in ('T20','ODI'):
                for gender in ('male','female'):
                    for x in src.execute("""select * from games where reason='' and date=end and date between '2026-10-01' and ?
                      and format=? and gender=? and id not in (select id from additions) order by date desc,id limit 24""",(h.THROUGH,fmt,gender)):
                        sha=frozen.execute('select sha from records where id=?',(x['id'],)).fetchone()
                        if sha:ref.append(dict(x,feed='Cricsheet pinned',sha=sha[0],added=None))
    old=dict(db.execute('select id,sha from games'))
    revised=revisions|{x['id'] for x in pending+ref if old.get(x['id'],x['sha'])!=x['sha']}
    with db:
        db.executemany("update games set blocked='Conflicting revision' where id=?",[(k,) for k in revised])
        db.execute("update games set blocked='Model changed' where version<>? and blocked=''",(version,))
    errors=set(x[0] for x in db.execute('select game from alerts'))
    queue=sorted([x for x in ref+pending if x['id'] not in old and x['id'] not in revised],key=lambda x:x['id'] in errors)
    added=0;failed=0
    for item in queue[:144]:
        try:
            with db:
                added+=int(ingest(db,item,now,version))
                db.execute('delete from alerts where game=?',(item['id'],))
        except (IndexError,ArithmeticError,ValueError,KeyError,TypeError) as exc:
            failed+=1
            with db:db.execute('insert or replace into alerts values(?,?,?)',(item['id'],now,type(exc).__name__+' '+str(exc)[:90]))
    return dict(added=added,waiting=max(0,len(queue)-144),failed=failed,revisions=len(revised))

def profiles(db):
    # Rebuild derived rows only, excluding withdrawn matches. A team wicket is not a bowler credit.
    db.execute('delete from profiles')
    for kind,key in [('Striker','batter'),('Bowler','bowler'),('Venue','venue'),('Pair',"batter||'/'||bowler")]:
        db.execute(f"""insert into profiles select ?,cohort,{key},count(*),sum(runs),sum(y),max(day)
          from events join games on id=game where blocked='' and ({key}) is not null group by cohort,{key}""",(kind,))
    return dict(db.execute('select kind,count(*) from profiles group by kind'))
