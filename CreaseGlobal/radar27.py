"""Owner-declared free trial snapshot. Field audits only, no stored individual deliveries."""
import math,time,json,sqlite3
from contextlib import closing
import radar19 as r
from radar19 import check
def path():return r.core.DATA/'cricket-allowance27.json'
def account(now):
    a=r.src.read(path())
    if not a:return None
    check(a['pin']==r._pin(),'Key changed. Check Cricket v2 usage for the saved account.')
    check(a['at']<=now,'Server clock is earlier than the usage check.')
    check(now<a['expiry'],'Cricket v2 expiry reached. Verify the new end date and balance.')
    check(a['included'] is True,'Confirm private field-count permission and included access.')
    return a

def authority(now):
    a=account(now)
    return a if a and not a.get('paused') else None

def shared_gate(db,now):
    # Executed inside the same immediate transaction as both kinds of reservation.
    # Pausing the audit worker never removes limits on other licensed routes.
    a=account(now)
    if not a:return False
    cap=caps(db,a,now)
    check(cap['available']>0,'No included requests available under the saved Cricket v2 limits.')
    last=db.execute("select max(stamp) from (select stamp from attempts union all select stamp from scheduled where source='sportradar')").fetchone()[0]
    check(last is None or now-last>=1,'Wait for the shared Cricket v2 request interval.')
    if db.execute("select 1 from sqlite_master where type='table' and name='radar_control'").fetchone():
        retry=db.execute('select retry from radar_control where id=1').fetchone()
        check(not retry or not retry[0] or now>=retry[0],'Sportradar cooldown is active.')
    return True


def used(db,at):
    return db.execute("""select count(*) from (select stamp from scheduled where source='sportradar'
        union all select stamp from attempts) where stamp>=?""",(at,)).fetchone()[0]

def caps(db,a,now):
    # Count other channels and failed attempts. Never assume an external allowance resets.
    check(a['at']<=now<a['expiry'])
    import policy29
    # Owner-confirmed snapshots already carry the binding, allocation and expiry.
    # Apply their shared balance even on legacy installations. Do not change global policy.
    if a.get('included') is True or policy29.active():
        window=used(db,now-a['period']*86400)
        left=max(0,min(a['remaining']-used(db,a['at']),a['limit']-window))
        import trial31
        m=trial31.remaining(db,now)
        if m:
            left=min(left,m['remaining'])
            return dict(owner_max=m['limit'],day=used(db,now-86400),remaining_after_reserve=max(0,left-m['reserve']),
                reserve=m['reserve'],available=max(0,min(m['available'],left-m['reserve'])),expires=m['expires'],
                period=a['period'],limit=a['limit'],asof=a['at'],provider_only=True,study31=m)
        return dict(owner_max=None,day=used(db,now-86400),remaining_after_reserve=left,reserve=0,available=left,
            expires=a['expiry'],period=a['period'],limit=a['limit'],asof=a['at'],provider_only=True)
    days=max(1,math.ceil((a['expiry']-now)/86400))
    reserve=math.ceil(a['limit']*.05)
    day=used(db,now-86400)
    window=used(db,now-a['period']*86400)
    balance=max(0,min(a['remaining']-used(db,a['at']),a['limit']-window)-reserve)
    pace=math.ceil((balance+day)/days) if a['period']==30 else balance+day
    available=max(0,min(balance,500-day,pace-day))
    return dict(owner_max=500,day=day,remaining_after_reserve=balance,reserve=reserve,
        available=available,expires=a['expiry'],period=a['period'],limit=a['limit'],asof=a['at'])

def sampling_room(budget,limit):
    return max(0,min(budget['available'],budget['remaining_after_reserve']-
                     max(0,math.ceil(limit/10)-budget['reserve'])))

