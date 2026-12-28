"""Bounded diagnostics, conservative quiet-page pacing and budget experiments. No network."""
import math,time,sqlite3,json,logging,collections
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime,timezone

def calendar_complete(c,start,now,usable):
    """Mark only complete, nonempty rolling calendars. Never copy scores or keys."""
    import intel38
    intel38.put(c,'calendar54',dict(start=start,through=now) if usable and
        0<=now-start<3600 else {},now+10800)

def idle_window(c,now):
    """A directory row alone may be years ahead or be a single detail receipt."""
    import intel38
    if not intel38.exists(c):return None
    seen=intel38.get(c,'calendar54',now)
    if not seen or not 0<=now-seen['through']<10800:return None
    if c.execute("select 1 from major_pages where kind in ('schedule','live','window:-1')").fetchone():return None
    if c.execute("""select 1 from major_fixtures where status='Live' or
       (status='Upcoming' and (start is null or start<=0 or start between ? and ?)) limit 1""",
       (now-5*86400,now+3600)).fetchone():return None
    nxt=c.execute("select min(start) from major_fixtures where status='Upcoming' and start>?",(now,)).fetchone()[0]
    if not nxt or nxt>seen['start']+13*86400:return None
    # A raw 200 is insufficient. No recent truncated sweep, adapter error or backoff.
    r=c.execute("select success,n,warning,aux_error from major_poll where k=1").fetchone()
    if not r or not r[0] or not 0<=now-r[0]<=3900 or r[1]!=0 or r[2] or r[3]:return None
    tail=c.execute("""select n,http,started from major_calls where kind='sync' and resource='livescores'
         order by id desc limit 3""").fetchall()
    if len(tail)!=3 or any(n!=0 or http!=200 or not 0<=now-t<=4*3600 for n,http,t in tail):return None
    # Preserve a discovery heartbeat and a full hour of ordinary pre-match checks.
    return dict(calendarUTC=seen['through'],nextStartUTC=nxt,
        maxQuietSeconds=max(0,int(min(3600,nxt-3600-now,seen['through']+10800-now))))

def recheck(c,now,period,failed=False):
    """A fixture moved forward while asleep. Preserve existing short polls and cooldowns."""
    deadline=c.execute('select next_live from major_ctl where k=1').fetchone()
    if not deadline or not deadline[0] or deadline[0]<=now+period:return
    nxt=c.execute("select min(start) from major_fixtures where status='Upcoming' and start>?",(now,)).fetchone()[0]
    wake=now+600 if failed else deadline[0]
    if nxt:wake=min(wake,nxt-300)
    if c.execute("""select 1 from major_fixtures where status='Live' or
             (status='Upcoming' and start between ? and ?) limit 1""",(now-1800,now+300)).fetchone():
        wake=now
    c.execute('update major_ctl set next_live=min(next_live,?) where k=1',(max(now+period,wake),))

def empty_floor(c,now,interval,left,live):
    # Only a successful empty first page with no possible action near a known start.
    # Never move a poll earlier. Caller caps the result at the next start and UTC reset.
    if live or left is None or left<=0:return interval
    if c.execute("select 1 from major_fixtures where status='Live' or (status='Upcoming' and start between ? and ?) limit 1",(now-3600,now+300)).fetchone():return interval
    quiet=idle_window(c,now)
    if quiet and quiet['maxQuietSeconds']>=1800:
        return max(interval,quiet['maxQuietSeconds'])
    if not c.execute("select 1 from major_fixtures where status='Upcoming' and start>? and received between ? and ? limit 1",(now+300,now-21600,now)).fetchone():return interval
    prev=c.execute("""select n,http from major_calls where kind='sync' and resource='livescores'
                      order by id desc limit 3""").fetchall()
    if len(prev)<3 or any(n!=0 or status!=200 for n,status in prev):return interval
    # At most 30 minutes between probes, only on a populated calendar.
    nxt=c.execute("select min(start) from major_fixtures where status='Upcoming' and start>?",(now,)).fetchone()[0]
    return max(interval,min(1800,int(nxt-now-300)))

