"""Private active-cache projections. No provider payload, token or new history file is written here."""
import collections as co,threading,json,time,logging,math,sqlite3
from contextlib import closing
import core
LOG=logging.getLogger(__name__)
LOCK=threading.RLock()
DAY=86400
def empty():
    return dict(fixtures={},calls=co.Counter(),counts=co.Counter(),generation=0,refit={},last=0,scope=None)
BOX=empty()

def error():
    with LOCK:BOX['counts']['errors']+=1
    LOG.warning('Provider projection withheld',exc_info=False)

def response(resource,items,manual=False):
    # Probes have no authority to publish, replace production fixtures or issue a forecast.
    rows=items if isinstance(items,list) else [items]
    with LOCK:
        BOX['calls'][resource]+=1
        BOX['counts']['objects']+=sum(isinstance(x,dict) for x in rows)
    if manual:
        import major_match as mm
        for raw in rows:
            if isinstance(raw,dict) and raw.get('balls') and 'status' in raw:
                try:
                    f=mm.normalize(raw,time.time())
                    if f['consistent']:
                        attempted=project(f)
                        with LOCK:BOX['counts']['probe_validated']+=len(attempted)
                except (ValueError,KeyError,TypeError):error()

def project(f):
    import major_match as mm
    if not f.get('consistent') or f.get('gaps') or not f.get('events'):return ()
    board=f['periods'][-1];ids=f['delivery_ids'];balls=f['events']
    if len(ids)!=len(balls) or len(set(ids))!=len(ids) or any(type(i)!=int or i<=0 for i in ids):return ()
    if (sum(x['runs'] for x in balls),sum(x['wicket'] for x in balls),sum(x['legal'] for x in balls))!=(
        board['runs'],board['wickets'],mm._overs(board['overs'])):return ()
    lookup=co.defaultdict(set)
    for q in f.get('lineup',[]):
        if q.get('player') and q.get('player_id'):
            lookup[q['team_id'],q['player']].add(q['player_id'])
    sides=f['team_ids'];bat=board['team_id'];bowl=next(i for i in sides if i!=bat)
    def pid(side,name):
        s=lookup[side,name]
        return next(iter(s)) if len(s)==1 else None
    out=[]
    for j,(i,b) in enumerate(zip(ids,balls,strict=True)):
        if b.get('seq')!=j+1:return ()
        role=(f.get('role_ids31') or {}).get(str(i))
        a,z=role or (pid(bat,b['batter']),pid(bowl,b['bowler']))
        if a and a==z:return ()
        out.append((i,a,z,b['bat'],b['runs'],int(b['legal']),int(b['wicket']),int(bool(b.get('wide'))),int(bool(b.get('noball')))))
    return tuple(out)

def prior(raw,f):
    # Reuse the very same illegal-ball, ID, batting and scorecard checks for the closed first innings.
    import major_match as mm
    if not raw or len(f.get('periods',()))!=2 or not f.get('consistent'):return None
    data=dict(raw,balls=[x for x in raw['balls'] if mm._inning(x['scoreboard'])==1])
    if not data['balls']:return None
    p=dict(f,innings=1,periods=f['periods'][:1],events=[],delivery_ids=[],update_times=[],event_times=[],
           target=None,diagnostics=[],batting_team=f['periods'][0]['team'],lineup=[],batting=[],bowling=[])
    teams=dict(zip(f['team_ids'],f['teams'],strict=True))
    remember=mm._players(raw,p,teams)
    mm._deliveries(data,p,teams,remember)
    mm._bowling(p)
    if p['diagnostics'] or set(p['delivery_ids']).intersection(f['delivery_ids']):return None
    return p

def context44(f):
    profile={}
    ids=f.get('team_ids') or []
    sides=f.get('teams') or []
    if len(ids)!=2 or len(sides)!=2 or len(set(ids))!=2:return profile
    if f.get('xi_confirmed') is True:
        pairs=sorted((r['team_id'],r['player_id']) for r in f.get('lineup',[]) if r.get('substitute') is False
                     and r.get('team_id') in ids and type(r.get('player_id')) is int and r['player_id']>0)
        if len(set(p for _,p in pairs))==22 and all(sum(t==i for t,_ in pairs)==11 for i in ids):
            profile['xi']=pairs
    team,_,decision=(f.get('toss') or '').partition(' · ')
    if sides.count(team)==1 and team:profile['toss']=ids[sides.index(team)]
    if profile.get('toss') and decision.lower() in ('bat','field','bowl','batting','bowling'):profile['decision']=decision.lower()
    return profile

