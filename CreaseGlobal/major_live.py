"""Owner-only trial with no paid fallback and no path to the paired verification ledger."""
import json,math,time,threading,datetime as dt,re,sqlite3,recovery21
import core,worker,activation,major_http as h,major_match as mm,major_cache as cache,major_research as research
from live_costs import IST
LOCK=threading.Lock()
TARGETS={'IPL':r'\bindian premier league\b|\bipl\b','BBL':r'\bbig bash league\b|\bbbl\b',
 'PSL':r'\bpakistan super league\b|\bpsl\b','Syed Mushtaq Ali Trophy':r'mushtaq ali',
 'Ranji Trophy':'ranji','Vijay Hazare Trophy':'vijay hazare','Women’s Premier League':r'women.s premier league|\bwpl\b',
 'Women’s Big Bash League':r'women.s big bash|\bwbbl\b','Caribbean Premier League':'caribbean premier league',
 'The Hundred':r'the hundred','SA20':r'sa20','County Championship':'county championship',
 'Men’s ODI (standalone)':r'^one day international$','Test (standalone)':r'^test(s| series| matches)?$',
 'T20 internationals':r'twenty20 international|t20i','Women’s ODI':r'one day international women|women.s odi'}
LIVE_SECONDS=15
QUIET_SECONDS=120
def setup(c):
    cache.init(c)
    c.execute("create table if not exists major_windows(first integer primary key,days integer,due real)")
    # Reconcile older matches plus every accessible competition across the next season.
    # One bounded cross-check of today's date between ordinary catalogue sweeps.
    # A previous-day UTC boundary is included for games that run past midnight.
    c.execute('insert or ignore into major_windows values(-1,1,0)')
    for d in [-30]+list(range(14,365,28)):
        c.execute('insert or ignore into major_windows values(?,?,0)',(d,17 if d==-30 else 28))
def authorize(c,enabled):
    activation.check(type(enabled)==bool)
    if not enabled:
        c.execute('update major_ctl set enabled=0 where k=1')
        return
    now=time.time()
    activation.check(not worker.offline() and now<h.deadline() and activation.key_state(core.DATA,'sportmonks')=='Saved','Check stored token or trial expiry.')
    p=h.pin(core.DATA)
    old=c.execute('select pin from major_ctl where k=1').fetchone()
    if old and p!=old[0]:
        # Isolate permission scopes. Keep the old ledger but never inherit a research prefix.
        raise activation.Problem('The key has changed. Review the new account and reset trial data before resuming.')
    c.execute("""insert into major_ctl values(1,?,?,1,NULL,'',0,0,0,NULL,'Major scoped')
      on conflict(k) do update set enabled=1,mode=excluded.mode,next_live=0,next_schedule=0,next_leagues=0,last_live=NULL,last_error=''""",(p,h.deadline()))
    c.execute("delete from cg_ext_intel38 where id='calendar54'")
    c.execute("delete from major_pages where kind='live'")
    c.execute("update major_poll set total=0,warning=''")
def _ctl(c):
    r=c.execute('select * from major_ctl where k=1').fetchone()
    return dict(r) if r else {}
def enabled(cfg,now):
    return bool(cfg and cfg['enabled'] and now<min(h.deadline(),cfg['until']) and not worker.offline() and h.pin(core.DATA)==cfg['pin'])
def _active(c,now):
    return c.execute("select 1 from major_fixtures where status='Live' or (status='Upcoming' and start between ? and ?) limit 1",(now-1800,now+300)).fetchone() is not None
def _view(c,now):
    cfg=_ctl(c)
    state=enabled(cfg,now)
    if not cfg:return 'Not activated',False
    if now>=min(cfg['until'],h.deadline()):return 'Trial stopped',False
    if not cfg['enabled']:return 'Paused',False
    if not state:return 'Offline or key changed',False
    if cfg['last_error'] or cache.schedule.cooldown(c,now):return 'Review feed',True
    if not cfg['last_live']:return 'Awaiting live sync',True
    if not -2<=now-cfg['last_live']<=(90 if _active(c,now) else 240):return 'Stale',True
    return 'Connected',True
def _feed(c,cfg,now,state,on):
    """Separate a successful complete bulk sweep from probes, cards and fixture lists."""
    attempt=c.execute("""select started,http,elapsed,finished from major_calls
                         where kind='sync' and resource='livescores' order by id desc limit 1""").fetchone()
    ready=c.execute("select 1 from sqlite_master where name='major_poll'").fetchone()
    info=c.execute("select success,n,aux_error,aux_at,warning from major_poll where k=1").fetchone() if ready else None
    success,n,aux,other,warning=info or (cfg.get('last_live'),None,'',None,'')
    age=round(now-success,1) if success else None
    active=_active(c,now)
    stale=age is None or age < -2 or age>(mm.TTL if active else QUIET_SECONDS*2)
    period=LIVE_SECONDS if active else QUIET_SECONDS
    delay=0
    if ready:
        planned,delay=c.execute('select period,delay from major_pacing where id=1').fetchone()
        if success:period=planned
    left,deadline=h.available(c,'livescores',now)
    wait=max(delay or 0,cache.schedule.cooldown(c,now) or 0,deadline if left==0 else 0)
    issue=cfg.get('last_error') or ''
    if wait>now and not issue:issue='Provider cooldown'
    pending=bool(ready and c.execute("select 1 from major_pages where kind='live'").fetchone())
    return dict(state=state,last_success=success,last_count=n,error=issue,warning=warning,
        last_attempt=attempt[0] if attempt else None,http=attempt[1] if attempt else None,
        http_ms=attempt[2] if attempt else None,age_seconds=age,
        next_attempt=max(cfg.get('next_live') or 0,wait) if on else None,
        period_seconds=period,stale=stale,aux_error=aux,aux_at=other,
        quiet=bool(state=='Connected' and n==0 and not pending and not stale and not issue and not warning
                   and not c.execute("select 1 from major_fixtures where status='Live' limit 1").fetchone()),
        between_checks=bool(on and state=='Stale' and success and success<=now and n==0 and
            attempt and attempt[1]==200 and not (issue or pending or warning or aux) and
            (cfg.get('next_live') or 0)>now and not _active(c,now)),
        provider_delay_ms=None,in_progress=pending)