def window(cap,seconds=17*3600,pages=1,other=96):
    if not (type(cap) is int and cap>=0 and pages>=1 and seconds>=1):return {}
    left=max(0,cap-other)
    return dict(liveHours=seconds/3600,pages=pages,nonLive=other,shortest=math.ceil(seconds/(left//pages)) if left>=pages else None,
        estimate=[dict(seconds=s,requests=(n:=math.ceil(seconds/s)*pages+other),excess=max(0,n-cap)) for s in (15,30,45,60,90,120)])

def explain(c,now,sources,feed,settings):
    origin=sources.get('sportmonks') or {}
    left,cap,reset=[origin.get(x) for x in ('remaining','limit','reset')]
    interval=feed.get('period_seconds') or 0
    pages=(c.execute("select v_pages from cg_ext_collection35 where id='1'").fetchone() or [1])[0] or 1
    pages=max(1,int(pages))
    rows=c.execute("""select case when resource like 'fixtures/%' then 'fixture detail' else substr(resource,1,32) end bucket,
               count(*),sum(case when http=200 and n=0 then 1 else 0 end),sum(case when retry>started then 1 else 0 end),
               sum(case when http>=400 then 1 else 0 end),round(avg(elapsed),1) from major_calls
               where started>=? group by bucket order by 2 desc limit 20""",(int(now//86400)*86400,)).fetchall()
    by=[dict(zip(('endpoint','calls','empty','retryDeadline','errors','meanHTTPms'),row)) for row in rows]
    reserved=max(math.ceil((cap or 0)*.08),sum(r['calls'] for r in by if r['endpoint']!='livescores'))
    provider=(origin.get('observed') or {}).get('provider_remaining')
    cause='Current sweep'
    if origin.get('reason'):cause=origin['reason']
    elif left==0:cause='Local allowance spent. Await UTC reset.'
    elif feed.get('error'):cause='Collection error or cooldown'
    elif feed.get('in_progress'):cause='Incomplete sweep'
    elif feed.get('last_count')==0:cause='Last sweep returned no active fixture. Match status still requires confirmation.'
    elif feed.get('stale'):cause='No fresh accepted sweep'
    elif not feed.get('last_success'):cause='Awaiting initial sweep'
    idle=idle_window(c,now)
    if idle and not origin.get('reason') and not feed.get('error') and left and feed.get('last_count')==0:
        cause='No live fixture in the last completed sweep. Next scheduled start '+datetime.fromtimestamp(idle['nextStartUTC'],timezone.utc).strftime('%d %b %H:%M UTC')+'. Quiet discovery continues.'
    elif interval>settings['fresh']:cause+=' · Polling interval exceeds freshness. Next-ball coverage may be intermittent.'
    projected=None
    if reset and interval and origin.get('used')!=None:
        due=max(now,feed.get('next_attempt') or now)
        projected=origin['used']+max(0,math.ceil((reset-due)/interval))*pages
    import major_schedule,live_costs
    plan=None
    if reset and reset>now:
        state=dict(remaining=left,reset=reset,detail=dict(gap=origin.get('gap') or 0,windows=origin.get('windows') or {}))
        plan=major_schedule.rolling(c,state,now,pages)
    vendor=origin.get('vendor') or []
    utc=lambda t:datetime.fromtimestamp(t,timezone.utc).isoformat() if type(t) in (float,int) and 0<t<253402300799 else None
    return dict(utc=origin.get('used'),limit=cap,remaining=left,headerRemaining=vendor[0] if vendor else provider,
        resetIST=utc(reset) and datetime.fromtimestamp(reset,timezone.utc).astimezone(
            live_costs.IST).isoformat(),vendorReset=utc(vendor[1]) if vendor else None,
        vendorAt=utc(vendor[3]) if vendor else None,vendorRetry=utc(origin.get('header_retry')),
        expiry=utc(origin.get('until')),earliest=utc(origin.get('earliest')),hold=origin.get('hold'),
        adaptive=plan,yield53=report_yield(c,now,origin),
        reset=datetime.fromtimestamp(reset,timezone.utc).isoformat() if reset else None,interval=interval,
        cause=cause,quietWindow=idle,continuousDemandAtCurrentCadence=projected,utcEndpoints=by,
        scenario=window(cap,pages=pages,other=reserved))


def learning(data,now):
    import relay38,matrix53
    import json
    snapshot=matrix53.status()
    try:
        status=relay38.report()
        peer=status.get('peer') or {}
        local=status['role']=='Laptop'
        if local:
            file=data/'manager35'/'worker50.json'
            if file.is_file() and not file.is_symlink() and file.stat().st_size<1024:peer=json.loads(file.read_bytes())
        evidence={k:peer.get(k) for k in ('check','fit','evaluation','fits','studies48','review48','votes48')}
        for k in ('check','fit','evaluation','review48'):
            v=evidence[k]
            evidence[k]=datetime.fromtimestamp(v,timezone.utc).isoformat() if type(v)==int and 0<v<=now+60 else None
        evidence.update(source='Local worker' if local else 'Paired laptop counters',promotion='No automatic replacement from descriptive profiles',
            review='See independent settlement below. Research publications and worker checks are separate.')
        transport={k:status.get(k) for k in ('role','paired','status','last_sync','acknowledged','received','pending','held','channels','profiles53','alerts')}
        transport['commentaryGate']='Aligned fit only: 1500 rows, 75 games, 30 dates. Blend >=400, at least 12 wickets per fit and blend. Later test required.'
        transport['next']='Check matching fixture, private transfer, training, clock and retention scopes on both peers. Do not infer any grant from a token.'
        return dict(matrix=snapshot,relay=transport,evidence=evidence)
    except Exception as e:
        return dict(matrix=snapshot,relay={'state':'Unavailable · '+type(e).__name__},evidence=None)

def field_counts(f):
    """Presence per fixture observation, never commentary text or proof of rights."""
    if type(f)!=dict:return {}
    flag=f.get('commentaries')
    out={'observations53':1,'commentaryYes53':int(flag is True),'commentaryNo53':int(flag is False),
        'commentaryMissing53':int(type(flag) is not bool)}
    for name in ('balls','runs','batting','bowling','scoreboards','lineup','venue','tosswon','localteam','visitorteam'):
        x=f.get(name)
        if isinstance(x,dict) and 'data' in x:x=x['data']
        out[name+'53']=int(isinstance(x,(dict,list)) and bool(x))
    return out


# Delivery statistics are private operational telemetry, not a training grant.
# No URLs, account identifiers, player identity, text or provider bodies in this ledger.
_REQUEST=ContextVar('major53',default=None)
_LOG=logging.getLogger(__name__)
_ADDITIVE='seen fixtures changed new initialAttempts additionalAttempts repeated edits corrections gaps recovered fields profiles missing expected eligible eligibleOrigins shadow publications invalid scorecards withdrawals'.split()
def purpose(c,action,k):
    if action=='detail':
        row=c.execute('select status from major_fixtures where id=?',(k,)).fetchone()
        return {'Live':'Repair live prefix','Completed':'Reconcile result','Upcoming':'Toss or XI'}.get(row[0] if row else None,'Card request')
    if action=='window':return 'Current-day discovery' if k[0]==-1 else 'Calendar extension'
    if action=='live':
        return 'Live sweep' if c.execute("select 1 from major_fixtures where status='Live' limit 1").fetchone() else 'Bulk discovery'
    return 'Fixture calendar' if action=='schedule' else 'League inventory'

def reused(route,manual):
    # Cache hits and in-flight followers spend no reservation. Count them
    # without a database write or creating a false upstream request receipt.
    import collector34
    lane=(_REQUEST.get() or {}).get('lane') or ('Owner probe' if manual else 'Background enrichment')
    label=lane+' / '+route.split('/')[0]
    with collector34.LOCK:collector34.COUNTS['sportmonks','avoided53',label]+=1

def ticket(route,manual,page,uid):
    r=_REQUEST.get()
    if r is None:r={'lane':'Owner probe' if manual else 'Background enrichment'}
    r.update(id=uid,page=page,endpoint='fixture detail' if route.startswith('fixtures/') else route.split('/')[0])
    return r

def _write(c,r):
    import intel38
    if not r.get('id') or not intel38.exists(c):return
    key='yield53:'+str(r['id'])
    intel38.put(c,key,{k:v for k,v in r.items() if not k.startswith('_')},r['at']+172800)

def wire(c,r,result,at):
    """Log the physical attempt even if normalization never completes or the provider rejects it."""
    try:
        import gateway52
        if not gateway52.policy(c)['metrics']:
            r.clear()
            return
        r.update(at=at,http=result['http'],elapsedMs=result['ms'],pages=result.get('pages'),
            received=result['count'],status=result['reason'],remaining=result['remaining'],
            reset=result['reset'],retry=result['retry'],retryAfter=result.get('header_retry'))
        _write(c,r)
        if r['id']%32==1:
            c.execute("delete from cg_ext_intel38 where id glob 'yield53:*' and v_end<=?",(at,))
    except Exception:
        r.clear()
        _LOG.warning('Request metrics unavailable')

@contextmanager
def observe(c,action,k):
    """One mutable receipt passed to the ordered accept worker. No per-viewer writes."""
    r={'lane':purpose(c,action,k)}
    token=_REQUEST.set(r)
    try:
        yield r
    except Exception:
        if r.get('id'):r['rejected']=1
        raise
    else:
        if r.get('id'):r['processed']=True
    finally:
        _REQUEST.reset(token)
        if r.get('id') and not c.in_transaction:
            try:
                _write(c,r)
                c.commit()
            except Exception:
                c.rollback()
                _LOG.warning('Yield counters unavailable')

def attempts(row,prior):
    """Compare a consistent innings with its own previous version, never aggregate scores."""
    prior=prior or {}
    before=dict(zip(prior.get('delivery_ids') or (),prior.get('events') or ())) if row.get('innings')==prior.get('innings') else {}
    accepted=dict(zip(row['delivery_ids'],row['events'])) if row['consistent'] else {}
    overlap=before.keys() & accepted.keys()
    edits=sum(before[k]!=accepted[k] for k in overlap)
    # The first retained prefix may include dozens of deliveries before startup.
    # A later increment is an observed change, never proof of pre-event timing.
    new=len(accepted)-len(overlap)
    return dict(new=new,initialAttempts=0 if before else new,additionalAttempts=new if before else 0,
        repeated=len(overlap)-edits+row['duplicates'],edits=edits,
        corrections=int(bool(row['changed'])),gaps=int(bool(row['gaps'])),usable=len(accepted))

def card_changes(x,prior):
    def frozen(row,name):
        return {(p.get('team'),p.get('player_id'),p.get('innings')):p for p in row.get(name,[])}
    return sum(1 for name in ('bowling','batting') if x.get(name) and frozen(x,name)!=frozen(prior,name))

def changed_fields(x,old,prior):
    keys='status start venue_id league_id team_ids season_id format gender score toss result target periods'.split()
    count=sum(1 for k in keys if x.get(k) not in (None,'','Unconfirmed','Unknown',[]) and x.get(k)!=old.get(k))
    # Preserve the distinction between an explicit false (withdrawn XI or revised terms)
    # and a thin schedule page which never included the detailed scorecard.
    for name in ('rpc_overs','rpc_target','scorer_batter','scorer_bowler','provider_status','revised','xi_confirmed'):
        if name not in x or x[name] in ('',None):continue
        if name=='xi_confirmed' and not x.get('lineup'):continue
        if name not in old and not x[name]:continue
        count+=int(x[name]!=old.get(name))
    count+=card_changes(x,prior)
    fields='player battingstyle bowlingstyle position_id captain keeper substitute'.split()
    def known(row):
        return {(p['player_id'],p['team_id'],k):p[k] for p in row.get('lineup',[]) for k in fields
            if p.get('player_id') and p.get('team_id') and p.get(k) not in (None,'','Unconfirmed','Unknown')}
    previous=known(prior)
    profiles=sum(previous.get(k)!=v for k,v in known(x).items())
    return count,profiles

def accept(c,r,k,x,prepared,raw,at):
    """Only attach yield after cache.store committed. A failed counter must not reject a score."""
    try:
        import major_match as mm
        d=r.get('_stage',{}).get(k,{})
        d.update(seen=1)
        if x:
            old,prior=prepared[1],prepared[2] or {}
            d['fields'],d['profiles']=changed_fields(x,old,prior)
            d['fixtures']=int(not old)
            if old.get('xi_confirmed') and x.get('lineup') and x.get('xi_confirmed') is False:d['withdrawals']=1
            d['scorecards']=card_changes(x,prior)
            d['changed']=int(any(d.get(field) for field in ('fields','profiles','fixtures','new','corrections','edits','withdrawals')))
            if r['endpoint'] in ('livescores','fixture detail') or r['lane'] in ('Toss or XI','Reconcile result'):
                d['eligible']=int(mm.eligible(x,at) and not x.get('repair_reason'))
                d['eligibleOrigins']=int(bool(d['eligible'] and d.get('new')))
                d['recovered']=int(bool((prior.get('gaps') or prior.get('repair_reason')) and
                    x['consistent'] and not x.get('repair_reason') and not x['changed']))
                d['shadow'],d['publications']=c.execute("""select count(*),count(p.seq) from sm_shadow s
                   left join sm_publication p using(seq) where s.fixture=? and s.received=?""",(k,at)).fetchone()
                if d.get('new') and x.get('stamp') and x['stamp']<=at:
                    d['editAgeMs']=round((at-x['stamp'])*1000,1)
                if d.get('new') and x.get('event_time') and x['event_time']<=at:
                    d['sourceMs']=round((at-x['event_time'])*1000,1)
            if d.get('recovered'):d['changed']=1
        coverage=field_counts(raw)
        required=['localteam','visitorteam','venue']
        if r['endpoint']=='livescores':required+=['balls','runs','batting','bowling','lineup','tosswon','scoreboards']
        missing=[key for key in required if not coverage.get(key+'53')]
        d.update(expected=len(required),missing=len(missing))
        for field in missing:
            target=r.setdefault('missingFields',{})
            target[field]=target.get(field,0)+1
        for field in _ADDITIVE:
            if d.get(field):r[field]=r.get(field,0)+d[field]
        if r['endpoint'] in ('livescores','fixture detail') or r['lane'] in ('Toss or XI','Reconcile result'):
            if len(r.setdefault('matches',{}))<100:
                r['matches'][str(k)]={key:v for key,v in d.items() if v}
            else:r['matchBreakdownTruncated']=True
    except Exception:
        r['incomplete']=True

def report_yield(c,now,origin):
    """Private aggregates for this UTC day. Cold-start and partial observation are explicit."""
    import intel38
    if not intel38.exists(c):return None
    lanes=collections.defaultdict(collections.Counter)
    matches=collections.defaultdict(collections.Counter)
    samples=collections.defaultdict(list)
    missing=collections.Counter()
    start=(int(now//86400))*86400
    recent=[]
    for raw, in c.execute("""select v_body from cg_ext_intel38 where id glob 'yield53:*'
            and v_end>=? and v_end<=? order by v_end desc limit 10000""",(start+172800,now+172800)):
        try:r=json.loads(raw)
        except (ValueError,TypeError):continue
        if not isinstance(r,dict) or not r.get('lane'):continue
        total=lanes[r['lane']]
        clean=r.get('status')=='OK' and r.get('processed') and not r.get('incomplete') and not r.get('rejected')
        steady=bool(clean and not any(r.get(k) for k in ('changed','leagues','edits','recovered','gaps','invalid')))
        total.update(calls=1,bytes=r.get('bytes',0),bytesMeasured=int('bytes' in r),
            failed=int(r.get('status')!='OK'),continuations=int(r.get('page',1)>1),
            measured=int(bool(r.get('processed') and not r.get('incomplete'))),
            noChange=int(steady),emptyChecks=int(steady and not r.get('seen')),
            unchangedChecks=int(steady and bool(r.get('seen'))),
            productiveOverlap=int(bool(clean and r.get('repeated') and r.get('changed'))))
        total.update({key:r[key] for key in _ADDITIVE if key in r})
        missing.update(r.get('missingFields',{}))
        for key in ('elapsedMs','parseMs','scoreCommitMs'):
            if r.get(key)!=None:samples[key].append(r[key])
        for k,d in r.get('matches',{}).items():
            matches[k].update({key:d[key] for key in _ADDITIVE if key in d})
            for key in ('sourceMs','editAgeMs'):
                if key in d:samples[key].append(d[key])
        if len(recent)<12:recent.append({k:v for k,v in r.items() if k!='matches'})
    def roll(v):
        n=v['calls'] or v['seen']
        return dict(dict.fromkeys(_ADDITIVE,0) | dict(v),newPerCall=round(v['new']/n,3) if n else None,
            fieldsPerCall=round((v['fields']+v['profiles'])/n,3) if n else None,
            completenessPct=round(100*(1-v['missing']/v['expected']),1) if v['expected'] else None)
    def pct(values):
        a=sorted(values)
        return [a[math.ceil(p*len(a))-1] for p in (.5,.95)] if a else None
    totals=collections.Counter()
    for values in lanes.values():totals.update(values)
    bulk=collections.Counter(calls=0,measured=0,bytes=0,bytesMeasured=0,emptyChecks=0,unchangedChecks=0)
    for lane in ('Bulk discovery','Live sweep'):bulk.update(lanes.get(lane,{}))
    # Older receipts lack the split. Keep those deliveries unclassified.
    split=bulk['new']-bulk['initialAttempts']-bulk['additionalAttempts']
    measured=bulk['measured']
    bulkYield=dict(roll(bulk),unclassifiedAttempts=split,
        additionalPerCall=round(bulk['additionalAttempts']/bulk['calls'],3)
            if bulk['calls'] and not split and measured==bulk['calls'] else None)
    import collector34
    with collector34.LOCK:
        avoided={k[-1]:v for k,v in collector34.COUNTS.items() if k[:2]==('sportmonks','avoided53')}
    return dict(source='Sportmonks',sinceUTC=start,calls=totals['calls'],localReservations=origin.get('used'),
        processCacheHits=origin.get('cache_hits'),processMerged=origin.get('merged'),processAvoided=avoided,
        supplierUnits=None,incrementalBill=None,totals=roll(totals),bulkYield=bulkYield,lanes={k:roll(v) for k,v in lanes.items()},
        missing=dict(missing),perMatch={k:roll(v) for k,v in list(matches.items())[:100]},
        matchCount=len(matches),clipped=totals['calls']>=10000 or len(matches)>100,
        times={k:pct(samples[k]) for k in ('elapsedMs','parseMs','scoreCommitMs','editAgeMs','sourceMs')},
        recent=recent)
