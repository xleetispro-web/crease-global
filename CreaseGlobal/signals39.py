"""Completed-book projections for the permanent learning supervisor.

The scorebook and people table remain the authoritative event and player logs.
These summaries are descriptive. They are NEVER same-game numerical inputs.
A game revision gets a new book id. A replay can also select the ledger clock.
"""
import collections as co
import datetime as dt
import json
import math
import re
import time
import archive29 as ar
import memory37 as m
import owner38 as owner
import timeline38 as tl
from memory37 import check

REV='signals39/1'
WORKERS=(1,2,3,4,5,6,11,12,13,16)
PRESSURE=('attempts','runs','wickets','boundaries','dots')
DUEL=('attempts','credited_wickets','bat_runs','dots','boundaries','legal','odd_bat_runs')
STAND=('a','b','start','attempts','legal','runs','boundaries','dots','odd_bat_runs',
       'first_six_runs','first_six_legal','after_wicket','observed_switches')
STATE=('attempts','legal','runs','wickets','dots','boundaries','last_12_attempts',
       'last_12_runs','last_12_dots','last_12_boundaries','last_12_wickets','last_attempt')


def init(c):
    c.execute('''create table if not exists signals39(
        id integer primary key, rev text not null, at real not null,
        sha text not null, body blob not null)''')


def _rules(c,key):
    if c.execute("select 1 from sqlite_master where type='table' and name='league39'").fetchone():
        rec=c.execute("select rules,target,reason from league39 where id=?",(key,)).fetchone()
        if rec:
            value=json.loads(rec[0])
            if rec[2] not in ('','No named event'):return {}
            value['inferred']=rec[1]
            return value
    return {}


def _item(data,key,i,default):
    rows=data.get(key) or ()
    return (rows[i-1] or default) if 0<i<=len(rows) else default


def _limits(info,i):
    # Only use the original target when explicitly supported. Revised targets
    # lack an announcement clock and cannot be back-projected into a chase.
    if info.get('revised') is not False:return None,None,None
    limit=info.get('limit')
    if not isinstance(limit,int) or limit<=0:return None,None,None
    spans=_item(info,'spans',i,[])
    pp=next((v[1] for v,k in zip(spans,_item(info,'powerplays',i,[]))
             if v and v[0]==1 and v[1]>0 and k.get('type')=='mandatory'),None)
    t=_item(info,'targets',i,{})
    if i==1:return limit,None,pp
    target=t.get('runs',info.get('inferred'))
    if i!=2 or not isinstance(target,int) or target<1:return None,None,pp
    if t.get('overs') is not None and float(t['overs'])*info.get('unit',0)!=limit:return None,None,pp
    return limit,target,pp


def _state(states):
    out={}
    for pid,values in states.items():
        last=values[-12:]
        out[pid]=[len(values),sum(x[1] for x in values),sum(x[2] for x in values),
                  sum(x[3] for x in values),sum(x[4] for x in values),sum(x[5] for x in values),
                  len(last),sum(x[2] for x in last),sum(x[4] for x in last),
                  sum(x[5] for x in last),sum(x[3] for x in last),last[-1][0]]
    return out