def verified(c,now):
    import live_validation as lv
    cfg=lv.journal._policy(core.DATA,now)
    if not cfg:return 0
    cached=lv._cache.get((core.DATA,cfg['token']))
    if not cached or now-cached[0]>300:return None
    return cached[1].get('completed',0)
def status(c,page=1,filter='All',fixture=0,observe=None,criteria=None):
    activation.check(type(page) is int and 1<=page<=10000 and type(fixture) is int and 0<=fixture<2**53 and
                     type(filter) is str and filter in ('Live','Upcoming','Completed','All'))
    now=time.time()
    cfg=_ctl(c)
    state,on=_view(c,now)
    feed=_feed(c,cfg,now,state,on)
    calls=c.execute('select count(*) from usage where host=? and day=?',(h.HOST,worker.day())).fetchone()[0]
    last=c.execute('select elapsed,remaining,reset from major_calls where finished is not null order by id desc limit 1').fetchone()
    ready=cfg and cfg['pin']==h.pin(core.DATA) and now<min(cfg['until'],h.deadline())
    counts=dict(Live=0,Upcoming=0,Completed=0)
    if ready:counts.update(dict(c.execute('select status,count(*) from major_fixtures group by status')))
    counts['All']=sum(counts.values())
    criteria={} if criteria is None else criteria
    activation.check(isinstance(criteria,dict) and set(criteria)<=set(('day','text','format','gender','league')) and
        all(type(v) is str and len(v)<=110 and (not v or v.isprintable()) for v in criteria.values()))
    conditions=[];args=[]
    if filter!='All':conditions.append('status=?');args.append(filter)
    for name,expr in [('format',"json_extract(summary,'$.format')"),('gender',"json_extract(summary,'$.gender')"),('league','league')]:
        if criteria.get(name):
            conditions.append(expr+'=?');args.append(criteria[name])
    if criteria.get('text','').strip():
        conditions.append("instr(lower(coalesce(json_extract(summary,'$.title'),'')||' '||coalesce(league,'')||' '||coalesce(json_extract(summary,'$.venue'),'')),lower(?))>0")
        args.append(criteria['text'].strip())
    if criteria.get('day'):
        activation.check(re.fullmatch(r'\d{4}-\d\d-\d\d',criteria['day']))
        when=dt.datetime.fromisoformat(criteria['day']).replace(tzinfo=IST).timestamp()
        conditions.append('start>=? and start<?');args.extend((when,when+86400))
    clause=' where '+' and '.join(conditions) if conditions else ''
    n=c.execute('select count(*) from major_fixtures'+clause,args).fetchone()[0] if ready else 0
    pages=max(1,math.ceil(n/16))
    page=min(page,pages)
    results=c.execute("""select summary from major_fixtures"""+clause+""" order by case status when 'Live' then 0 when 'Upcoming' then 1 when 'Completed' then 2 else 3 end,
        case when status='Upcoming' then start else -start end,id limit 16 offset ?""",(*args,(page-1)*16)).fetchall() if n else []
    rows=[json.loads(r[0]) for r in results]
    watched=ready and c.execute("select 1 from sqlite_master where name='major_watch'").fetchone()
    activity=cache.overview(c,now) if watched else {}
    showing=bool(on and state=='Connected' and not feed['error'])
    if not showing and activity:activity.update(eligible=0,updating=0,partial=activity['live'])
    import gateway52
    wake=on and gateway52.tick(c)
    for r in rows:
        if wake:
            fast=gateway52.quick(c,r['id'],cfg,now)
            if fast:
                r.clear();r.update(fast);continue
        if r.get('status')!='Live' or not r.get('id'):continue
        import situation_state
        if r.get('periods'):
            statecard=situation_state.capture(r)
            r['equation']={k:statecard[k] for k in ('remaining','required','target','lead')}
        if watched:r['worker']=cache.health(c,r['id'],now)
        health=r.get('worker',{})
        if not showing:health.update(eligible=False,updating=False,partial=True,state=state,reason=feed['error'] or state)
        if not health.get('eligible') or health.get('deferred_until') or state!='Connected':continue
        v=research.latest(c,r['id'],now)
        if v.get('forecast'):
            r['outlook']=dict(wicket=v['forecast']['wicket'],expires=v['expires'],issued=v['issued'],review=v['forecast'].get('review_status','NOT REVIEWED'))
            if c.execute("select 1 from sqlite_master where name='situation_log'").fetchone():
                import situation
                try:
                    tip=situation._last(c,r['id'])
                    if tip and tip[10] and tip[2]==research._row(c,r['id'])[0]:
                        meta=situation.valid(tip)
                        if tip[10]<=now<meta['expires']:
                            r['outlook']['matchup']=meta['features'].get('pair_n')
                except (TypeError,ValueError,KeyError):pass
    detail=gateway52.quick(c,fixture,cfg,now) if fixture and wake else None
    if fixture and ready and detail is None:
        item=c.execute('select detail,summary,status from major_fixtures where id=?',(fixture,)).fetchone()
        if item:
            detail=json.loads(item[0] or item[1])
            if watched:
                detail['worker']=cache.health(c,fixture,now)
                if item[2]=='Live':
                    detail['recovery']=recovery21.view(c,fixture,now)
                if item[2]=='Live' and not showing:
                    detail['worker'].update(eligible=False,updating=False,partial=True,state=state,reason=feed['error'] or state)
                if item[2]=='Upcoming':detail['preparation']=cache.brief(c,fixture)
                if item[2]=='Completed':
                    detail['results']=cache.schedule.results(c,fixture)
            if not item[0]:
                detail.update(diagnostics=['Scorecard requested from local sync.' if on else 'Detailed feed paused.'])
                if on and item[2]!='Live' and observe is None:
                    c.execute('insert or ignore into major_queue values(?,?,0)',(fixture,now))
                    c.execute('update major_queue set requested=? where id=? and attempted<?',(now,fixture,now-900))
            if item[0]:
                try:
                    import major_context
                    ctx=major_context.context(c,detail,now) or {}
                except Exception as exc:
                    ctx={}
                    if hasattr(observe,'errors'):observe.errors.append('Context / '+type(exc).__name__)
                view=research.detail(c,fixture,detail,now,observe,ctx.get('Weather'))
                if (not showing or not mm.eligible(detail,time.time()) or not cfg.get('last_live')
                        or not mm.witnessed(cfg['last_live'],detail['received'],detail.get('detail_receipt'),now) or detail.get('worker',{}).get('deferred_until')):
                    why=feed['error'] or (state if not showing else detail.get('worker',{}).get('reason'))
                    view.update(forecast={},status='Withheld',reason=why or 'Paused, stale, not playing or incomplete data.')
                if ctx:
                    vals=dict(view.get('intelligence',[]))
                    for k,v in ctx.items():
                        old=vals.get(k)
                        if old and old!='No qualifying observations' and old!=v:
                            vals[k]=str(old)+' · '+v
                        else:vals[k]=v
                    view['intelligence']=list(vals.items())
                detail['research']=view
                try:
                    import situation
                    import quality_venues
                    detail['ground_history']=quality_venues.summary(detail)
                    ev=situation.evidence.snapshot(c,detail,now)
                    if on and ev.get('binding'):detail['evidence']=ev
                    detail['situation']=situation.inspect(c,detail,now,ev,on and state=='Connected' and bool(view.get('forecast')))
                except Exception as exc:
                    detail['situation']=dict(status='State review required',error=type(exc).__name__)
            try:
                import pitch18
                detail['pitch']=pitch18.fixture(c,detail,now,on)
            except Exception as exc:
                detail['pitch']=dict(error=type(exc).__name__)
            try:
                import coord19
                detail['audit19']=coord19.screen(c,detail,now,on)
            except Exception as e:
                detail['audit19']=dict(error=type(e).__name__)
            if item[0]:
                for name in ('delivery_ids','event_times','update_times','role_ids54'):detail.pop(name,None)
                detail['delivery_count']=len(detail.get('events',[]))
                detail['events']=detail.get('events',[])[-12:]
    if watched and detail and fixture and detail.get('status') in ('Live','Completed'):
        # Publication receipts survive episode changes. Read the fixture index only
        # for a selected owner detail, including the fast path. Never edit the cache.
        retained=c.execute('''select count(*),count(distinct s.episode)
                              from sm_shadow s join sm_publication p using(seq)
                              where s.fixture=?''',(fixture,)).fetchone()
        detail=dict(detail,published=retained[0],publication_sequences=retained[1])
    coverage=[]
    if ready:
        leagues=dict(c.execute('select name,0 from major_leagues'))
        leagues.update(dict(c.execute("select league,count(*) from major_fixtures where league!='Unknown' group by league")))
        coverage=[dict(name=k,count=v) for k,v in sorted(leagues.items())]
    missing=[k for k,pat in TARGETS.items() if not any(re.search(pat,l['name'],re.I) for l in coverage)]
    import live_costs
    b=live_costs.budget(c,core.DATA,now)
    met=c.execute("select coalesce(sum(n),0) from major_quota where day=? and host=?",(worker.day(),worker.WEATHER)).fetchone()[0]
    cost=dict(estimate=b['estimated'],cap=b['cap'],alert=b['alert'],level=b['level'],weather=met,
              shared=worker.general_calls(c),limit=worker.setting(c))
    cost.update({k:b[k] for k in ('fixed','metered','reserved','uncommitted','alert_inr','gemini')})
    from version44 import VERSION
    soon=[]
    if ready and filter=='Live' and not fixture and not n and not any((criteria or {}).values()):
        soon=[json.loads(x[0]) for x in c.execute("select summary from major_fixtures where status='Upcoming' and start>? order by start,id limit 3",(now,))]
    return dict(build=VERSION,soon=soon,status=state,enabled=on,cost=cost,trial_end='2026-12-30',access_end=dt.datetime.fromtimestamp(h.deadline(c=c),IST).strftime('%Y-%m-%d %H:%M IST') if h.deadline(c=c) else 'Review required',renewal='Account renewal separate · local end must match current term',
      feed=feed,last_ok=feed['last_success'],last_error=feed['error'],requests_today=calls,
      remaining=last[1] if last else None,reset=last[2] if last else None,http_ms=feed['http_ms'],latency_ms=None,
      poll_seconds=feed['period_seconds'],counts=counts,
      rows=rows,page=page,pages=pages,total=n,detail=detail,coverage=coverage,missing=missing,activity=activity,
      study=dict(target=c.execute('select target from live_controls').fetchone()[0],verified=verified(c,now),
        shadow=c.execute("select count(distinct fixture) from sm_shadow join sm_publication using(seq)").fetchone()[0] if ready else 0))
