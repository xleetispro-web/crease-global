"""Public player reports. Provider identity, verified career, and tournament totals
are separate evidence. Request handlers never enqueue, fetch, or write anything.
"""
import re,time
import roanuz66 as r
from roanuz66 import get,put,digest,key,check,add

def obj(x):return x if isinstance(x,dict) else {}
def biography(p):
    from rz_events66 import label
    bio={}
    for k,v in [('country',obj(p.get('nationality')).get('name')),
                ('role',p.get('seasonal_role')),('bat',p.get('batting_style'))]:
        text=label(v).replace('_',' ')
        if text and text.lower() not in ('unknown','none','null','na','n/a'):bio[k]=text[:64]
    bowl=obj(p.get('bowling_style'))
    style=' '.join(filter(None,(label(bowl.get(k)).replace('_',' ') for k in ('arm','pace','bowling_type'))))
    if style:bio['bowl']=style[:100]
    return bio

def participants(m,card):
    sides={p['innings']:int(p['innings'][0]=='b') for p in m.get('periods',[])
           if re.fullmatch('[ab]_[1-9][0-9]?',str(p.get('innings')))}
    extra=[set(),set()]
    for pid,items in card.get('players',{}).items():
        for line in items.values():
            for i,k in enumerate(('batting','bowling')):
                inn=obj(line.get(k)).get('innings')
                if inn in sides:extra[sides[inn]^i].add(pid)
    for inn,info in card.get('innings',{}).items():
        if inn in sides:
            for pair in info.get('partnerships',[]):extra[sides[inn]].update(pair['players'])
    return [sorted(extra[i]-extra[1-i]) for i in range(2)]

def allowed(s,t):
    return all(s.get(k) for k in ('display','forecast','transfer')) and r.allowed(s,t) and r.active_term(s,t)

def listing(c,m,t):
    import match71
    return match71.roster(c,m,t)

def card_for(c,m,t):
    import rz_match69 as mx
    raw=get(c,'card:'+m['mid'],{})
    if raw.get('expires',0)>t and raw.get('revision')==mx.identity(m):
        return raw['value'],raw['expires']
    return {},float('inf')

def identity(s,tour,pid):return digest([s['namespace'],s.get('pin'),tour,pid])
def token(pid):return digest(['rz',pid])[:18]
def valid(m,t):
    return bool(m and m.get('people') and m.get('received') and (m['status']!='Completed' or m['start']>=t-604800))
def roster(m,card):
    out={}
    for sides in (m.get('squad'),m.get('xi'),participants(m,card)):
        for i,side in enumerate(sides or []):
            for p in side:out.setdefault(p,set()).add(i)
    for i,k in enumerate('ab'):
        group=card.get('roles',{}).get(k,{})
        for p in group.get('reserves74',[])+group.get('ruled74',[]):
            if p not in out:out[p]={i}
    final={}
    for p,teams in out.items():
        if p not in m['people']:continue
        xi=[i for i,side in enumerate(m.get('xi') or []) if p in side]
        final[p]=xi[0] if len(xi)==1 else next(iter(teams)) if len(teams)==1 else -1
    return final

def lines(card,pid):
    data=[]
    for item in card.get('players',{}).get(pid,{}).values():
        for role in ('batting','bowling','fielding'):
            raw=item.get(role) or {}
            line={k:v for k,v in raw.items() if k in FIELDS[role] and number(k,v)}
            if line:data.append(dict(role=role,innings=raw.get('innings'),values=line))
    return data

def shared86(c,s,mid,who,t,cache):
    """After customer authorization only. No provider or model call on a cache miss."""
    import profiles83
    if not allowed(s,t):return
    epoch=c.execute("select v_count,v_at from cg_ext_roanuz66 where id='count:profiles86'").fetchone()
    cachekey=('player86',str(r.core.DATA),profiles83.policy(s),digest(s.get('pin')),mid,who,tuple(epoch or ()))
    data=cache(cachekey,t,lambda:report(c,s,mid,who,t),3)
    if data and data['until82']>t:return dict(data)
    if data:return report(c,s,mid,who,t)

