"""Owner-only quota and yield audit. Reuse the trial transport and the existing cache.
This worker never requests paid access, changes entitlements or promotes models.
"""
import json,time,sqlite3,threading,hashlib,collections
from contextlib import closing
import core,worker,live_costs,major_http as net,major_live as live,major_cache as cache
import major_match as mm,policy29

DAY=86400
LOCK=threading.Lock()
SEEN=collections.OrderedDict()
COUNTS=collections.defaultdict(collections.Counter)
FIELDS=collections.defaultdict(collections.Counter)
STATE='Awaiting first spare-capacity check'

def observe(resource,items):
    """Ephemeral digest only. New means unseen in this bounded process cache."""
    counts=collections.Counter(requests=1)
    records=[];coverage=collections.Counter()
    for row in items if type(items)==list else [items]:
        if not isinstance(row,dict) or type(row.get('id'))!=int:
            counts['held']+=1
            continue
        # Do not turn a provider refresh timestamp or language change into new play.
        if resource in ('fixtures','livescores'):
            obj=[row.get(k) for k in ('status','starting_at','venue_id','league_id','localteam_id','visitorteam_id','toss_won_team_id','elected')]
            for name in ('runs','batting','bowling','scoreboards','balls','lineup','venue','tosswon',
                         'localteam','visitorteam','league','season','partnerships','commentary','commentaries'):
                if row.get(name):coverage[name]+=1
            for key,fields in [('runs','inning score wickets overs team_id'),('balls','id ball scoreboard score_id team_id batsman_id bowler_id batsmanout_id batsman_one_on_creeze_id batsman_two_on_creeze_id catchstump_id'),
                    ('lineup','id'),('batting','player_id score ball scoreboard'),('bowling','player_id overs runs wickets')]:
                rows=row.get(key)
                if isinstance(rows,dict):rows=rows.get('data')
                if key=='balls' and type(rows)==list:
                    if any(type(x)==dict and x.get('commentary') for x in rows):coverage['ball_commentary']+=1
                    if any(type(x)==dict and x.get('batsmanout_id') for x in rows):coverage['dismissal_ids']+=1
                    if any(type(x)==dict and type(x.get('score'))==dict and x['score'].get('is_wicket') and x['score'].get('name') for x in rows):
                        coverage['wicket_labels']+=1
                columns=fields.split()
                def values(x):
                    data=[x.get(k) for k in columns]
                    if key=='balls' and isinstance(x.get('score'),dict):
                        s=x['score'].get('data',x['score'])
                        if isinstance(s,dict):
                            data.extend(s.get(k) for k in ('runs','wide','noball','noball_runs','bye','leg_bye','penalty','is_wicket','out','name'))
                    if key=='lineup' and isinstance(x.get('lineup'),dict):
                        data.extend(x['lineup'].get(k) for k in ('team_id','captain','wicketkeeper','substitution'))
                    return data
                obj.append([values(x) for x in (rows or []) if type(x)==dict])
            scope='card' if row.get('balls') else 'summary'
        else:
            obj=[row.get(k) for k in ('id','name','updated_at')]
            scope=resource
        records.append(((scope,row['id']),hashlib.sha256(json.dumps(obj,sort_keys=True).encode()).digest()))
    with LOCK:
        for k,h in records:
            counts['new' if k not in SEEN else 'same' if SEEN[k]==h else 'changed']+=1
            SEEN[k]=h;SEEN.move_to_end(k)
            if len(SEEN)>4096:SEEN.popitem(last=False)
        COUNTS[resource].update(counts)
        FIELDS[resource].update(coverage)

def exists(c,t):
    return bool(c.execute("select 1 from sqlite_master where type='table' and name=?",(t,)).fetchone())

def init(c):
    c.execute("""create table if not exists util35_jobs(
        token text primary key,kind text,attempts integer,due real,at real,status text)""")

def capacity(c,now):
    """Use actual latest endpoint header whenever available. Never invent a provider reset."""
    last=c.execute("""select remaining,finished,reset from major_calls where resource='fixtures'
        and remaining is not null and finished<=? order by id desc limit 1""",(now,)).fetchone()
    if not last:return False
    used=c.execute("select count(*) from major_calls where resource='fixtures' and started>?",(now-3600,)).fetchone()[0]
    # Stop optional work at 90% of the configured fixture plan. Allow for
    # later attempts lacking a fresh remaining-count header, including failures.
    if used>=1800:return False
    extra=c.execute("select count(*) from major_calls where resource='fixtures' and started>?",(last[1],)).fetchone()[0]
    return now-last[1]<=3600 and last[0]-extra>200 and (not last[2] or last[2]>now)

