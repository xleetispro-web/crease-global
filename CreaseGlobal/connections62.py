"""One credential-bound projection for the existing viewer, worker and member paths."""
import hashlib,math,sqlite3,time
import core,activation
from contextlib import closing

# A plan name or a successful authenticated GET never selects an agreement.
SCOPES={'schedule':(1,0,0,0),'live':(1,1,0,0),'results':(1,1,1,0),
        'public65':(1,1,0,1),'liveModel':(1,1,0,1),'complete':(1,1,1,1),'private':(0,0,0,0)}
FIELDS=('fixtures','scores','history','forecasts')
def fields(scope):
    return dict(zip(FIELDS,map(bool,SCOPES[scope])))

def ticket(p):
    return (p.get('domains',{}).get(p.get('primary'),{}).get('viewer34') or {})

def active(c,now):
    import major_http,major_live,channels44 as ch
    cfg=major_live._ctl(c)
    if not cfg or not cfg.get('enabled') or not cfg.get('pin') or not cfg.get('last_ok'):return
    if cfg['last_ok']>now+2 or now>=min(cfg['until'],major_http.deadline(core.DATA,c)):return
    if cfg['pin']!=major_http.pin(core.DATA) or ch.paused('api_sportmonks') or ch.paused('major'):return
    # Current key rejection must not allow an old success. Transient failures
    # retain the normal stale-score path, never a fresh prediction.
    row=c.execute("select http from major_calls where resource in ('livescores','fixtures') and finished is not null order by id desc limit 1").fetchone()
    if row and row[0] in (401,403):return
    return cfg

def resolve(p,c,now):
    import viewer_edge34 as viewer
    a=ticket(p)
    grant=a.get('connection62')
    off=dict.fromkeys(FIELDS,False)
    if not a or not a.get('rights') or not p.get('online') or not p.get('guests') or p.get('maintenance') or now>=p.get('until',0):return off
    if a.get('digest')!=viewer.scope(p):return off
    cfg=active(c,now)
    if not cfg:return off
    if grant is None:
        # Exact categories of the existing approved ticket. Never infer more.
        return {k:p.get(k) is True for k in FIELDS}
    if (grant.get('host')!=p['primary'] or grant.get('pin')!=cfg['pin'] or
        not now<grant.get('until',0) or grant.get('kind') not in SCOPES):return off
    return fields(grant['kind'])

def effective(p,c=None,now=None):
    """Return a copy. Never mutate the signed launch, member or archive ticket."""
    import viewer_edge34 as viewer
    a=ticket(p)
    if not a:return p
    result=dict(p,sources34=viewer.sources(p))
    if not a.get('connection62') and not p.get('fixtures'):return result
    now=time.time() if now is None else now
    try:
        if c is None:
            import guest44
            with guest44._reader() as db:flags=resolve(p,db,now)
        else:flags=resolve(p,c,now)
    except (sqlite3.Error,OSError,ValueError,KeyError,TypeError,AttributeError):
        flags=dict.fromkeys(FIELDS,False)
    return dict(result,**flags)

def same(p,live):
    return all(p.get(k)==live.get(k) for k in FIELDS) and ticket(p)==ticket(live)

def describe(c):
    import hosting44
    p=hosting44.read()['policy'];a=ticket(p)
    current=effective(p,c)
    contract=a.get('connection62') or {}
    return dict(host=p.get('primary',''),scope=a.get('digest',''),customer=(a.get('members44') or {}).get('at',0),
                reviewEnd=p.get('until'),supported={k:bool(current.get(k)) for k in FIELDS},
                kind=contract.get('kind') or ('existing' if a.get('rights') else 'private'),
                end=contract.get('until'),maintenance=bool(p.get('maintenance')))

def public_forecasts(p):
    """Requires the fresh effective policy, with an explicit anonymous forecast grant."""
    scope=ticket(p).get('connection62') or {}
    return (scope.get('kind')=='public65' and scope.get('host')==p.get('primary')
            and time.time()<min(scope.get('until',0),p.get('until',0))
            and all(p.get(k) is True for k in ('online','guests','fixtures','scores','forecasts'))
            and not p.get('maintenance'))

