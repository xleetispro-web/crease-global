"""Sportmonks Cricket v2 trial. No user URL, no redirects, no URL or credential logging."""
from contextlib import closing
from datetime import datetime,timezone,timedelta
from email.utils import parsedate_to_datetime
import time,json,re,hashlib,threading
from urllib.parse import urlencode
import activation,worker,live_costs,core,vault
HOST='cricket.sportmonks.com'
DAY=86400
STOP=datetime(2026,12,30,tzinfo=live_costs.IST).timestamp()
WINDOW=6400
MAX_HOUR=1200
MAX=12*1024*1024
BASIC='localteam,visitorteam,venue,league,runs'
CARD='batting,bowling,lineup,tosswon,scoreboards'
FULL=BASIC+',balls.score,'+CARD
ALLOWED=set((FULL+',balls,balls.batsman,balls.bowler,balls.batsmanout,balls.batsmanone,balls.batsmantwo,balls.catchstump,batting.batsman,batting.bowler,bowling.bowler,career,teams,country,results,fixtures,squad,season,stage,manofmatch,manofseries,referee,firstumpire,secondumpire,commentary,commentaries,balls.commentary,stats').split(','))
def exact(ok,reason='Invalid provider parameter'):
    if not ok:raise ValueError(reason)
def init(c):
    c.execute("create table if not exists major_quota(day text,host text,n integer not null,primary key(day,host))")
    c.execute("""create table if not exists major_calls(id integer primary key,kind text,resource text,started real,finished real,
        http integer,elapsed integer,remaining integer,reset real,retry real,n integer,reason text)""")
    c.execute('create index if not exists major_calls_started on major_calls(started)')
    c.execute('create index if not exists major_call_route on major_calls(kind,resource,id)')
    c.execute('create index if not exists major_call_retry on major_calls(retry) where retry is not null')
    # Keep the v20.52 schema during signed upgrades. available() reads newest rowids first.
    c.execute("""create table if not exists major_ctl (k integer primary key check(k=1),pin text,until real,enabled integer,
        last_ok real, last_error text, next_live real, next_schedule real, next_leagues real, last_live real, mode text)""")
    c.execute("""create table if not exists major_fixtures (id integer primary key,start real,status text,league text,received real,summary text,detail text)""")
    c.execute("create index if not exists major_status on major_fixtures(status,start)")
    c.execute("create index if not exists major_start on major_fixtures(start)")
    c.execute('create table if not exists major_leagues(id integer primary key,name text,received real)')
def pin(data):
    path=activation.keypath(data,'sportmonks')
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else ''
def deadline(data=None,c=None):
    """A verified local validity window is scoped to this encrypted credential.
    Original accounts retain the earlier trial stop until the owner records a term.
    This is never a display, storage, transfer or training grant.
    """
    data=core.DATA if data is None else data
    try:
        if c is None:
            import sqlite3
            file=data/'crease.db'
            if not file.is_file():return STOP
            with closing(sqlite3.connect(file.as_uri()+'?mode=ro',uri=True,timeout=.3)) as db:
                return deadline(data,db)
        if not c.execute("select 1 from sqlite_master where type='table' and name='major_term48'").fetchone():return STOP
        row=c.execute('select token,expiry from major_term48 order by id desc limit 1').fetchone()
        if not row:return STOP
        return row[1] if row[0] and row[0]==pin(data) else 0
    except Exception:
        return 0

def record_term(c,q):
    """Called only after owner reauthentication. Never implicitly resume a stopped feed."""
    now=time.time()
    old=c.execute('select pin,until from major_ctl where k=1').fetchone()
    activation.check(old and old[0] and old[0]==pin(core.DATA) and old[1]==q['previous'],
                     'Access changed. Refresh the Sportmonks settings.')
    activation.check(q['verified'] is True and type(q['reference']) is str and
                     re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9 ._/-]{3,79}',q['reference']) and
                     type(q['expiry']) is str and re.fullmatch(r'20[0-9]{2}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}',q['expiry']),
                     'Use an existing order reference and confirmed expiry in IST.')
    try:until=datetime.fromisoformat(q['expiry']).replace(tzinfo=live_costs.IST).timestamp()
    except ValueError:raise activation.Problem('Use a valid end date and time in IST.') from None
    activation.check(now<until<=now+367*DAY,'Confirm the current term end within the next year.')
    c.execute("create table if not exists major_term48(id integer primary key,token text,reference text,expiry real,entered real)")
    activation.check(c.execute("update major_ctl set until=?,last_live=null,next_live=0 where k=1 and pin=? and until=?",
                      (until,old[0],old[1])).rowcount==1,'Access changed. Refresh and retry.')
    c.execute("insert into major_term48(token,reference,expiry,entered)values(?,?,?,?)",
              (old[0],q['reference'],until,now))

