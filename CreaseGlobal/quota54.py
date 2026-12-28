"""Private verification lane. Uses the existing provider-quota transaction.
An allocation is a ceiling, never an instruction to poll or a grant of rights.
"""
from collections import OrderedDict
from contextlib import closing
import hashlib
import json
import math
import sqlite3
import threading
import time

import core

SM='sportmonks'
SR='sportradar'
DAY=86400
RESOURCE={SM:'fixtures',SR:'timeline'}
LABEL='Up to the full verified included balance, subject to every active limit. Shared responses cost no extra request.'
_lock=threading.Lock()
_cache=OrderedDict()


def schema(db):
    # Dedicated provider ledger only. No migration on the supervised application DB.
    db.execute("""create table if not exists validation54(
        source text primary key,opened real,until real,basis integer,ceiling integer,
        used integer,last real)""")
    db.execute("""create table if not exists charges54(
        source text,stamp real,tag text,shared int,bytes int,status text,
        primary key(source,stamp))""")
    db.execute('create index if not exists claim54 on charges54(source,tag,stamp)')
    db.execute('create table if not exists reused54(fixture text primary key,stamp real)')


def shared_attempts(db,now):
    import providers
    if not db.execute("select 1 from sqlite_schema where name='reused54'").fetchone():return {}
    return dict(db.execute('select fixture,stamp from reused54 where stamp>=?',(now-2*providers.TTL,)))


def now_count(db,source,since):
    return db.execute('select count(*) from charges54 where source=? and shared=0 and stamp>=?',
                      (source,since)).fetchone()[0]


def lane(db,view,now,until,limits,*,consume=False,tag=None,shared=False):
    """Called inside BEGIN IMMEDIATE for claims. Each limit is
    (window start, verified cap, remaining). Existing usage never disappears
    on a process restart, policy change or shorter nested window reset.
    """
    if consume and not db.in_transaction:raise ValueError('Reservation transaction required')
    source=view['source']
    prior=db.execute('select opened,until,basis,ceiling,used,last from validation54 where source=?',(source,)).fetchone()
    if prior and now<prior[5]:raise ValueError('Clock regression in validation ledger')
    if db.execute('select 1 from charges54 where source=? and stamp>? limit 1',(source,now)).fetchone():
        raise ValueError('Clock regression in validation ledger')
    view.update(reserved=0,used=0,remaining=0,reservationEnd=None,reservationBasis=None,
        reused=db.execute('select count(*) from charges54 where source=? and shared=1 and stamp>=?',
                          (source,now-now%DAY)).fetchone()[0])
    current=bool(prior and prior[0]<=now<prior[1])
    if current:
        opened,end,basis,ceiling,used,_=prior
        view.update(reserved=ceiling,used=used,reservationEnd=end,reservationBasis=basis)
    if consume and (not tag or db.execute('select 1 from charges54 where source=? and tag=?',
                                         (source,tag)).fetchone()):
        raise ValueError('Unchanged observation already reserved')
    if shared:
        if consume:db.execute("insert into charges54 values(?,?,?,1,0,'shared')",(source,now,tag))
        return view
    if view.get('hold') or not limits or until<=now:
        view['hold']=view.get('hold') or 'No verified allowance window'
        if consume:raise ValueError(view['hold'])
        return view
    if any(type(v) is not int or v<0 for _,total,left in limits for v in (total,left)):
        raise ValueError('Allowance not established')
    effective=min(x[2] for x in limits)
    # "left" is net of actual debits. Independently cap against all recorded claims
    # in each window, including attempts before an inner window was reset.
    available=min(max(0,min(left,total-now_count(db,source,start))) for start,total,left in limits)
    view['effective']=effective
    if not current:
        opened,end,basis,used=now,until,effective,0
        ceiling=available
    else:
        end=min(end,until)
        # Lift the legacy 50% policy once, without erasing spend or minting
        # extra headroom by re-reading a stale or subsequently larger balance.
        ceiling=min(basis,used+available)
    left=max(0,min(ceiling-used,effective))
    view['potential']=left
    if current or consume:
        view.update(reserved=ceiling,remaining=left,reservationEnd=end,reservationBasis=basis)
    if not left:
        view['hold']='Verified window ceiling reached' if effective else 'No confirmed units remaining'
        if consume:raise ValueError(view['hold'])
    if consume:
        db.execute('insert or replace into validation54 values(?,?,?,?,?,?,?)',
                   (source,opened,end,basis,ceiling,used+1,now))
        db.execute("insert into charges54 values(?,?,?,0,null,'reserved')",(source,now,tag))
        db.execute('delete from charges54 where stamp<?',(now-32*DAY,))
    return view


