"""Shared score lane. Only the scheduler writes. No keys, raw envelopes or model calls on reads."""
import concurrent.futures,collections,hashlib,json,sqlite3,time,threading
import core,style50

DEFAULT=dict(floor=15,quiet=120,ttl=2,fresh=90,stream=True,fast=True,metrics=True,capacity=12000)
_POOL=concurrent.futures.ThreadPoolExecutor(1,thread_name_prefix='CreaseInference')
_LOCK=threading.RLock()
COUNT=collections.Counter()
TIMES=collections.defaultdict(lambda:collections.deque(maxlen=512))
def count(name,n=1):
    with _LOCK:COUNT[name]+=n
def sample(name,value):
    with _LOCK:TIMES[name].append(round(value,3))
def stats():
    def pct(a):
        x=sorted(a)
        return [x[round(p*(len(x)-1))] for p in (.50,.95,.99)] if x else None
    with _LOCK:return dict(counters=dict(COUNT),milliseconds={k:pct(v) for k,v in TIMES.items()})
def drain():_POOL.submit(lambda:None).result()
def policy(c):
    try:return {**DEFAULT,**(style50.get(c,'gateway52') or {})}
    except sqlite3.OperationalError:return dict(DEFAULT)
def digest(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
def revision(f):
    return digest([f.get(k) for k in ('id','format','team_ids','venue_id','innings','provider_status','target',
        'periods','delivery_ids','events','legal','last_roles','toss','lineup','rpc_target','rpc_overs','super_over','revised','corrections')])
def decorate(card,f):
    import public20
    card['revision52']=revision(f)[:24]
    card['lane52']='Recorded score'
    if f.get('consistent') and not (f.get('changed') or f.get('gaps')) and f.get('events'):
        last=f['events'][-1]
        try:
            import crease64
            state=crease64.live(f,card['revision52'])
            if state:card['crease64']=state
        except (ValueError,TypeError,IndexError,KeyError,AttributeError,ArithmeticError):
            count('role_hold64')
        card['last52']=dict(public20.fields(last,'batter bowler bat runs wicket extras wide noball legal'),
                            attempt=len(f['events']),legalCount=f.get('legal'))
    return card

def emit(row,scope):
    """A transient current card only. Never attach a forecast to an uncommitted review."""
    import guest44
    if row['status']!='Live' or not row['periods'] or row['gender']=='Unknown' or not all(row['team_ids']) or not row['start']:return
    if any(s in row.get('diagnostics',()) for s in ('Incomplete fixture identity or division','Delivery clock regressed','Outside live fixture window')):return
    if row.get('venue')=='Unconfirmed' or not row.get('league_id') or 'Unconfirmed' in row['teams']:return
    card=decorate(guest44._card(row,True),row)
    if card.get('last52') and not (row.get('super_over') or row.get('revised') or card.get('pause')):
        ids=row['delivery_ids']
        def seq(n):return digest([row['id'],row['innings'],ids[:n],[[b.get(k) for k in ('bat','runs','wicket','legal')] for b in row['events'][:n]]])[:20]
        b=row['events'][-1]
        card['event50']=dict(prefix=seq(-1),id=seq(len(ids)),n=len(ids),
            kind='wicket' if b.get('wicket') else 'boundary' if b.get('bat') in (4,6) else 'delivery',bat=b.get('bat'))
    stage='delivery' if card.get('last52') else 'score'
    card.update(lane52='Score received',reason='Checking this delivery for a forecast.' if stage=='delivery' else 'Delivery reconciliation pending.')
    return dict(stage=stage,scope=digest(scope),card=card)

def quick(c,k,cfg,now):
    # Reconstruct only the score projection already permitted for this call.
    v=preview(c,k,cfg,now)
    if not v:return
    b=v.get('last52')
    return dict(v,id=k,eligible=False,consistent=False,events=[b] if b else [],diagnostics=[v['reason']],
                delivery_count=b['attempt'] if b else 0,legal=b['legalCount'] if b else None,
                worker=dict(eligible=False,state='Checking delivery',reason=v['reason']),
                batting=[],bowling=[],lineup=[],pitch={},roles={},research=dict(forecast={},reason=v['reason']),
                score=' · '.join(str(t['team'])+' '+str(t['runs'])+'/'+str(t['wickets'])+' ('+str(t['overs'])+')' for t in v['periods']))

def preview(c,k,cfg,now):
    try:item=style50.get(c,'fast52:'+str(k))
    except sqlite3.OperationalError:return
    if not item or not cfg.get('enabled') or digest(cfg['pin'])!=item['scope']:return
    card=item['card']
    settings=policy(c)
    if not settings['fast']:return
    due=card['received']+settings['fresh']
    if not card['received']-2<=now<due:return
    return dict(card,freshUntil=due,refreshAfter=5)

def stage(c,unique,scope,now,ms,bulk=True,*,receipt=None):
    import major_cache
    prepared={};updates={};totals=collections.Counter()
    settings=policy(c)
    for k,raw in unique.items():
        if raw is None:continue
        try:
            value=major_cache.prepare(c,raw,now,True,ms)
            prepared[k]=value
            if not value:continue
            row,_,prior,_=value
            if settings['metrics']:
                import efficiency53
                totals.update(efficiency53.field_counts(raw))
            changed=not prior or revision(row)!=revision(prior)
            if settings['metrics']:
                if prior and not prior.get('consistent'):
                    import recovery21
                    prior=recovery21.before(c,k,prior)
                delta=efficiency53.attempts(row,prior)
                totals.update(usable=delta['usable'],bulkUnique=delta['new'] if bulk else 0,unique=delta['new'],repeat=delta['repeated'],
                    corrections=delta['corrections'],editedAttempts53=delta['edits'],gaps=delta['gaps'],same=int(not changed),normalized=1)
                if receipt and receipt.get('id'):receipt.setdefault('_stage',{})[k]=delta
            if settings['fast'] and changed:
                item=emit(row,scope)
                if item:updates[k]=item
        except (ValueError,TypeError,KeyError,IndexError,OverflowError,AttributeError):
            # Let the existing per-match isolation and repair path classify bad inputs.
            prepared.pop(k,None)
    if settings['metrics']:sample('receive to normalized',1000*(time.time()-now))
    if c.execute("select 1 from sqlite_master where name='cg_ext_style50'").fetchone():
        c.execute("delete from cg_ext_style50 where id glob 'fast52:*' and v_stamp<?",(now-90,))
        for k,value in updates.items():style50.put(c,'fast52:'+str(k),value)
        if settings['metrics']:
            totals.update(bulkPages=int(bulk),detailPages=int(not bulk),
                emptyPages53=int(bulk and not unique),noChange53=int(bulk and bool(unique) and totals['same']==len(unique)))
            totals.update(style50.get(c,'counts52') or {})
            style50.put(c,'counts52',dict(totals))
        if updates:style50.put(c,'wake52',now)
        c.commit()
        if settings['metrics']:
            elapsed=1000*(time.time()-now)
            sample('receive to score commit',elapsed)
            if updates and receipt and receipt.get('id'):receipt['scoreCommitMs']=round(elapsed,3)
    return prepared

def consume(run,scope,*args):
    # A single outstanding page under the cross-process ingestion lease. No unbounded backlog.
    def work():
        import major_live
        with core.db() as db:
            cfg=major_live._ctl(db)
            if not major_live.enabled(cfg,time.time()) or cfg['pin']!=scope:return
            return run(db,*args)
    t=time.perf_counter()
    try:return _POOL.submit(work).result()
    finally:sample('ordered worker wait incl inference',(time.perf_counter()-t)*1000)

def finish(c,k):
    if c.execute("select 1 from sqlite_master where name='cg_ext_style50'").fetchone():
        if c.execute("delete from cg_ext_style50 where id=?",('fast52:'+str(k),)).rowcount:
            style50.put(c,'wake52',time.time())

def tick(c):
    try:return style50.get(c,'wake52')
    except sqlite3.OperationalError:return None

def frames(packet,previous=None):
    """SSE cursor survives reconnect via full replacement. Missing properties are explicit removals."""
    match=packet['match']
    receipt=match.get('received') or 0
    stamp=int(receipt*1_000_000)
    if previous and previous[1]==match and previous[2]==packet['until']:
        cursor=previous[0]
    else:
        cursor=max(stamp,previous[0]+1 if previous else 1)
    state=cursor,match,packet['until']
    def frame(fields):
        data=dict(cursor=cursor,key=match['id'],until=packet['until'],now=packet['now'],**fields)
        return ('id: '+str(cursor)+'\nevent: match52\ndata: '+json.dumps(data,allow_nan=False,separators=(',',':'))+'\n\n').encode()
    full=frame(dict(snapshot=match))
    if not previous:return state,full,full
    if previous[0]==cursor:return state,full,None
    old=previous[1]
    diff=frame(dict(base=previous[0],set={k:v for k,v in match.items() if k not in old or old[k]!=v},
                    drop=sorted(old.keys()-match.keys())))
    return state,full,min(full,diff,key=len)

def report(c):
    import collector34,major_live,major_http,live_costs,live_validation as lab,stream43,health47
    now=time.time()
    cfg=major_live._ctl(c)
    cost=live_costs.budget(c,core.DATA,now)
    feed=major_live._feed(c,cfg,now,*major_live._view(c,now))
    # Counts reflect available log coverage, never invented billing units.
    calls=c.execute("""select count(*),sum(started>=?),sum(started>=?),sum(http=429),sum(http>=500),
         sum(case when resource='livescores' then 1 else 0 end),
         avg(case when resource='livescores' and http=200 then n end),min(started)
         from major_calls where started>=?""",(now-3600,now-86400,now-30*86400)).fetchone()
    sources={}
    for name in ('sportmonks','sportradar','gemini'):
        try:
            z=collector34.summary(name)
            sources[name]={k:z.get(k) for k in ('used','remaining','limit','reset','paused','reason')}
            sources[name].update({k:z['detail'].get(k) for k in ('http','cache_hits','merged','observed','tokens','pages_today','header_retry','retry','windows','gap','earliest','until','vendor','recovery','hold')})
        except (ValueError,KeyError,OSError,sqlite3.Error,TypeError):sources[name]=None
    rights={}
    try:
        import hosting44,viewer_edge34
        p=hosting44.read()['policy']
        rights={k:bool(p.get(k) and p['online'] and not p['maintenance'] and now<p['until']) for k in ('fixtures','scores','forecasts','history')}
        rights['sources']=list(viewer_edge34.sources(p))
    except (ValueError,KeyError,OSError,sqlite3.Error,TypeError):pass
    verified=None
    cfg=lab.journal._policy(core.DATA,now)
    if cfg:
        item=lab._cache.get((core.DATA,cfg['token']))
        if item and 0<=now-item[0]<300:
            verified={k:item[1].get(k) for k in ('completed','eligible','calibration','metrics')}
    import engine_global,prospective54,player54
    proof=dict(active=engine_global.VERSION,authorized=bool(cfg),assessment=None,asOf=None,
               components=[prospective54.BASE,*prospective54.PRIMARY,prospective54.FULL])
    if cfg and item and 0<=now-item[0]<300:
        proof.update(assessment=item[1].get('independent54'),asOf=item[0])
    proof['assets']={}
    proof['profilePrep']=player54.warm_stats()
    for name,pin in [('open54.sqlite',player54.PIN),('context54.json.gz',player54.EXTRA_PIN),
                     ('style54.json',player54.STYLE_PIN)]:
        try:proof['assets'][name]=bool(player54.revision(core.ROOT/name,pin))
        except (OSError,ValueError):proof['assets'][name]=False
    # Only the owner sees operational state. Do not publish raw station data.
    import match_weather49
    try:
        prefix=match_weather49.PREFIX
        checked=c.execute("select max(json_extract(v_body,'$.checked')) from cg_ext_open43 where id>=? and id<? and v_end>?",
                          (prefix,prefix+'g',now)).fetchone()[0]
        if isinstance(checked,(float,int)) and 0<checked<=now:proof['lastWeatherCheck']=checked
    except sqlite3.Error:pass
    proof['primary']=prospective54.single_source(c)
    proof['artifact']=prospective54.artifact()
    settings=policy(c)
    import efficiency53
    detail=efficiency53.explain(c,now,sources,feed,settings)
    # Local UTC planning and dated endpoint evidence have independent clocks.
    # A bulk header without a reset never supplies a fixture allowance.
    plan=detail.get('adaptive')
    if plan:
        budget=major_live.sweep_budget(c,sources['sportmonks'],now,plan['pages'])
        budget['datedFixtureRemaining'],budget['fixtureReset']=major_http.available(c,'fixtures',now)
        detail['sweepBudget']=budget
        if (budget['localShort'] or budget['bulkShort']) and not (sources['sportmonks'].get('reason') or feed['error']):
            detail['hold']='Waiting for enough allowance to finish the estimated live sweep'
    detail['learning']=efficiency53.learning(core.DATA,now)
    import transfer53
    detail['profiles']=transfer53.options()
    import quota54
    return dict(liveProof54=proof,validation54=quota54.report(c,now,detail.get('yield53')),efficiency53=detail,settings=settings,stamp=digest(settings),undo=bool(style50.get(c,'undo52')),
        change=[r[0] for r in c.execute("select stamp from audit where action='Feed efficiency' order by rowid desc limit 5")],
        at=now,calls=dict(zip(('last30d','hour','day','429','5xx','bulk','perBulk','first'),calls)),
        endpoint='livescores · '+major_http.FULL,collector=sources,counts=style50.get(c,'counts52') or {},
        feed=feed,resources=health47.report(),review=style50.get(c,'live'),stream=stream43.status(),
        budget={k:cost[k] for k in ('cap','estimated','alert_inr','gemini','recorded','reported','level')},
        worker=stats(),verified=verified,rights=rights,publications=c.execute("select count(*) from sm_publication").fetchone()[0])

def owner(c,q):
    import accounts40
    check=style50.check
    if q=={'op':'efficiency52'}:return report(c)
    check(q['op'] in ('set52','undo52','profiles53') and q.get('confirm') is True)
    accounts40.reauth(c,q.get('current'))
    c.execute('begin immediate')
    old=policy(c)
    check(q.get('stamp')==digest(old))
    if q['op']=='profiles53':
        import transfer53
        result=transfer53.configure(q)
        style50.audit(c,'Derived profile exchange',result)
        c.commit()
        return result
    v=q.get('settings') if q['op']=='set52' else style50.get(c,'undo52')
    check(type(v)==dict and set(v)==set(DEFAULT))
    for k,(lo,hi) in dict(floor=(15,120),quiet=(120,1800),fresh=(15,90),ttl=(1,3),capacity=(1,12000)).items():
        check(type(v[k]) is int and lo<=v[k]<=hi)
    check(all(type(v[k]) is bool for k in ('metrics','fast','stream')))
    style50.put(c,'undo52',old)
    style50.put(c,'gateway52',v)
    style50.audit(c,'Feed efficiency',dict(previous=old,next=v))
    c.commit()
    return dict(saved=True)