def _build(frames,rules,complete,venue):
    frames_out=[];counts=dict.fromkeys(WORKERS,0)
    for seq,frame in enumerate(frames,1):
        side,total,legal,outs,balls=frame[:5]
        i=frame[5] if len(frame)>5 else seq
        limit,target,pp=_limits(rules,i) if complete else (None,None,None)
        if limit and legal>limit:limit=target=pp=None
        unit=rules.get('unit')
        orders={};spells=[];stands=[];duels={};pressure={}
        attack=co.defaultdict(list);defence=co.defaultdict(list)
        n=runs=lost=dots=boundaries=0
        previous=bowler=None
        previous_wicket=previous_boundary=False
        for j,(a,p,z,ok,v,y,wide,nb,kind,victim,bound) in enumerate(balls,1):
            wicket=bool(kind)
            # Independent prefix channels. All conditions here are measured
            # BEFORE the delivery, including wides and no-balls as attempts.
            if limit and n<limit:
                left=limit-n
                phase='opening restriction' if pp and j<=pp else (
                    'first third' if n*3<limit else 'final third' if left*3<=limit else 'middle third')
                rate=('need <= 1 per ball' if target-runs<=left else
                      'need > 2 per ball' if target-runs>left*2 else 'need 1 to 2 per ball') if target and runs<target else None
            else:
                phase='attempt '+('1-60' if j<=60 else '61-240' if j<=240 else '241+')
                rate=None
            tags=(phase,'wickets down '+str(min(lost,9)), 'dot chain '+('4+' if dots>=4 else str(dots)),
                  'after boundary' if previous_boundary else None,
                  'after wicket' if previous_wicket else None,rate)
            for tag in tags:
                if tag is None:continue
                b=pressure.get(tag)
                if b is None:b=pressure[tag]=[0,0,0,0,0]
                b[0]+=1;b[1]+=y;b[2]+=wicket;b[3]+=bound or 0;b[4]+=y==0
            if complete:
                credit=kind in m.CREDIT
                orders.setdefault(a,len(orders)+1)
                if p:orders.setdefault(p,len(orders)+1)
                if z!=bowler:
                    spells.append([z,j,n,0,0,0,0])
                    bowler=z
                spell=spells[-1]
                spell[3]+=ok;spell[4]+=v+wide+nb;spell[5]+=credit;spell[6]+=1
                if p:
                    if (not stands or previous_wicket or
                        not ((a==stand[0] and p==stand[1]) or (a==stand[1] and p==stand[0]))):
                        stand=[a,p,j,0,0,0,0,0,0,0,0,int(previous_wicket),0]
                        stands.append(stand)
                    elif previous!=a:stand[12]+=1
                    if stand[4]<6:stand[9]+=y;stand[10]+=ok
                    stand[3]+=1;stand[4]+=ok;stand[5]+=y;stand[6]+=bound
                    stand[7]+=y==0;stand[8]+=v%2
                    counts[13]+=1
                pair=(a,z);d=duels.get(pair)
                if d is None:d=duels[pair]=[0,0,0,0,0,0,0]
                d[0]+=1;d[1]+=credit and victim==a;d[2]+=v;d[3]+=y==0
                d[4]+=bound;d[5]+=ok;d[6]+=v%2
                attack[a].append((j,ok,v,victim==a,y==0,bound))
                defence[z].append((j,ok,v+wide+nb,credit,y==0,bound))
                previous=a
            previous_boundary=bound
            previous_wicket=wicket
            dots=dots+1 if y==0 else 0
            n+=ok;runs+=y;lost+=wicket;boundaries+=bound or 0
        check((runs,n,lost)==(total,legal,outs),'Signals frame mismatch')
        count=len(balls)
        counts[11]+=count
        if venue:counts[6]+=count
        if complete:
            for k in (1,2,3,4,5,16):counts[k]+=count
            if side:counts[12]+=count
        elif count:
            # Owner imports name both players but only carry team runs and
            # team dismissals. Never impute individual runs or wicket credit.
            for b in pressure.values():b[3]=None
        frames_out.append(dict(i=i,team=side,runs=runs,legal=n,outs=lost,
            boundaries=boundaries if complete else None,limit=limit,target=target,unit=unit,opening=pp,
            order=orders,spells=spells,stands=stands,pressure=pressure,
            pairs=[[a,z,*v] for (a,z),v in duels.items()],bat=_state(attack),bowl=_state(defence)))
    return frames_out,counts


def ingest(c,book,decoded):
    """Process once per immutable version, inside the supervisor transaction."""
    key=book['id']
    old=c.execute("select rev,sha,body from signals39 where id=?",(key,)).fetchone()
    if old and old[0]==REV:
        check(ar.digest(old[2])==old[1],'Signal integrity')
        return dict.fromkeys(WORKERS,0)
    complete=book['provider']=='Cricsheet'
    rules=_rules(c,key) if complete else {}
    result,counts=_build(decoded,rules,complete,bool(book['site']))
    check(counts[11]==book['n'],'Signals count mismatch')
    raw=ar.pack(dict(version=book['version'],frames=result))
    c.execute('insert or replace into signals39 values(?,?,?,?,?)',(key,REV,time.time(),ar.digest(raw),raw))
    return counts


def unpack(row):
    check(row['rev']==REV and ar.digest(row['body'])==row['sha'],'Signal integrity')
    payload=ar.unpack(row['body'])
    check(payload['version']==row['version'],'Signal version mismatch')
    return payload['frames']