def observe(f,raw=None,hydrate=False):
    if f.get('source')!='Sportmonks' or f.get('status') not in ('Live','Completed'):return
    rows={};fid=f['id'];t=f['received']
    if raw and f.get('consistent'):
        f=dict(f,role_ids31={str(r['id']):[r['batsman_id'],r['bowler_id']] for r in raw.get('balls',[])
                         if r.get('id') and r.get('batsman_id') and r.get('bowler_id')})
    items=project(f)
    if items:
        rows[f['innings']]=(f,items)
        try:
            p=prior(raw,f)
            if p and (first:=project(p)):rows[1]=(p,first)
        except (ValueError,KeyError,TypeError,IndexError,StopIteration):
            with LOCK:BOX['counts']['first_held']+=1
    with LOCK:
        store=BOX['fixtures'];old=store.get(fid)
        if old and t<=old['time']:return
        oldrows=old['rows'] if old else {}
        # A new full packet replaces the old one including withdrawals. No accumulating a corrected total.
        def index(rows):return {(n,b[0]):b for n,(_,balls) in rows.items() for b in balls}
        a,b=index(oldrows),index(rows)
        u=BOX['counts'];u['hydrated' if hydrate else 'packets']+=1
        u['duplicates']+=f.get('duplicates',0)
        u['same']+=sum(a.get(k)==x for k,x in b.items())
        u['changed']+=sum(k in a and a[k]!=x for k,x in b.items())
        u['withdrawn']+=len(a.keys()-b.keys())
        if not rows:u['held']+=1
        last=(f['status'],f.get('venue_id'),f.get('format'),f.get('gender'),f.get('target'),f.get('date'),f.get('revision'))
        changed=not old or a!=b or last!=old['identity']
        if changed:BOX['generation']+=1
        store[fid]=dict(time=t,rows=rows,identity=last,status=f['status'],changed=t if changed else old['changed'])
        prune(time.time())

def prune(now):
    store=BOX['fixtures']
    stale={i for i,g in store.items() if now-g['time']>32*DAY}
    if len(store)>512:stale.update(sorted(store,key=lambda i:store[i]['time'])[:-512])
    for i in stale:del store[i]
    if stale:BOX['generation']+=1

def hydrate(c):
    for row, in c.execute("select detail from major_fixtures where detail is not null order by received desc limit 512"):
        try:observe(json.loads(row),hydrate=True)
        except Exception:error()

def profiles(fixtures):
    bat=co.defaultdict(co.Counter);bowl=co.defaultdict(co.Counter);site=co.defaultdict(co.Counter)
    for g in fixtures.values():
        for f,rows in g['rows'].values():
            group=(f['format'],f['gender']);venue=f.get('venue_id')
            for _,a,z,r,y,legal,w,wide,nb in rows:
                if a:bat[group,a].update(attempts=1,runs=r,nonwide=1-wide,dots=int(not y))
                if z:bowl[group,z].update(attempts=1,legal=legal,team_runs=y,team_wickets=w)
                if venue:site[group,venue].update(attempts=1,runs=y,legal=legal,wickets=w)
    return bat,bowl,site