def report(c,s,mid,who,t):
    import career82,profiles83,rz_match69 as mx
    if not allowed(s,t):return
    m=get(c,'fixture:'+mid)
    if not valid(m,t):return
    card,expiry=card_for(c,m,t)
    end=min(expiry,r.bound(s,m['received']),s.get('end') or float('inf'))
    if end<=t:return
    full=listing(c,m,t);members=roster(full,card)
    ids=[k for k in members if token(k)==who]
    if len(ids)!=1:return
    pid=ids[0];side=members[pid];person=full['people'][pid]
    if pid not in m['people']:
        end=min(end,get(c,'roster71:'+m['mid'],{}).get('until',0))
        if end<=t:return
    linked=career82.profile(c,s,mid,who,t) if side>=0 else None
    mark=get(c,'generation83:'+m['mid'],{})
    edition=mark['id'][:20] if mark.get('until',0)>t and mark.get('policy')==profiles83.policy(s) and profiles83.matches(m,mark) else ''
    if edition:end=min(end,mark['until'])
    x=linked or dict(person82=who,edition83=edition,until82=end)
    summary=dict(name=person['name'],team=full['teams'][side] if side>=0 else None,opponent=full['teams'][1-side] if side>=0 else None,
        league=m.get('league'),format=m.get('format'),venue=m.get('venue'),start=m['start'],
        source='Roanuz',revision=mx.identity(m),bio=card.get('bio84',{}).get(pid,{}),
        score=lines(card,pid),officialDebut=None,recent=[])
    score,limit=totals(c,s,m,side,who,t)
    if score:summary['team84']=score;end=min(end,limit)
    if m.get('tour'):
        if side>=0 and m.get('ids'):end=min(end,extras(c,s,m,side,pid,who,t,summary))
        group=identity(s,m['tour'],pid)
        data=get(c,'tournament84:'+group,{})
        if data.get('until',0)>t and data.get('gender')==m['gender']:
            summary['tournament']=data['public']
            end=min(end,data['until'])
        # Completed appearances only. Revalidate the source fixture on read so
        # corrections and expiry immediately invalidate old evidence.
        for _,v,_,lease,_ in r.listing(c,'appear84:'+group+':'):
            if side<0 or v.get('team')!=m['ids'][side] or lease<=t or v['id']==mid or v['start']>=min(m['start'],t) or v['gender']!=m['gender'] or v['format']!=m['format']:continue
            other=get(c,'fixture:'+v['id'])
            if not valid(other,t) or other['status']!='Completed' or mx.identity(other)!=v['revision']:continue
            score,last=card_for(c,other,t)
            summary['recent'].append(dict(start=v['start'],against=v['against'],score=lines(score,pid)))
            end=min(end,lease,last)
        summary['recent']=sorted(summary['recent'],key=lambda a:-a['start'])[:5]
    return dict(x,fixture86=mid,summary84=summary,until82=min(end,x['until82']),detail84='linked' if linked else 'match')

FIELDS={'batting':'matches innings not_outs runs balls fours sixes high_score average strike_rate hundreds fifties'.split(),
        'bowling':'matches innings runs balls wickets average economy strike_rate three_wickets four_wickets five_wickets'.split(),
        'fielding':'catches stumpings runouts runout_assists'.split()}
def number(k,v):
    return type(v) in (float,int) and 0<=v<=1000000 and (k in ('average','economy','strike_rate') or int(v)==v)
