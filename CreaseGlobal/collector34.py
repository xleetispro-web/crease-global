"""One provider ledger and bounded in-process request sharing. No public display grants."""
import collections
import copy
import hashlib
import json
import math
import sqlite3
import threading
import time
from concurrent.futures import Future
from contextlib import closing
from email.utils import parsedate_to_datetime

import activation
import channels44 as ch
import core
import vault

DAY=86400
NAMES=frozenset(ch.HOSTS.values())
KEYS=(*activation.NAMES,'gemini')
LOCK=threading.RLock()
PENDING={}
CACHE=collections.OrderedDict()
MAX_ENTRIES=32
MAX_BYTES=8*1024*1024
COUNTS=collections.Counter()

def measured(provider,*,responses=0,size=0,parse=0,unchanged=0,remaining=None):
    """Bounded process counters only. Never infer invoice units from HTTP messages."""
    with LOCK:
        for kind,n in (('responses',responses),('bytes',size),('parse_us',round(1e6*parse)),('unchanged',unchanged)):
            COUNTS[provider,kind]+=n
        if type(remaining)==int and 0<=remaining<10**13:COUNTS[provider,'last_remaining']=remaining

def stats(provider):
    with LOCK:
        return dict(responses=COUNTS[provider,'responses'],body=COUNTS[provider,'bytes'],
                    parse_ms=round(COUNTS[provider,'parse_us']/1000,2),unchanged=COUNTS[provider,'unchanged'],
                    provider_remaining=COUNTS.get((provider,'last_remaining')),billing=None)

def name_for(provider):
    activation.check(type(provider) is str and provider in NAMES,'Choose a configured connection.')
    return 'api_'+provider

def local_dispatch():
    """Paired laptop consumes permitted sync only. Never split the same cap between ledgers."""
    if (core.DATA/'server35.flag').exists():return True
    if not (core.DATA/'manager35'/'pair.dpapi').exists():return True
    import sync35
    return sync35.config().get('role')=='Server'

def shared(provider,scope,fetch,ttl=0,valid=lambda value:True):
    """Identical authorized callers share the result or failure. Never retain URLs or keys."""
    key=(str(core.DATA),provider,hashlib.sha256(json.dumps(scope,sort_keys=True).encode()).digest())
    with LOCK:
        now=time.monotonic()
        for k in [k for k,(end,_) in CACHE.items() if now>=end]:del CACHE[k]
        if key in CACHE:
            COUNTS[provider,'hits']+=1
            return json.loads(CACHE[key][1])
        job=PENDING.get(key)
        leader=job is None
        if leader:
            if len(PENDING)>=32:raise ValueError('Collector busy')
            job=PENDING[key]=Future()
        else:COUNTS[provider,'merged']+=1
    if not leader:return copy.deepcopy(job.result(timeout=40))
    try:
        value=fetch()
        if ttl and valid(value):
            blob=json.dumps(value,separators=(',',':'),allow_nan=False).encode()
            with LOCK:
                if len(blob)<=MAX_BYTES:
                    while CACHE and (len(CACHE)>=MAX_ENTRIES or
                           sum(len(entry[1]) for entry in CACHE.values())+len(blob)>MAX_BYTES):
                        CACHE.popitem(last=False)
                    CACHE[key]=(time.monotonic()+ttl,blob)
        job.set_result(value)
        return value
    except BaseException as exc:
        job.set_exception(exc)
        raise
    finally:
        with LOCK:PENDING.pop(key,None)

def tables(db):
    db.execute('''create table if not exists transport34(
        name text primary key, at real, http int, retry real, failures int, hold int)''')
    db.execute('''create table if not exists token34(
        day int primary key, reports int, prompts int, outputs int, cached int, tools int)''')

