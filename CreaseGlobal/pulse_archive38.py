"""Derived chronological Cricsheet evidence. No live provider requests or account access."""
from collections import Counter,defaultdict
from contextlib import closing
from functools import lru_cache
from pathlib import Path
from datetime import date
import hashlib,json,sqlite3,time,zlib
import archive29 as archive,core,world,make_data,features29

REV='pulse-1'
# Analytic stages in legal balls, not field restriction rules.
RULE={'T20':(120,36,90,24),'ODI':(300,60,240,60)}
CREDIT={'bowled','caught','caught and bowled','lbw','stumped','hit wicket'}
def digest(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
def phase(fmt,n):
    _,p,d,_=RULE[fmt]
    return 'early' if n<p else 'middle' if n<d else 'late'
def clean(g,obj):
    parts,sig,_,missing,reason=archive.examine(g,obj)
    info=obj['info']
    L=RULE[g['format']][0]
    if reason or len(parts)!=2 or info.get('overs')!=L//6:return None,reason or 'nonstandard length'
    if any(t[3]>L or t[4] or t[5] or not bb or gap for t,bb,gap in parts):return None,'irregular'
    if any(i.get('penalty_runs') or i.get('miscounted_overs') for i in obj['innings']):return None,'adjustments'
    a,b=parts[0][0],parts[1][0]
    chase=obj['innings'][1].get('target') or {}
    if chase.get('runs')!=a[1]+1 or chase.get('overs')!=L//6:return None,'target unavailable or changed'
    if a[0]==b[0] or (a[3]<L and a[2]!=10) or (b[3]<L and b[1]<=a[1] and b[2]!=10):return None,'incomplete'
    for idx,(_,bs,_) in enumerate(parts):
        n=w=r=0
        for x in bs:
            if w>=10 or n>=L or (idx and r>a[1]):return None,'after stop'
            n+=x['legal'];r+=x['runs'];w+=x['wicket']
            x['extras']=x['runs']-x['bat']
            x['non_boundary']=not x['boundary']
    return (parts,sig,missing),''

def summarize(g,obj,checked,sha,*,matchups=False):
    parts,sig,missing=checked
    fmt=g['format'];L,p,d,cap=RULE[fmt]
    info=obj['info'];meta=obj['meta']
    available=max(g['end'],date.fromisoformat(meta['created']).isoformat())
    teams=[t[0] for t,_,_ in parts]
    duels=defaultdict(Counter)
    total,reply=[t[1] for t,_,_ in parts]
    players=defaultdict(Counter);names={};stages=[];pairs=defaultdict(Counter)
    for i,(end,bs,_) in enumerate(parts):
        n=w=r=0;checkpoints=[[0,0]];order=[];early=0;late=0;top=0
        for x in bs:
            a,b=x['batter_id'],x['bowler_id'];bat=x['bat'];legal=int(x['legal'])
            if a and a not in order:order.append(a)
            if a and order.index(a)<3:top+=bat
            if n>=d:late+=x['runs']
            if n<p:early+=x['wicket']
            state=phase(fmt,n)
            leverage=i and n>=L//2 and (total+1-r)*L >= (total+1)*(L-n)
            out=int(bool(x['wicket'] and x['player_out']==x['batter']))
            credit=int(x['dismissal'] in CREDIT)
            if a:
                names[a]=x['batter']
                st=players[a];st['side']=i+1
                if not x['wide']:
                    st['balls']+=1;st['runs']+=bat;st['dots']+=int(bat==0);st['singles']+=int(bat in (1,3))
                    st['boundaries']+=int(x['boundary']);st['outs']+=out
                    st[state+'Balls']+=1;st[state+'Runs']+=bat
                    if i:
                        st['chaseBalls']+=1;st['chaseRuns']+=bat
                        if leverage:st['pressureBalls']+=1;st['pressureRuns']+=bat
                    if n>=p and early>=2:st['rescueBalls']+=1;st['rescueRuns']+=bat
            if b:
                st=players[b];st['side']=2-i
                st['deliveries']+=1;st['legal']+=legal;st['conceded']+=bat+x['wide']+x['noball']
                st['taken']+=credit;st[state+'Legal']+=legal;st[state+'Wickets']+=credit
                st[state+'Cost']+=bat+x['wide']+x['noball']
                if i and n>=d:st['defendLegal']+=legal;st['defendCost']+=bat+x['wide']+x['noball']
            if a and b:
                row=pairs[a+':'+b];row['attempts']+=1;row['dismissals']+=credit;row['runs']+=bat
                row['legal']+=legal;row['boundaries']+=int(x['boundary']);row['dots']+=int(legal and x['runs']==0)
                if matchups:
                    duel=duels[a+':'+b+':'+state]
                    duel.update(attempts=1,runs=bat,legal=legal,balls=int(not x['wide']),
                             dots=int(legal and x['runs']==0),boundaries=int(x['boundary']),
                             dismissals=credit,cost=bat+x['wide']+x['noball'])
            n+=legal;r+=x['runs'];w+=x['wicket']
            if legal and n%6==0:checkpoints.append([r,w])
        stages.append(dict(series=checkpoints,top=top,late=late,end=[r,w,n]))
    return dict(id=g['id'],fmt=fmt,gender=g['gender'],day=g['date'],end=g['end'],available=available,
        scope=g['scope'],venue=g['vid'],competition=g['competition'],teams=teams,players=players,
        stages=stages,pairs=pairs,**({'duels':dict(duels)} if matchups else {}),names=names,missing=missing,rows=g['attempts'],sha=sha,
        revision=meta.get('revision'),sig=sig,regulation='chase' if reply>total else 'tie' if reply==total else 'defense')

def tables(db):
    db.executescript("""
    create table if not exists source(id text,sha text,ver text,day text,fmt text,gender text,n int,
        reason text,sig text,available text,packet blob,primary key(id,sha,ver));
    create index if not exists source_time on source(ver,day,id);
    create table if not exists checkpoints(step text primary key,version text,at real,info text);
    """)
def open_db(folder):
    folder=Path(folder);folder.mkdir(exist_ok=True,parents=True)
    path=folder/'pulse38.sqlite'
    if path.is_symlink() or (path.exists() and path.stat().st_nlink!=1):raise ValueError('Unsafe cache')
    c=sqlite3.connect(path,timeout=10);c.row_factory=sqlite3.Row
    c.execute('pragma trusted_schema=off');tables(c)
    return c
def log(db,step,info):
    db.execute('insert or replace into checkpoints values(?,?,?,?)',(step,REV,time.time(),json.dumps(info)));db.commit()

def scan(folder,limit=None):
    if (core.DATA/'server35.flag').exists():raise ValueError('Laptop only')
    with closing(open_db(folder)) as db,world.database() as src,make_data.database() as base:
        src.execute('begin')
        import identity46
        patches=identity46.overlays(src,base)
        bad={r[0] for r in src.execute('select distinct id from revisions')}-set(patches)
        known={(r[0],r[1]):r[2] for r in db.execute('select id,sha,sig from source where ver=?',(REV,))}
        seen=set();used=set();count=0
        for g in src.execute("select * from games where format in ('ODI','T20') order by date,id"):
            gid=g['id']
            row=base.execute('select sha from records where id=?',(gid,)).fetchone() or src.execute('select sha from additions where id=?',(gid,)).fetchone()
            if not row:continue
            sha=patches[gid][1] if gid in patches else row[0];used.add((gid,sha))
            if gid in bad:
                # Keep the prior packet immutable for replay. It may no longer feed any active profile.
                used.discard((gid,sha))
                continue
            if (gid,sha) in known and gid not in bad:
                seen.add(known[gid,sha]);continue
            reason='conflicting revision';sig=available=data=None
            if gid not in bad:
                obj=patches[gid][2] if gid in patches else archive.source(src,base,gid)[1]
                try:checked,reason=clean(g,obj)
                except (ValueError,KeyError,IndexError,TypeError):checked,reason=None,'invalid source fields'
                if checked and checked[1] in seen:reason='duplicate'
                elif checked:
                    v=summarize(g,obj,checked,sha);sig=v['sig'];seen.add(sig);available=v['available']
                    if gid in patches:
                        available=v['available']=max(available,identity46.REVIEW_DAY)
                    data=archive.pack(v)
            db.execute('insert or replace into source values(?,?,?,?,?,?,?,?,?,?,?)',(gid,sha,REV,g['date'],g['format'],g['gender'],g['attempts'],reason,sig,available,data))
            count+=1
            if count%250==0:log(db,'scan-progress',{'last':gid,'processed':count})
            if limit and count>=limit:return
        db.execute('create temp table valid(id,sha,primary key(id,sha))')
        db.executemany('insert into valid values(?,?)',used)
        db.execute('create table if not exists active(id text primary key,sha text)')
        db.execute('delete from active');db.execute('insert into active select * from valid')
        db.execute('create table if not exists reviewed46(id text, original text, corrected text, primary key(id,original,corrected))')
        db.executemany('insert or ignore into reviewed46 values(?,?,?)',((k,v[0],v[1])for k,v in patches.items()))
        report=dict(reviewed=len(patches),conflicting=len(bad),archive=list(src.execute('select count(*),sum(attempts) from games').fetchone()),new=count,
           coverage=[list(r) for r in db.execute("select fmt,gender,reason,count(*),sum(n) from source join active using(id,sha) where ver=? group by 1,2,3",(REV,))])
        log(db,'archive',report)
        return report

def records(db):
    for r in db.execute("select packet from source join active using(id,sha) where ver=? and reason='' order by day,id",(REV,)):
        yield archive.unpack(r[0])
