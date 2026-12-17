"""Cricsheet prior-only form. Rankings here are local volume ranks, never ICC ratings."""
from collections import defaultdict,Counter
from functools import lru_cache
from datetime import date,timedelta
import math,statistics
import world
from ledger28 import pack,unpack,digest
from selection28 import metrics,tune,blend
CREDIT={'bowled','caught','caught and bowled','lbw','stumped','hit wicket'}
def init(db):
    db.execute("""create table if not exists form28(game text,role text,pid text,other text,features blob,
       primary key(game,role,pid,other)) without rowid""")
    db.execute("""create table if not exists ranks28(day text,gender text,format text,pid text,
       runs int,wickets int,bat_rank int,bowl_rank int,primary key(day,gender,format,pid)) without rowid""")

def window(rows,role):
    field='b' if role=='bat' else 'legal'
    use=[r for r in rows if r[field]>0 or (r['outs'] if role=='bat' else r['attempts'])][:5]
    return dict(n=len(use),balls=sum(r[field] for r in use),runs=sum(r['r' if role=='bat' else 'conceded'] for r in use),
       outs=sum(r['outs' if role=='bat' else 'wkts'] for r in use),dots=sum(r['bounds' if role=='bat' else 'dots'] for r in use),
       sources=[[r['id'],r['end']] for r in use])
@lru_cache(96)
def pairs(key):
    obj=world.raw(key);ids=obj['info']['registry']['people']
    data=defaultdict(lambda:[0,0,0,0])
    for inn in obj['innings']:
        if inn.get('super_over'):continue
        for over in inn.get('overs',[]):
            for d in over['deliveries']:
                row=data[ids.get(d['batter']),ids.get(d['bowler'])]
                row[0]+=1;row[1]+=int(not d.get('extras',{}).get('wides'));row[2]+=d['runs']['batter']
                row[3]+=sum(w['kind'] in CREDIT and w['player_out']==d['batter'] for w in d.get('wickets',[]))
    return dict(data)
def direct(bat,bowl,a,b):
    faced={x['id'] for x in bowl if x['attempts']}
    row=dict(attempts=0,balls=0,runs=0,outs=0,sources=[])
    games=[g for g in bat if g['id'] in faced and g['b']>0][:20]
    for g in games:
        hit=pairs(g['id']).get((a,b))
        if hit:
            for k,n in zip(('attempts','balls','runs','outs'),hit):row[k]+=n
            row['sources'].append([g['id'],g['end']])
    return row
def rank_for(src,stamp,gender,fmt):
    # One year of completed matches. Equal totals share rank, no artificial points.
    start=(date.fromisoformat(stamp)-timedelta(days=365)).isoformat()
    return list(src.execute("""with x as (select pid,sum(r) as rs,sum(wkts) as ws from stats join games using(id)
       where end>=? and end<? and format=? and gender=? and id not in (select id from revisions)
       group by pid) select pid,rs,ws,case when rs>0 then rank() over(order by rs desc) end,
       case when ws>0 then rank() over(order by ws desc) end from x""",(start,stamp,fmt,gender)))

def running_ranks(db,src):
    days=defaultdict(set)
    for day,group,feed in db.execute("select distinct day,cohort,feed from games where blocked=''"):
        fmt,sex=group.split('/')
        for kind in (('ODI','Test','T20') if feed=='Cricsheet update' else (fmt,)):
            if not db.execute('select 1 from ranks28 where day=? and gender=? and format=? limit 1',(day,sex,kind)).fetchone():
                days[sex,kind].add(day)
    from datetime import datetime,timezone
    today=datetime.now(timezone.utc).date().isoformat()
    for sex in ('male','female'):
        for fmt in ('ODI','Test','T20'):
            if not db.execute("select 1 from ranks28 where day=? and gender=? and format=? limit 1",(today,sex,fmt)).fetchone():
                days[sex,fmt].add(today)
    from collections import deque
    for (sex,fmt),cuts in days.items():
        lo=(date.fromisoformat(min(cuts))-timedelta(days=365)).isoformat()
        events=iter(src.execute('''select end,pid,r,wkts from stats join games using(id) where gender=? and format=?
           and end>=? and end<? and id not in(select id from revisions) order by end''',(sex,fmt,lo,max(cuts))))
        head=next(events,None);active=deque()
        runs=Counter();wk=Counter()
        def ranks(x):
            d={}
            for i,v in enumerate(sorted(x.values(),reverse=True),1):
                if v:d.setdefault(v,i)
            return d
        for stamp in sorted(cuts):
            while head and head[0]<stamp:
                _,p,r,w=head;active.append(head);runs[p]+=r;wk[p]+=w;head=next(events,None)
            lo=(date.fromisoformat(stamp)-timedelta(days=365)).isoformat()
            while active and active[0][0]<lo:
                _,p,r,w=active.popleft();runs[p]-=r;wk[p]-=w
            a,b=ranks(runs),ranks(wk)
            db.executemany('insert into ranks28 values(?,?,?,?,?,?,?,?)',((stamp,sex,fmt,p,runs[p],wk[p],a.get(runs[p]),b.get(wk[p]))
               for p in runs if runs[p] or wk[p]))