def transport(name,status,retry_after=None):
    """Persist Retry-After, transient backoff and rejected keys across service restarts."""
    now=time.time()
    retry=0
    if retry_after:
        try:
            retry=now+int(retry_after) if str(retry_after).isdigit() else parsedate_to_datetime(retry_after).timestamp()
            if retry>253402300799:retry=0
        except (ValueError,TypeError,OverflowError,OSError):retry=0
    with ch.LOCK,closing(ch.ledger()) as db,db:
        db.execute('begin immediate')
        prev=db.execute('select failures,retry,hold from transport34 where name=?',(name,)).fetchone()
        failures,until,hold=prev or (0,0,0)
        if status==401:hold=1
        if status==429 and retry<=now:retry=now+3600
        if status==0 or status>=500:
            failures=min(failures+1,8)
            retry=max(retry,now+min(300,2**failures))
        elif 200<=status<300:failures=0
        db.execute('insert or replace into transport34 values(?,?,?,?,?,?)',
                   (name,now,status,max(retry,until),failures,hold))

def tokens(meta):
    """Aggregate provider-reported token counts only. No request, model output or identifiers."""
    if type(meta)!=dict or 'promptTokenCount' not in meta:return
    values=[meta.get(field,0) for field in ('promptTokenCount','candidatesTokenCount',
            'thoughtsTokenCount','cachedContentTokenCount','toolUsePromptTokenCount')]
    if not all(type(v)==int and 0<=v<=10000000 for v in values):return
    a,b,c,d,e=values
    try:
        with closing(ch.ledger()) as db,db:
            db.execute('''insert into token34 values(?,1,?,?,?,?) on conflict(day) do update set
                    reports=reports+1,prompts=prompts+excluded.prompts,outputs=outputs+excluded.outputs,
                    cached=cached+excluded.cached,tools=tools+excluded.tools''',(int(time.time()//DAY),a,b+c,d,e))
    except (OSError,sqlite3.Error):pass

def snapshot(provider,now):
    name=name_for(provider)
    with ch.LOCK,closing(ch.ledger()) as db:
        cfg=ch.settings()
        day=int(now//DAY)
        r=db.execute('select day,runs,stamp,success from meter where name=?',(name,)).fetchone()
        n=r[1] if r and r[0]==day else 0
        usage=dict(db.execute('select period,n from usage46 where name=? and period="day" and bucket=?',(name,day)))
        used=max(n,usage.get('day',0))
        gap,legacy=cfg.get('limits',{}).get(name,[0,0])
        windows=cfg.get('allowances',{}).get(name,{})
        limit=windows.get('day')
        if legacy:limit=min(legacy,limit) if limit is not None else legacy
        remaining=max(0,limit-used) if limit is not None else None
        status=db.execute('select http,retry,hold from transport34 where name=?',(name,)).fetchone()
        http,retry,hold=status or (None,0,False)
        paused=ch.blocked(cfg,name)
        reason=''
        if paused:reason='Paused by owner. Resume this connection when ready.'
        elif cfg.get('pauseCalls'):reason='All API requests are paused in Settings.'
        elif not local_dispatch():reason='The paired server collects provider data. Check its dashboard.'
        elif hold:reason='Key rejected. Correct the saved key before retrying.'
        elif remaining==0:reason='Daily cap reached. Local allowance resets at midnight UTC. Other holds still apply.'
        elif retry>now:reason='Provider cooldown. Automatic retry after '+time.strftime('%d %b %H:%M UTC',time.gmtime(retry))+'.'
        elif http==403:reason='Access refused. Check this endpoint in your subscription.'
        elif http is not None and not (200<=http<300 or http==304):reason='Last request failed. Check the connection and provider access.'
        detail=dict(http=http,retry=retry if retry>now else None,windows=windows,gap=gap,
                    cache_hits=COUNTS[provider,'hits'],merged=COUNTS[provider,'merged'],observed=stats(provider))
        if provider=='gemini':
            t=db.execute('select reports,prompts,outputs,cached,tools from token34 where day=?',(day,)).fetchone()
            detail['tokens']=dict(zip(('reports','input','output','cached','tool_input'),t or [0]*5))
            detail['tool_charges']=0  # Tools are disabled at all current transports.
        return dict(used=used,limit=limit,remaining=remaining,reset=(day+1)*DAY,
                    last_ok=r[3] if r else None,last_attempt=r[2] if r else None,
                    paused=paused,reason=reason,period_seconds=None,recommended=None,detail=detail)

def pace(state,now,pages=1):
    """Spread bulk live pages over remaining UTC day, protecting 8% for fixture work."""
    left=state['remaining']
    gap=state['detail']['gap']
    windows=state['detail']['windows']
    seconds=state['reset']-now
    period=max(15,pages*gap)
    for key,span in [('minute',60),('hour',3600)]:
        if windows.get(key) is not None:
            period=max(period,math.ceil(span*pages/max(1,windows[key])/.92))
    if left is not None:
        period=max(period,math.ceil(seconds*pages/max(1,left)/.92))
    spacing=15 if left is None else max(15,math.ceil(seconds/max(1,left-math.ceil(seconds*pages/period))))
    return period,spacing

def summary(provider):
    now=time.time()
    out=snapshot(provider,now)
    detail=out['detail']
    reason=out['reason']
    if provider in KEYS:
        saved=activation.key_state(core.DATA,provider)
        if saved=='Locked':reason='Unlock the protected key under its Windows account.'
        elif saved=='Missing' and provider!='openmeteo':reason='Save a key to connect.'
    if provider=='sportmonks':
        import major_http as h,major_live
        with core.db() as c:
            row=major_live._ctl(c)
            detail['until']=min(row['until'],h.deadline()) if row else None
            detail['active']=major_live.enabled(row,now) and not ch.paused('major') and not reason
            if not reason:
                if not row:reason='Confirm private Major access to start automatic collection.'
                elif now>=detail['until']:reason='Major access expired. Review the current subscription.'
                elif row['pin']!=h.pin(core.DATA):reason='Key changed. Review this account before collecting.'
                elif not row['enabled'] or ch.paused('major'):
                    out['paused']=True
                    reason='Collection paused. Resume to restart this feed.'
                elif row.get('last_error'):reason='The last live sweep failed. Review provider access and retry time.'
            pages=c.execute("select v_pages from cg_ext_collection35 where id='1'").fetchone()[0]
            from major_schedule import calendar_plan,cooldown
            period,_,quiet,span=calendar_plan(c,out,now,pages)
            vendor=c.execute("select remaining,reset,retry,finished,http from major_calls where resource='livescores' and finished is not null order by id desc limit 1").fetchone()
            wait=cooldown(c,now)
            # Aggregate route counts only. A row can recur in multiple snapshots.
            used_by_route=c.execute("""select count(*),sum(resource='livescores'),
                sum(resource='livescores' and http=200 and n=0),sum(resource='fixtures'),
                sum(case when http=200 then n else 0 end) from major_calls
                where started>=? and started<=?""",(out['reset']-DAY,now)).fetchone()
            detail['pages_today']=[v or 0 for v in used_by_route]
            sweep=c.execute("select success from major_poll where k=1").fetchone()
            delay=c.execute("select delay from major_pacing where id=1").fetchone()
            next_tick=max(now,(row or {}).get('next_live') or 0,wait or 0,detail.get('retry') or 0,
                (delay or [0])[0] or 0,out['reset'] if out['remaining']==0 else 0,
                (out['last_attempt'] or 0)+detail['gap'])
            ready=bool(row and row['enabled'] and not ch.paused('major') and not out['paused'] and
                 now<detail['until'] and detail['until']>next_tick and saved=='Saved' and row['pin']==h.pin(core.DATA))
            import intel38
            raw=intel38.get(c,'limits49',now) if c.execute("select 1 from sqlite_master where name='cg_ext_intel38'").fetchone() else {}
            detail['recovery']=intel38.get(c,'recovery49',now) if intel38.exists(c) else {}
            detail.update(header_retry=raw.get('raw') if vendor and raw.get('at')==vendor[3] else None,vendor=list(vendor) if vendor else [],earliest=next_tick if ready else None,
                complete=sweep[0] if sweep else None,quiet=quiet,play_seconds=span,pages=pages,measured=now,
                hold=reason or ('Access ends before next check' if not ready else
                 'Provider cooldown' if wait else 'Waiting for next scheduled check' if next_tick>now else 'Due on worker tick'))
            out.update(period_seconds=period,recommended=math.ceil(DAY*pages/15/.92))
            if period>15:detail['recommendation']='Allow about '+str(out['recommended'])+' requests/day for 15-second bulk updates. Shorter limits can miss deliveries.'
    elif provider=='gemini':
        import news_weather as nw
        cfg=nw._config()
        detail['active']=bool(cfg.get('enabled'))
        if not reason and not cfg:reason='Confirm project mode and consent to test Gemini.'
        elif not reason and not cfg.get('enabled'):reason='News analysis is paused. Review consent in Advanced.'
        elif not reason:
            with core.db() as c:
                if not nw._report(c,now,cfg)['verified']:reason='Test the saved Gemini connection before processing news.'
    elif provider in ('sportradar','opencricket') and not reason:
        import activation_sources,providers
        cfg=activation_sources.read(core.DATA/'providers.json')
        try:
            providers.approved_credentials(core.DATA,cfg,(provider,))
            providers.schedule_entitlement(cfg,provider,now)
            if not cfg.get('enabled') or provider not in cfg.get('discovery',{}).get('sources',[]):raise ValueError()
            detail['discovery']=True
        except (ValueError,KeyError,OSError,TypeError):
            detail['discovery']=False
            if provider=='sportradar':
                import radar27
                try:detail['trial']=bool(radar27.account(now))
                except Exception:detail['trial']=False
            if not detail.get('trial'):reason='Save Cricket v2 usage in Automatic checks.' if provider=='sportradar' else 'Check schedule or live permissions for this account in Advanced.'
    out['reason']=reason
    return out

def validate_daily(daily):
    activation.check(type(daily) is int and 1<=daily<=100000000,'Enter a whole daily limit from 1 to 100,000,000.')

def set_daily(provider,daily):
    validate_daily(daily)
    name=name_for(provider)
    with ch.LOCK:
        cfg=ch.settings()
        windows=dict.fromkeys(ch.windows(time.time()))
        windows.update(cfg.get('allowances',{}).get(name,{}))
        windows['day']=daily
        ch.control(dict(op='manage44',channel=name,action='allowance',allowance=windows,
                        gap=cfg.get('limits',{}).get(name,[0])[0],confirm=True))

def action(provider,op):
    name=name_for(provider)
    activation.check(op in ('pause','resume'),'Choose Pause or Resume.')
    if op=='resume' and provider=='sportmonks':
        import major_live
        with core.db() as c:
            row=major_live._ctl(c)
            if row and not row['enabled']:
                activation.check(time.time()<row['until'],'Check the actual Major expiry before resuming.')
                major_live.authorize(c,True)
        for command in ('enable','resume'):
            if ch.paused('major'):ch.control(dict(op='manage44',channel='major',action=command))
    with ch.LOCK:
        if op=='resume' and name in ch.settings().get('disabled',[]):
            ch.control(dict(op='manage44',channel=name,action='enable'))
        ch.control(dict(op='manage44',channel=name,action=op))

def save(provider,secret,daily,mode=None):
    validate_daily(daily)
    activation.check(provider in KEYS and type(secret) is str,'Choose a supported provider.')
    activation.check(mode is None or provider=='gemini' and mode in ('free','prepaid')
                     or provider=='sportmonks' and mode=='major','Check the selected account type.')
    with activation.mutex:
        path=activation.keypath(core.DATA,provider)
        saved=activation.key_state(core.DATA,provider)=='Saved'
        activation.check(secret or saved,'Enter a key to connect this provider.')
        activation.check(not secret or activation.acceptable(provider,secret),'Check the key format.')
        changed=bool(secret and (not saved or secret!=vault.read(path)))
        restoring=False
        if provider=='sportmonks':
            import major_live,major_http,providers,worker
            with core.db() as c:
                row=major_live._ctl(c)
                if changed and row:
                    binding=providers.bindings({provider:secret})[provider]
                    restoring=not saved and c.execute('select 1 from cg_ext_removed35 where id=? and v_binding=?',
                                        (row['pin'],binding)).fetchone() is not None
                    activation.check(restoring,'This Major account has saved records. Use the original key to preserve its access scope.')
            if mode=='major' and not row:
                activation.check(not worker.offline(),'Offline mode is active. No key or limit was saved.')
                activation.check(time.time()<major_http.deadline(),'Confirm current Major subscription dates first.')
        if provider=='gemini' and mode:
            import news_weather as nw
            nw.control(dict(action='newsWeather',op='gemini',args=dict(secret=secret if changed else '',
                limit=daily,enabled=True,consent=True,free=mode=='free',prepaid=mode=='prepaid')), {})
        elif changed:activation.credential(core.DATA,provider,secret)
        elif provider=='gemini':
            import news_weather as nw,activation_sources
            with nw.LOCK:
                cfg=nw._config()
                if cfg:activation_sources.commit(nw._path(),dict(cfg,limit=daily))
        set_daily(provider,daily)
        if changed:
            with ch.LOCK,closing(ch.ledger()) as db,db:
                db.execute('delete from transport34 where name=? and hold=1',(name_for(provider),))
                db.execute('update meter set success=null where name=?',(name_for(provider),))
        if restoring:
            # The original plaintext key matched the removed credential. Never extend its grant.
            with core.db() as c:
                c.execute('begin immediate')
                new=major_http.pin(core.DATA)
                activation.check(new and c.execute('update major_ctl set pin=? where pin=?',
                    (new,row['pin'])).rowcount==1,'The account changed during restore. Check access.')
                c.execute('delete from cg_ext_removed35 where id=?',(row['pin'],))
        if mode=='major' and not row:
            with core.db() as c:major_live.authorize(c,True)

def remove(provider):
    activation.check(provider in KEYS,'Choose a supported provider.')
    with activation.mutex:
        if provider=='gemini':
            import news_weather
            news_weather.control(dict(action='newsWeather',op='geminiRemove',args=dict(confirm=True)),{})
        else:
            if provider=='sportmonks' and activation.key_state(core.DATA,provider)=='Saved':
                import providers,major_http
                pin=major_http.pin(core.DATA)
                binding=providers.bindings(providers.credentials(core.DATA,(provider,)))[provider]
                with core.db() as c:
                    c.execute('insert or replace into cg_ext_removed35 select pin,? from major_ctl where pin=?',(binding,pin))
            activation.credential(core.DATA,provider)
        with ch.LOCK,closing(ch.ledger()) as db,db:
            db.execute('update meter set success=null where name=?',(name_for(provider),))


def test_schedule(provider):
    """One owner-requested schedule page only. Never probe an unrelated provider."""
    import discovery,providers,worker
    activation.check(provider in ('sportradar','opencricket'),'Choose a schedule connection.')
    activation.check(not worker.offline() and ch.due(name_for(provider),preview=True),
                     'Check offline mode, pauses, cooldown and the daily allowance.')
    try:
        cfg=discovery.configuration(core.DATA)
        now=time.time()
        if provider in cfg.get('discovery',{}).get('sources',[]):
            providers.schedule_entitlement(cfg,provider,now)
            key=providers.approved_credentials(core.DATA,cfg,(provider,))[provider]
            path=core.DATA/'provider-quota.db'
            activation.check(not path.is_symlink(),'Check the protected quota file.')
            with closing(sqlite3.connect(path,timeout=4)) as db:
                providers.prepare(db)
                def get(url,headers):
                    providers.reserve_search(db,cfg,provider,time.time())
                    return providers.loads(providers.authorized_get(core.DATA,cfg,provider,
                             discovery.RIGHT,worker.provider_request,url,headers))
                rows,_=next(discovery.pages(provider,key,cfg,int(now//DAY)*DAY,get))
                activation.check(type(rows) is list,'Schedule format could not be verified.')
                return dict(http=200,count=len(rows))
        if provider=='sportradar':
            import radar19,radar27
            a=radar27.account(now)
            if a:
                limit=a['limit']
                trial=dict(plan='trial',limit=limit*(30 if a['period']==1 else 1),
                           hour=min(3600,limit),
                           match='schedule',snapshot27=a)
                with worker.CHANNELS[radar19.HOST]:
                    result,_=radar19._trial_get(trial,radar19._pin(),'schedule')
                activation.check(result.get('http')==200 and 'fixtures' in result,
                                 'Schedule test failed. Check the saved plan and key.')
                return dict(http=200,count=result['fixtures'])
        raise activation.Problem('Confirm schedule access and expiry for this account in Advanced.')
    except activation.Problem:raise
    except Exception:
        raise activation.Problem('Check schedule permissions, expiry, protected key and account quota.') from None