def header(c,uid,resource,expected,result,finish):
    """Bind an accepted resource header to the account that actually fetched it."""
    import intel38
    if resource not in ('fixtures','livescores') or not intel38.exists(c):return
    left=result.get('remaining');until=result.get('reset')
    if (result.get('http')==200 and result.get('reason','OK')=='OK' and type(left)==int and left>=0 and
            type(until) in (float,int) and math.isfinite(until) and finish<until):
        # A later observation of the same window must not invent a new
        # starting balance. Keep its earlier, already depleted baseline.
        prev=intel38.get(c,'quota54:'+resource,finish)
        same=(prev and prev.get('pin')==expected and prev['at']<=finish)
        if same and prev['receipt']>=uid:return
        start=prev.get('start',prev['at']) if same else finish
        total=prev.get('total',prev['left']) if same else left
        intel38.put(c,'quota54:'+resource,
                    dict(receipt=uid,pin=expected,left=left,at=finish,start=start,total=total,end=until),until)


def sm_window(c,db,resource,now):
    import intel38,major_http as h
    row=intel38.get(c,'quota54:'+resource,now) if intel38.exists(c) else {}
    if not row or not row.get('pin') or row['pin']!=h.pin(core.DATA) or now<row['at']:return None
    start=row['at']
    n=c.execute('select count(*) from major_calls where resource=? and id>?',(resource,row['receipt'])).fetchone()[0]
    if resource=='fixtures':
        n+=db.execute('select count(*) from attempts where stamp>=?',(start,)).fetchone()[0]
        n+=db.execute('select count(*) from scheduled where source=? and stamp>=?',(SM,start)).fetchone()[0]
    return max(0,row['left']-n),row['end'],row.get('start',start),row.get('total',row['left'])


def local(name,now):
    import collector34,channels44 as ch
    status=collector34.snapshot(name,now)
    detail=status['detail']
    windows=detail.get('windows') or {}
    meter='api_'+name
    ready=now
    if status.get('last_attempt'):ready=max(ready,status['last_attempt']+(detail.get('gap') or 0))
    ready=max(ready,detail.get('retry') or 0)
    periods=[]
    if status['limit'] is not None:
        periods.append((now-now%DAY,status['limit'],status['remaining']))
    with closing(ch.ledger()) as d:
        counters={k:(b,n) for k,b,n in d.execute('select period,bucket,n from usage46 where name=?',(meter,))}
    for k,bucket in ch.windows(now).items():
        limit=windows.get(k)
        if k=='day' or limit is None:continue
        old,count=counters.get(k,(None,0))
        left=max(0,limit-(count if old==bucket else 0))
        if k=='month':
            import datetime as dt
            d=dt.datetime.fromtimestamp(now,dt.timezone.utc).replace(day=1,hour=0,minute=0,second=0,microsecond=0)
            start=d.timestamp()
            end=(d+dt.timedelta(days=32)).replace(day=1).timestamp()
        else:
            span={'minute':60,'hour':3600}[k]
            start=now-now%span
            end=start+span
        periods.append((start,limit,left))
        if not left:ready=max(ready,end)
    if status['remaining']==0:ready=max(ready,status['reset'])
    reason=status['reason'] if (status['paused'] or detail.get('retry') or detail.get('http') in (401,403) or status['remaining']==0) else ''
    cfg=ch.settings()
    if cfg.get('pauseCalls') or ch.blocked(cfg,'providers') or ch.blocked(cfg,'live_validation'):
        reason='Owner paused verification or provider calls'
    if not collector34.local_dispatch():reason='Server collector only'
    if not reason and ready>now:reason='Local pacing or cooldown'
    return status,periods,ready,reason