def path_for(route,include='',page=1,dates=None):
    exact(type(route)==str and re.fullmatch(r'(?:fixtures|players|teams|venues|leagues|seasons)(?:/[1-9]\d{0,14})?|livescores|scores|team-rankings',route))
    exact(type(page)==int and 1<=page<=100)
    params={}
    if include:
        items=include.split(',')
        exact(len(items)<=20 and all(x in ALLOWED for x in items))
        params['include']=include
    if dates:
        exact(route=='fixtures' and len(dates)==2 and all(re.fullmatch(r'\d{4}-\d\d-\d\d',x) for x in dates))
        a,b=map(datetime.fromisoformat,dates)
        exact(0<=(b-a).days<=31)
        params['filter[starts_between]']=','.join(dates)
    if page>1:params['page']=page
    return '/api/v2.0/'+route+'?'+(urlencode(params,safe=',')+'&' if params else '')
def number(x):
    if type(x) in (int,str) and re.fullmatch(r'[0-9]{1,13}',str(x)):return int(x)
def timestamp(x,now):
    n=number(x)
    if n is not None:return now+n if n<=86400 else (n/1000 if n>10**12 else n)
    if type(x)==str:
        try:return datetime.fromisoformat(x.replace('Z','+00:00')).timestamp()
        except Exception:
            try:return parsedate_to_datetime(x).timestamp()
            except Exception:pass
def rate(res,packet,now):
    meta=packet.get('meta') or {}
    obj=packet.get('rate_limit') or (meta.get('rate_limit') if isinstance(meta,dict) else None) or {}
    if type(obj)!=dict:obj={}
    r=number(res.getheader('X-RateLimit-Remaining'))
    if r is None:r=number(obj.get('remaining',obj.get('remaining_requests')))
    reset=timestamp(res.getheader('X-RateLimit-Reset') or obj.get('resets_at') or obj.get('resets_in_seconds') or obj.get('reset'),now)
    retry=timestamp(res.getheader('Retry-After'),now)
    if res.status==429 or r is not None and r<=(0 if worker.policy29.active() else 10):
        # Honor the longer stated deadline, with a conservative fallback if neither is supplied.
        retry=max(retry or 0,reset or 0,now+60 if retry or reset else now+3600)
    return r,reset,retry
def scoped(c):
    return c.execute("select 1 from major_ctl where k=1 and mode='Major scoped' and enabled=1").fetchone() is not None
def track(c,host,now,manual=False):
    exact(host in (HOST,worker.WEATHER))
    day=worker.day()
    c.execute('insert into usage values(?,?,?,?)',(day,host,0,now))
    if not manual and scoped(c):
        c.execute("insert into major_quota values(?,?,1) on conflict(day,host) do update set n=n+1",(day,host))
def available(c,resource,now):
    """Only a dated supplier counter can bound a known window. Later attempts
    still consume capacity when a response omits quota fields or fails.
    """
    row=c.execute("""select id,remaining,reset from major_calls where resource=? and remaining is not null
        and finished<=? and reset>? order by id desc limit 1""",(resource,now,now)).fetchone()
    if not row:return None,None
    later=c.execute("select count(*) from major_calls where resource=? and id>?",(resource,row[0])).fetchone()[0]
    return max(0,row[1]-later),row[2]

def check(c,now,p,manual,resource=None):
    exact(p and not worker.offline() and now<deadline(c=c),'Offline, missing key or trial stop reached')
    if not manual:
        cfg=c.execute('select pin,enabled,until from major_ctl where k=1').fetchone()
        exact(cfg and cfg[0]==p and cfg[1] and now<cfg[2],'Trial paused')
    if resource:exact(available(c,resource,now)[0]!=0,'Provider cooldown')
    mode=worker.policy29.active()
    if mode and resource:
        exact(c.execute('select count(*) from major_calls where resource=? and started>?',(resource,now-3600)).fetchone()[0]<2000,'Hourly allowance exhausted')
    elif not mode:
        exact(c.execute('select count(*) from major_calls where started>?',(now-3600,)).fetchone()[0]<MAX_HOUR,'Hourly allowance exhausted')
    exact(not c.execute('select 1 from major_calls where retry>? limit 1',(now,)).fetchone(),'Provider cooldown')
    used=c.execute("select count(*) from usage where day=? and host=?",(worker.day(),HOST)).fetchone()[0]
    exact(mode or used<(80 if manual else WINDOW),'Trial allowance exhausted')
    shared=worker.setting(c)
    if shared and not mode and (manual or not scoped(c)):exact(worker.general_calls(c)<shared,'Shared daily allowance exhausted')
    b=live_costs.budget(c,core.DATA,now)
    exact(b['level'] not in ('Stop','Review') and not any(s['per_thousand'] for s in b['services'] if s['key']=='sportmonks'),'Review monthly limits')
    # A second verification channel cannot revoke this independently pinned Major grant.
    # Both routes still acquire the same Sportmonks TLS reservation.