def signals(data,tour,pid):
    # Fixed field names only. No URL, free text, identifiers or provider bodies.
    known=('player','key','player_key','gender','tournament','tournament_key','stats','batting',
           'bowling','fielding','matches','runs','wickets','player_stats','data_review')
    def kind(v):
        return 'object' if isinstance(v,dict) else 'list' if isinstance(v,list) else 'null' if v is None else 'scalar'
    def schema(v):return {k:kind(v[k]) for k in known if k in v}
    x=obj(data);player=obj(x.get('player'));stats=obj(x.get('stats'))
    return dict(body=schema(x),player=schema(player),stats=schema(stats),
                playerConfirmed=player.get('key')==pid or x.get('player_key')==pid or x.get('player')==pid,
                tournamentConfirmed=x.get('tournament_key')==tour or obj(x.get('tournament')).get('key')==tour)

def project(data,tour,pid,gender,t):
    # Never infer attribution from the URL, player name, or batting record.
    stats=obj(data.get('stats'))
    p=obj(data.get('player'))
    ids=[];tours=[]
    for row in (data,stats,*(obj(stats.get(role)) for role in FIELDS)):
        if row.get('gender') not in (None,gender):raise r.PlayerPayload('Gender mismatch')
        for field,refs in [('player',ids),('tournament',tours)]:
            item=row.get(field)
            if item is not None and not isinstance(item,(dict,str)):
                raise r.PlayerPayload('Unexpected identity type')
            if isinstance(item,dict):
                refs.extend([item.get('key'),item.get(field+'_key')])
                if item.get('gender') not in (None,gender):raise r.PlayerPayload('Gender mismatch')
            else:refs.append(item)
            refs.append(row.get(field+'_key'))
        if row is stats and not any(k is not None for k in ids):
            raise r.PlayerPayload('Missing player identity')
    if any(k is not None and k!=pid for k in ids):raise r.PlayerPayload('Player mismatch')
    if any(k is not None and k!=tour for k in tours):raise r.PlayerPayload('Tournament mismatch')
    if p and p.get('key',p.get('player_key'))!=pid:p={}
    if data.get('stats') is not None and not isinstance(data['stats'],dict):raise r.PlayerPayload('Unexpected stats type')
    result={}
    for role,fields in FIELDS.items():
        raw=obj(stats.get(role))
        row={k:raw[k] for k in fields if number(k,raw.get(k))}
        if row:result[role]=row
    if not result and any(stats.get(k) for k in FIELDS):raise r.PlayerPayload('Unrecognized statistics')
    return dict(asof=t,bio=biography(p),stats=result)

def telemetry(c):
    counters={k[6:]:n for k,n in c.execute("select id,v_count from cg_ext_roanuz66 where id in ('count:purpose.player stats','count:playerStats84','count:playerBio84','count:playerMiss84','count:playerErrors84')")}
    row=get(c,'status84',{})
    return dict(counters=counters,at=row.get('at'),result=row.get('result'),
                problems={k.split('.',1)[-1]:n for k,n in c.execute("select id,v_count from cg_ext_roanuz66 where id glob 'count:playerFault84.*'")},
                retry=get(c,'nextPlayer84',0),lastFault=get(c,'lastFault84',{}),
                pending=c.execute("select count(*) from cg_ext_roanuz66 where id glob 'need84:*' and v_end>?",(time.time(),)).fetchone()[0],
                access=get(c,'cap:player stats'),bulk={k[13:]:v for k,v,*_ in r.listing(c,'bulkStatus84:')})

def team_scope(s,m,side):
    import match71
    return digest([s['namespace'],s.get('pin'),m['ids'][side],m['gender'],m['format'],match71.circuit74(m) or m.get('tour')])

def invalidate(c,mid):
    # Called in the same transaction as a correction. Old totals disappear
    # immediately, rebuilding takes place away from the score path.
    name='sides84:'+mid
    for k in get(c,name,[]):r.remove(c,k)
    r.remove(c,name)