def control(q):
    with core.db() as c:
        if q['action']=='majorControl':
            activation.check(set(q)=={'action','enabled','confirm'} and q['confirm'] is True)
            authorize(c,q['enabled'])
            c.commit()
            return {'major':status(c)}
        activation.check(set(q)-{'criteria'}=={'action','page','filter','fixture'})
        return {'major':status(c,q['page'],q['filter'],q['fixture'],criteria=q.get('criteria'))}
def telegram_status(c):
    cfg=_ctl(c)
    state,on=_view(c,time.time())
    at=dt.datetime.fromtimestamp(cfg['last_live'],IST).strftime('%d %b %H:%M IST') if cfg.get('last_live') else 'pending'
    import coord19
    ids=coord19.telegram_refs(c,time.time())
    return 'Sportmonks Major · '+state+' · live check '+at+'. Single source only. No independent verification. Current reviews '+str(len(ids))+'. Private match details are in Match centre.'+(' Review references '+', '.join(i[:16]for i in ids[:12]) if ids else '')
def _days(now,start,span):
    date=dt.datetime.fromtimestamp(now,dt.timezone.utc).date()+dt.timedelta(days=start)
    return date.isoformat(),(date+dt.timedelta(days=span)).isoformat()

def sweep_budget(c,state,now,pages):
    """Estimate the calls needed to finish a sweep. Only unexpired pages count.

    The previous bulk size is a planning estimate. The actual response still
    controls pagination and each page still requires a transport reservation.
    """
    current=c.execute("select page,started from major_pages where kind='live'").fetchone()
    page=current[0] if current and 0<=now-current[1]<mm.TTL else 1
    needed=max(1,pages-page+1)
    left=state.get('remaining')
    available,reset=h.available(c,'livescores',now)
    local=left is not None and left<needed
    vendor=available is not None and available<needed
    return dict(previousPages=pages,nextPage=page,estimatedCalls=needed,
        localRemaining=left,localReset=state.get('reset'),localShort=local,
        datedBulkRemaining=available,bulkReset=reset,bulkShort=vendor)