def check_agreement(x):
    from datetime import datetime
    import live_costs
    check=activation.check
    simple={'host','scope','customer','kind','attest'}
    if isinstance(x,dict) and x.get('kind')=='public65':
        check(set(x)==simple|{'everyone65'} and x['attest'] is True and x['everyone65'] is True,
              'Confirm free public display of scores and forecasts on this website.')
        return None
    check(isinstance(x,dict) and set(x) in (simple,simple|{'derived64'},simple|{'reference','end'}),'Refresh the connection.')
    if set(x)==simple|{'derived64'}:
        check(x['kind']=='liveModel' and x['attest'] is True and x['derived64'] is True,
              'Confirm permission to show scores and derived forecasts to eligible customers.')
        return None
    if set(x)==simple:
        check(x['attest'] is True and x['kind'] in ('live','private'),'Confirm free score display or withdrawal for this site.')
        return None
    check(type(x['kind']) is str and x['kind'] in SCOPES and type(x['attest']) is bool and x['attest'],'Confirm the applicable agreement or withdrawal.')
    if x['kind']=='private':return 0
    check(type(x['reference']) is str and 3<=len(x['reference'].strip())<=180 and x['reference'].isprintable(),'Enter the existing agreement reference.')
    try:end=datetime.strptime(x['end'],'%Y-%m-%dT%H:%M').replace(tzinfo=live_costs.IST).timestamp()
    except (TypeError,ValueError):raise activation.Problem('Check the coverage end time in IST.') from None
    check(time.time()<end<=time.time()+367*86400,'Enter the future coverage end within a year.')
    return int(end)

def apply(g,x,c,*,probed=False):
    import hosting44,major_http
    until=check_agreement(x)
    pin=major_http.pin(core.DATA)
    simple=until is None
    if simple:until=x['kind'] in ('live','liveModel','public65')
    if until:
        cfg=active(c,time.time())
        # A valid probe may precede the first scheduled collection. Store
        # the reviewed scope once, but resolve() waits for that collection.
        if not cfg and probed:
            import major_live
            pending=major_live._ctl(c)
            if pending and major_live.enabled(pending,time.time()):cfg=pending
        activation.check(cfg and cfg['pin']==pin,'Waiting for a valid scheduled provider response. Check term, key and pauses.')
    # Re-use the existing DNS, ticket, account revision and TLS preflight.
    with hosting44.LOCK:
        d=describe(c)
        activation.check(d['host'] and d['scope'] and (d['host'],d['scope'],d['customer'])==(x['host'],x['scope'],x['customer']),'Site or access changed. Refresh before saving.')
        if simple:
            # This records the owner's authenticated declaration. It is not a vendor
            # response. Forecast display needs its own explicit confirmation.
            import math
            now=time.time()
            end=min(d['reviewEnd'],cfg['until'],major_http.deadline(core.DATA,c)) if until else 0
            activation.check(not until or (math.isfinite(end) and now<int(end)<=now+367*86400),'Current site or provider access has ended.')
            until=int(end)
            x=dict(x,reference=('Owner confirmed anonymous scores and forecasts ' if x['kind']=='public65' else 'Owner confirmation for scores and derived forecasts ' if x['kind']=='liveModel' else 'Owner confirmation for free live scorecards ')+str(time.time_ns()) if until else '')
        evidence=dict(kind=x['kind'],until=until,host=d['host'],pin=pin) if until else None
        cmd=dict(action='scope43',host=d['host'],scope=d['scope'],accessRevision=d['customer'],
                 keepCustomers=bool(d['customer']),reference=x['reference'],confirm=True,rights=True,
                 until=d['reviewEnd'],**fields(x['kind']))
        hosting44.manage(g,cmd,connection=evidence)

def validate(name,row,weather=None):
    """Re-use a recent successful response or do one bounded normal, metered check."""
    import collector34,news_weather
    if row.get('paused') or row.get('remaining')==0:return 'Paused or quota reached. Saved limits apply.'
    now=time.time()
    if name=='sportmonks':
        with core.db() as c:
            cfg=active(c,now)
            if cfg and 0<=now-cfg['last_ok']<600:return 'Connected · reused the latest successful collection.'
        r=activation.major_check20(dict(action='majorCheck20',confirm=True,included=True))
        activation.check(r['http']==200 and r['count'] is not None,'Check the included live endpoint.')
        return 'Connected · live response, %d matches, %d deliveries. Scheduled collection handles new matches.'%(r['count'],r['deliveries'])
    if name=='sportradar':
        if not row.get('detail',{}).get('trial') and not row.get('detail',{}).get('discovery'):
            return 'Enter the current Cricket v2 usage and expiry in Automatic checks.'
        if row.get('last_ok') and 0<=now-row['last_ok']<3600:return 'Connected · reused the last schedule check.'
        r=collector34.test_schedule(name)
        return 'Schedule checked · %d fixtures'%r['count']
    if name=='gemini':
        if row.get('verified') and row.get('enabled'):return 'Connected · verified project, shared analysis ready.'
        return news_weather._probe('geminiTest',dict(confirm=True),{})
    if name=='openmeteo' and weather:
        return news_weather._probe('weatherTest',dict(confirm=True,venue=weather,noncommercial=True),{})
    if name=='metnorway':return 'Public weather uses the next scheduled stadium refresh.'
    return 'Settings saved.'