def configure(q):
    fields={'action','op','included','limit','period','remaining','expires'}
    check(set(q) in (fields,fields|{'revision','spent'}))
    check(q['included'] is True,'Confirm Cricket v2 terms, QPS and included access.')
    check(type(q['limit']) is int and 3<=q['limit']<=1000000,'Enter the included quota from 3 to 1,000,000.')
    check(type(q['period']) is int and q['period'] in (1,30),'Select the Marketplace period.')
    check(type(q['remaining']) is int and 0<=q['remaining']<=q['limit'],'Remaining requests must be between zero and the quota.')
    try:expiry=r.providers.instant(q['expires'])
    except (ValueError,TypeError,OverflowError,OSError):raise r.auth.Problem('Enter the Marketplace end date and time.') from None
    check(time.time()<expiry,'Trial end must be in the future. Check the time zone.')
    check(r.auth.key_state(r.core.DATA,r.VENDOR)=='Saved','Save the trial key first.')
    pin=r._pin()
    with r.worker.CHANNELS[r.HOST],closing(sqlite3.connect(r._path(),timeout=4)) as db,db:
        r._tables(db)
        db.execute('begin immediate')
        prev=r.src.read(path())
        stamp=time.time()
        check(pin==r._pin() and stamp<expiry,'Key or expiry changed. Refresh the account.')
        if prev:
            check(q.get('revision')==prev['at'] and q.get('spent')==used(db,prev['at']),
                  'Usage changed. Refresh and check the latest balance before replacing it.')
        else:check(q.get('revision') is None,'Account changed. Refresh the page.')
        # An explicit, fresh Marketplace reading is the only operation that sets a new baseline.
        r.src.commit(path(),dict(at=stamp,expiry=expiry,limit=q['limit'],remaining=q['remaining'],
                                 period=q['period'],pin=pin,included=True))

def pause_sampling(paused,revision=None):
    with r.worker.CHANNELS[r.HOST]:
        a=r.src.read(path()) if paused else account(time.time())
        check(a and (revision==a['at'] or paused and revision is None),'Refresh the saved Cricket v2 account.')
        a.pop('stopped_http',None)
        r.src.commit(path(),dict(a,paused=paused))

def status():
    if not path().exists():return None
    try:
        t=time.time()
        raw=r.src.read(path())
        if not raw:return None
        with closing(sqlite3.connect(r._path(),timeout=4)) as db,db:
            r._tables(db)
            db.execute('begin')
            spent=used(db,raw['at'])
            version=dict(revision=raw['at'],spent=spent)
            try:
                a=account(t)
                check(a==raw,'Account changed. Refresh the page.')
                cap=caps(db,a,t)
                remaining=max(0,min(a['remaining']-spent,a['limit']-used(db,t-a['period']*86400)))
                return dict(cap,**version,balance=remaining,accountExpiry=a['expiry'],paused=bool(a.get('paused')),stopped_http=a.get('stopped_http'),
                            sampleRoom=sampling_room(cap,a['limit']),knownTimeline=bool(r.reusable(db,a,t)),
                            retryAt=next_check(db,a,cap,t))
            except r.auth.Problem as exc:return dict(version,reason=str(exc))
    except Exception:return dict(reason='Cannot verify the shared Cricket v2 ledger. Check protected storage.')

def pause(db,budget):
    # Discover high-detail games first. Reduce polling after a thin or exhausted schedule.
    # A schedule can be reused while still fresh. Space future discovery using the actual
    # balance and remaining entitlement time, without reserving a percentage or a day slice.
    provider=budget.get('provider_only')
    base=max(300,math.ceil(2*max(0,budget.get('expires',time.time())-time.time())/max(2,budget['available']))) if provider else max(3600,172800/max(2,budget['available']+budget['day']))
    row=db.execute('select packet from radar_receipt24 order by at desc limit 1').fetchone()
    if not row:return base
    last=json.loads(row[0])
    t=last.get('timeline') or {}
    if not t.get('delivery_events'):return max(10800,base)
    if t.get('level') not in ('advanced','fielding'):return max(7200,base)
    return base