def request_view(name):
    return dict(source=name,resource=RESOURCE[name],localLimit=None,localUsed=None,localRemaining=None,
                localReset=None,providerLimit=None,providerRemaining=None,providerReset=None,term=None,
                effective=None,reserved=0,used=0,remaining=0,reused=0,lastSuccess=None,nextPoll=None,
                hold='',evidence='',unit='request',potential=0)


def evidence(c,db,name,now,right=None,study=None):
    import providers as p,live_costs,major_http as h,radar27
    r=request_view(name)
    s,limits,ready,reason=local(name,now)
    r.update(localLimit=s['limit'],localUsed=s['used'],localRemaining=s['remaining'],localReset=s['reset'],
             lastSuccess=s.get('last_ok'),nextPoll=ready,hold=reason)
    def hold(why):r['hold']=r['hold'] or why
    end=s['reset']
    r['windows']=s['detail'].get('windows') or {}
    r['lastHttp']=s['detail'].get('http')
    r['cooldown']=s['detail'].get('retry')
    if r['cooldown']:r['nextPoll']=max(r['nextPoll'],r['cooldown'])
    if name==SM:
        r['term']=h.deadline(c=c)
        r['termBasis']='Default local stop' if r['term']==h.STOP else 'Credential-bound local term'
        header_data=sm_window(c,db,'fixtures',now)
        live=sm_window(c,db,'livescores',now)
        r['liveRemaining']=live[0] if live else None
        r['liveReset']=live[1] if live else None
        r['evidence']='Account-bound fixture header' if header_data else 'No dated fixture balance'
        if not header_data:hold('Missing confirmed Sportmonks fixtures remaining and reset')
        else:
            left,reset,at,total=header_data
            r.update(providerRemaining=left,providerReset=reset)
            if not left:r['nextPoll']=max(ready,reset)
            limits.append((at,total,left))
            end=min(end,reset)
        retry=c.execute('select max(retry) from major_calls where retry>?',(now,)).fetchone()[0]
        if retry:
            r['nextPoll']=max(ready,retry);hold('Sportmonks cooldown')
        ctl=c.execute('select pin,enabled,until from major_ctl where k=1').fetchone()
        if not ctl or not ctl[1] or not ctl[0] or ctl[0]!=h.pin(core.DATA):hold('Major collection not authorized or paused')
        elif ctl[2]:r['term']=min(ctl[2],r['term'])
    else:
        try:a=radar27.account(now)
        except Exception:
            a=None
            hold('Cricket v2 account expired, changed or unreadable')
        r['evidence']='Owner-confirmed included balance less recorded attempts' if a else 'No current Marketplace balance'
        if not a:hold('No verified Sportradar allowance or expiry')
        else:
            if a.get('paused'):hold('Sportradar paused')
            cap=radar27.caps(db,a,now)
            r.update(providerLimit=a['limit'],providerRemaining=cap['remaining_after_reserve'],
                     termBasis='Owner-confirmed Marketplace window',observedRemaining=a['remaining'],
                     term=min(a['expiry'],cap['expires']),periodDays=a['period'],asOf=a['at'])
            limits.extend([(a['at'],a['remaining'],cap['available']),
                           (now-a['period']*DAY,a['limit'],cap['remaining_after_reserve'])])
            if cap['available']==0:hold('Sportradar available balance exhausted or protected reserve')
        if db.execute("select 1 from sqlite_schema where name='radar_control'").fetchone():
            retry=db.execute('select retry from radar_control where id=1').fetchone()
            if retry and (retry[0] or 0)>now:
                r['nextPoll']=max(ready,retry[0]);hold('Sportradar cooldown')
    if r['term'] is not None:
        end=min(end,r['term'])
        if now>=r['term']:hold('Subscription or local term expired')
    if right:
        if not right.get('no_expiry'):
            expiry=p.instant(right['expires'])
            r['term']=min(expiry,r['term'] or expiry)
            end=min(end,expiry)
        for seconds,cap in ((3600,right.get('hourly_calls',1000)),(30*DAY,right['max_calls'])):
            start=now-seconds
            prior=db.execute('select count(*) from attempts where stamp>=?',(start,)).fetchone()[0]
            prior+=db.execute('select count(*) from scheduled where source=? and stamp>=?',(name,start)).fetchone()[0]
            limits.append((start,cap,max(0,cap-prior)))
    else:hold('No paired storage and model-use entitlement')
    budget=live_costs.budget(c,core.DATA,now)
    if budget['level'] in ('Stop','Review'):hold('Budget stop or review required')
    if budget.get('paused'):hold('Owner paused study')
    line=next(x for x in budget['services'] if x['key']==name)
    if line['per_thousand']>0:
        cents=max(0,1000*budget['cap']-round(budget['estimated']*1000))
        affordable=cents//line['per_thousand']
        hold('Only included validation requests are authorized')
        limits.append((now-now%DAY,affordable+now_count(db,name,now-now%DAY),affordable))
    if not study:hold('No active study approval with distinct upstream groups')
    else:end=min(end,p.instant(study['expires']))
    return r,end,limits

