"""Private evidence links. Never infer a person from spelling, initials or co-occurrence alone."""
import json,hashlib,os,re,sqlite3,threading,unicodedata
from collections import defaultdict
from contextlib import suppress
from datetime import date,datetime,timezone
from tempfile import NamedTemporaryFile
from pathlib import Path
import core,world,time

MUTEX=threading.RLock()
MAX=4*1024*1024
VERSION='prior-roles-v1'
MAPPING='verified-roles-v5'
ROLE_FIELDS=('batter_id','non_striker_id','bowler_id')
FILENAME='player-links.json'
def require(x):
    if not x:raise ValueError('Ambiguous cricket identities')
def digest(x):
    return hashlib.sha256(json.dumps(x,ensure_ascii=True,sort_keys=True,allow_nan=False,separators=(',',':')).encode()).hexdigest()
def positive(x):return type(x) is int and 0<x<2**53
def label(x):
    require(type(x) is str and x.isprintable() and 1<=len(x)<=120)
    value=''.join(c for c in unicodedata.normalize('NFKC',x.casefold()) if c.isalnum())
    require(value)
    return value
def key(division,pid):return digest([division,pid])
def side(gender,team_id,name,title):
    return digest([gender,team_id,label(name),label(title)])
def lineup(f):
    require(f.get('xi_confirmed') is True and f.get('gender') in ('male','female'))
    teams=f['teams'];ids=f['team_ids']
    require(len(teams)==len(ids)==len(set(ids))==len(set(teams))==2 and all(positive(i) for i in ids))
    by_player={};names=set()
    for x in f['lineup']:
        if x.get('substitute') is not False:continue
        pid=x['player_id'];team=x['team'];name=x['player']
        require(positive(pid) and team in teams and pid not in by_player and label(name) not in names)
        if x.get('team_id') is not None:require(positive(x['team_id']) and x['team_id']==ids[teams.index(team)])
        names.add(label(name));by_player[pid]=(name,ids[teams.index(team)])
    require(all(sum(a[1]==t for a in by_player.values())==11 for t in ids))
    return by_player
def team_name(f,t):
    if (f['gender']=='female' and f.get('league_id')==16 and f.get('league')=="ICC Women's T20 World Cup"
            and (f['team_ids'][f['teams'].index(t)],t) in ((73,'South Africa W'),(78,'India W'),
            (80,'Pakistan W'),(77,'Australia W'),(76,'Bangladesh W'),(1838,'Netherlands W'))):
        return t[:-2]
    if f['gender']=='female' and f.get('league_id') in (258,261) and t.endswith(' W'):return t[:-2]
    return t
def raw_attempts(d):
    import major_match as mm
    out=[]
    innings=defaultdict(list)
    for r in d.get('balls',[]):innings[mm._inning(r['scoreboard'])].append(r)
    for r in (r for n in sorted(innings) for r in mm.ordered(innings[n])[0]):
        require(r['fixture_id']==d['id'])
        q=mm._score(r)
        batter,bowler=(mm._entity(r,k)[0] for k in ('batsman','bowler'))
        require(positive(batter) and positive(bowler) and batter!=bowler)
        out.append([r['id'],mm._inning(r['scoreboard']),r['team_id'],batter,bowler,
                    int(q['legal']),q['runs'],q['bat'],int(q['wicket'])])
    return out
