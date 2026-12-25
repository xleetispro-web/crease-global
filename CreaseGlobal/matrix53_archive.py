"""Incremental private evidence on the laptop. Reads only explicitly supplied, local Cricsheet data."""
from collections import defaultdict,Counter
from contextlib import closing
from datetime import datetime,date,timezone
from pathlib import Path
import json,sqlite3,time,hashlib,re
import archive29,identity46
from pulse_archive38 import CREDIT, RULE, phase

REV='cgim-53.1'
SCHEMA="""
CREATE TABLE IF NOT EXISTS meta(name text PRIMARY KEY,value text);
CREATE TABLE IF NOT EXISTS game(id text PRIMARY KEY,sha text,day text,available text,fmt text,gender text,scope text,
 league text,season text,venue text,team1 text,team2 text,result text,toss text,attempts integer,hold text,source_rev integer,summary blob);
CREATE TABLE IF NOT EXISTS person(pid text,id text,team text,alias text,stats blob,PRIMARY KEY(pid,id)) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS roster ON person(id);
CREATE TABLE IF NOT EXISTS pair(bat text,bowl text,id text,stage text,attempts int,runs int,dots int,bounds int,outs int,legal int,
 PRIMARY KEY(bat,bowl,id,stage)) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS pair_game ON pair(id);
CREATE INDEX IF NOT EXISTS gamescope ON game(fmt,gender,scope,available);
"""
def read(path):
    uri=Path(path).resolve().as_uri()+'?mode=ro'
    db=sqlite3.connect(uri,uri=True,timeout=5)
    db.row_factory=sqlite3.Row
    db.execute('pragma query_only=on')
    db.execute('pragma trusted_schema=off')
    return closing(db)

def inspect_game(g,obj,seen):
    info=obj['info']
    parts,sig,gaps,unknown,reason=archive29.examine(g,obj)
    if sig in seen:return 'duplicate',None
    if reason:return reason,None
    if unknown:return 'unresolved participant',None
    players={};ids=info.get('registry',{}).get('people',{})
    for team,squad in info.get('players',{}).items():
        for name in squad:
            pid=ids.get(name)
            # Only identity46's pinned homonym overlays may use a strictly game-local ID.
            # It can never become an eligible cross-match player in matrix53.identity.
            reviewed_local=g['id'] in identity46.DUAL and pid in {f"local:{g['id']}:1",f"local:{g['id']}:2"}
            if not pid or pid in players or not (re.fullmatch('[0-9a-f]{8}',pid) or reviewed_local):return 'unresolved roster',None
            players[pid]=(team,name,Counter())
    if not players:return 'no roster',None
    fmt=g['format']
    details=[];pairs=defaultdict(lambda:[0]*6)
    for idx,(total,balls,_) in enumerate(parts):
        team,score,wickets,legal,*_=total
        n=0;order=[];stages=defaultdict(Counter);last={};runs=0
        for x in balls:
            a,b,z=x['batter_id'],x['bowler_id'],x['non_striker_id']
            if (not all(uid in players for uid in (a,z,b)) or a==z or players[a][0]!=team or
                    players[z][0]!=team or players[b][0]==team):return 'roster conflict',None
            f=phase(fmt,n) if fmt in RULE else 'other'
            for uid in (a,z):
                if uid not in order:
                    order.append(uid)
                    p=players[uid][2];p['position'+str(idx+1)]=len(order)
                    p['opener' if len(order)<3 else 'middleOrder' if len(order)<6 else 'lateOrder']+=1
            bat=players[a][2];bowl=players[b][2];ok=int(x['legal']);face=int(not x['wide'])
            credit=int(x['dismissal'] in CREDIT)
            out=ids.get(x['player_out'])
            if out in players:players[out][2]['outs']+=1
            bat['balls']+=face;bat['runs']+=x['bat'];bat['dots']+=int(face and not x['bat'])
            bat['boundaries']+=int(x['boundary'])
            bat[f+'Balls']+=face;bat[f+'Runs']+=x['bat']
            if idx==1 and fmt in RULE:
                bat['chaseBalls']+=face;bat['chaseRuns']+=x['bat']
                if (parts[0][0][1]+1-runs)*RULE[fmt][0]>(parts[0][0][1]+1)*(RULE[fmt][0]-n):
                    bat['behindBalls']+=face;bat['behindRuns']+=x['bat']
            cost=x['bat']+x['wide']+x['noball']
            bowl['legal']+=ok;bowl['attempts']+=1;bowl['cost']+=cost;bowl['extras']+=x['wide']+x['noball']
            bowl['wickets']+=credit;bowl['dotBalls']+=int(ok and not x['runs'])
            bowl[f+'Cost']+=cost;bowl[f+'Legal']+=ok;bowl[f+'Wickets']+=credit
            u=n//info['balls_per_over']
            if b not in last or u-last[b]>2:bowl['spells']+=1
            last[b]=u
            pv=pairs[a,b,f];pv[0]+=1;pv[1]+=x['bat'];pv[2]+=int(ok and not x['runs'])
            pv[3]+=int(x['boundary']);pv[4]+=credit;pv[5]+=ok
            st=stages[f];st['attempts']+=1;st['runs']+=x['bat'];st['legal']+=ok;st['lost']+=x['wicket']
            st['credit']+=credit;st['dots']+=int(ok and not x['runs']);st['boundaries']+=int(x['boundary'])
            n+=ok;runs+=x['runs']
        details.append(dict(team=team,score=score,legal=legal,lost=wickets,phase=stages))
    for inn in obj['innings']:
        for over in inn.get('overs',[]):
            for x in over.get('deliveries',[]):
                for w in x.get('wickets',[]):
                    for f in w.get('fielders',[]):
                        k=ids.get(f.get('name'))
                        if k in players:players[k][2]['fieldingCredits']+=1
    seen.add(sig)
    return '',(players,pairs,details,sig)