def scope(data,now,cfg=None):
    import condition_ledger,providers as p
    rule=condition_ledger._policy(data,now)
    if not rule:return None
    groups=[rule['sources'].get(v) for v in p.SOURCES]
    if not all(type(g)==str and g.strip() for g in groups) or len({g.casefold().strip() for g in groups})!=2:
        return None
    if cfg and not any('live-'+f['id'] in rule['matches'] for f in cfg['fixtures']):return None
    return rule


def offer(k,record,raw,at,pin):
    """At most eight short-lived entries, no keys, no disk-backed payload.
    Only an already approved paired study can consume an accepted response.
    """
    import providers as p,major_match as mm
    key=(str(core.DATA),k)
    with _lock:
        _cache.pop(key,None)
        for old in [s for s,v in _cache.items() if at>=v[0]]:del _cache[old]
    if not record or not mm.eligible(record,at) or not pin or not (core.DATA/'condition-study.json').is_file():return
    cfg=p.configuration(core.DATA/'providers.json')
    p.validate(cfg,at)
    rule=scope(core.DATA,at,cfg)
    if not rule:return
    game=next((g for g in cfg['fixtures'] if g[SM]['fixture']==k),None)
    if not game or 'live-'+game['id'] not in rule['matches']:return
    reduced={field:raw[field] for field in ('id','league_id','venue_id','starting_at','localteam_id',
            'visitorteam_id','type','status','live','super_over','rpc_overs','rpc_target','localteam_dl_data',
            'visitorteam_dl_data','runs','balls') if field in raw}
    body=json.dumps(dict(data=reduced),allow_nan=False,separators=(',',':')).encode()
    if len(body)>p.MAX_BYTES:return
    end=min(at+min(p.TTL,cfg['interval_seconds']),p.instant(rule['expires']),record['stamp']+p.TTL)
    with _lock:
        while _cache and (len(_cache)>=8 or sum(len(v[-1]) for v in _cache.values())+len(body)>4*1024*1024):
            _cache.popitem(last=False)
        _cache[key]=(end,at,pin,rule['token'],body)