def extract(f,attempts):
    """Read-only reconciliation. Accept an innings only if its entire ordered score fingerprint matches."""
    require(f['status']=='Completed' and positive(f['id']) and f['format'] in ('ODI','List A','T20','Hundred'))
    players=lineup(f);teams={j:team_name(f,t) for j,t in zip(f['team_ids'],f['teams'],strict=True)}
    require(len(set(teams.values()))==2 and len(f['periods'])==2 and len(attempts)<=750)
    require(len(set(a[0] for a in attempts))==len(attempts) and all(positive(a[0]) and a[1] in (1,2) for a in attempts))
    day=f['date']
    require(day==datetime.fromtimestamp(f['start'],timezone.utc).date().isoformat())
    with world.database() as db:
        games=[dict(r) for r in db.execute("select * from games where format=? and gender=? and date=? and reason='' and team1 in (?,?) and team2 in (?,?)",
            (f['format'],f['gender'],day,*teams.values(),*teams.values())) if set((r['team1'],r['team2']))==set(teams.values())]
    require(len(games)==1)
    g=games[0];archived=json.loads(g['innings'])
    require(len(archived)==2 and len(f['periods'])==2)
    for n,p in enumerate(f['periods']):
        require(p['innings']==n+1 and [teams[p['team_id']],p['runs'],p['wickets']]==archived[n][:3])
    evidence=[];accepted=[]
    for n in (1,2):
        rows=[r for r in attempts if r[1]==n]
        archived_balls=world.replay(g['id'],n)['balls']
        if len(rows)!=len(archived_balls) or len(rows)<24:continue
        if any(a[5:]!=[int(b['legal']),b['runs'],b['bat'],int(b['wicket'])] for a,b in zip(rows,archived_balls)):continue
        bat=f['periods'][n-1]['team_id']
        field=next(id for id in teams if id!=bat)
        mapping=defaultdict(list)
        for r,b in zip(rows,archived_balls):
            require(r[2]==bat and players[r[3]][1]==bat and players[r[4]][1]==field)
            mapping[r[3]].append(b.get('batter_id'))
            mapping[r[4]].append(b.get('bowler_id'))
        if any(len(set(a))!=1 or not re.fullmatch('[a-f0-9]{8}',a[0] or '') for a in mapping.values()):continue
        if len({a[0] for a in mapping.values()})!=len(mapping):continue
        accepted.append(n)
        for pid,arr in mapping.items():
            name,tid=players[pid]
            ticket=side(f['gender'],tid,f['teams'][f['team_ids'].index(tid)],name)
            evidence.append([key(f['gender'],pid),ticket,arr[0],str(g['id']),g['end'],len(arr)])
    require(accepted)
    return dict(fixture=f['id'],game=str(g['id']),days=g['end'],innings=accepted,rows=evidence)
def stored(data):
    p=Path(data)/FILENAME
    if not p.exists():return {}
    require(not p.is_symlink() and p.is_file() and p.stat().st_size<=MAX)
    d=json.loads(p.read_bytes())
    require(d.get('version')==VERSION and d['digest']==digest([VERSION,d['games']]))
    return d['games']
def save(records,data):
    """Record each provider fixture at most once. Revisions quarantine the disputed source."""
    with MUTEX:
        old=stored(data);new=old.copy()
        for r in records:
            k=str(r['fixture'])
            if k not in old and k not in new:new[k]=r
            elif new[k]!=r:new[k]={'fixture':r['fixture'],'conflict':True,'rows':[]}
        if new==old:return False
        raw=json.dumps(dict(version=VERSION,games=new,digest=digest([VERSION,new])),separators=(',',':')).encode()
        require(len(raw)<=MAX)
        with NamedTemporaryFile(delete=False,dir=data,suffix='.pending') as temp:
            tmp=Path(temp.name);temp.write(raw);temp.flush();os.fsync(temp.fileno())
        try:os.replace(tmp,Path(data)/FILENAME)
        finally:
            with suppress(OSError):tmp.unlink()
        return True
def learn(f,body):
    """Use an already-permitted completed card. No API calls, billing or release of score data."""
    if f.get('status')!='Completed' or not f.get('xi_confirmed') or not body.get('balls'):return
    try:
        import roles30
        roles30.remember(f,body,core.DATA)
    except (ValueError,TypeError,KeyError,IndexError,OSError,OverflowError,sqlite3.Error,AttributeError):pass
    try:
        save([extract(f,raw_attempts(body))],core.DATA)
    except (ValueError,TypeError,KeyError,IndexError,OSError,OverflowError,sqlite3.Error,AttributeError):return