def live(rows,through,batter,bowler):
    """Read a compact verified prefix (count of attempts already observed).
    This helper never writes a feed or exposes observations from later attempts.
    It leaves the next player unknown unless supplied by the caller.
    """
    check(type(through) is int and 0<=through<=len(rows))
    bat=[];arm=[];recent=[];dots=0
    for j in range(through):
        a,_,z,ok,v,r,wd,nb,kind,victim,bound=rows[j]
        check(v is not None and wd is not None and nb is not None and bound is not None,
              'Missing individual performance columns')
        if a==batter:bat.append((j+1,ok,v,victim==a,r==0,bound))
        if z==bowler:arm.append((j+1,ok,v+wd+nb,kind in m.CREDIT,r==0,bound))
        dots=dots+1 if r==0 else 0
        recent.append((r,int(bool(kind)),bound))
    def view(pid,seq):
        return dict(zip(STATE,_state({pid:seq})[pid])) if seq else None
    return dict(through=through,bat=view(batter,bat),bowl=view(bowler,arm),
                dots=dots,last_six_attempts=recent[-6:])


def _drift(series):
    """Two non-overlapping windows with whole-match robust uncertainty.
    These descriptive flags are for review. They do not select a model.
    """
    def summarize(data):
        n=sum(v for v,r in data)
        mean=sum(r for v,r in data)/n
        var=sum((r-v*mean)**2 for v,r in data)/(n*n)*len(data)/(len(data)-1)
        return n,mean,var
    if len(series)<20:return dict(state='Insufficient')
    then=series[:-10];now=series[-10:]
    n,u,v=summarize(then)
    k,x,y=summarize(now)
    if min(n,k)<120 or v+y<=0:return dict(state='Insufficient')
    agreement=all((summarize(t)[1]-u)*(x-u)>0 for t in (now[:5],now[5:]))
    z=(x-u)/math.sqrt(v+y)
    state=('Rising' if z>0 else 'Falling') if abs(z)>3 and agreement else 'Unclear'
    return dict(previous=u,last10=x,z=z,state=state,attempts=[n,k])


def _summary(seq,player,other,day,league):
    roles={'bat':[],'bowl':[]};ties=[];pressure=co.defaultdict(lambda:[0]*len(PRESSURE))
    flags=co.defaultdict(list)
    strategy=[];stands=[];by_partner=co.defaultdict(lambda:[0]*5);recent=[];pair_totals=[0]*len(DUEL)
    prior_slot={};prior_order={}
    splits=co.defaultdict(lambda:co.defaultdict(lambda:[0]*7))
    for rec in seq:
        d=tl.ordinal(rec['end']);s=json.loads(rec['stats'])
        for role,k,w,r,fields in (
            ('bat',s[0],s[5],s[2],dict(scoring=s[2],boundary=s[3],dot=s[4],ones_threes=s[6])),
            ('bowl',s[8],s[11],s[10],dict(cost=s[10],dot=s[12],illegal=s[13],boundary=s[15]))):
            if k:
                roles[role].append((d,k,w,r))
                for field,a in fields.items():flags[role+'_'+field].append((k,a))
        common=dict(game=rec['game'],end=rec['end'],site=rec['site'],league=rec['comp'])
        n=w=r=0
        frames=unpack(rec)
        teams={f['team'] for f in frames if f['team']}
        for frame in frames:
            common['inning']=frame['i']
            if other:
                for a,z,*v in frame['pairs']:
                    if a==player and z==other:
                        n+=v[0];w+=v[1];r+=v[2]
                        for k,x in enumerate(v):pair_totals[k]+=x
            pos=frame['order'].get(player)
            spells=[sp for sp in frame['spells'] if sp[0]==player]
            for role in roles:
                if player in frame[role]:
                    values=frame[role][player]
                    recent.append(dict(common,role=role,state=dict(zip(STATE,values))))
                    comp=rec['comp']
                    if comp and comp!='-' and (not league or comp==league):
                        team=frame['team']
                        opponent=(team if role=='bowl' else
                                  next(iter(teams-{team})) if len(teams)==2 and team in teams else None)
                        if role=='bat':
                            slot='Opening pair' if pos<=2 else '3–5' if pos<=5 else '6–8' if pos<=8 else '9+'
                        else:
                            slot='First bowler' if spells[0][1]==1 else 'Change bowler'
                        for dimension,key in [('league',comp),('opposition',opponent),
                                              ('role',slot),('venue',rec['site'])]:
                            if key is None:continue
                            t=splits[dimension][comp,role,key]
                            t[0]+=1
                            for index,val in enumerate(values[:6],1):t[index]+=val
            if pos or spells:
                team=frame['team']
                previous=prior_slot.get(team) if pos else None
                order=set(frame['order'])
                prior=prior_order.get(team)
                strategy.append(dict(common,batting_team=team,observed_slot=pos,
                    previous_slot=previous,bowling_turns=len(spells),
                    first_bowling_attempt=spells[0][1] if spells else None,
                    opening_through_attempt=frame['opening'],
                    opening_bowling_turns=sum(v[1]<=frame['opening'] for v in spells) if frame['opening'] else None,
                    observed_order=sorted(frame['order'],key=frame['order'].get),
                    added_batters=sorted(order-prior) if prior else None,
                    absent_batters=sorted(prior-order) if prior else None,
                    bowling_order=[v[0] for v in frame['spells']]))
                if pos:prior_slot[team]=pos
                prior_order[team]=order
                # Team-level conditions in innings involving this player.
                for tag,values in frame['pressure'].items():
                    total=pressure[tag]
                    for idx,value in enumerate(values):total[idx]+=value
            for stand in frame['stands']:
                if player not in stand[:2]:continue
                partner=stand[1] if stand[0]==player else stand[0]
                stands.append(dict(common,**dict(zip(STAND,stand))))
                vals=by_partner[partner]
                for idx,x in enumerate((1,stand[4],stand[5],stand[8],stand[11])):vals[idx]+=x
        if n:ties.append((d,n,w,r))
    pairs=sorted(by_partner.items(),key=lambda item:-item[1][1])[:12]
    # Keep the owner response bounded for multi-decade careers. A specific
    # competition can be requested without disturbing the all-format totals.
    role_splits={name:[[*k,*v] for k,v in sorted(data.items(),key=lambda p:-p[1][1])[:50]]
                 for name,data in splits.items()}
    return dict(games=len(seq),form={role:owner.summarize(v,day) for role,v in roles.items()},
                evolution={role:tl.classify(v,role) for role,v in roles.items()},
                drift={k:_drift(v) for k,v in flags.items()},
                pair=owner.summarize(ties,day) if other else None,
                pair_change=owner.delta(ties,day) if other else None,
                matchup=dict(zip(DUEL,pair_totals)) if other else None,
                recent=recent[-6:],tactics=strategy[-6:],partnerships=stands[-8:],
                splits=role_splits,split_totals={k:len(v) for k,v in splits.items()},
                partners=[dict(partner=p,stands=v[0],legal=v[1],runs=v[2],odd_bat_runs=v[3],
                               starts_after_wicket=v[4]) for p,v in pairs],
                pressure={tag:dict(zip(PRESSURE,total)) for tag,total in pressure.items()},
                pressure_scope='Whole innings where player appeared. Dot chains capped at 4+.',
                latest=dict(game=seq[-1]['game'],version=seq[-1]['version'],received=seq[-1]['received'],
                            available=seq[-1]['at'],end=seq[-1]['end']))