def update(db):
    init(db)
    stale=set()
    with world.database() as src:
        src.execute('begin')
        changed=list(src.execute('select distinct id from revisions'))
        # Invalidate cached joins if any contributing result was disputed or arrived late.
        stamp=digest([sorted(x[0] for x in changed),[tuple(x) for x in src.execute('select id,sha from additions order by id')]])
        past=db.execute("select detail from jobs where name='profile snapshot'").fetchone()
        if not past or stamp!=past[0]:
            if past:
                before=db.execute("select stamp from jobs where name='profile snapshot'").fetchone()[0]
                earliest=src.execute("""select min(end) from games where id in (select id from revisions where noticed>=?
                     union select id from additions where added>=?)""",(before,before)).fetchone()[0] or ''
                db.execute('delete from form28 where game in(select id from games where day>?)',(earliest,))
                db.execute('delete from ranks28 where day>?',(earliest,))
            pairs.cache_clear()
        for g in db.execute("select * from games where blocked='' and not exists(select 1 from form28 where game=id) order by day"):
            fmt,gender=g['cohort'].split('/')
            if fmt not in ('ODI','T20','Test','List A','Hundred'):continue
            people=list(db.execute('select distinct striker,arm from scores where game=? and free=0',(g['id'],)))
            ids={p for pair in people for p in pair if p}
            if g['feed']=='Cricsheet update':
                raw=world.raw(g['id'])['info']
                ids.update(raw['registry']['people'][name] for side in raw.get('players',{}).values() for name in side if name in raw['registry']['people'])
            prior={}
            def save(role,a,b,o):
                if any(day>=g['day'] for _,day in o['sources']):raise ValueError('Future form')
                db.execute('insert into form28 values(?,?,?,?,?)',(g['id'],role,a,b,pack(o)))
            for pid in ids:
                prior[pid]=list(src.execute("""select stats.*,end from stats join games using(id)
                    where pid=? and format=? and gender=? and end<? and id not in(select id from revisions)
                    order by end desc,id desc""",(pid,fmt,gender,g['day'])))
                for role in ('bat','bowl'):save(role,pid,'',window(prior[pid],role))
            for a,b in people:
                if a and b:save('pair',a,b,direct(prior[a],prior[b],a,b))
        import time
        running_ranks(db,src)
        db.execute("insert or replace into jobs values('profile snapshot',?,'OK',?)",(time.time(),stamp))
    return db.execute('select count(*) from form28').fetchone()[0]

def raw_features(r,features):
    x=[]
    for k in [('bat',r['striker'],''),('bowl',r['arm'],''),('pair',r['striker'],r['arm'])]:
        o=features.get(k);n=o['balls'] if o else 0
        x.extend([math.log1p(n),o['runs']/n if n else None,o['outs']/n if n else None])
    return x
def attach(db,rows):
    last=None
    for r in rows:
        if r['game']!=last:
            last=r['game']
            f={(a,b,c):unpack(o) for a,b,c,o in db.execute('select role,pid,other,features from form28 where game=?',(last,))}
            fmt,gender=r['cohort'].split('/')
            ranks={p:(b,w) for p,b,w in db.execute('select pid,bat_rank,bowl_rank from ranks28 where day=? and gender=? and format=?',(r['day'],gender,fmt))}
        r['form']=raw_features(r,f)
        for idx,pid in enumerate((r['striker'],r['arm'])):
            rank=ranks.get(pid,(None,None))[idx]
            r['form'].append(math.log(rank) if rank else None)
def learn(db,parts):
    # Penalized logistic regression around a fixed champion log-odds offset. No team labels or future outcomes.
    fit,cal,test=parts
    for part in parts:attach(db,part)
    avg=[];sd=[]
    for v in zip(*(r['form'] for r in fit)):
        observed=[x for x in v if x!=None] or [0]
        avg.append(statistics.mean(observed));sd.append(statistics.pstdev(observed) or 1.)
    def vec(r):
        return [max(-4.,min(4.,(x-a)/s)) if x!=None else 0. for x,a,s in zip(r['form'],avg,sd)]
    def prob(p,x,w):
        p=min(1-1e-9,max(1e-9,p))
        return 1/(1+math.exp(max(-32.,min(32.,math.log((1-p)/p)-math.sumprod(x,w)))))
    scaled=[(r['base'],vec(r),r['y']) for r in fit]
    result={};models={}
    for name,cols in [('Recent form',range(6)),('Direct matchup',range(6,9)),('Form + matchup',range(9)),('Local ranks',range(9,11)),('Form + matchup + ranks',range(11))]:
        # Conservative fixed iteration cap, convex penalty. Calibration may set the learned coefficient to zero.
        v=[0.]*11
        step=1/(32+sum(sum(x[j]**2 for j in cols) for _,x,_ in scaled)/4)
        for _ in range(48):
            grad=[32*a for a in v]
            for p,x,y in scaled:
                err=prob(p,x,v)-y
                for j in cols:grad[j]+=err*x[j]
            for j in cols:v[j]-=step*grad[j]
        def raw(r):return prob(r['base'],vec(r),v)
        w=tune((raw(r),r) for r in cal)
        pred=[blend(r,raw(r),w) for r in test]
        models[name]=dict(means=avg,sd=sd,coeff=v,mix=w)
        result[name]=dict(raw=metrics((raw(r),r['y']) for r in test),calibrated=metrics((p,r['y']) for p,r in zip(pred,test)),mix=w)
    return models,dict(candidates=result,bat=sum(r['form'][0]>0 for r in test),bowl=sum(r['form'][3]>0 for r in test),
        pair=sum(r['form'][6]>0 for r in test))