def latest(c,game,now):
    """A previously frozen forecast and a later complete state are prerequisites.
    Verification uses the shared prefix, never request timing as outcome timing.
    """
    import major_match as mm
    fid=game[SM]['fixture']
    row=c.execute("select received,detail from major_fixtures where id=? and status='Live'",(fid,)).fetchone()
    if not row or not row[1]:return None,'No active fixture on the primary collector'
    f=json.loads(row[1])
    if (not mm.eligible(f,now) or row[0]!=f.get('received') or len(f['events'])<2 or f.get('repair_reason') or f.get('gaps') or
        f.get('innings')!=(2 if game['target'] else 1) or f.get('target')!=game['target']):
        return None,'Stale, incomplete, revised or unsupported innings'
    pos=len(f['events'])
    import major_research as research,providers
    issue=c.execute("""select s.seq,s.fixture,s.episode,s.inning,s.pos,s.received,s.built,
        s.valid_until,s.body,s.proof,p.issued,p.witness from sm_shadow s join sm_publication p using(seq)
        join sm_cursor h on h.fixture=s.fixture join sm_shadow active on active.seq=h.seq
        where s.fixture=? and s.inning=? and s.pos=? and active.episode=s.episode
        order by s.seq desc limit 1""",(fid,f['innings'],pos-1)).fetchone()
    if not issue or not issue[10]<row[0]<=issue[7]:
        return None,'No pre-existing publication for this attempt'
    frozen=research._valid(issue)
    if (not frozen.get('forecast') or frozen.get('revision')!=f.get('revision',0) or
        frozen.get('target')!=game['target'] or frozen.get('terminal') or
        frozen.get('prefix')!=research._digest([f['delivery_ids'][:-1],f['events'][:-1]])):
        return None,'Unforecast, revised or unmatched prefix'
    times=f.get('event_times') or []
    if len(times)!=pos or not all(type(t) in (float,int) and math.isfinite(t) for t in times):
        return None,'Sportmonks occurrence time unavailable. Edit and arrival times excluded'
    if (not issue[10]<times[-1]<=row[0] or any(t>=u for t,u in zip(times,times[1:])) or
        times[0]<providers.instant(game['start']) or times[-2]>issue[10]):
        return None,'Late or inconsistent event clock'
    return dict(at=row[0],tag=hashlib.sha256(issue[9].encode()).hexdigest(),times=times),''


def candidate(data,game,cfg,now):
    """No new validation loop. Only a matching, existing study uses the lane."""
    import major_http as h,providers as p
    if not (data/'condition-study.json').is_file():return None
    rule=scope(data,now,cfg)
    if not rule:
        import condition_ledger
        eligible=condition_ledger._policy(data,now)
        if eligible and 'live-'+game['id'] in eligible['matches']:
            raise p.Reject('No independent provenance')
        return None
    if 'live-'+game['id'] not in rule['matches']:return None
    if data!=core.DATA:raise p.Reject('Study requires the bound server profile')
    with core.db() as c:
        state,hold=latest(c,game,now)
        if not state:raise p.Reject(hold)
    with _lock:
        val=_cache.get((str(data),game[SM]['fixture']))
        if not val:return dict(study=rule,tag=state['tag'],body=None)
        end,at,pin,token,body=val
        if (not at<=now<end or at!=state['at'] or pin!=h.pin(data) or token!=rule['token']):
            return dict(study=rule,tag=state['tag'],body=None)
    # Require the exact paired parser, including league, score labels, teams,
    # innings, known players and ordering. A compatible-looking slug is not enough.
    paired=p.sportmonks(game,p.loads(body))
    if not -2<=now-paired['stamp']<=p.TTL:raise p.Reject('Expired shared fixture')
    return dict(study=rule,tag=state['tag'],body=body,expires=end,pin=pin,times=state['times'])


def reserve_pair(db,cfg,game,now,plan):
    """Runs under providers.reserve's transaction, with the same attempts ledger."""
    import providers as p
    schema(db)
    shared=bool(plan['body'])
    plan['end']=p.instant(plan['study']['expires'])
    if shared:
        import channels44
        ctl=channels44.settings()
        if channels44.blocked(ctl,'api_sportmonks'):raise ValueError('Primary paused')
    with core.db() as c:
        for name in p.SOURCES:
            if name==SM and shared:
                lane(db,request_view(name),now,now+1,[],consume=True,tag=plan['tag'],shared=True)
                continue
            p.quota(db,cfg,name,now)
            view,end,limits=evidence(c,db,name,now,cfg['rights'][name],plan['study'])
            lane(db,view,now,end,limits,consume=True,tag=plan['tag'])
            plan['end']=min(plan['end'],view['reservationEnd'])
    if shared:
        db.execute("insert into scheduled values(?,?)",(SR,now))
        db.execute('delete from reused54 where stamp<?',(now-2*p.TTL,))
        db.execute("insert or replace into reused54 values(?,?)",(game['id'],now))
    else:db.execute("insert into attempts values(?,?)",(game['id'],now))