def check_receipts(c,games):
    # Pair the original publication to the same, unchanged delivery prefix. Unclocked pairs are diagnostics only.
    import major_research as mr
    checked=co.Counter();counts=co.Counter();scored=co.defaultdict(list)
    for fid,g in games.items():
        if not g['rows']:continue
        for r in c.execute("""select s.seq,s.fixture,s.episode,s.inning,s.pos,s.received,s.built,s.valid_until,
            s.body,s.proof,p.issued,p.witness from sm_shadow s join sm_publication p using(seq)
            join sm_cursor h on h.fixture=s.fixture join sm_shadow k on k.seq=h.seq and k.episode=s.episode
            where s.fixture=? order by s.seq desc""",(fid,)):
            n,pos=r[3:5]
            if n not in g['rows'] or (fid,n,pos) in checked:continue
            f,rows=g['rows'][n]
            if not 0<pos<len(rows):continue
            v=mr._valid(r)
            if (v['prefix']!=mr._digest([f['delivery_ids'][:pos],f['events'][:pos]]) or v['target']!=f['target']
                or v['team']!=f['batting_team'] or r[10]>=f['received']):continue
            checked[fid,n,pos]+=1
            label=rows[pos][6]
            event=f['event_times'][pos]
            s=v.get('execution',{}).get('six29') or {}
            if not (s.get('weight')==0 and s.get('state')==v.get('state_id') and s.get('scope')=='Prospective shadow'
                    and s['trained']<=s['built']<=r[10] and len(s['probabilities'])==6):continue
            timed=event and r[10]<event<=r[7] and 0<=f['received']-event<=mr.LIFE
            import research34
            arm=s.get('research34')
            if research34.valid(arm,s['state'],r[10]):
                for name,p in zip([*s['names'],'Combined'],[*arm['p'],arm['blend']],strict=True):
                    desc='Form '+arm['version'][:10]+' '+name
                    counts[desc]+=1
                    if timed:scored[desc].append((p,label))
            for name,p in zip(s['names'],s['probabilities'],strict=True):
                counts[name]+=1
                if timed:scored[name].append((p,label))
    return dict(matched=len(checked),engines=dict(counts),timed={k:mr._binary(v) for k,v in scored.items()})

def report(c,data,report):
    import incremental31 as inc
    now=time.time()
    with LOCK:
        prune(now)
        games=BOX['fixtures'].copy();activity=dict(BOX['counts']);routes=dict(BOX['calls'])
        refit=BOX['refit'];gen=BOX['generation'];auto=BOX.get('errors34') or {}
    bat,bowl,site=profiles(games)
    sm=sum(len(rows) for g in games.values() for _,rows in g['rows'].values())
    t=report.get('trial31',{});services=dict(report['services'])
    access=inc.rights(data,now)
    if not access or not refit or refit.get('token')!=access['token'] or refit.get('paired_key')!=inc.obs.digest(inc.paired(data,now)) or refit.get('signature')!=inc.signature(games,access,now):
        refit=dict(groups=[],status='Awaiting authorized run' if access else 'No scoped Sportmonks training grant')
    active={k:v for k,v in refit.items() if k not in ('token','signature','models','paired_key','comment_key')}
    if any(g['provider']=='Commentary' for g in active.get('groups',[])):
        import field32
        if refit.get('comment_key')!=field32.binding(data,now):
            active['groups']=[g for g in active['groups'] if g['provider']!='Commentary']
    joined=inc.linked(data,now)
    return dict(active=active,joined=joined,sm=sm,sr=t.get('totals',{}).get('events',0),
        calls=[services.get('Sportmonks',0),services.get('Sportradar',0)],sm_ready=bool(access),
        fixtures=sum(bool(g['rows']) for g in games.values()),roles=[len(bat),len(bowl),len(site)],
        coverage=[sum(x['attempts'] for x in a.values()) for a in (bat,bowl,site)],
        checks=check_receipts(c,games),worker34=auto.get('at'),activity=activity,routes=routes,asof=max((g['time'] for g in games.values()),default=None))

def auto_score():
    # No persistent extra provider data. Reconstruct after startup, replace corrections in full.
    with LOCK:
        generation=BOX['generation']
        previous=BOX.get('errors34') or {}
        games=BOX['fixtures'].copy()
    now=time.time()
    if previous.get('generation')==generation and now-previous.get('at',0)<120:return {'status':'Idle'}
    with core.db()as c:
        if c.execute('select paused from live_controls').fetchone()[0]:return {'status':'Paused'}
        c.execute('begin')
        result=check_receipts(c,games)
    with LOCK:
        if BOX['generation']==generation:BOX['errors34']=dict(generation=generation,at=now,checks=result)
    return {'status':'Checked','positions':result['matched']}