def lookup(f,data=None,*,history=None,diagnostics=None):
    """Exact provider and side ticket. A transfer needs a proven prior ticket and independent corroboration."""
    players=lineup(f);day=f['date'];date.fromisoformat(day)
    by=defaultdict(set);inv=defaultdict(set);seen=defaultdict(set);counts=defaultdict(int)
    history=stored(data or core.DATA) if history is None else history
    for rec in history.values():
        if rec.get('conflict') or rec.get('fixture')==f['id']:continue
        for k,ticket,person,game,end,n in rec['rows']:
            if not end<day:continue
            require(re.fullmatch('[a-f0-9]{8}',person))
            by[k].add(person);inv[person].add(k)
            seen[k,ticket].add(end);counts[k,ticket]+=n
    result={}
    established=defaultdict(list)
    for (k,t),days in seen.items():
        if len(days)>=2 and counts[k,t]>=4:established[k].append(t)
    for pid,(name,tid) in players.items():
        k=key(f['gender'],pid);ticket=side(f['gender'],tid,f['teams'][f['team_ids'].index(tid)],name)
        # A change of side need not restart an already verified provider/registry pair.
        # Require an independent earlier fingerprint on the new exact ticket too.
        # Opaque legacy team tickets cannot prove a player's spelling on a new side.
        prior=any(t!=ticket and len(seen[k,t]|seen[k,ticket])>=3 and
                  counts[k,t]+counts[k,ticket]>=12 for t in established[k])
        reuse=bool(prior and len(seen[k,ticket])==1 and counts[k,ticket]>=4)
        reason=('No completed links on this device' if not history else
                'No prior provider ID for this cohort' if not by[k] else
                'Conflicting provider identities' if len(by[k])!=1 else
                'Different team or name ticket' if not seen[k,ticket] else
                'Only one earlier date' if len(seen[k,ticket])<2 and not reuse else
                'Fewer than four role observations' if counts[k,ticket]<4 else
                'Conflicting reverse identity' if len(inv[next(iter(by[k]))])!=1 else '')
        if diagnostics is not None:
            diagnostics.append(dict(provider=pid,name=name,teamId=tid,dates=len(seen[k,ticket]),attempts=counts[k,ticket],
                registry=next(iter(by[k])) if not reason else None,
                reason=reason or ('Established ID + new side fingerprint' if reuse else 'Verified prior roles')))
        if reason:continue
        person=next(iter(by[k]))
        if len(inv[person])!=1:continue
        result[str(pid)]=[name,person,tid]
    return result

def trace_roster(f):
    """Private diagnostics only. No current team label is evidence about past predictions."""
    if not f.get('xi_confirmed'):return [],'Awaiting the confirmed XI and substitution flags.'
    try:
        players=lineup(f)
    except (KeyError,ValueError,TypeError,AttributeError,IndexError):
        return [],'Conflicting XI, team, gender or provider IDs.'
    try:
        details=[]
        lookup(f,diagnostics=details)
        require(len(details)==len(players))
        return details,''
    except (KeyError,ValueError,TypeError,AttributeError,OSError,IndexError):
        return [],'Prior identity evidence unreadable or failed integrity check.'
def experimental_roles(f,cut):
    """A separately timestamped scorecard study. Never mutate the registered match roster."""
    try:
        folder=core.DATA/'pending-BBL-29'
        if not folder.is_dir() or folder.is_symlink() or folder.is_junction():return {}
        lock=folder/'approval29'
        if not lock.is_file() or lock.is_symlink() or lock.stat().st_size>300:return {}
        at,version=json.loads(lock.read_text('ascii'))
        if not (0<at<=cut<=time.time()):return {}
        additional=stored(folder)
        if not additional or digest(additional)!=version:return {}
        base=stored(core.DATA)
        for k,v in additional.items():
            if k in base and base[k]!=v:return {}
        combined=base|additional
        roster=lookup(f,history=combined)
        import roles30
        extra,available=roles30.snapshot(core.DATA,cut)
        if extra:
            roster=roles30.resolve(f,extra,combined)
            version=digest([version,extra])
            at=max(at,available)
        roles=active(f,roster)
        if not roles:return {}
        return dict(available=at,version=version,roles=roles,linked=len(roster))
    except (ValueError,TypeError,AttributeError,OSError,KeyError,IndexError,OverflowError,RecursionError):
        return {}