def due(c,cfg,now):
    """One HTTP page per pass. Live sweeps preempt catalogues and near-term card work."""
    other,delay=c.execute('select other,delay from major_pacing where id=1').fetchone()
    if delay>now or cache.schedule.cooldown(c,now):return '',None
    import collector34
    state=collector34.snapshot('sportmonks',now)
    if state['remaining']==0 or (state.get('detail',{}).get('retry') or 0)>now:return '',None
    pages=c.execute("select v_pages from cg_ext_collection35 where id='1'").fetchone()[0]
    if cfg['next_live']<=now:
        budget=sweep_budget(c,state,now,pages)
        if budget['localShort'] or budget['bulkShort']:return '',None
        return 'live',None
    if state['remaining'] is not None and state['remaining']<=pages:return '',None
    # All auxiliary paths share the same transport. A late catalogue or
    # repair can otherwise consume the next live slot via the owner gap.
    if cfg['next_live']-now<max(5,state.get('detail',{}).get('gap') or 0):return '',None
    if c.execute("select 1 from major_pages where kind='live' and started>? and started<=?",
                 (now-mm.TTL,now)).fetchone():return '',None
    action,params=_auxiliary(c,cfg,now,state,pages,other)
    if action:
        # Check the relevant resource before reserving a repair or marking
        # a cohort attempted. Exhausted fixture headers must not delay live.
        resource='leagues' if action=='leagues' else 'fixtures'
        if h.available(c,resource,now)[0]==0:return '',None
    return action,params