def accumulate(c,s,m,card,t,end):
    if not m.get('ids') or m['status']!='Completed' or end<=t or not card:return
    mid=m['mid'];index='sides84:'+mid
    if get(c,index):return
    teams=[{},{}]
    for pid,side in roster(m,card).items():
        if side<0:continue
        # Attribute a batting line only to the verified batting team. Discard
        # ambiguous innings, missing run counts and super overs.
        inns={}
        for part in lines(card,pid):
            if part['role']!='batting':continue
            inn=part['innings']
            if not inn or inn[0]!='ab'[side] or 'runs' not in part['values']:continue
            if inn not in {k['innings'] for k in m.get('periods',[])}:continue
            if inn[2:]!='1' and not (inn[2:]=='2' and m['format'] in ('Test','First-class')):continue
            if inn in inns:inns={};break
            inns[inn]=part['values']
        if inns:
            balls=[x.get('balls') for x in inns.values()]
            teams[side][token(pid)]=[len(inns),sum(x['runs'] for x in inns.values()),sum(balls) if None not in balls else None]
    keys=[]
    for side,stats in enumerate(teams):
        if not stats:continue
        k='scores84:'+team_scope(s,m,side)+':'+mid
        put(c,k,dict(start=m['start'],scores=stats),end)
        keys.append(k)
    put(c,index,keys,end)

def rebuild(c,s,t):
    if get(c,'nextSide84',0)>t:return False
    cursor=get(c,'sideScan84','')
    rows=c.execute("select id,v_body,v_end from cg_ext_roanuz66 where id glob 'card:*' and id>? and v_end>? order by id limit 8",(cursor,t)).fetchall()
    with c:
        for name,b,end in rows:
            mid=name[5:]
            if c.execute("select 1 from cg_ext_roanuz66 where id=? and v_end>?",('sides84:'+mid,t)).fetchone():continue
            m=get(c,'summary:'+mid)
            if not m or m.get('status')!='Completed':continue
            raw=r.unpack(b)
            if raw.get('revision')!=m.get('revision'):continue
            accumulate(c,s,m,raw['value'],t,min(end,raw['expires'],r.bound(s,m['received'])))
        put(c,'sideScan84',rows[-1][0] if len(rows)==8 else '')
        if len(rows)<8:put(c,'nextSide84',t+120,t+120)
    return len(rows)==8

def totals(c,s,m,side,who,t):
    if side<0 or not m.get('ids'):return None,float('inf')
    rows=[];end=float('inf')
    for _,v,_,until,_ in r.listing(c,'scores84:'+team_scope(s,m,side)+':'):
        if until<=t or v['start']>t or who not in v['scores']:continue
        rows.append((v['start'],*v['scores'][who]))
        end=min(end,until)
    if not rows:return None,end
    dates,innings,runs,balls=zip(*rows)
    return dict(matches=len(rows),innings=sum(innings),runs=sum(runs),balls=sum(balls) if None not in balls else None,
                first=r.day(min(dates)),last=r.day(max(dates))),end

def bulk_id(s,lane,args):
    return 'reference84:'+digest([s['namespace'],s.get('pin'),lane,args])

def from_bulk(lane,data,args,gender):
    from rz_events66 import FORMATS
    tour=obj(data.get('tournament'))
    check(tour.get('key') in (None,args[0]) and tour.get('gender') in (None,gender))
    if lane=='tournament details':
        check(tour.get('key')==args[0])
        return dict(formats=[FORMATS.get(k,'unknown') for k in (tour.get('formats') or []) if type(k)is str])
    if lane=='team roster':
        check(obj(data.get('team')).get('key')==args[1] and tour.get('key')==args[0])
        return {token(pid):biography(p) for pid,p in obj(obj(data.get('tournament_team')).get('players')).items()
                if obj(p).get('key')==pid and p.get('gender') in (None,gender)}
    results={}
    for row in obj(obj(data.get('player')).get('batting')).get('most_runs') or []:
        if obj(row).get('player_key') and row.get('team_key') and number('runs',row.get('value')):
            tag=digest([row['team_key'],row['player_key']])
            results[tag]=row['value'] if tag not in results else None
    return results