def report(c,pid,other,day,g=None,clock=None,league=None):
    """Completed books strictly before day. Optional receipt and calculation cutoff.
    Debuts, withdrawals, revisions and incomplete processing can all yield no rows.
    """
    for code in (pid,other or pid):check(type(code) is str and re.fullmatch('[0-9a-f]{8}',code))
    check(other!=pid and dt.date.fromisoformat(day).isoformat()==day)
    check(g is None or type(g) is str and len(g)<=32)
    check(league is None or type(league) is str and len(league)<=200)
    now=time.time()
    if clock is None:clock=now
    check(type(clock) in (int,float) and 0<clock<=now+1 and math.isfinite(clock))
    groups=co.defaultdict(list)
    for row in c.execute("""select p.stats,b.g,b.game,b.end,b.site,b.comp,b.received,b.version,s.*
       from people p cross join books b on b.id=p.id cross join signals39 s on s.id=b.id
       where p.pid=? and (? is null or b.g=?) and b.end<? and b.provider='Cricsheet' and s.rev=?
         and b.received<=? and s.at<=?
         and b.id=(select after from revisions r where r.game=b.game and r.stamp<=? order by r.id desc limit 1)
       order by b.end,b.game""",(pid,g,g,day,REV,clock,clock,clock)):
        groups[row['g']].append(row)
    return dict(pid=pid,other=other,day=day,clock=clock,
                columns=['window','games','attempts','dismissals','runs','runs_per_attempt','dismissals_per_100'],
                split_columns=['league','role','group','innings',*STATE[:6]],
                split_scope='Top 50 groups by attempts. Striker dismissals and credited bowling wickets. Observed batting order only.',
                split_league=league,
                formats={key:_summary(seq,pid,other,day,league) for key,seq in groups.items()})