def index(root,path,seconds=480):
    root=Path(root);path=Path(path)
    if (root/'private/server35.flag').exists() or path.resolve().is_relative_to(root.resolve()):
        raise ValueError('Use a separate laptop research folder')
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.is_symlink() or (path.exists() and path.stat().st_nlink!=1):raise ValueError('Unsafe matrix destination')
    start=time.monotonic()
    with read(root/'private/library.db') as c, read(root/'deliveries.sqlite') as raw,closing(sqlite3.connect(path)) as db:
        c.execute('begin')
        db.executescript(SCHEMA)
        db.execute('pragma cache_size=-49152')
        db.execute('pragma trusted_schema=off')
        meta=dict(db.execute('select * from meta'))
        if meta.get('version',REV)!=REV:raise ValueError('Build a separate matrix version')
        changed={k for k, in c.execute('select distinct id from revisions')}
        corrections=identity46.overlays(c,raw)
        pins=dict(raw.execute('select id,sha from records'))
        added={}
        for k,sha,t in c.execute('select id,sha,added from additions'):
            pins.setdefault(k,sha);added[k]=datetime.fromtimestamp(t,timezone.utc).date().isoformat()
        pins.update({k:x[1] for k,x in corrections.items()})
        rows=list(c.execute('select * from games order by date,id'))
        eligible={g['id']:pins.get(g['id']) for g in rows if (g['id'] not in changed or g['id'] in corrections) and g['id'] in pins}
        known={};seen=set()
        with db:
            db.executemany('insert or replace into meta values(?,?)',[('version',REV),('ready','0')])
            for k,sha,packet,hold in db.execute('select id,sha,summary,hold from game').fetchall():
                if eligible.get(k)!=sha or (k in corrections and hold=='unresolved roster'):
                    for table in ('game','person','pair'):db.execute('delete from '+table+' where id=?',(k,))
                else:
                    known[k]=sha
                    if packet:seen.add(archive29.unpack(packet)['sig'])
        n=0
        for g in rows:
            k=g['id']
            if k in known or k not in eligible:continue
            sha,obj=corrections[k][1:] if k in corrections else archive29.source(c,raw,k)
            if sha!=eligible[k]:raise ValueError('Pinned source changed')
            meta=obj['meta'];info=obj['info']
            available=max(g['end'],date.fromisoformat(meta['created']).isoformat(),added.get(k,''),identity46.REVIEW_DAY if k in corrections else '')
            try:reason,values=inspect_game(g,obj,seen)
            except (ValueError,KeyError,TypeError,IndexError):reason,values='source mismatch',None
            packet=None
            if values:
                persons,pairs,innings,sig=values
                packet=archive29.pack(dict(innings=innings,sig=sig))
                db.executemany('insert into person values(?,?,?,?,?)',((pid,k,t,name,archive29.pack(st))for pid,(t,name,st) in persons.items()))
                db.executemany('insert into pair values(?,?,?,?,?,?,?,?,?,?)',((a,b,k,f,*v)for (a,b,f),v in pairs.items()))
            db.execute('insert into game values(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                 (k,sha,g['date'],available,g['format'],g['gender'],g['scope'],g['competition'],str(info.get('season','')),g['vid'],
                  g['team1'],g['team2'],g['result'],g['toss'],g['attempts'],reason,int(meta.get('revision',0)),packet))
            n+=1
            if n%100==0:
                db.commit()
                if n%1000==0:print('matrix',n,'new, seconds',round(time.monotonic()-start,1),flush=True)
                if time.monotonic()-start>=seconds:return dict(ready=False,indexed=n)
        with db:
            db.executemany('insert or replace into meta values(?,?)',[('ready','1'),('sourceSet',hashlib.sha256(json.dumps(sorted(eligible.items())).encode()).hexdigest())])
        return dict(ready=True,indexed=n,total=len(eligible),seconds=round(time.monotonic()-start,2),
                    sourceSet=db.execute("select value from meta where name='sourceSet'").fetchone()[0],unresolved=len(rows)-len(eligible),latency='Archive availability proxy. Revisions without publication clocks require sensitivity checks.')

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument('root');p.add_argument('index');p.add_argument('--seconds',type=int,default=480)
    args=p.parse_args()
    print(json.dumps(index(args.root,args.index,args.seconds),indent=2))