def extras(c,s,m,side,pid,who,t,summary):
    end=float('inf');tour=m['tour'];team=m['ids'][side]
    def read(kind,args):
        nonlocal end
        v=get(c,bulk_id(s,kind,args),{})
        if v.get('until',0)<=t or v['gender']!=m['gender']:return {}
        end=min(end,v['until'])
        return v['body']
    squad=read('team roster',[tour,team])
    if who in squad:summary['bio']={**squad[who],**summary['bio']}
    meta=read('tournament details',[tour])
    if meta.get('formats')==[m['format']]:
        board=read('tournament totals',[tour])
        score=board.get(digest([team,pid]))
        if score is not None:summary['teamTournamentRuns']=score
    return end

def add_bulk(c,s,m,end,t):
    if not m.get('ids'):return
    for order,kind,args in [(-3,'tournament details',[m['tour']]),(-2,'tournament totals',[m['tour']])]+[
            (-1,'team roster',[m['tour'],team]) for team in m['ids']]:
        ref=bulk_id(s,kind,args)
        if get(c,'cap:'+kind)=='Denied' or c.execute("select 1 from cg_ext_roanuz66 where id in (?,?) and v_end>?",(ref,'req84:'+ref,t)).fetchone():continue
        put(c,'req84:'+ref,dict(lane=kind,args=args,id=m['id'],gender=m['gender']),end,order)

def lease(doc,h,s,t):
    control=str(h.get('cache-control','')).lower()
    if 'no-store' in control or 'no-cache' in control:return t
    until=min(r.bound(s,t),t+86400)
    age=re.search(r'max-age\s*=\s*(\d+)',control)
    if age:until=min(until,t+int(age[1]))
    lim=obj(doc.get('cache')).get('expires')
    if lim:until=min(until,r.epoch(lim))
    return until

def bulk(c,s,t):
    row=c.execute("select id,v_body,v_end from cg_ext_roanuz66 where id glob 'req84:*' and v_end>? order by v_count,v_at limit 1",(t,)).fetchone()
    if not row:return False
    name,b,end=row;job=r.unpack(b);lane=job['lane'];args=job['args'];m=get(c,'fixture:'+job['id'])
    ref=bulk_id(s,lane,args)
    if (not valid(m,t) or m.get('tour')!=args[0] or name!='req84:'+ref or m['gender']!=job['gender']
        or len(args)==2 and args[1] not in m['ids'] or get(c,'cap:'+lane)=='Denied'):
        with c:r.remove(c,name)
        return False
    data=None;code='Unsupported response';until=t+1800
    try:
        doc,h=r.fetch(c,s,lane,args,None)
        exp=lease(doc,h,s,time.time())
        result=from_bulk(lane,doc['data'],args,job['gender'])
        if exp>time.time():data=result;until=exp;code='Parsed'
    except r.Hold as exc:
        code=str(exc) if re.fullmatch(r'HTTP \d{3}',str(exc)) else 'Provider hold'
        if code=='HTTP 404':until=t+86400
    except (AttributeError,ValueError,KeyError,TypeError,OverflowError,OSError):pass
    now=time.time()
    with r.LOCK,c:
        if s!=r.scope(c) or not allowed(s,now):return True
        r.remove(c,name)
        put(c,'next84',now+1,now+1)
        put(c,'bulkStatus84:'+lane,dict(at=now,result=code,rows=len(data or {})))
        if data is None:
            put(c,ref,dict(until=0),min(end,until))
            if code=='HTTP 402':put(c,'cap:'+lane,'Denied')
        else:
            put(c,ref,dict(until=until,body=data,gender=m['gender']),until)
            put(c,'cap:'+lane,'Data received')
    return True