def guard(data,plan,name):
    import major_http,providers as p
    now=time.time()
    if now>=plan['end']:raise p.Reject('Validation window ended')
    grant=scope(data,now)
    if not grant or grant['token']!=plan['study']['token']:raise p.Reject('Study scope changed')
    if name==SM and plan['body'] and (now>=plan['expires'] or plan['pin']!=major_http.pin(data)):
        raise p.Reject('Shared fixture expired or key changed')


def finish(db,source,at,state,size):
    # Charge even a failed request. Never store URLs, headers, IDs or bodies.
    with db:
        db.execute("""update charges54 set status=?,bytes=? where source=? and stamp=? and shared=0""",
                   (state,size,source,at))


def report(c,now,metrics=None):
    """Local owner projection. Do not allocate from a read or poll for a counter."""
    import providers as p
    result=[]
    try:
        cfg=p.configuration(core.DATA/'providers.json')
        p.validate(cfg,now)
    except Exception:cfg={}
    study=scope(core.DATA,now,cfg) if cfg else None
    try:
        path=core.DATA/'provider-quota.db'
        if path.is_symlink() or path.is_junction():raise ValueError()
        with closing(sqlite3.connect(path.as_uri()+'?mode=ro' if path.is_file() else ':memory:',uri=True,timeout=.4)) as db:
            if not path.is_file():p.prepare(db)
            # The panel may be opened before first collection. Temporary tables
            # only model an empty ledger on the private read connection.
            if not db.execute("select 1 from sqlite_schema where name='validation54'").fetchone():
                db.execute('create temp table validation54(source,opened,until,basis,ceiling,used,last)')
                db.execute('create temp table charges54(source,stamp,tag,shared,bytes,status)')
            for name in (SM,SR):
                try:
                    row,end,limits=evidence(c,db,name,now,cfg.get('rights',{}).get(name),study)
                    lane(db,row,now,end,limits)
                    if study:
                        states=[latest(c,game,now) for game in cfg['fixtures'] if 'live-'+game['id'] in study['matches']]
                        if not any(v for v,why in states):
                            row['matchHold']=next((why for v,why in states),'No approved live fixtures')
                            row['hold']=row['hold'] or row['matchHold']
                    if row['hold'] and row['nextPoll']<=now:row['nextPoll']=None
                    row['responses']=[dict(status=s,count=n,bytes=b) for s,n,b in db.execute(
                        'select status,count(*),sum(bytes) from charges54 where source=? and stamp>=? group by status',
                        (name,now-now%DAY))]
                except Exception:
                    row=request_view(name)
                    row['hold']='Local account or quota evidence unavailable'
                result.append(row)
    except Exception:
        result=[dict(request_view(name),hold='Verification ledger unavailable') for name in (SM,SR)]
    if study and result[0]['hold'] and not result[1]['hold']:
        # A blocked fixture lane also prevents a secondary-only call unless
        # the exact primary state is already available for lawful reuse.
        ready=False
        for game in cfg['fixtures']:
            if 'live-'+game['id'] not in study['matches']:continue
            try:
                plan=candidate(core.DATA,game,cfg,now)
                if plan and plan.get('body'):
                    ready=True
                    break
            except Exception:continue
        if not ready:
            result[1].update(hold='Pair needs the primary fixture. '+result[0]['hold'],nextPoll=None)
    if study and result[1]['hold'] and not result[0]['hold']:
        result[0].update(hold='Pair needs a secondary witness. '+result[1]['hold'],nextPoll=None)
    if metrics:
        result[0]['sharedSingleSourcePublications']=metrics.get('totals',{}).get('publications')
    return dict(providers=result,policy=LABEL)