def reserve(resource,kind,p,manual):
    with core.db() as c:
        c.execute('begin immediate')
        now=time.time()
        check(c,now,p,manual,resource)
        live_costs.reserve(c,core.DATA,HOST,now)
        track(c,HOST,now,manual)
        return c.execute("insert into major_calls(kind,resource,started,reason) values(?,?,?,'pending')",(kind,resource,now)).lastrowid
def parse_response(res,key,receipt=None):
    length=res.getheader('Content-Length')
    transfer=res.getheader('Transfer-Encoding')
    exact(res.getheader('Content-Encoding','identity')=='identity')
    exact(not transfer or (length is None and transfer.lower()=='chunked'))
    exact(length is None or 0<(number(length) or 0)<=MAX)
    raw=res.read(MAX+1)
    if receipt is not None:receipt["bytes"]=len(raw)
    import collector34
    collector34.measured('sportmonks',size=len(raw))
    exact(0<len(raw)<=MAX and (length is None or len(raw)==number(length)))
    if res.status!=200:return {}
    exact('json' in res.getheader('Content-Type','').lower())
    import membership
    t=time.perf_counter()
    data=json.loads(raw,object_pairs_hook=membership.no_duplicates,parse_constant=lambda x:exact(False))
    elapsed=time.perf_counter()-t
    if receipt is not None:receipt['parseMs']=round(elapsed*1000,3)
    collector34.measured('sportmonks',parse=elapsed)
    exact(type(data)==dict)
    # Never retain pagination URLs (they can contain the token).
    items=data.get('data')
    exact(type(items) in (dict,list) and key not in json.dumps(items,ensure_ascii=False))
    return data
def pagination(obj,page):
    m=obj.get('meta') or {}
    pag=(m.get('pagination') or obj.get('pagination') or m) if isinstance(m,dict) else {}
    if type(pag)!=dict:return None
    idx=number(pag.get('current_page'))
    if idx is not None and idx!=page:raise ValueError('page mismatch')
    last=number(pag.get('last_page',pag.get('total_pages')))
    if last is not None:
        if last<page and not (last==0 and page==1 and obj.get('data')==[]):
            raise ValueError('Conflicting pagination')
        return max(1,last)
    links=obj.get('links') or {}
    # Some responses put pagination links inside meta.pagination. Only the
    # presence of another page matters. Never follow or retain a supplied URL.
    if (pag.get('has_more') or pag.get('has_more_pages') or pag.get('next_page_url')
            or any(isinstance(ref,dict) and ref.get('next') for ref in (links,pag.get('links')))):
        return page+1
    return page
def fetch(route,include='',page=1,dates=None,*,expected,manual=False,source=None):
    import collector34,channels44
    path=path_for(route,include,page,dates)
    data=source if manual and source is not None else core.DATA
    def permitted():
        exact(expected and pin(data)==expected and time.time()<deadline(data) and not worker.offline(),'Access changed')
        exact(not channels44.paused('api_sportmonks') and not channels44.settings().get('pauseCalls'),'Connection paused')
        if not manual:
            with core.db() as c:
                row=c.execute('select pin,enabled,until from major_ctl where k=1').fetchone()
                exact(row and row[0]==expected and row[1] and time.time()<row[2],'Trial paused')
    permitted()
    # Relationships are a set for the cache only. Keep the authorized wire request unchanged.
    canonical=path_for(route,','.join(sorted(set(include.split(',')))) if include else '',page,dates)
    changing=set(include.split(',')) & {'fixtures','results','balls','balls.score','lineup','runs','batting','bowling','scoreboards'}
    stable=route.split('/')[0] in ('leagues','players','teams','venues','seasons') and not changing
    ttl=900 if stable and not manual else 0
    # Only future fixture metadata can be reused between sweeps. Never cache a live score.
    future=not manual and route=='fixtures' and dates and dates[0]>time.strftime('%Y-%m-%d',time.gmtime(time.time()+86400)) and include==BASIC
    if future:ttl=90
    def reusable(v):
        if v[0] is None:return False
        if not future:return True
        return type(v[0])==list and all(isinstance(f,dict) and f.get('status')=='NS' and not any(f.get(k) for k in ('live','runs','balls','result_info')) for f in v[0])
    # A manual probe must bypass a stable cache. Uncached live reads may join
    # an identical authorized in-flight request, with permission rechecked per caller.
    separate=bool(manual) if route!='livescores' else False
    dispatched=False
    def request():
        nonlocal dispatched
        dispatched=True
        return _fetch(route,include,page,dates,expected=expected,manual=manual,source=source)
    result=collector34.shared('sportmonks',[str(data),expected,canonical,separate],request,ttl,valid=reusable)
    permitted()
    if not dispatched:
        import efficiency53
        efficiency53.reused(route,manual)
    return tuple(result)