def _auxiliary(c,cfg,now,state,pages,other):
    # Repairs take precedence over background catalogue work, but never
    # preempt a live sweep or consume its last reserved page. recovery21.reserve
    # still enforces rolling per-fixture and global backfill limits.
    gap=c.execute("""select f.id from major_watch w join major_fixtures f using(id)
        where f.status='Live' and w.due<=? and w.reason<>'' order by w.due limit 1""",(now,)).fetchone()
    if gap:return 'detail',gap[0]
    # Urgent near-start detail has a separate small cadence, using the same
    # budget and reserve as other work. Do not defer the toss until a league refresh.
    left=state['remaining']
    spare=left is None or left>pages+max(4,math.ceil(left*.03))
    if not spare:return '',None
    toss=c.execute("""select f.id from major_watch w join major_fixtures f using(id)
        where f.status='Upcoming' and f.start between ? and ? and w.due<=?
        order by f.start,w.due limit 1""",(now-1800,now+2700,now)).fetchone()
    if toss:
        if c.execute("select 1 from major_calls where resource='fixtures' and started>? limit 1",
                     (now-60,)).fetchone():return '',None
        return 'detail',toss[0]
    # An empty live endpoint must not keep an imminent game hidden behind
    # old result downloads. One current-day query, no repeated page-1 burst.
    if (cfg['next_schedule']-now>180 and
            c.execute("select 1 from major_windows where first=-1 and due<=?",(now,)).fetchone() and
            c.execute("select 1 from major_poll where k=1 and n=0 and success between ? and ?",(now-180,now)).fetchone() and
            c.execute("select 1 from major_fixtures where status='Upcoming' and start between ? and ? limit 1",
                (now-3600,now+2700)).fetchone() and not c.execute(
                "select 1 from major_calls where resource='fixtures' and started>? limit 1",(now-60,)).fetchone() and
            not c.execute("select 1 from major_pages where kind='window:-1'").fetchone()):
        return 'window',(-1,1)
    if other>now:return '',None
    if c.execute("select 1 from major_pages p join major_windows w on w.first=-1 where p.kind='window:-1' and w.due<=?",(now,)).fetchone():
        return 'window',(-1,1)
    if cfg['next_schedule']<=now and not c.execute(
            "select 1 from major_pages where kind='schedule'").fetchone():return 'schedule',(-14,28)
    # Merge owner cache misses and automatic refreshes. Retries wait behind healthy jobs.
    task=c.execute("""select id from (
            select id,due from major_watch where due<=?
            union all
            select q.id,q.requested from major_queue q left join major_watch w using(id)
            where q.requested>q.attempted and q.attempted<? and coalesce(w.failures,0)=0
        ) j left join major_fixtures f using(id)
        order by case when f.status='Live' then 0
                      when f.status='Upcoming' and f.start between ? and ? then 1
                      when f.status='Completed' then 2 else 3 end,due,id limit 1""",
        (now,now-180,now-1800,now+3600)).fetchone()
    if task:return 'detail',task[0]
    if cfg['next_schedule']<=now:return 'schedule',(-14,28)
    # Without a known imminent start, optional discovery draws only on slack.
    if (cfg['next_schedule']-now>180 and cfg['next_live']-now>25 and
        (left is None or left>math.ceil(pages*(state['reset']-now)/15/.92)) and
        c.execute("select 1 from major_windows where first=-1 and due<=?",(now,)).fetchone() and
        c.execute("select 1 from major_poll where k=1 and n=0 and success between ? and ?",(now-180,now)).fetchone()):
        import efficiency53
        if not efficiency53.idle_window(c,now):return 'window',(-1,1)
    if cfg['next_leagues']<=now:return 'leagues',None
    win=c.execute('select first,days from major_windows where first<>-1 and due<=? order by due,first limit 1',(now,)).fetchone()
    if win:return 'window',tuple(win)
    return '',None

def _page(c,cfg,action,params):
    kind=action if action!='window' else 'window:'+str(params[0])
    now=time.time()
    state=c.execute('select page,started,dates,errors from major_pages where kind=?',(kind,)).fetchone()
    # A resumed live page can no longer be combined with a stale pre-downtime
    # page. Catalogue pages are pinned to their original UTC bounds for a day.
    if state and 0<=now-state[1]<(mm.TTL if action=='live' else 86400):
        page,start,dates,errors=state
        dates=json.loads(dates)
    else:
        page,start,errors=1,now,0
        dates=_days(now,*params) if action in ('schedule','window') else None
    if action=='detail':
        # Retain the one-page scheduler contract. A missing or bad member stays due
        # for its normal single-card path, even after a crash. Live work never joins.
        group=None
        if cfg['next_live']-now>30 and not _active(c,now):
            group=cache.schedule.cohort(c,params,now)
        if group:
            day,ids,status=group
            c.executemany("update major_watch set reason='Individual card pending' where id=?",[(i,) for i in ids])
            c.commit()
            date=time.strftime('%Y-%m-%d',time.gmtime(day))
            items,m=h.fetch('fixtures',h.FULL,1,(date,date),expected=cfg['pin'])
            if items is None:raise ValueError(m['reason'])
            rows=[];seen=set()
            if type(items)==list and len(items)<=6000 and m.get('pages')==1:
                for item in items:
                    k=item.get('id') if type(item)==dict else None
                    if type(k)!=int or k not in ids:continue
                    if k in seen:
                        rows=[r for r in rows if r['id']!=k]
                        continue
                    seen.add(k)
                    if status=='Completed' and not item.get('balls'):continue
                    try:card=mm.normalize(item,now,None)
                    except (ValueError,TypeError,KeyError,IndexError):continue
                    if card['status']!=status or not card.get('start') or not day<=card['start']<day+86400:continue
                    if status=='Completed' and not (card.get('events') and card.get('consistent')):continue
                    rows.append(item)
            return kind,1,False,start,None,len(ids)-len(rows),rows,m['ms']
        item,m=h.fetch('fixtures/'+str(params),h.FULL,expected=cfg['pin'])
        if not isinstance(item,dict) or item.get('id')!=params:raise ValueError('Fixture unavailable')
        return kind,1,False,start,None,0,[item],m['ms']
    route,include={'live':('livescores',h.FULL),'leagues':('leagues','')}.get(action,('fixtures',h.BASIC))
    items,m=h.fetch(route,include,page,dates,expected=cfg['pin'])
    if items is None:raise ValueError(m['reason'])
    if not isinstance(items,list) or len(items)>6000 or type(m['pages'])!=int:
        raise ValueError('Invalid page')
    more=page<m['pages']
    if more and page>=100:
        c.execute('delete from major_pages where kind=?',(kind,))
        c.commit()
        raise ValueError('Pagination exceeds local safety limit')
    return kind,page,more,start,dates,errors,items,m['ms']

def task_run(c,cfg,action,params):
    if action=='detail' and not recovery21.reserve(c,params,time.time()):return
    import efficiency53
    with efficiency53.observe(c,action,params) as receipt:
        return _run_page(c,cfg,action,params,receipt)

