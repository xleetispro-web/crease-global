"""Owner-only Sportradar timeline field audit. No raw events, claims or provider text retained.
The existing paired delivery reader remains separate and requires its own approval."""
from contextlib import closing
import json,re,sqlite3,time,hashlib
from email.utils import parsedate_to_datetime
import activation as auth, activation_sources as src,core,live_costs,providers,worker

HOST='api.sportradar.com'
VENDOR='sportradar'
LEVELS=('post','core','advanced','fielding')
MATCH=r'sr:match:[1-9][0-9]{0,14}'
BODY=r'sr:(?:sport_event|match):[1-9][0-9]{0,14}'
CONFIG='timeline-diagnostic.json'
TRIAL_SAMPLE=3
TRIAL_ATTEMPTS=20
WINDOW=30*86400
check=auth.check
SHOTS=set('defensive leave padded cut late_cut square_cut pull hook drive glance leg_glance ramp sweep reverse_sweep switch_hit paddle flick scoop'.split())
CONNECT=set('good poor play_miss inside_edge outside_edge hit_gloves'.split())
VARIANTS=set('stock slower variation wrong_un'.split())
def _term(v):
    return type(v) is str and 0<len(v.strip())<=120 and v.isprintable() and v.strip().lower() not in ('unknown','none','n/a','null','-','unspecified')
def _player(v):
    return type(v)is dict and type(v.get('id'))is str and bool(re.fullmatch('sr:player:[1-9][0-9]{0,15}',v['id']))
def _obj(v):
    return v if isinstance(v,dict) else {}
def _level(packet,event):
    levels=set()
    for owner in (packet,event):
        coverage=_obj(owner.get('coverage'))
        for group in ('sport_event_property','sport_event_properties'):
            v=coverage.get(group)
            for x in v if type(v)is list else [v]:
                if _obj(x).get('level') in LEVELS:levels.add(x['level'])
    return next(iter(levels)) if len(levels)==1 else ('Conflicting' if levels else 'Unspecified')

def profile(packet,expected,now):
    """Count fields actually supplied. Unknown values never stand in for tracked measurements."""
    event=_obj(packet.get('sport_event'))
    events=packet.get('timeline')
    check(event.get('id')==expected,'Timeline identity mismatch. Verify the event and route IDs.')
    check(type(events)is list and len(events)<=20000,'Timeline absent or invalid.')
    conditions=_obj(packet.get('sport_event_conditions')) or _obj(event.get('sport_event_conditions'))
    fields={key:_term(_obj(conditions.get(group)).get(key)) for group,keys in (
        ('pitch_info',('pitch_moisture','pitch_quality','grass_cover','boundary_position')),
        ('outfield_info',('outfield_conditions',)),('weather_info',('rain_conditions','wind_conditions','sky_conditions','temperature_range'))) for key in keys}
    names=('striker','non_striker','bowler','shot_type','connect','edge','play_miss','trace','shot_angle','zone_played_in',
           'delivery_type','bowling_end','bowling_from','beat_bat','pitch_xy','fielding','commentary','event_time','speed_value','line_code','length_code','team_id')
    counts=dict.fromkeys(names,0)
    seen=set();clocks=[];unknown=0
    for item in events:
        check(type(item)is dict,'Invalid timeline entries.')
        if item.get('type') not in providers.DELIVERY_TYPES:
            if item.get('batting_params') or item.get('bowling_params'):unknown+=1
            continue
        ident=item.get('id')
        check(type(ident) in (str,int) and 0<len(str(ident).strip())<=100 and str(ident) not in seen,'Duplicate or invalid timeline delivery ID.')
        seen.add(str(ident))
        batting=_obj(item.get('batting_params'));bowling=_obj(item.get('bowling_params'))
        comment=item.get('commentary')
        contact=batting.get('connect')
        supplied=dict(speed_value=any(type(bowling.get(k)) in (float,int) and 0<bowling[k]<300 for k in ('speed','bowling_speed','ball_speed')),
            line_code=_term(bowling.get('line')),length_code=_term(bowling.get('length')),
            team_id=bool(re.fullmatch(r'sr:competitor:[0-9]+',str(item.get('team_id','')))),striker=_player(batting.get('striker')),non_striker=_player(batting.get('non_striker')),
            bowler=_player(bowling.get('bowler')),shot_type=_term(batting.get('shot_type')) and batting['shot_type'] in SHOTS,
            connect=_term(contact) and contact in CONNECT,edge=contact in ('inside_edge','outside_edge'),play_miss=contact=='play_miss',
            trace=type(batting.get('trace')) is bool,
            shot_angle=type(batting.get('angle_traversed')) is int and 0<=batting['angle_traversed']<=360,
            zone_played_in=_term(batting.get('zone_played_in')),delivery_type=_term(bowling.get('delivery_type')) and bowling['delivery_type'] in VARIANTS,
            bowling_end=_term(bowling.get('bowling_end')),bowling_from=bowling.get('bowling_from') in ('over','around'),
            beat_bat=type(bowling.get('beat_bat')) is bool,
            pitch_xy=all(type(bowling.get(k)) is int for k in ('pitch_x','pitch_y')),
            fielding=any(v is not None for v in _obj(item.get('fielding_params')).values()),
            commentary=any(_term(_obj(x).get('text')) for x in (comment if type(comment)is list else [comment])))
        for k,v in supplied.items():counts[k]+=int(v)
        try:t=providers.instant(item.get('time'))
        except (ValueError,OverflowError,OSError):continue
        if 0<t<=now+2:clocks.append(t)
    counts['event_time']=len(clocks)
    return dict(level=_level(packet,event),delivery_events=len(seen),other_parameter_events=unknown,fields=fields,
                last_event_age_s=round(now-max(clocks),2) if clocks else None,
                counts=counts,times_in_order=bool(seen) and len(clocks)==len(seen) and clocks==sorted(clocks),
                independent=False,training=False,weight=0)