def gaps(c,now):
    """Keep closed-card repair in the existing 32-day trial cache only."""
    for raw, in c.execute("""select detail from major_fixtures f join major_watch w using(id)
        where status='Completed' and f.start>=? and f.received<=? and detail is not null
        and w.due is null and w.failures=0 order by f.start desc limit 128""",(now-32*DAY,now-900)):
        a=json.loads(raw)
        if a.get('provider_status','').lower() not in ('finished','completed') or a.get('format') not in ('T20','ODI','List A'):continue
        if not a.get('periods') or not a.get('team_ids'):continue
        problems=a.get('diagnostics') or []
        if problems and set(problems)<=set(('Delivery gap','Delivery count disagrees with scoreboard',
               'Missing innings scoreboard','No deliveries available','Runs or wickets disagree with scoreboard',
               'Batter total disagrees with deliveries','Missing player ID','No matching player record')):
            yield 'Repair completed card',a
        elif a.get('consistent') and a.get('events') and not a.get('lineup'):
            yield 'Missing lineup',a

def _key(kind,a):
    return hashlib.sha256(json.dumps([kind,a['id'],a.get('start'),a.get('periods'),a.get('diagnostics')],
                                      sort_keys=True).encode()).hexdigest()

def choose(c,now,grant):
    jobs={k:(n,t) for k,n,t in c.execute("select token,attempts,due from util35_jobs")}
    def eligible(kind,a):
        key=_key(kind,a)
        n,t=jobs.get(key,(0,0))
        return (kind,a,key,n+1) if n<3 and t is not None and t<=now else None
    for kind,a in gaps(c,now):
        job=eligible(kind,a)
        if job:return job
    if not grant:return
    # Explicitly scoped IDs only. Do not expand the existing retention window.
    # The grant can recover a missing fixture that never appeared on the schedule.
    ids={r[0] for r in c.execute('select id from major_fixtures')}
    for fid in sorted(grant['ids']-ids):
        if type(fid)!=int or not 0<fid<10**15:continue
        job=eligible('Granted fixture',dict(id=fid))
        if job:return job

def checkpoint(c,cfg,now):
    if not live.enabled(cfg,now) or not net.scoped(c):return 'Major collection paused or outside scope'
    if live._active(c,now) or cfg['next_live']-now<30 or live.due(c,cfg,now)[0]:return 'Foreground has priority'
    if c.execute('select 1 from major_pacing where id=1 and (other>? or delay>?)',(now,now)).fetchone():
        return 'Respecting scheduler backoff'
    if not cfg['last_live'] or not 0<=now-cfg['last_live']<180 or cfg['last_error']:return 'Awaiting healthy live sweep'
    if cache.schedule.cooldown(c,now) or not capacity(c,now):return 'Preserving live quota'
    # A scoped Major collector can repair a known gap under its original limits.
    # Never switch legacy installations to provider-only policy.
    import collector34,channels44,math
    state=collector34.snapshot('sportmonks',now)
    if state['paused'] or not channels44.due('api_sportmonks',preview=True):return 'Shared allowance or pause'
    room=state['remaining']
    if not policy29.active():
        used=c.execute('select count(*) from usage where day=? and host=?',(worker.day(),net.HOST)).fetchone()[0]
        hour=c.execute('select count(*) from major_calls where started>?',(now-3600,)).fetchone()[0]
        if hour>=net.MAX_HOUR*.9:return 'Preserving hourly live capacity'
        room=min(room if room is not None else net.WINDOW,net.WINDOW-used)
    pages=c.execute("select v_pages from cg_ext_collection35 where id='1'").fetchone()[0]
    if room is not None and room<=math.ceil((state['reset']-now)*pages/live.LIVE_SECONDS/.92):
        return 'Preserving daily live capacity'
    budget=live_costs.budget(c,core.DATA,now)
    if budget['paused'] or budget['level']!='Within limit':return 'Budget hold'
    net.check(c,now,cfg['pin'],False,'fixtures')
    return ''