def _run_page(c,cfg,action,params,receipt):
    kind,page,more,start,dates,errors,rows,ms=_page(c,cfg,action,params)
    now=time.time()
    current=_ctl(c)
    if not enabled(current,now) or current['pin']!=cfg['pin']:
        receipt['incomplete']=True
        return
    import gateway52
    settings=gateway52.policy(c)
    # Pace a completed live sweep once using its committed calendar.
    if action=='live' and not more:period,spacing=settings['floor'],0
    else:
        period,spacing=cache.schedule.pacing(c,now,page+int(more) if action=='live' else 1)
        period=max(period,settings['floor'])
    args=(action,params,now,period,spacing,kind,page,more,start,dates,errors,rows,ms,settings,receipt)
    if action=='leagues':
        import field_watch44
        field_watch44.primary(rows,action,now)
    if action=='leagues':
        for item in rows:
            if not isinstance(item,dict) or type(item.get('id'))!=int or not 0<item['id']<2**53 or not mm._text(item.get('name')):
                errors+=1
                continue
            if receipt.get('id') and not c.execute("select 1 from major_leagues where id=? and name=?",(item['id'],mm._text(item['name']))).fetchone():
                receipt['leagues']=receipt.get('leagues',0)+1
            c.execute('insert or replace into major_leagues values(?,?,?)',(item['id'],mm._text(item['name']),now))
        if errors:receipt['incomplete']=True
        if not more:
            if not errors and rows:c.execute('delete from major_leagues where received<?',(start,))
            c.execute('update major_ctl set next_leagues=?',(now+86400,))
    else:
        # Detect duplicate IDs *before* issuing any forecast for the affected fixture.
        unique={}
        for item in rows:
            key=item.get('id') if isinstance(item,dict) else None
            if type(key)!=int or not 0<key<2**53:
                errors+=1
            elif key in unique and unique[key]!=item:
                unique[key]=None
            else:
                unique[key]=item
        ages=dict(c.execute("select id,received from major_fixtures where status='Live'")) if action=='live' else {}
        prepared={}
        if action in ('live','detail'):
            prepared=gateway52.stage(c,unique,cfg['pin'],now,ms,action=='live',receipt=receipt)
            c.commit()
            return gateway52.consume(_accept,cfg['pin'],args,unique,ages,prepared,errors)
        return _accept(c,args,unique,ages,prepared,errors)
    _end(c,action,period,spacing,errors,now,more,kind,page,start,dates)