def _pin():
    return providers.bindings(providers.credentials(core.DATA,(VENDOR,)))[VENDOR]
def _validated(cfg,now):
    check(type(cfg)is dict and set(cfg)=={'match','event','plan','expires','rights_ref','limit','hour','approved','included'})
    check(type(cfg['match'])is str and re.fullmatch(MATCH,cfg['match']) and type(cfg['event'])is str and re.fullmatch(BODY,cfg['event']),
          'Use the exact Sportradar match route and confirmed response IDs.')
    check(cfg['plan'] in ('trial','prepaid') and cfg['approved'] is True and cfg['included'] is True,
          'Confirm private diagnostic rights and zero additional charge.')
    check(type(cfg['expires'])is str and now<providers.instant(cfg['expires']),'Use the future expiry shown by the account.')
    check(type(cfg['limit']) is int and 1<=cfg['limit']<=(1000 if cfg['plan']=='trial' else 10000000)
          and type(cfg['hour']) is int and 1<=cfg['hour']<=2000,'Set a positive limit within the account allowance.')
    src.text(cfg['rights_ref'],120)
def _read():
    return src.read(core.DATA/CONFIG)
def _scope(config,now):
    check(type(config)is dict and set(config)=={'cfg','pin'} and config['pin']==_pin(),'Reapprove the saved account.')
    _validated(config['cfg'],now)
    return config['cfg']
def _budget(cfg):
    with core.db() as db:
        cost=live_costs.budget(db,core.DATA,time.time())
        item=next(v for v in cost['services'] if v['key']==VENDOR)
        check(not cost['paused'] and cost['level'] not in ('Review','Stop') and not item['per_thousand'],
              'Review the spending limit, pause state and per-call prices.')
        if cfg['plan']=='prepaid':
            check(max(item['committed'],item['floor'])>0,'Record the prepaid Sportradar commitment for this month in the budget first.')
def _confirm(saved):
    check(not worker.offline() and _read()==saved,'Offline or permission changed.')
    cfg=_scope(saved,time.time())
    _budget(cfg)
    return cfg
def _path():
    path=core.DATA/'provider-quota.db'
    check(not path.is_symlink() and not path.is_junction() and (not path.exists() or path.is_file() and path.stat().st_nlink==1))
    return path
def _tables(db):
    providers.prepare(db)
    db.execute('create table if not exists radar_control(id integer primary key,checked real,retry real)')
    db.execute('create table if not exists radar_sample20(route text,at real)')
    db.execute('create table if not exists radar_receipt24(at real primary key,pin text,packet text)')
    db.execute('create table if not exists radar_trial22(at real,day text)')
