"""Owner-declared free trial snapshot. Field audits only, no stored individual deliveries."""
import math,time,json,sqlite3
from contextlib import closing
import radar19 as r
from radar19 import check
def path():return r.core.DATA/'cricket-allowance27.json'
def authority(now):
    a=r.src.read(path())
    if not a:return None
    check(a['pin']==r._pin() and a['at']<=now<a['expiry'] and a['included'] is True,'Check account snapshot or expiry.')
    return a

def used(db,at):
    return db.execute("""select count(*) from (select stamp from scheduled where source='sportradar'
        union all select stamp from attempts) where stamp>=?""",(at,)).fetchone()[0]

def caps(db,a,now):
    # Count other channels and failed attempts. Never assume an external allowance resets.
    check(a['at']<=now<a['expiry'])
    import policy29
    if policy29.active():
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

def configure(q):
    check(set(q)=={'action','op','included','limit','period','remaining','expires'} and q['included'] is True)
    check(type(q['limit'])==type(q['remaining'])==type(q['period'])==int and
          3<=q['remaining']<=q['limit']<=1000000 and q['period'] in (1,30))
    now=time.time()
    expiry=r.providers.instant(q['expires'])
    check(now<expiry<=now+31*86400,'Verify trial expiry.')
    check(r.auth.key_state(r.core.DATA,r.VENDOR)=='Saved','Save the trial key first.')
    r._pilot_check(r._pin())
    with r.worker.CHANNELS[r.HOST]:
        r.src.commit(path(),dict(at=time.time(),expiry=expiry,limit=q['limit'],remaining=q['remaining'],
                                 period=q['period'],pin=r._pin(),included=True))
def status():
    if not path().exists():return None
    try:
        t=time.time()
        a=authority(t)
        if not a:return None
        with closing(sqlite3.connect(r._path())) as db,db:
            r._tables(db)
            return caps(db,a,t)
    except Exception:return dict(reason='Snapshot expired or key changed. Refresh from Marketplace.')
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
            room=min(budget['available'],budget['remaining_after_reserve']-max(0,math.ceil(a['limit']/10)-budget['reserve']))
            if room<2:return
            last=db.execute("select max(at) from radar_trial22 where day<>''").fetchone()[0]
            # Respect schedule freshness and all provider backoffs.
            if last and now-last<pause(db,budget):return
        result=r._evaluate(a['pin'],a['limit'],a)
        if any((result['trial'].get(k) or {}).get('http') in (401,403,429) for k in ('schedule','timeline')):
            with r.worker.CHANNELS[r.HOST]:
                if r.src.read(path())==a:r.src.commit(path(),{})
            return dict(checked=False,stopped=True)
        return dict(checked=bool(result['trial'].get('schedule')),sampled=bool(result['trial'].get('timeline')))
    except Exception:return dict(checked=False)

def unseen(db,now):
    return {x[0] for x in db.execute('select distinct route from radar_sample20 where at>=?',(now-r.WINDOW,))}