def discover(c,s,t):
    import rz_match69 as mx
    if get(c,'scanAt84',0)>t:return
    cursor=get(c,'scan84','')
    rows=c.execute("select id,v_body,v_end from cg_ext_roanuz66 where id glob 'fixture:*' and id>? and v_end>? order by id limit 6",(cursor,t)).fetchall()
    with c:
        for name,b,lease in rows:
            m=r.unpack(b)
            if not valid(m,t) or not m.get('tour') or m['start']>t+31*86400:continue
            try:tour=key(m['tour'])
            except ValueError:continue
            card,_=card_for(c,m,t)
            full=listing(c,m,t)
            end=min(lease,r.bound(s,m['received']))
            if end<=t:continue
            flag='seen84:'+m['id']
            tag=digest([s.get('pin'),mx.cohort(m),full.get('xi'),full.get('squad'),m['status'],sorted(card.get('players',{})),
                        mx.identity(m) if m['status']=='Completed' else None])
            done=get(c,flag,{})
            if done.get('tag')==tag and done['until']>t:continue
            put(c,flag,dict(tag=tag,until=min(end,t+1800)),end)
            # One ordinary, quota-accounted backfill when a visible results
            # packet lacks player lines. A projected result is not a batting duck.
            if (m['status']=='Completed' and m.get('periods') and not card.get('players')
                and m.get('group') in ('MG100','MG101') and (m['start']>=t-86400 or
                    (s.get('since') and m['start']>=s['since'])) and not get(c,'repair84:'+m['mid'])):
                import rz_collector66 as col
                if not col.denied73(c,'match',[m['mid']],t):
                    r.enqueue(c,'match',[m['mid']],t,5)
                    put(c,'repair84:'+m['mid'],True,end)
            add_bulk(c,s,m,end,t)
            for pid,side in roster(full,card).items():
                ref=identity(s,tour,pid)
                played=side>=0 and (pid in (m.get('xi') or [[],[]])[side] or bool(lines(card,pid)))
                if m['status']=='Completed' and played:
                    put(c,'appear84:'+ref+':'+m['id'],dict(id=m['id'],start=m['start'],revision=mx.identity(m),
                        gender=m['gender'],format=m['format'],team=m['ids'][side],against=m['teams'][1-side]),end)
                if c.execute("select 1 from cg_ext_roanuz66 where id in (?,?) and v_end>?",('tournament84:'+ref,'miss84:'+ref,t)).fetchone():continue
                known=c.execute("select 1 from cg_ext_roanuz66 where id=? and v_end>?",('bio82:'+m['mid']+':'+token(pid),t)).fetchone()
                order=(0 if m['status']=='Live' else 1 if abs(t-m['start'])<86400 else 2)+(3 if not played else 0)+(6 if known else 0)
                old=c.execute("select v_count from cg_ext_roanuz66 where id=? and v_end>?",('need84:'+ref,t)).fetchone()
                if not old or old[0]>order:
                    put(c,'need84:'+ref,dict(id=m['id'],tour=tour,pid=pid,gender=m['gender']),end,order)
        put(c,'scan84',rows[-1][0] if len(rows)==6 else '')
        put(c,'scanAt84',t+(.5 if len(rows)==6 else 90))