def _counts(db,cfg,now):
    trial=cfg['plan']=='trial'
    limit=cfg['limit'];hour=cfg['hour']
    paired=src.read(core.DATA/'providers.json')
    if paired.get('enabled') and VENDOR in paired.get('rights',{}):
        alt=paired['rights'][VENDOR]
        limit=min(limit,alt['max_calls'])
        hour=min(hour,alt.get('hourly_calls',1000))
    # Counters include live pairs, discovery and all failed reservations.
    used,hourly,latest=db.execute("""select count(*),coalesce(sum(stamp>=?),0),max(stamp) from (
        select stamp from scheduled where source=? and stamp>=?
        union all select stamp from attempts where stamp>=?)""",(now-3600,VENDOR,now-WINDOW,now-WINDOW)).fetchone()
    route=hashlib.sha256(cfg['match'].encode('ascii')).hexdigest()
    n,fixtures,included=db.execute('select count(*),count(distinct route),max(route=?) from radar_sample20 where at>=?',(route,now-WINDOW)).fetchone()
    # Schedule evaluation consumes a pilot request but is not itself a match.
    n+=db.execute("select count(*) from radar_trial22 where at>=? and day<>''",(now-WINDOW,)).fetchone()[0]
    # Leave 5% of the declared account quota for follow-up diagnostics outside
    # this pilot. One-request plans can only be used for a single check.
    import policy29
    reserve=min(limit-1,(limit+19)//20) if trial and not policy29.active() else 0
    old=db.execute('select checked,retry from radar_control where id=1').fetchone()
    next_at=max(old[0]+30,old[1]) if old else 0
    if latest:next_at=max(next_at,latest+1.05)
    left=max(0,min(limit-used-reserve,hour-hourly,TRIAL_ATTEMPTS-n if trial else limit))
    if policy29.active() or cfg.get('snapshot27'):
        left=max(0,min(limit-used,hour-hourly))
        if old:next_at=max(old[1] or 0,(latest+1.05) if latest else 0)
    elif trial and fixtures>=TRIAL_SAMPLE and not included:left=0
    if cfg.get('snapshot27'):
        import radar27
        a=cfg['snapshot27']
        check(radar27.account(now)==a,'Trial permission changed.')
        cap=radar27.caps(db,a,now)
        left=max(0,min(cap['available'],hour-hourly))
        return dict(active31='study31' in cap,limit=cap['limit'],period=cap['period'],hour=hour,used=radar27.used(db,now-cap['period']*86400),
                    hourly=hourly,reserve=cap['reserve'],attempts=n,fixtures=fixtures,maximum=None,sample=None,
                    available=left,wait_until=next_at if next_at>now else None),route
    return dict(limit=limit,hour=hour,used=used,hourly=hourly,reserve=reserve,attempts=n,fixtures=fixtures,
                sample=TRIAL_SAMPLE if trial and not policy29.active() else None,maximum=TRIAL_ATTEMPTS if trial and not policy29.active() else None,
                available=left,wait_until=next_at if next_at>now else None),route
def counters(cfg,now):
    with closing(sqlite3.connect(_path(),timeout=3)) as db,db:
        _tables(db)
        return _counts(db,cfg,now)[0]
def _reserve(cfg,now,trial_step=None):
    """Share the paired reader’s rolling counters. Charge failed attempts conservatively."""
    with closing(sqlite3.connect(_path(),timeout=4)) as db, db:
        _tables(db)
        db.execute('begin immediate')
        meter,route=_counts(db,cfg,now)
        if not cfg.get('snapshot27'):
            import radar27
            a=radar27.account(now)
            if a:check(radar27.caps(db,a,now)['available']>0,'Account reserve reached.')
        if cfg.get('automated'):
            if trial_step=='schedule':
                check(not db.execute("select 1 from radar_trial22 where day<>'' and at>? limit 1",(now-300,)).fetchone(),
                      'A recent schedule check is already reserved.')
            import radar27
            a=cfg['snapshot27']
            check(radar27.authority(now)==a,'Field checks paused or changed.')
            room=radar27.sampling_room(radar27.caps(db,a,now),a['limit'])
            check(room>=(2 if trial_step=='schedule' else 1),'Live request reserve protected.')
        if trial_step:
            if trial_step=='known':
                import radar27
                a=cfg.get('snapshot27')
                check(a and radar27.authority(now)==a and cfg.get('reuse') and
                      reusable(db,a,now)==cfg['reuse'] and cfg['match']==cfg['reuse'][0],
                      'Timeline approval changed or already sampled.')
                if cfg['reuse'][2]=='approved match':
                    direct=_scope(_read(),now)
                    providers.quota(db,{'rights':{VENDOR:dict(max_calls=direct['limit'],
                                    hourly_calls=direct['hour'])}},VENDOR,now)
            # A single owner action may read one schedule followed by one timeline.
            # Cooldown and QPS still bind. Never overlap a paired reader.
            check(cfg['plan']=='trial' and not src.read(core.DATA/'providers.json').get('enabled'))
            n,today=db.execute('select count(*),sum(at>=?) from radar_trial22 where at>=?',
                              (now-now%86400,now-WINDOW)).fetchone()
            if not cfg.get('snapshot27') and not worker.policy29.active():
                check(n<6 and (today or 0)<2,'Trial evaluation reached 2 attempts today or 6 in 30 days.')
            elif trial_step=='schedule':check(meter['available']>=2,'Wait for two included requests.')
            if trial_step=='timeline':
                checked,retry=db.execute('select checked,retry from radar_control where id=1').fetchone()
                check(checked==cfg['batch'] and not retry and now-checked>=1.1 and now-checked<=60,
                      'Schedule expired or provider cooldown.')
                meter['wait_until']=None
        check(meter['wait_until'] is None,'Wait for the diagnostic interval or provider cooldown.')
        check(meter['available']>0,'Timeline limit, fixture sample or reserved allowance reached.')
        caps={'rights':{VENDOR:dict(max_calls=cfg['limit'],hourly_calls=cfg['hour'])}}
        try:
            providers.quota(db,caps,VENDOR,now)
            paired=src.read(core.DATA/'providers.json')
            if paired.get('enabled') and VENDOR in paired.get('rights',{}):
                providers.quota(db,paired,VENDOR,now)
        except (ValueError,TypeError,KeyError):raise auth.Problem('Review rolling quota or paired account limits.') from None
        if cfg.get('claim31'):
            token,kind=cfg['claim31']
            check(route==token or kind=='schedule')
            check(not db.execute('select 1 from radar_sample20 where route=?',(token,)).fetchone())
            db.execute("insert into field31 values(?,?,?,0,0,'{}')",(token,kind,now))
        db.execute('insert into scheduled values(?,?)',(VENDOR,now))
        if trial_step:
            db.execute('insert into radar_trial22 values(?,?)',(now,worker.day() if trial_step=='schedule' else ''))
        if trial_step!='schedule':db.execute('insert into radar_sample20 values(?,?)',(route,now))
        db.execute('insert or replace into radar_control values(1,?,0)',(now,))
def _cooldown(retry='',fallback=300):
    now=time.time()
    try:
        seconds=int(retry) if retry.isascii() and retry.isdigit() and len(retry)<=8 else parsedate_to_datetime(retry).timestamp()-now
        seconds=max(60,seconds)
    except (ValueError,TypeError,OverflowError,AttributeError,OSError):seconds=fallback
    worker.NEXT_REQUEST[HOST]=max(worker.NEXT_REQUEST.get(HOST,0),time.monotonic()+seconds)
    with closing(sqlite3.connect(_path())) as c,c:
        c.execute('update radar_control set retry=max(retry,?) where id=1',(now+seconds,))
def _probe(saved):
    with worker.CHANNELS[HOST]:
        cfg=_confirm(saved)
        with core.db() as c:
            check(worker.setting(c)>0 and (worker.policy29.active() or worker.setting(c)>worker.general_calls(c)),'Shared calls are paused.')
        check(worker.NEXT_REQUEST.get(HOST,0)<=time.monotonic(),'Shared provider cooldown. Try again later.')
        _reserve(cfg,time.time())
        worker.reserve(HOST)
        key=providers.credentials(core.DATA,(VENDOR,))[VENDOR]
        check(providers.bindings({VENDOR:key})[VENDOR]==saved['pin'])
        level='t' if cfg['plan']=='trial' else 'p'
        path=f"/cricket-{level}2/en/matches/{cfg['match']}/timeline.json"
        start=time.monotonic();http=None
        try:
            with closing(worker.DirectTLS(HOST,worker.addresses(HOST)[0])) as conn:
                conn.set_debuglevel(0)
                _confirm(saved)
                conn.request('GET',path,headers={'x-api-key':key,'Accept':'application/json','Accept-Encoding':'identity'})
                with conn.getresponse() as res:
                    http=res.status
                    if http in (401,403,429) or 500<=http<600:
                        _cooldown(res.getheader('Retry-After',''))
                    if http!=200:
                        return dict(http=http,reason={401:'Credential rejected',403:'Access denied',404:'Timeline unavailable',429:'Rate limited'}.get(http,'Provider response rejected'))
                    check(res.getheader('Content-Encoding','identity')=='identity' and res.getheader('Content-Type','').split(';')[0].strip().lower()=='application/json')
                    n=res.getheader('Content-Length');te=res.getheader('Transfer-Encoding')
                    check(te is None or (n is None and te.lower()=='chunked'))
                    check(n is None or n.isdigit() and 0<int(n)<=providers.MAX_BYTES)
                    data=res.read(providers.MAX_BYTES+1)
                    check(n is None or int(n)==len(data))
            now=time.time()
            _confirm(saved)
            result=profile(providers.loads(data),cfg['event'],now)
            result.update(http=http,received=now,ms=round((time.monotonic()-start)*1000),
                reason='Field counts only' if result['delivery_events'] else 'Timeline has no confirmed delivery events')
            return result
        except Exception:
            if http is None:_cooldown(fallback=60)
            return dict(http=http,reason='Unable to verify the response, identity, permission or transport')
        finally:
            worker.NEXT_REQUEST[HOST]=max(worker.NEXT_REQUEST.get(HOST,0),time.monotonic()+1.05)
def _pilot_check(pin):
    check(not worker.offline() and _pin()==pin,'Offline or credential changed.')
    check(not src.read(core.DATA/'providers.json').get('enabled'),'Pause paired collection before trial evaluation.')
    _budget({'plan':'trial'})
    with core.db() as c:
        check(worker.setting(c)>0,'Network access paused. Review the daily network setting.')

def _trial_usage(auto=False):
    # This opt-in trial shares the cost ledger but has its own hard zero-rate cap.
    with core.db() as c:
        c.execute('begin immediate')
        check(worker.setting(c)>0 and not worker.offline(),'Network access paused.')
        now=time.time()
        budget=live_costs.budget(c,core.DATA,now)
        check(not budget['paused'] and not next(s for s in budget['services'] if s['key']==VENDOR)['per_thousand'])
        c.execute('create table if not exists radar_trial_quota(day text primary key,n integer not null)')
        day=worker.day()
        if not auto and not worker.policy29.active():check(not c.execute('select 1 from radar_trial_quota where day=? and n>=2',(day,)).fetchone(),'Two trial checks already used today.')
        live_costs.reserve(c,core.DATA,HOST,now)
        c.execute('insert into usage values(?,?,0,?)',(day,HOST,now))
        c.execute('insert into radar_trial_quota values(?,1) on conflict(day) do update set n=n+1',(day,))

def _schedule(packet,now,seen_routes=(),live=None):
    items=packet.get('sport_events')
    check(type(items)is list and len(items)<=2500,'Unexpected daily schedule.')
    candidates=[];levels={};statuses={};tournaments=set();formats={};seen=set()
    for event in items:
        check(type(event)is dict)
        tournament=_obj(event.get('tournament'))
        league=tournament.get('id')
        if type(league)is str and re.fullmatch(r'sr:tournament:[1-9][0-9]{0,14}',league):tournaments.add(league)
        level=_level({},event)
        levels[level]=levels.get(level,0)+1
        fmt=tournament.get('type')
        if fmt not in ('test','odi','t10','t20i','first_class','list_a','t20','the_hundred'):fmt='other'
        formats[fmt]=formats.get(fmt,0)+1
        status=event.get('status')
        if status not in ('live','started','closed','ended','not_started','finished','interrupted',
                          'suspended','delayed','postponed','start_delayed','abandoned','cancelled'):status='other'
        statuses[status]=statuses.get(status,0)+1
        eid=event.get('id')
        if type(eid)is not str or not re.fullmatch(BODY,eid):continue
        check(eid not in seen,'Conflicting schedule IDs.')
        seen.add(eid)
        if status in ('live','started','closed','ended','finished') and level not in ('post','Conflicting') and hashlib.sha256(eid.encode('ascii')).hexdigest() not in seen_routes:
            candidates.append((status not in ('live','started'),level not in ('advanced','fielding'),status!='live',not eid.startswith('sr:match:'),eid))
    if live is not None:
        live.extend(v[-1] for v in sorted(candidates)[:32] if not v[0])
    return dict(fixtures=len(items),tournaments=len(tournaments),levels=levels,statuses=statuses,formats=formats,status_schema=2),min(candidates)[-1] if candidates else None

# The HOST lock serialises requests. Keep only transient route IDs, never events.
_live_routes=None
def reusable(db,a,now):
    global _live_routes
    if not a or a.get('paused') or not a.get('included') or not a['at']<=now<a['expiry']:return
    import radar27
    used=radar27.unseen(db,now)
    def fresh(route):
        return hashlib.sha256(route.encode('ascii')).hexdigest() not in used
    cached=_live_routes
    if cached:
        root,account,stamp,ids=cached
        if now-stamp>=300 and _live_routes is cached:_live_routes=None
        if core.DATA==root and a==account and 0<=now-stamp<300 and int(now//86400)==int(stamp//86400):
            for mid in ids:
                if fresh(mid):return (mid,mid,'recent live schedule')
    saved=_read()
    if not saved:return
    try:single=_scope(saved,now)
    except (auth.Problem,ValueError,TypeError,KeyError):return
    if single['plan']=='trial' and saved['pin']==a['pin'] and fresh(single['match']):
        if single['event']!=single['match'] and radar27.caps(db,a,now).get('study31'):return
        return (single['match'],single['event'],'approved match',saved)

def _current_route(cfg,now):
    if not cfg.get('snapshot27'):return
    import radar27
    check(radar27.account(now)==cfg['snapshot27'],'Trial permission changed.')
    route=cfg.get('reuse')
    if route:
        check(radar27.authority(now)==cfg['snapshot27'],'Field audit paused.')
        if route[2]=='approved match':
            check(_read()==route[3] and _scope(route[3],now)['event']==route[1],
                  'Fixture approval changed.')
        else:
            cache=_live_routes
            check(cache and cache[:2]==(core.DATA,cfg['snapshot27']) and 0<=now-cache[2]<300
                and int(now//86400)==int(cache[2]//86400) and route[0] in cache[3],'Live schedule expired.')

def _trial_get(cfg,pin,step):
    global _live_routes
    _pilot_check(pin)
    check(worker.NEXT_REQUEST.get(HOST,0)<=time.monotonic(),'Provider cooldown. Try again later.')
    now=time.time()
    cfg.pop('claim31',None)
    if counters(cfg,now).get('active31'):
        ident=cfg['match'] if step=='timeline' else 'daily/'+str(now)
        cfg['claim31']=(hashlib.sha256(ident.encode('ascii')).hexdigest(),step)
    _reserve(cfg,now,'known' if cfg.get('reuse') else step)
    _trial_usage(bool(cfg.get("snapshot27")))
    if step=='schedule':cfg['batch']=now
    path='/cricket-t2/en/'+('schedules/'+worker.day()+'/schedule.json' if step=='schedule'
          else 'matches/'+cfg['match']+'/timeline.json')
    received=None;http=None
    start=time.monotonic()
    try:
        with closing(worker.DirectTLS(HOST,worker.addresses(HOST)[0])) as conn:
            conn.set_debuglevel(0)
            _pilot_check(pin)
            _current_route(cfg,time.time())
            key=providers.credentials(core.DATA,(VENDOR,))[VENDOR]
            check(providers.bindings({VENDOR:key})[VENDOR]==pin)
            conn.request('GET',path,headers={'x-api-key':key,'Accept':'application/json','Accept-Encoding':'identity'})
            with conn.getresponse() as res:
                http=res.status
                if http!=200:
                    exhausted=http==429 and str(res.getheader('x-amzn-errortype','')).split(':')[0]=='LimitExceededException'
                    if http in (401,403,429) or http>=500:
                        _cooldown(res.getheader('Retry-After',''),86400 if exhausted else 300)
                    reason='Provider quota exceeded. Review the account.' if exhausted else {
                        401:'Credential rejected',403:'Trial access denied',404:'Resource unavailable',
                        429:'Rate limited. Check the product usage report.'}.get(http,'Provider response rejected')
                    return dict(http=http,reason=reason,ms=round((time.monotonic()-start)*1000)),None
                check(res.getheader('Content-Encoding','identity')=='identity' and res.getheader('Content-Type','').split(';')[0].strip().lower()=='application/json')
                n=res.getheader('Content-Length');te=res.getheader('Transfer-Encoding')
                check(te is None or (n is None and te.lower()=='chunked'))
                check(n is None or n.isdigit() and 0<int(n)<=providers.MAX_BYTES)
                data=res.read(providers.MAX_BYTES+1)
                check(n is None or int(n)==len(data))
                received=time.time()
                ms=round((time.monotonic()-start)*1000)
        _pilot_check(pin)
        _current_route(cfg,time.time())
        obj=providers.loads(data)
        if step=='schedule':
            live=[]
            result,match=_schedule(obj,received,cfg.get('seen_routes',()),live)
            if cfg.get('snapshot27'):
                _live_routes=(core.DATA,dict(cfg['snapshot27']),received,tuple(live))
            import field_watch44
            field_watch44.schedule(result,received)
            result.update(reason='Daily schedule checked' if match else 'No supported live or completed fixture ID today.')
        else:
            # No substitution between sr:match and sr:sport_event namespaces.
            if cfg.get('claim31'):
                import trial31
                result=trial31.detail(obj,cfg['match'],received)
                with closing(sqlite3.connect(_path())) as c,c:
                    c.execute('update field31 set code=?,ms=? where route=?',(http,ms,cfg['claim31'][0]))
                trial31.record(cfg['claim31'][0],result)
                result={k:v for k,v in result.items() if k not in ('ground','competition')}
            else:result=profile(obj,cfg['reuse'][1] if cfg.get('reuse') else cfg['match'],received)
            import field_watch44
            field_watch44.secondary(result,received)
            result['reason']='Field counts only' if result['delivery_events'] else 'No confirmed deliveries'
            match=None
        if cfg.get('snapshot27') and step=='schedule' and not match:
            result['reason']='No new eligible timeline in this schedule.'
        if step=='schedule' and cfg.get('claim31'):
            with closing(sqlite3.connect(_path())) as c,c:
                c.execute('update field31 set code=?,ms=? where route=?',(http,ms,cfg['claim31'][0]))
        result.update(http=http,received=received,ms=ms)
        return result,match
    except Exception:
        if http is None:_cooldown(fallback=60)
        return dict(http=http,reason='Response, identity or transport could not be verified.'),None
    finally:
        worker.NEXT_REQUEST[HOST]=max(worker.NEXT_REQUEST.get(HOST,0),time.monotonic()+1.1)

def _trial(q):
    check(set(q)=={'action','op','limit','included','approved','secret'} and q['approved']is True and q['included']is True,
          'Confirm the free Cricket v2 trial, permission and quota first.')
    import radar27,policy29
    if radar27.path().exists() and src.read(radar27.path()):
        check(not q['secret'],'Save a replacement key separately and verify its Cricket v2 allowance.')
        a=radar27.account(time.time())
        return _evaluate(_pin(),a['limit'],a)
    check(type(q['limit'])is int and 3<=q['limit']<=1000,'Set the usable 30-day trial cap from 3 to 1,000.')
    check(type(q['secret'])is str)
    if q['secret']:auth.credential(core.DATA,VENDOR,q['secret'])
    check(auth.key_state(core.DATA,VENDOR)=='Saved','Save the trial key first.')
    check(not policy29.active(),'Save the Cricket v2 allowance once under APIs, then Automatic checks.')
    return _evaluate(_pin(),q['limit'])

def _evaluate(pin,limit,allowance=None,automatic=False):
    cfg=dict(plan='trial',limit=limit,hour=min(3600,limit) if worker.policy29.active() else 2,match='schedule')
    if allowance:
        import radar27,policy29
        cfg['hour']=min(3600,limit)
        with closing(sqlite3.connect(_path())) as db,db:
            _tables(db)
            cfg.update(snapshot27=allowance,automated=automatic,seen_routes=radar27.unseen(db,time.time()))
        if allowance['period']==1:cfg['limit']=30*limit
    result={'limit':cfg['limit'],'day':worker.day(),'attempted':time.time()}
    if allowance:result['automatic']=automatic
    with worker.CHANNELS[HOST]:
        try:
            reuse=None
            if allowance:
                with closing(sqlite3.connect(_path())) as db:
                    reuse=reusable(db,allowance,time.time())
            if reuse:
                cfg['reuse']=reuse
                match=reuse[0]
                result['routeSource']=reuse[2]
            else:
                daily,match=_trial_get(cfg,pin,'schedule')
                result['schedule']=daily
            if match:
                cfg['match']=match
                if not reuse:time.sleep(1.15)
                result['timeline'],_=_trial_get(cfg,pin,'timeline')
        except auth.Problem as exc:result['stop']=str(exc)[:150]
        except Exception:result['stop']='Trial paused. Check the account, permissions and spending limits.'
        with closing(sqlite3.connect(_path(),timeout=4)) as db,db:
            _tables(db)
            now=time.time()
            result['meter']=_counts(db,cfg,now)[0]
            result['attempts']=db.execute('select count(*) from radar_trial22 where at>=?',(now-WINDOW,)).fetchone()[0]
            db.execute('delete from radar_receipt24 where at<?',(now-WINDOW,))
            db.execute('insert into radar_receipt24 values(?,?,?)',(result['attempted'],pin,json.dumps(result,allow_nan=False)))
    return dict(trial=result)

def receipt24(pin,now):
    with closing(sqlite3.connect(_path(),timeout=3)) as db,db:
        _tables(db)
        row=db.execute('select packet from radar_receipt24 where pin=? and at between ? and ? order by at desc limit 1',(pin,now-WINDOW,now)).fetchone()
        return json.loads(row[0]) if row else None

def control(q):
    if q.get('op')=='trial':return _trial(q)
    import radar27
    op=q.get('op')
    if op in ('enable27','stop27','resume27'):
        if op=='enable27':radar27.configure(q)
        else:
            check(set(q) in ({'action','op'},{'action','op','revision'}))
            radar27.pause_sampling(op=='stop27',q.get('revision'))
        op='status';q={'action':'radar19','op':'status'}
    check(op in ('status','approve','disable','probe') and set(q)=={'action','op'}|({'cfg'} if op=='approve' else {'confirm'} if op!='status' else set()))
    probe=None;path=core.DATA/CONFIG
    if op=='approve':
        cfg=q['cfg']
        if type(cfg) is dict and 'shared' in cfg:
            a=radar27.account(time.time())
            check(a and cfg.get('plan')=='trial' and cfg['shared']==a['at'] and not {'limit','hour'}&cfg.keys(),
                  'The Cricket v2 allowance changed. Reload the fixture approval.')
            cfg=dict(cfg)
            cfg.pop('shared')
            cfg.update(limit=min(1000,a['limit']*(30 if a['period']==1 else 1)),hour=min(2000,a['limit']))
            check(providers.instant(cfg.get('expires'))<=a['expiry'],'This fixture permission extends past the Cricket v2 expiry.')
        _validated(cfg,time.time())
        check(auth.key_state(core.DATA,VENDOR)=='Saved','Save the Sportradar key in API keys first.')
        for service in (*auth.NAMES,'gemini'):
            if auth.key_state(core.DATA,service)=='Saved':
                check(auth.vault.read(auth.keypath(core.DATA,service)) not in json.dumps(cfg),'Keep credentials in the protected form only.')
        _read()
        src.commit(path,dict(cfg=cfg,pin=_pin()))
    if op in ('disable','probe'):
        check(q['confirm'] is True)
        if op=='disable':
            _read();src.commit(path,{})
        else:
            try:probe=_probe(_read())
            except auth.Problem:raise
            except Exception:raise auth.Problem('Review credentials, permission expiry and the configured budget.') from None
    saved=_read()
    out=dict(key=auth.key_state(core.DATA,VENDOR),status='Off',offline=worker.offline(),probe=probe)
    import pair27
    out['alignment27']=pair27.report(core.DATA)
    balance=radar27.status()
    out['allowance27']=None if balance and balance.get('paused') else balance
    out['saved27']=balance
    if out['key']=='Saved' and _path().exists():
        try:out['last_trial']=receipt24(_pin(),time.time())
        except Exception:out['last_trial']=None
    if saved:
        try:
            cfg=_scope(saved,time.time())
            out.update(status='Approved',match=cfg['match'],expires=cfg['expires'],plan=cfg['plan'],meter=counters(cfg,time.time()))
        except Exception:out['status']='Reapproval required'
    return dict(radar=out)