def accept(c,old,raw,kind,now,grant,ms):
    if type(raw)!=dict or raw.get('id')!=old['id']:return 'Identity withheld'
    a=mm.normalize(raw,now,old if old.get('events') else None)
    if (a.get('status')!='Completed' or not a.get('consistent') or a.get('changed')
        or not now-32*DAY<=a['start']<now or a.get('provider_status','').lower() not in ('finished','completed')):
        return 'No confirmed improvement'
    if kind=='Granted fixture':
        if not grant or old['id'] not in grant['ids'] or a['start']<grant['start']:return 'Scope withheld'
        # Retain only in the volatile research lane, never as an unlicensed archive.
        import intake31
        intake31.observe(a,raw)
        return 'Scoped projection'
    if any(a.get(k)!=old.get(k) for k in ('start','venue_id','league_id','format','innings','team_ids','periods','score')):
        return 'Conflicting result withheld'
    if kind=='Missing lineup' and (not a.get('lineup') or a['delivery_ids']!=old.get('delivery_ids')):
        return 'No confirmed improvement'
    if not a.get('events'):return 'No confirmed improvement'
    item=cache.store(c,raw,now,True,ms)
    return 'Reconciled' if item and item.get('consistent') else 'Withheld'

def run(c):
    import incremental31
    now=time.time();cfg=live._ctl(c)
    reason=checkpoint(c,cfg,now)
    if reason:return reason
    init(c)
    c.execute('delete from util35_jobs where at<?',(now-32*DAY,));c.commit()
    grant=incremental31.rights(core.DATA,now)
    job=choose(c,now,grant)
    if not job:return 'No new eligible gap'
    kind,old,key,n=job
    # A crash keeps an interrupted reservation. Never loop on the same unknown outcome.
    c.execute("insert or replace into util35_jobs values(?,?,?,null,?,'Reserved')",(key,kind,n,now))
    c.commit()
    due=None;result='Interrupted'
    try:
        raw,meta=net.fetch('fixtures/'+str(old['id']),net.FULL,expected=cfg['pin'])
        now=time.time()
        if meta.get('http')==401:
            c.execute('update major_ctl set enabled=0 where pin=?',(cfg['pin'],));c.commit()
        if raw is None:
            result='Provider hold'
            if n<3 and (meta['http'] in (None,429) or meta['http']>=500):
                due=max(now+300*2**(n-1),meta.get('retry') or 0)
        elif not live.enabled(live._ctl(c),now) or net.pin(core.DATA)!=cfg['pin'] or live_costs.budget(c,core.DATA,now)['paused']:
            result='Scope changed'
        else:
            current=incremental31.rights(core.DATA,now)
            if kind=='Granted fixture' and grant!=current:result='Scope changed'
            else:result=accept(c,old,raw,kind,now,current,meta.get('ms'))
    finally:
        c.rollback()
        c.execute('update util35_jobs set due=?,status=? where token=?',(due,result,key));c.commit()
    return result

def tick():
    global STATE
    import field_watch44
    field_watch44.tick()
    if worker.offline() or not live.LOCK.acquire(False):return {'status':'Offline or foreground active'}
    try:
        with cache.schedule.exclusive() as owner,core.db() as c:
            STATE=run(c) if owner else 'Foreground has priority'
    except Exception as exc:STATE='Withheld · '+type(exc).__name__
    finally:live.LOCK.release()
    return {'status':STATE}

def limits(c,now,budget):
    import news_weather,queue22,context19
    groups=collections.defaultdict(lambda:[0,0])
    for host,count,today in c.execute("select host,count(*),sum(day=?) from usage group by host",(worker.day(),)):
        k=live_costs.HOSTS.get(host,'headlines')
        groups[k][0]+=count;groups[k][1]+=today
    cfg=news_weather._config()
    plan=queue22.plan(c,cfg,now,budget)
    radar={}
    try:
        import radar27
        auth=radar27.authority(now)
        if auth and radar27.r._path().exists():
            with closing(sqlite3.connect(radar27.r._path().as_uri()+'?mode=ro',uri=True)) as db:
                radar=radar27.caps(db,auth,now)
    except Exception:pass
    left=radar.get('available')
    rows=[]
    def add(k,allowance,remaining,reset,note):
        calls,today=groups[k]
        rows.append(dict(name=live_costs.SERVICES[k],calls=calls,today=today,allowance=allowance,
             remaining=remaining,reset=reset,note=note,estimated=next(s['estimated'] for s in budget['services'] if s['key']==k)))
    add('sportmonks','2,000 per endpoint/hour',None,None,'Local plan guard. See dated response headers for remaining calls. No inferred reset.')
    add('sportradar',str(radar['limit'])+' / '+str(radar['period'])+' days' if radar else 'Unknown',left,None,
        'Snapshot less usage and '+str(radar['reserve'])+' reserved. No provider balance check.' if radar else 'No usable trial snapshot')
    if radar:rows[-1].update(snapshot_at=radar['asof'],expires=radar['expires'])
    add('ai',str(plan['limit'])+' per project day' if policy29.rpd(cfg) else str(plan['limit'])+' / 25h',
        max(0,plan['limit']-plan['rolling']),context19.project_reset(now) if policy29.rpd(cfg) else None,
        'Local estimate. Other clients unknown. '+str(plan['queued'])+' eligible jobs. ₹'+str(budget['gemini']['remaining'])+' available.')
    used=c.execute('select count(*) from usage where host=? and stamp>?',(worker.WEATHER,now-DAY)).fetchone()[0]
    add('openmeteo','10,000 units / 24h',max(0,10000-3*used),None,'Conservative private estimate at three units per multi-field request. Grid moisture proxy only.')
    rows[-1].update(windows=[dict(seconds=length,units=limit,estimated_used=3*c.execute(
        'select count(*) from usage where host=? and stamp>=?',(worker.WEATHER,now-length)).fetchone()[0])
        for length,limit in ((60,600),(3600,5000),(DAY,10000),(30*DAY,300000))])
    add('headlines','Source-specific',None,None,'AI requires explicit rights. Reading is separate.')
    for k in ('gnews','other','opencricket'):
        if groups[k][0]:add(k,'Source-specific',None,None,'No inferred provider balance.')
    return rows