def idle(c,s,t):
    """One low-priority unit under the existing serial collector. No viewer fan-out."""
    if not allowed(s,t) or get(c,'pauseArchive82') or get(c,'delay84',0)>t or r.bound(s,t)<=t:return False
    with r.LOCK:
        if r.scope(c)!=s:return False
        discover(c,s,t)
        rebuild(c,s,t)
    if get(c,'next84',0)>t:return False
    acc=get(c,'account',{})
    left=r.remaining(s,acc,t)
    if acc.get('retry',0)>t or (left is not None and left<=max(2,(acc.get('limit') or 0)*.05)):return False
    if c.execute("select 1 from cg_ext_roanuz66 where id glob 'task:*' and v_count<=2 and v_end<? limit 1",(t+2,)).fetchone():return False
    # A player response failure must not stall team rosters, leaderboard or match work.
    player_ready=get(c,'cap:player stats')!='Denied' and get(c,'nextPlayer84',0)<=t
    if (not player_ready or get(c,'bulkTurn84',True)) and bulk(c,s,t):
        with c:put(c,'bulkTurn84',False)
        return True
    if not player_ready:return False
    if not get(c,'bulkTurn84',True):
        with c:put(c,'bulkTurn84',True)
    row=c.execute("select id,v_body,v_end from cg_ext_roanuz66 where id glob 'need84:*' and v_end>? order by v_count,v_at limit 1",(t,)).fetchone()
    if not row:return bulk(c,s,t)
    name,b,end=row;job=r.unpack(b)
    pid,tour=job['pid'],job['tour'];ref=identity(s,tour,pid)
    m=get(c,'fixture:'+job['id'])
    if (not valid(m,t) or m.get('tour')!=tour or name!='need84:'+ref or m['gender']!=job['gender']
        or pid not in roster(listing(c,m,t),card_for(c,m,t)[0]) or get(c,'tournament84:'+ref,{}).get('until',0)>t):
        with c:r.remove(c,name)
        return False
    result='Request validation failed';cool=60;payload=None;duration=3600;fault=False;shape={}
    try:
        doc,h=r.fetch(c,s,'player stats',[tour,pid],None)
        at=time.time()
        result='Player projection failed'
        data=r.player_data(doc)
        shape=signals(data,tour,pid)
        public=project(data,tour,pid,job['gender'],at)
        control=str(h.get('cache-control','')).lower()
        if 'no-store' in control or 'no-cache' in control:
            result='Non-cacheable';cool=10;duration=86400
        elif public['stats'] or public['bio']:
            result='Invalid player expiry'
            until=lease(doc,h,s,at)
            if until>at:
                payload=dict(public=public,gender=m['gender'],until=until)
                result='Statistics' if public['stats'] else 'Biography'
                cool=1.4
            else:result='Expired response'
        else:result='No published figures';duration=86400;cool=2
    except r.Hold as exc:
        if re.fullmatch(r'HTTP \d{3}',str(exc)):result=str(exc)
        else:result='Provider or budget hold'
        if result=='HTTP 404':duration=86400;cool=2
        elif result in ('HTTP 402','HTTP 403'):cool=5
    except r.PlayerPayload as exc:
        result=exc.reason;fault=True
    except OSError:
        result='Player transport failed';fault=True
    except (AttributeError,ValueError,KeyError,TypeError,OverflowError):
        fault=True
    now=time.time()
    with r.LOCK,c:
        if s!=r.scope(c) or not allowed(s,now):return True
        r.remove(c,name)
        if fault:
            add(c,'playerFault84.'+result)
            put(c,'lastFault84',dict(at=now,reason=result,fields=shape),min(end,now+3600))
            failures=min(6,1+get(c,'playerFaultStreak84',0))
            put(c,'playerFaultStreak84',failures,now+3600)
            if failures>=3:cool=min(1800,300*2**(failures-3))
        elif result in ('Statistics','Biography','No published figures','HTTP 404'):
            r.remove(c,'playerFaultStreak84')
        put(c,'nextPlayer84',now+cool,now+cool)
        put(c,'next84',now+min(1,cool),now+min(1,cool))
        put(c,'status84',dict(at=now,result=result))
        if payload and payload['until']>now:
            put(c,'tournament84:'+ref,payload,payload['until'])
            put(c,'cap:player stats','Data received')
            add(c,'playerStats84' if result=='Statistics' else 'playerBio84')
        else:
            if result in ('HTTP 402','HTTP 403'):put(c,'cap:player stats','Denied')
            add(c,'playerMiss84' if result in ('HTTP 404','No published figures') else 'playerErrors84')
            put(c,'miss84:'+ref,True,min(end,now+duration))
    return True