def _accept(c,args,unique,ages,prepared,errors):
    action,params,now,period,spacing,kind,page,more,start,dates,_,rows,ms,settings,receipt=args
    import field_watch44
    field_watch44.primary(rows,action,now)
    for k in sorted(unique,key=lambda key:ages.get(key,0)):
        raw=unique[k]
        if raw is None:
            errors+=1
            receipt['invalid']=receipt.get('invalid',0)+1
            if action=='live':
                if k not in ages:cache.store(c,dict(id=k,live=True,status='Live'),now,False,ms)
                cache.schedule.defer(c,k,now,'Conflicting duplicate fixture',True)
                c.commit()
            continue
        try:
            import efficiency53
            prior=prepared.get(k,cache._UNSET)
            if receipt.get('id') and prior is cache._UNSET and action not in ('live','detail'):
                prior=cache.prepare(c,raw,now,False,ms)
            x=cache.store(c,raw,now,action in ('live','detail'),ms,
                prepared=prior,exact_fixture=params if action=='detail' and len(rows)==1 and not errors else None)
            if receipt.get('id'):
                efficiency53.accept(c,receipt,k,x,prior,raw,now)
                if action in ('live','detail') and (core.DATA/'condition-study.json').is_file():
                    try:
                        import quota54
                        quota54.offer(k,x,raw,now,_ctl(c).get('pin'))
                    except Exception:
                        pass  # A malformed or unlicensed response is never reusable.
            if x is not None and action=='detail':
                issue=x.get('repair_reason')
                recovery21.finish(c,k,issue or ('Reconciled' if x.get('consistent') else 'Card received · checks pending'))
                if issue:cache.schedule.defer(c,k,now,issue,True)
                c.commit()
            if x is None and action=='detail':
                c.execute('update major_watch set due=null where id=?',(k,))
                c.execute('update major_queue set attempted=? where id=?',(now,k))
                c.commit()
        except Exception as exc:
            c.rollback()
            errors+=1
            receipt['invalid']=receipt.get('invalid',0)+1
            if action in ('live','detail'):
                # Keep a newly discovered ID visible without accepting malformed score facts.
                if action=='live' and not c.execute('select 1 from major_fixtures where id=?',(k,)).fetchone():
                    cache.store(c,dict(id=k,live=True,status='Live'),now,False,ms)
                if action=='detail':recovery21.finish(c,k,'Snapshot rejected')
                cache.schedule.defer(c,k,now,'Snapshot rejected: '+type(exc).__name__,True)
                c.commit()
    if errors:receipt['incomplete']=True
    if action=='live':
        if not more:
            previous=0 if page==1 else c.execute('select total from major_poll where k=1').fetchone()[0]
            if errors and errors>=previous+len(rows):
                # A malformed collection cannot prove a quiet feed, close
                # existing matches, or refresh the preceding good sweep.
                c.execute("delete from major_pages where kind='live'")
                c.execute("update major_poll set total=0,warning=''")
                c.commit()
                raise ValueError('All live fixtures rejected')
            for k, in c.execute("select id from major_fixtures where status='Live' and received<?",(start,)).fetchall():
                cache.schedule.defer(c,k,now,'Absent from live sweep. Awaiting reconciliation.')
        active=bool(rows or _active(c,now) or page>1)
        if not more:
            # The first confirmed match may not have appeared in the previous calendar.
            # Include the just-accepted state now, not one poll later.
            period=max(settings['floor'],cache.schedule.pacing(c,now,page)[0])
        interval=period if active else max(period,settings['quiet'])
        if not active and not more:
            import collector34
            meter=collector34.snapshot('sportmonks',now)
            interval=max(interval,cache.schedule.calendar_plan(c,meter,now,page)[2])
            if not errors and page==1:
                import efficiency53
                interval=efficiency53.empty_floor(c,now,interval,meter.get('remaining'),active)
        if not more:
            c.execute("update cg_ext_collection35 set v_pages=? where id='1'",(page,))
            if rows and page==1 and all(isinstance(v,dict) and
                    re.search(r'rain|interrupted|innings break|lunch|tea break|stumps',str(v.get('status','')),re.I)
                    for v in rows):interval=max(interval,45)
        # A delayed toss or broadcast is not proof of play. Keep checking a
        # confirmed start window without consuming every active slot while empty.
        if not rows and not more and page==1 and not errors and active:
            if not c.execute("select 1 from major_fixtures where status='Live' limit 1").fetchone():
                interval=max(interval,30)
        # Do not slow a growing prefix or a mixed page because one fixture is quiet.
        # A wholly unchanged, already stale page can idle until the next short check.
        if (not more and page==1 and prepared and not errors and len(prepared)==len(unique)
            and all(value and value[2] and value[0].get('stamp') and
                value[0]['stamp']==value[2].get('stamp') and now-value[0]['stamp']>mm.TTL
                and not value[0].get('repair_reason') and not value[0]['changed']
                and value[0]['delivery_ids']==value[2].get('delivery_ids') for value in prepared.values())):
            interval=max(interval,45)
        if not more and interval>=120:
            # Spread quiet reconnects without shortening the quota-safe interval.
            interval+=int(now*1000)%4
        # The last response receipt is not the calculation clock, nor the stadium clock.
        deadline=now+1 if more else max(time.time()+1,start+interval)
        # A depleted UTC allowance cannot push the next sweep past the reset.
        if not active and not more:deadline=cache.schedule.next_start(c,now,deadline,period)
        if not more:
            deadline=min(deadline,max(now+1,(int(now//86400)+1)*86400))
        c.execute("update major_ctl set next_live=?,last_live=?",(deadline,now))
        c.execute("update major_pacing set period=?",(interval,))
        if page==1:c.execute("update major_poll set total=0")
        c.execute("update major_poll set total=total+?",(len(rows),))
        if not more:
            c.execute("update major_poll set success=?,n=total,total=0",(now,))
            if not errors:
                try:cache.schedule.trace_reset(c,now,complete=True)
                except (ValueError,TypeError,KeyError,sqlite3.Error):pass
    elif action=='schedule' and not more:
        # Do not re-download a 28-day calendar every half-hour when several
        # pages were needed. Keep the smaller current-day checks separate.
        import efficiency53
        efficiency53.calendar_complete(c,start,now,not errors and bool(rows))
        if not rows:efficiency53.recheck(c,now,period,failed=True)
        refresh=min(10800,max(1800,900*page))
        c.execute('update major_ctl set next_schedule=?',(now+refresh,))
        if not errors:c.execute('update major_windows set due=max(due,?) where first=-1 and not exists(select 1 from major_pages where kind=?)',(now+900,'window:-1'))
        c.execute("delete from major_fixtures where start<? and status!='Live'",(now-32*86400,))
        c.execute('delete from major_audit where received<?',(now-30*86400,))
        c.execute('delete from major_calls where started<?',(now-30*86400,))
        c.execute('delete from major_queue where id not in (select id from major_fixtures)')
        c.execute('delete from major_watch where id not in (select id from major_fixtures)')
        c.execute('delete from major_recovery where fixture not in (select id from major_fixtures)')
        c.execute('delete from major_results where received<?',(now-32*86400,))
    elif action=='window' and not more:
        c.execute('update major_windows set due=? where first=?',(now+(900 if params[0]==-1 else 86400),params[0]))
    _end(c,action,period,spacing,errors,now,more,kind,page,start,dates)

def _end(c,action,period,spacing,errors,now,more,kind,page,start,dates):
    if more:
        c.execute('insert or replace into major_pages values(?,?,?,?,?)',
                  (kind,page+1,start,json.dumps(dates),errors))
    else:
        c.execute('delete from major_pages where kind=?',(kind,))
    if action in ('schedule','detail','window'):
        import efficiency53
        efficiency53.recheck(c,now,period,failed=bool(errors))
    if action!='live':
        # Unused live capacity may prepare near-start cards without competing for
        # every active 15 second slot. Hard allowance checks remain in net.reserve.
        if not _active(c,now) and period==LIVE_SECONDS:
            import collector34
            if collector34.snapshot('sportmonks',now)['limit'] is None:spacing=min(spacing,20)
        c.execute('update major_pacing set other=?',(now+spacing,))
    c.execute("update major_pacing set delay=0,reason=''")
    note=('Rejected '+str(errors)+' incomplete records.') if errors else ''
    if action=='live':
        c.execute("update major_poll set warning=?",(note,))
        c.execute("update major_ctl set last_ok=?,last_error='' where k=1",(now,))
    else:
        # A fixture detail or league response cannot clear a live transport error.
        c.execute('update major_poll set aux_error=?,aux_at=?',(note,now))
        c.execute("update major_ctl set last_ok=? where k=1",(now,))
        if _active(c,now):
            c.execute("update major_ctl set next_live=min(next_live,?)",(now+period,))
    c.commit()

def _failed(c,action,params,exc,now,prior):
    c.rollback()
    last=c.execute('select http,reason,retry from major_calls where id>? order by id desc limit 1',(prior,)).fetchone()
    note=last[1] if last and last[1]!='OK' else 'Sync interrupted'
    if type(exc)==ValueError and str(exc) in ('Provider cooldown','Trial allowance exhausted','Shared daily allowance exhausted',
            'Review monthly limits','Hourly allowance exhausted','Separate paired approval is active','Pagination exceeds local safety limit','All live fixtures rejected','Invalid page'):
        note=str(exc)
    if action in ('schedule','live','window'):
        c.execute("delete from cg_ext_intel38 where id='calendar54'")
        if action=='schedule':c.execute("update major_ctl set next_live=min(next_live,?)",(now+600,))
    if last and last[0]==401:c.execute("update major_ctl set enabled=0")
    retry=cache.schedule.cooldown(c,now)
    if retry or note in ('Trial allowance exhausted','Shared daily allowance exhausted','Hourly allowance exhausted','Review monthly limits','Connection paused or owner limit reached'):
        c.execute('update major_pacing set reason=?,delay=?',(note,retry or now+60))
    if action=='live' or retry or last and last[0]==401:
        c.execute('update major_ctl set last_error=?',(note,))
    if action!='live':
        c.execute('update major_poll set aux_error=?,aux_at=?',(note,now))
    if action in ('live','schedule','leagues'):
        field={'live':'next_live','schedule':'next_schedule','leagues':'next_leagues'}[action]
        c.execute('update major_ctl set '+field+'=?',(retry or now+(30 if action=='live' else 900),))
    if action=='window':c.execute('update major_windows set due=? where first=?',(now+3600,params[0]))
    if action=='detail':
        recovery21.finish(c,params,note)
        cache.schedule.defer(c,params,now,note,True)
        if last and last[0] in (400,403,404,422):
            # Missing or restricted card. Continue the bulk live route and let
            # a successful live payload clear this hold immediately.
            c.execute('update major_watch set due=? where id=?',(now+86400,params))
    if action!='live':
        c.execute('update major_pacing set other=?',(retry or now+cache.schedule.pacing(c,now)[1],))
    c.commit()

def tick(startup=False):
    if not LOCK.acquire(False):return
    try:
        with core.db() as c, cache.schedule.exclusive() as owner:
            if not owner:return
            cfg=_ctl(c)
            now=time.time()
            if not enabled(cfg,now):return
            # Probe promptly after a worker restart without bypassing any quota,
            # a recent request, a deferred retry or multi-page work.
            if (startup and not cfg['last_error'] and (not cfg['last_live'] or now-cfg['last_live']>=LIVE_SECONDS)
                    # The quiet cadence includes up to three seconds of deterministic spread.
                    and now<cfg['next_live']<=now+QUIET_SECONDS+3 and not c.execute(
                        "select 1 from major_pages where kind='live'").fetchone()):
                latest=c.execute("select max(started) from major_calls where kind='sync' and resource='livescores'").fetchone()[0]
                if not latest or now-latest>=LIVE_SECONDS:cfg['next_live']=now
            import channels44
            if not channels44.due('api_sportmonks',preview=True):
                cache.schedule.trace_reset(c,now)
                return
            # An old quiet deadline must not survive a UTC bucket change or
            # an imminent newly discovered fixture. Quota/cooldown checks still apply.
            if cfg.get('last_live') and not cfg['last_error'] and not c.execute(
                    "select 1 from major_pages where kind='live'").fetchone():
                if cfg['last_live']//86400<now//86400 and now-cfg['last_live']>=LIVE_SECONDS:
                    cfg['next_live']=now
                elif cfg['next_live']>now+QUIET_SECONDS and now-cfg['last_live']>=QUIET_SECONDS and c.execute(
                    "select 1 from major_fixtures where status='Upcoming' and start between ? and ? limit 1",
                    (max(now-300,cfg['last_live']+300),now+300)).fetchone():
                    cfg['next_live']=now
            action,params=due(c,cfg,now)
            if not action:
                cache.schedule.prepare_one(c,now)
                return
            prior=c.execute('select coalesce(max(id),0) from major_calls').fetchone()[0]
            try:task_run(c,cfg,action,params)
            except Exception as exc:
                _failed(c,action,params,exc,time.time(),prior)
                return False
            return True
    finally:LOCK.release()

def monitor(stop):
    # Backoff is per job, with an additional provider-wide cooldown for HTTP 429.
    import pipeline47
    startup=True
    next_repair=heartbeat=0
    while not stop.is_set() and not worker.offline():
        try:
            import channels44
            if time.monotonic()>=heartbeat:
                pipeline47.pulse('major','Checking collection policy')
                heartbeat=time.monotonic()+20
            if not channels44.due('major'):
                stop.wait(5)
                continue
            if time.monotonic()>=next_repair:
                next_repair=time.monotonic()+900
                try:
                    with core.db() as c:
                        if enabled(_ctl(c),time.time()):pipeline47.repair(c,time.time())
                except Exception as exc:pipeline47.pulse('repair',type(exc).__name__)
            result=tick(startup)
            if result is not None:
                pipeline47.pulse('lastPoll','Page processed' if result else 'Request failed. Retry scheduled.')
                channels44.observed('major','OK' if result else 'Error')
            startup=False
            stop.wait(1)
        except Exception as exc:
            # Expose failures outside the HTTP handler too, without paths or keys.
            channels44.observed('major','Error')
            try:
                with core.db() as c:
                    c.execute("update major_ctl set last_error=? where enabled=1",
                              ('Worker interrupted: '+type(exc).__name__,))
            except (OSError,sqlite3.Error):pass
            stop.wait(5)