def live_window(db,a,budget,now,last):
    """Bring one thin-schedule retry forward on a new real live window.
    This is a timing hint only. It cannot establish a Sportradar result or identity.
    """
    if (not last or now-last<300 or not a.get('included') or a.get('paused')
            or sampling_room(budget,a['limit'])<2):return False
    row=db.execute('select packet from radar_receipt24 where pin=? and at>=? and at<=? order by at desc limit 1',
                   (a['pin'],max(a['at'],now-r.WINDOW),now)).fetchone()
    if not row:return False
    try:
        prev=json.loads(row[0])
        s=prev.get('schedule') or {}
        if (s.get('http')!=200 or not s.get('fixtures') or prev.get('stop') or prev.get('timeline')
                or not 0<=last-prev['attempted']<120):return False
        # Once only, recheck a previous parser's unclassified event during the
        # same UTC schedule. The new receipt never interprets 'other' as live.
        if (prev.get('automatic') and not s.get('status_schema') and
                (s.get('statuses') or {}).get('other',0)>0 and int(last//86400)==int(now//86400)):
            return True
        if now-last<10800:return False
        import major_live,major_match,channels44
        if channels44.paused('major'):return False
        with r.core.db() as c:
            cfg=major_live._ctl(c)
            if not major_live.enabled(cfg,now) or cfg['last_error']:return False
            return bool(c.execute("""select 1 from major_fixtures where status='Live'
                and start>? and start<=? and received between ? and ? and detail is not null
                and json_extract(detail,'$.consistent')=1 and json_extract(detail,'$.legal')>0 limit 1""",
                (last,now,now-major_match.TTL,now)).fetchone())
    except (ValueError,TypeError,KeyError,sqlite3.Error,OSError):return False

def next_check(db,a,budget,now):
    last=db.execute("select max(at) from radar_trial22").fetchone()[0]
    retry=db.execute("select retry from radar_control where id=1").fetchone()
    # A pilot run before the new allocation still counts, but cannot delay the first
    # eligible scheduled check for days. Keep a minimum five-minute schedule cache.
    delay=0 if last is None else last+(300 if last<a['at'] else pause(db,budget))
    if delay>now and live_window(db,a,budget,now,last):delay=now
    next_at=max(delay,(retry[0] or 0) if retry else 0)
    return next_at if next_at>now else None

def tick():
    import trial31
    try:trial31.expire()
    except (ValueError,OSError,sqlite3.Error):return
    if not path().exists() or r.worker.offline():return
    try:
        now=time.time()
        a=authority(now)
        if not a:return
        r._pilot_check(a['pin'])
        with closing(sqlite3.connect(r._path())) as db,db:
            r._tables(db)
            budget=caps(db,a,now)
            # Protect at least one tenth for essential service even with no narrower trial meter.
            room=sampling_room(budget,a['limit'])
            if next_check(db,a,budget,now):return
            if room<1 or room<2 and not r.reusable(db,a,now):return
        import channels44
        if not channels44.due('api_sportradar',preview=True):return
        result=r._evaluate(a['pin'],a['limit'],a,automatic=True)
        stop=next((p['http'] for k in ('schedule','timeline')
                   if (p:=result['trial'].get(k)) and p.get('http') in (401,403,429)),None)
        if stop:
            with r.worker.CHANNELS[r.HOST]:
                if r.src.read(path())==a:r.src.commit(path(),dict(a,paused=True,stopped_http=stop))
            return dict(checked=False,stopped=True)
        return dict(checked=bool(result['trial'].get('schedule') or result['trial'].get('timeline')),sampled=bool(result['trial'].get('timeline')))
    except Exception:return dict(checked=False)

def unseen(db,now):
    return {x[0] for x in db.execute('select distinct route from radar_sample20 where at>=?',(now-r.WINDOW,))}