def report():
    import incremental31,intake31
    now=time.time()
    with core.db() as c:
        b=live_costs.budget(c,core.DATA,now)
        endpoints=[]
        for resource,n,objects,ok,hour in c.execute("""select resource,count(*),coalesce(sum(n),0),
            sum(case when http=200 and reason='OK' then 1 else 0 end),sum(started>?) from major_calls group by resource""",(now-3600,)):
            hdr=c.execute("select remaining,finished,reset from major_calls where resource=? and remaining is not null order by id desc limit 1",(resource,)).fetchone()
            left,at,reset=hdr or (None,None,None)
            endpoints.append(dict(resource=resource,calls=n,objects=objects,success=ok,hour=hour,remaining=left,reported_at=at,reset=reset,errors=n-ok))
        n,completed,held,leagues,venues=c.execute("""select count(*),count(case when status='Completed' then 1 end),
            count(case when status='Completed' and coalesce(json_extract(detail,'$.consistent'),0)=0 then 1 end),
            count(distinct league),count(distinct json_extract(summary,'$.venue_id')) from major_fixtures""").fetchone()
        players=c.execute("""select count(distinct json_extract(x.value,'$.player_id')) from major_fixtures f,
            json_each(f.detail,'$.lineup') x where f.detail is not null""").fetchone()[0]
        jobs=[dict(kind=k,status=s,attempts=n,at=t,due=d) for k,s,n,t,d in c.execute(
              'select kind,status,attempts,at,due from util35_jobs order by at desc limit 32')] if exists(c,'util35_jobs') else []
        queued=c.execute('select count(*) from util35_jobs where due is not null').fetchone()[0] if jobs else 0
        access=incremental31.rights(core.DATA,now)
        with intake31.LOCK:games=intake31.BOX['fixtures'].copy()
        ready=incremental31.authorized(games,access,now)
        summary=dict(fixtures=n,completed=completed,gaps=sum(1 for _ in gaps(c,now)),withheld=held,
            queued=queued,granted=len(access.get('ids',())),training_candidates=len(ready),
            competition_count=leagues,venue_count=venues,player_count=players)
        summary['empty_sweeps']=c.execute("select count(*) from major_calls where resource='livescores' and kind='sync' and http=200 and reason='OK' and n=0").fetchone()[0]
        summary['usable_cards']=c.execute("select count(*) from major_fixtures where json_extract(detail,'$.consistent')=1 and json_array_length(detail,'$.events')>0").fetchone()[0]
        summary['active_cards']=c.execute("select count(*) from major_fixtures where status='Live'").fetchone()[0]
        summary['publications']=c.execute("select count(*) from sm_publication").fetchone()[0]
        providers=limits(c,now,b)
    with LOCK:
        activity=[dict(resource=k,fields=dict(FIELDS[k]),**{v:x[v] for v in ('requests','new','changed','same','held')}) for k,x in COUNTS.items()]
    return dict(providers=providers,endpoints=endpoints,activity=activity,state=STATE,summary=summary,jobs=jobs,
                note='The badge applies to spare-capacity repair only. UTC usage and retained page counts include repeats. Card changes are counted since worker start. Publications are separate from verified outcomes and training.')