def shadow_balls(balls,evidence):
    if not evidence or not balls:return balls
    # Owner-reviewed IDs win. Do not merge a conflicting pair or overwrite earlier observations.
    last=balls[-1];roles=evidence['roles']
    if any(last.get(k) not in (None,v) for k,v in roles.items()):return balls
    return balls[:-1]+[dict(last,**roles)]

def roster(f):
    try:return lookup(f)
    except (ValueError,OSError,TypeError,KeyError,IndexError,AttributeError):return {}

def same_role(players,pid,name,team):
    # This comparison is only for a supplied numeric ID in a validated, unique XI.
    # Normalise typography as in the prior side ticket. No initials or fuzzy search.
    if not positive(pid) or pid not in players or players[pid][1]!=team:return False
    try:return label(players[pid][0])==label(name)
    except ValueError:return False

def active(f,roster):
    if not roster or not f.get('events'):return {}
    last=f['events'][-1]
    try:
        players=lineup(f)
        batting=f['team_ids'][f['teams'].index(f['batting_team'])]
        fielding=next(t for t in f['team_ids'] if t!=batting)
        pairs=f.get('role_ids54')
        roles=f.get('last_roles') or []
        if pairs is not None:
            if len(pairs)!=len(f['events']) or type(pairs[-1]) is not list:return {}
            a,b=pairs[-1]
        elif roles:
            a,_,b=roles
        else:return {}
        if not positive(a) or not positive(b):return {}
        if not same_role(players,a,last['batter'],batting) or not same_role(players,b,last['bowler'],fielding):return {}
        if len({v[1] for v in roster.values()})!=len(roster):return {}
        for pid,(name,person,team) in roster.items():
            if players[int(pid)]!=(name,team) or not re.fullmatch('[a-f0-9]{8}',person):return {}
    except (KeyError,TypeError,ValueError,IndexError,AttributeError,StopIteration):return {}
    out={k+'_id':roster[str(pid)][1] for k,pid in (('batter',a),('bowler',b)) if str(pid) in roster}
    if roles:
        if (type(roles) is not list or len(roles)!=3 or not positive(roles[0]) or not positive(roles[2])
                or roles[0]!=a or roles[2]!=b):return {}
        z=roles[1]
        if positive(z) and not last.get('wicket') and z in players and z!=a and players[z][1]==batting and str(z) in roster:
            out.update(non_striker=players[z][0],non_striker_id=roster[str(z)][1])
    return out
def reconcile(b,links):
    """Only accepts internal results of active(), never a provider payload.
    A conflict quarantines the whole fallback, including apparently vacant slots.
    """
    if not links:return {},'No verified prior roles'
    if (not isinstance(links,dict) or set(links)-set(ROLE_FIELDS)-{'non_striker'} or
            any(not isinstance(v,str) or not re.fullmatch('[0-9a-f]{8}',v)
                for k,v in links.items() if k in ROLE_FIELDS)):
        return {},'Invalid role evidence'
    if 'non_striker_id' in links or 'non_striker' in links:
        z=links.get('non_striker')
        if (not isinstance(z,str) or not z or 'non_striker_id' not in links or
                z in (b.get('batter'),b.get('bowler')) or b.get('wicket')):
            return {},'Unverified batting partner'
    if any(b.get(k) not in (None,v) for k,v in links.items()):
        return {},'Reviewed and prior roles conflict'
    ids=[v for k in ROLE_FIELDS if (v:=links.get(k,b.get(k))) is not None]
    if not all(isinstance(v,str) for v in ids) or len(ids)!=len(set(ids)):
        return {},'Canonical role collision'
    fill={k:v for k,v in links.items() if b.get(k) is None}
    return fill,'Verified missing roles' if fill else 'Reviewed roles agree'

def linked(m,balls,links):
    """Fill missing IDs on the last observation only, without mutating its source."""
    if not balls or not links:return balls
    fill,_=reconcile(balls[-1],links)
    return balls[:-1]+[dict(balls[-1],**fill)] if fill else balls

def checked_prior(people,links,b):
    reverse={v:k for k,v in people.items()}
    for k in ROLE_FIELDS:
        if k not in links:continue
        name=b.get(k[:-3]) or links.get(k[:-3])
        if (name in people and people[name]!=links[k]) or (links[k] in reverse and reverse[links[k]]!=name):
            return False
    return True