def _fetch(route,include='',page=1,dates=None,*,expected,manual=False,source=None):
    # The manual option is restricted to local activation tools, never customer inputs.
    resource=route.split('/')[0]
    path=path_for(route,include,page,dates)
    data=source if manual and source is not None else core.DATA
    with worker.CHANNELS[HOST]:
        pause=worker.NEXT_REQUEST.get(HOST,0)-time.monotonic()
        if 0<pause<3:time.sleep(pause)
        elif pause>=3:raise ValueError('Provider cooldown')
        with core.db() as c:check(c,time.time(),expected,manual)
        exact(pin(data)==expected,'Provider key changed')
        key=vault.read(activation.keypath(data,'sportmonks'))
        exact(activation.acceptable('sportmonks',key),'Invalid credential')
        # Reject a paused or exhausted local window before committing a supplier reservation.
        # The shared TLS request path still acquires the atomic slot on every attempt.
        import channels44
        exact(channels44.due('api_sportmonks',preview=True),'Connection paused or owner limit reached')
        uid=reserve(resource,'probe' if manual else 'sync',expected,manual)
        result=dict(http=None,ms=None,remaining=None,reset=None,retry=None,reason='Connection failed',count=0,pages=page)
        import efficiency53
        receipt=efficiency53.ticket(route,manual,page,uid)
        start=time.monotonic()
        items=None
        try:
            addr=worker.addresses(HOST)[0]
            with closing(worker.DirectTLS(HOST,addr)) as conn:
                conn.set_debuglevel(0)
                conn.timeout=16
                with core.db() as c:
                    if not manual:
                        cfg=c.execute('select pin,enabled,until from major_ctl where k=1').fetchone()
                        exact(cfg and cfg[0]==expected and cfg[1] and time.time()<cfg[2])
                exact(not worker.offline() and pin(data)==expected and time.time()<deadline(data))
                conn.request('GET',path+'api_token='+key,headers={'Accept':'application/json','Accept-Encoding':'identity'})
                with conn.getresponse() as res:
                    result['http']=res.status
                    result['reason']={400:'Request rejected',401:'Check token',403:'Access denied',404:'Unavailable',422:'Unsupported request',429:'Rate limited',200:'Unexpected schema'}.get(res.status,'Provider error')
                    try:packet=parse_response(res,key,receipt)
                    except Exception:
                        if res.status==200:raise
                        packet={}
                    result['remaining'],result['reset'],result['retry']=rate(res,packet,time.time())
                    import collector34
                    result['header_retry']=timestamp(res.getheader('Retry-After'),time.time())
                    collector34.measured('sportmonks',remaining=result['remaining'])
                    if res.status==200:
                        result['pages']=pagination(packet,page)
                        items=packet['data']
                        result.update(count=len(items) if type(items)==list else 1,reason='OK')
        except Exception:items=None
        finally:
            if result['http']==429 and not result['retry']:result['retry']=time.time()+3600
            del key
            worker.NEXT_REQUEST[HOST]=time.monotonic()+1
            finish=time.time()
            result['ms']=round((time.monotonic()-start)*1000)
            with core.db() as c:
                if route=='livescores' and c.execute("select 1 from sqlite_master where name='cg_ext_intel38'").fetchone():
                    import intel38
                    intel38.put(c,'limits49',dict(at=finish,raw=result.get('header_retry')),finish+86400)
                c.execute("""update major_calls set finished=?,http=?,elapsed=?,remaining=?,reset=?,retry=?,n=?,reason=? where id=?""",
                      (finish,result['http'],result['ms'],result['remaining'],result['reset'],result['retry'],result['count'],result['reason'],uid))
                efficiency53.wire(c,receipt,result,finish)
                try:
                    import quota54
                    quota54.header(c,uid,resource,expected,result,finish)
                except Exception:
                    pass  # Missing account evidence holds validation, never the score.
    if items is not None:
        if not manual:
            try:
                import util35
                util35.observe(resource,items)
            except Exception:
                import logging
                logging.getLogger(__name__).warning('Utilization counters withheld')
        try:
            import intake31
            intake31.response(resource,items,manual)
        except Exception:
            import logging
            logging.getLogger(__name__).warning('Intake counters withheld')
    return items,result