def prefix_evidence(f,people,verified):
    """Private diagnostic of today's verifiable pair coverage. Never backfill prior model inputs."""
    events=f.get('events') or []
    if not events:return 'No attempts to inspect.'
    pairs=f.get('role_ids54') or []
    if len(pairs)!=len(events):return 'Attempt IDs missing. Only the last roles can be checked.'
    try:
        players=lineup(f)
        batting=f['team_ids'][f['teams'].index(f['batting_team'])]
        other=next(t for t in f['team_ids'] if t!=batting)
        if (len({v[1] for v in verified.values()})!=len(verified) or
            any(players[int(pid)]!=(name,team) for pid,(name,_,team) in verified.items())):
            return 'Prior roster conflicts with XI.'
    except (KeyError,ValueError,TypeError,IndexError,StopIteration,AttributeError):
        return 'Confirmed XI and batting side required to check attempt IDs.'
    matched=conflict=partial=0
    holds=defaultdict(int)
    for ball,ids in zip(events,pairs):
        if type(ids) is not list or len(ids)!=2 or not all(positive(i) for i in ids):
            holds['invalid or missing provider IDs']+=1
            continue
        if any(pid not in players for pid in ids):
            holds['outside confirmed XI']+=1
            continue
        if not same_role(players,ids[0],ball.get('batter'),batting) or not same_role(players,ids[1],ball.get('bowler'),other):
            holds['side or spelling conflicts']+=1
            conflict+=1
            continue
        current=world.map_reviewed(people,[ball])[0]
        links={k:verified[str(i)][1] for k,i in zip(('batter_id','bowler_id'),ids) if str(i) in verified}
        fill,why=reconcile(current,links)
        if not checked_prior(people,links,current) or (links and why not in ('Verified missing roles','Reviewed roles agree')):
            conflict+=1
            holds['reviewed identity conflicts']+=1
            continue
        now=dict(current,**fill)
        n=sum(bool(now.get(k)) for k in ('batter_id','bowler_id'))
        matched+=n==2
        partial+=n==1
        if n==0:holds['no prior verified links']+=1
    detail=' · '.join(f'{n} {why}' for why,n in holds.items())
    return (f'Current XI check: {matched}/{len(events)} linked pairs, {partial} partial, '
            f'{conflict} conflicts. {detail}. Not a record of inputs used at issue.')

def reviewed_partner(f,balls,people):
    """Recover the off-strike name only from the same delivery's confirmed crease IDs.
    Normalized delivery events omit the partner name. A fixture review can identify
    that player even if the prior-role file contains no records for this fixture.
    """
    try:
        if (not people or not f or f.get('events')!=balls or balls[-1].get('wicket')
                or balls[-1].get('non_striker') is not None):return {}
        _,partner,_=f['last_roles']
        if not positive(partner):return {}
        name,team=lineup(f)[partner]
        if name not in people:return {}
        # Validate both other players, the side, the prefix IDs and the reviewed ID.
        return active(f,{str(partner):[name,people[name],team]})
    except (KeyError,ValueError,TypeError,IndexError,AttributeError):return {}

def freeze_roles(key,m,balls,links,*,people=None,fixture=None):
    """One checked resolution for prediction, issue receipt, cache and review."""
    if people is None:people=world.reviewed_people(key,m)
    reviewed=world.map_reviewed(people,balls)
    partner=reviewed_partner(fixture,balls,people)
    if partner:reviewed=linked(m,reviewed,partner)
    b=reviewed[-1]
    fill,reason=reconcile(b,links)
    if fill and not checked_prior(people,links,b):
        fill,reason={},'Reviewed roster conflict'
    current=dict(b,**fill)
    ids={k:current[k] for k in ROLE_FIELDS if current.get(k) is not None}
    if 'non_striker_id' in ids and current.get('non_striker'):
        ids['non_striker']=current['non_striker']
    return ids,dict(version=MAPPING,ownerDigest=digest(people),reviewed=reviewed is not balls,
                    filled=sorted(fill),reason=reason)
