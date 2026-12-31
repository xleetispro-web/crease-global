"""Private Roanuz v5 control plane. Only the server collector performs network I/O."""
import contextlib,datetime as dt,email.utils,hashlib,http.client as transport,json,math,os,random,re,shutil,sqlite3,ssl,threading,time,zlib
from pathlib import Path
import core,vault

TABLE='cg_ext_roanuz66'
INFERENCE_DUE80=threading.Event()
BASE='api.sports.roanuz.com'
CAPS=('fixtures','featured','match','winning','balls','commentary','rankings','lineup','squad','push',
      'history','player stats','team stats','venue stats','bulk export','news')
FLAGS=('display','forecast','transfer','training','push','commentary','rankings','included')
LOCK=threading.RLock()
WAKE=threading.Event()
MAX=8*1024*1024
def check(x,why='Invalid Roanuz response'):
    if not x:raise ValueError(why)
def key(s):
    check(type(s)is str and re.fullmatch('[A-Za-z0-9_-]{1,150}',s))
    return s
def enc(o):return json.dumps(o,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def digest(o):return hashlib.sha256(enc(o)).hexdigest()
def epoch(t):
    if type(t)in (int,float):
        check(math.isfinite(t) and 0<t<1e14)
        return float(t/1000 if t>=1e11 else t)
    if isinstance(t,str) and re.fullmatch(r'\d{10,13}(?:\.\d+)?',t):return epoch(float(t))
    v=dt.datetime.fromisoformat(str(t))
    check(v.tzinfo is not None)
    return v.timestamp()
def day(t):return time.strftime('%Y-%m-%d',time.gmtime(t))
def nowdb():
    return sqlite3.connect((core.DATA/'crease.db').resolve().as_uri()+'?mode=rw',uri=True,timeout=4)
def init(c):
    c.execute('create table if not exists cg_ext_roanuz66 (id text primary key,v_at REAL,v_body BLOB,v_count INTEGER,v_end REAL)')
def pack(value):return vault.transform(zlib.compress(enc(value)),True)
def inflate(data,mode=15):
    obj=zlib.decompressobj(mode)
    b=obj.decompress(data,MAX+1)
    check(len(b)<=MAX and obj.eof and not obj.unused_data)
    return b
def unpack(blob):return json.loads(inflate(vault.transform(blob,False)))
def get(c,k,default=None):
    r=c.execute('select v_body from cg_ext_roanuz66 where id=?',(k,)).fetchone()
    return unpack(r[0]) if r and r[0] else default
def put(c,k,v,end=0,n=0,at=None):
    check(len(enc(v))<=MAX)
    data=pack(v)
    check(len(data)<MAX)
    c.execute('insert or replace into cg_ext_roanuz66(id,v_body,v_at,v_end,v_count) values(?,?,?,?,?)',
              (k,data,time.time() if at is None else at,end,n))
    if k.startswith(_PROFILE86):add(c,'profiles86')
    # Wake the existing inference loop, never run a model on the collector thread.
    if k.startswith('infer:'):INFERENCE_DUE80.set()
    # One indexed stream generation for every viewer. Never scan the fixture archive on a heartbeat.
    if k.startswith(('fixture:', 'view:', 'before69:', 'context69:', 'facts69:', 'duel:')):
        put(c,'bump69',True)
_PROFILE86=('fixture:','card:','roster71:','generation83:','bio82:','scores84:','reference84:','tournament84:','appear84:')
def remove(c,k):
    deleted=c.execute('delete from cg_ext_roanuz66 where id=?',(k,)).rowcount
    if deleted and k.startswith(_PROFILE86):add(c,'profiles86')
def listing(c,prefix):
    for k,b,t,end,n in c.execute('select id,v_body,v_at,v_end,v_count from cg_ext_roanuz66 where id glob ? order by id',(prefix+'*',)):
        yield k,unpack(b),t,end,n
def add(c,k,n=1):
    c.execute("insert into cg_ext_roanuz66(id,v_at,v_count) values(?,?,?) on conflict(id) do update set v_count=v_count+excluded.v_count,v_at=excluded.v_at",('count:'+k,time.time(),n))
def endpoint(project,kind,args):
    p=key(project)
    if kind=='auth':return '/v5/core/'+p+'/auth/'
    base='/v5/cricket/'+p+'/'
    a=list(map(key,args))
    if kind in ('subscribe','unsubscribe'):
        check(len(a)==1)
        return base+'match/'+a[0]+'/'+kind+'/'
    if kind=='featured':return base+'featured-matches-2/'
    if kind in ('fixtures','history'):
        if not a:return base+'fixtures/'
        check(re.fullmatch(r'\d{4}-\d\d',a[0]))
        return base+('fixtures/date/'+a[0]+'/' if len(a)==1 else 'fixtures/mg/MG101/date/'+a[0]+'/page/'+a[1]+'/')
    if kind in ('tournament details','tournament totals'):
        check(len(a)==1)
        return base+'tournament/'+a[0]+'/'+('stats/' if kind=='tournament totals' else '')
    if kind=='team roster':
        check(len(a)==2)
        return base+'tournament/'+a[0]+'/team/'+a[1]+'/'
    if kind=='player stats':
        check(len(a)==2)
        return base+'tournament/'+a[0]+'/player/'+a[1]+'/stats/'
    if kind=='rankings':
        check(len(a)==3 and a[0] in ('t20','oneday','test') and a[1] in ('male','female') and a[2] in ('batsman','bowler','all_rounder'))
        return base+'rankings/player-rankings/c__board__icc__c2ab7ee61/'+'/'.join(a)+'/'
    if kind=='winning' and len(a)==1:return base+'match/'+a[0]+'/winning-probability/'
    check(kind in ('match','balls','commentary') and a)
    return base+'match/'+a[0]+'/'+('' if kind=='match' else ('ball-by-ball/' if kind=='balls' else 'commentary/')+('/'.join(a[1:])+'/' if len(a)>1 else ''))
def http(host,route,body=None,headers=None,timeout=10):
    # No redirects or proxy forwarding. Never place the API key or token in a query.
    check(host in (BASE,'socket.sports.roanuz.com'))
    conn=transport.HTTPSConnection(host,timeout=timeout,context=ssl.create_default_context())
    try:
        conn.request('GET' if body is None else 'POST',route,body,headers or {})
        resp=conn.getresponse()
        h={k.lower():v for k,v in resp.getheaders()}
        raw=resp.read(MAX+1)
        check(len(raw)<=MAX)
        b=inflate(raw,31) if raw.startswith(b'\x1f\x8b') else raw
        return resp.status,h,b,len(raw)
    finally:conn.close()
def retry(v,t):
    try:return t+max(1,int(v))
    except (ValueError,TypeError):
        try:return max(t+1,email.utils.parsedate_to_datetime(v).timestamp())
        except Exception:return t+60
def stamp(s):
    if not s:return 0
    parsed=dt.date.fromisoformat(s)
    return dt.datetime.combine(parsed,dt.time(),dt.timezone.utc).timestamp()
def scope(c):return get(c,'scope',{})
def allowed(s,t):
    return bool(s and not s.get('paused') and not s.get('blocked') and (not s.get('end') or s['end']>t))
def legacy_auto():
    if not (core.DATA/'server35.flag').exists():return True
    try:
        with contextlib.closing(nowdb()) as c:
            s=scope(c)
            return not s or not (s.get('included') and s.get('project')) or get(c,'legacy72') is True
    except sqlite3.Error:return True
def remaining(s,state,t):
    left=state.get('left')
    if state.get('reset') and state['reset']<=t:left=None
    return left
WINDOW68=72*3600
def active_term(s,t):
    # Token expiry controls reauthentication, never the lifetime of a subscription.
    return bool(s.get('included') and (s['end']>t or (not s['end'] and s.get('rolling68'))))
def bound(s,t):
    if s.get('rolling68'):
        # A separately recorded retention end can outlast collection but never the agreed rolling window.
        return min(t+WINDOW68,s.get('keep') or s.get('end') or float('inf'))
    return min(t+172800,s.get('keep') or s.get('end') or t+300)
def retention(s,t):
    return bound(s,t) if s.get('rolling68') else s.get('keep',0)

def assign(c,q,host,now,*,rolling=False):
    old=scope(c)
    check(set(q)=={'op','action','provider','current','confirm','project','secret','settings'} and q['confirm'] is True)
    check(isinstance(q['project'],str) and isinstance(q['secret'],str))
    project=key(q['project'].strip() or old.get('project'))
    api=q['secret'].strip() or old.get('api')
    check(type(api)is str and re.fullmatch(r'[\x21-\x7e]{8,512}',api),'Check both Roanuz keys.')
    check(project==old.get('project') or q['secret'].strip(),'Enter both keys for a new project.')
    x=q['settings']
    check(isinstance(x,dict) and set(x)==set(FLAGS)|{'end','keep','since','allowance','reset'})
    check(all(type(x[k]) is bool for k in FLAGS))
    pin=digest([project,api])
    same=old.get('project')==project
    end=epoch(x['end']) if x['end'] else old.get('end',0) if same else 0
    keep=epoch(x['keep']) if x['keep'] else 0
    since=stamp(x['since'])
    reset=epoch(x['reset']) if x['reset'] else 0
    check(not since or since<=now,'History must begin in the past.')
    check(not x['forecast'] or x['display'],'Public estimates require score display rights.')
    current=end>now or (rolling and not end)
    check(not x['display'] or (host and current),'A current agreement and active host are required.')
    check(not x['training'] or x['transfer'],'Laptop training needs transfer permission.')
    check(not x['transfer'] or current and (keep>=end or rolling and not keep),'Enter the authorized collection end and retention end.')
    check(not x['commentary'] or x['transfer'],'Commentary requires authorized storage.')
    check(not since or x['transfer'],'History needs laptop archive permission.')
    check(not x['included'] or current,'Set the actual trial end for automatic retrieval.')
    left=x['allowance']
    check(left is None or type(left)is int and left>=0)
    check(not reset or reset>now,'Use a future quota reset time.')
    # A new key is a new auth binding. Re-saving the same scope never creates new allowance.
    if old and not same:
        check(not c.execute("select 1 from cg_ext_roanuz66 where id glob 'batch:*' limit 1").fetchone(),'Pending encrypted batches must first be acknowledged.')
        c.execute("delete from cg_ext_roanuz66 where id not glob 'count:*' and id not glob 'audit:*'")
    if old.get('pin')!=pin:remove(c,'token')
    if x['push'] and not old.get('push'):remove(c,'cap:push')
    s=dict(studyStart=old.get('studyStart',now) if same else now,project=project,api=api,host=host,pin=pin,namespace=digest(project)[:18],
           end=end,keep=keep,since=since,paused=False,blocked='',saved=now,**{k:x[k] for k in FLAGS})
    if rolling:s['rolling68']=True
    state=get(c,'account',{})
    if reset and left is None:raise ValueError('Provide the remaining balance for this quota window.')
    if left is not None:state.update(left=left,reset=reset,origin='Owner reading')
    put(c,'account',state)
    put(c,'scope',s)
    if old.get('pin')!=pin or (x.get('rankings') and not old.get('rankings')):
        c.execute("delete from cg_ext_roanuz66 where id glob 'rankOff79:*' or id glob 'rankFail79:*' or id glob 'rankMiss73:*'")
    if old.get('pin')!=pin:
        c.execute("delete from cg_ext_roanuz66 where id glob 'cap:*' or id glob 'etag:*' or id glob 'task:*'")
        remove(c,'matchCheck73');remove(c,'matchScan73')
    put(c,'health',dict(state='Connecting',reason='Checking access'))
    for name in ('fixtures','featured'):enqueue(c,name,[],now,1,True)
    if since:enqueue(c,'history',[day(now)[:7]],now,6)
    if x['included']:enqueue(c,'fixtures',[day(now)[:7],'1'],now+4,3)
    return s
def enqueue(c,k,args,at,priority=3,force=False):
    code='task:'+digest([k,args])
    job=get(c,code)
    if job and not force and job['due']<=at:return
    put(c,code,dict(k=k,args=args,tries=(job or {}).get('tries',0),due=at),at,priority)
def state(c,**kv):put(c,'health',dict(get(c,'health',{}),**kv))
def historical73(c,mid,t):
    if get(c,'past72:'+mid):return True
    v=get(c,'summary:'+mid,{})
    return v.get('status')=='Completed' and v['start']<t-86400

def match_hold73(c):
    if get(c,'cap:match')!='Denied':return ''
    last=get(c,'matchCheck73',{})
    return 'Match detail on hold · '+last.get('result','old HTTP 403 · waiting for an eligible fixture')

def status(c):
    try:s=scope(c)
    except sqlite3.OperationalError:return {'state':'Waiting for signed migration'}
    if not s:return dict(state='Waiting for credentials',mode='Waiting for match',cap=None)
    now=time.time()
    h=get(c,'health',{});account=get(c,'account',{})
    h.update(matchCheck73=get(c,'matchCheck73',{}),historyHeld73=bool(get(c,'cap:history')=='Denied' or get(c,'cap:archiveMatch73')=='Denied'))
    reason=match_hold73(c)
    if reason and allowed(s,now) and active_term(s,now):
        h.update(state='Needs attention',reason=reason)
    if not s['included']:h.update(reason='Save & Connect to start the included feed.')
    if s['end'] and now>=s['end']:h.update(state='Needs attention',reason='Collection term ended')
    if s['paused']:h.update(state='Paused')
    if s['blocked']:h.update(state='Needs attention',reason=s['blocked'])
    live=c.execute("select 1 from cg_ext_roanuz66 where id glob 'live:*' and v_end>? limit 1",(now,)).fetchone()
    if not live:h['mode']='Waiting for match'
    elif h.get('webhookAt',0)>now-90:h['mode']='Webhook'
    elif h.get('mode')!='Socket' or now-h.get('pushAt',0)>90:h['mode']='REST fallback'
    counts={k[6:]:n for k,n in c.execute("select id,v_count from cg_ext_roanuz66 where id glob 'count:*'")}
    caps={k[4:]:obj for k,obj,*_ in listing(c,'cap:')}
    import rz_push72
    h.update(webhook=bool(s.get('pin') and get(c,'webhookBinding72')==s['pin']),
             pendingHooks75=sum(1 for _,v,_,end,_ in listing(c,'websub:') if end>now and v.get('pin')==s.get('pin')
                                and v.get('pending75') and not v.get('stop') and v.get('until',0)>now),
             activeHooks74=sum(1 for _,v,_,end,_ in listing(c,'websub:') if end>now and v.get('pin')==s.get('pin')
                               and v.get('ok') and not v.get('stop') and v.get('until',0)>now),
             endpoint72='https://'+s['host']+rz_push72.PATH if s.get('host') else '',
             hookQueue=c.execute("select count(*) from cg_ext_roanuz66 where id glob 'webjob:*'").fetchone()[0],
             retentionHours=WINDOW68//3600 if s.get('rolling68') else None,
             historyPaused82=bool(get(c,'pauseArchive82')),historyTasks82=c.execute("select count(*) from cg_ext_roanuz66 where id glob 'task:*' and v_count>=5").fetchone()[0],
             legacyAuto=get(c,'legacy72',False),saved=True,cap=None,scope={k:s[k] for k in (*FLAGS,'end','since','keep')},account=account,
             tokenEnd=get(c,'token',{}).get('expires'),metrics=counts,
             capabilities={k:caps.get(k,'Unverified') for k in CAPS},sync=get(c,'receipt',{}),
             pending=c.execute("select count(*) from cg_ext_roanuz66 where id glob 'batch:*'").fetchone()[0],
             queue=c.execute("select count(*) from cg_ext_roanuz66 where id glob 'task:*'").fetchone()[0],
             storage=dict(path=str(core.DATA/'crease.db'),used=c.execute('pragma page_count').fetchone()[0]*c.execute('pragma page_size').fetchone()[0],free=shutil.disk_usage(core.DATA).free if core.DATA.is_dir() else None))
    return h
def connect67(c,q,host,now):
    # The owner enters dates only for the complete included-use agreement.
    # No grant is inferred from successful authentication or a populated fixture feed.
    check(set(q)=={'op','action','provider','current','confirm','project','secret','until','retain','confirmedUses'})
    old=scope(c)
    check(all(type(q[k]) is str for k in ('project','secret','until','retain')))
    check(type(q['confirmedUses'])is bool and q['confirmedUses']==bool(q['until']))
    same=old and (not q['project'].strip() or q['project'].strip()==old['project'])
    check(not old or same,'Use the existing project for this connection.')
    if q['confirmedUses']:
        end=epoch(q['until']);keep=epoch(q['retain']) if q['retain'] else end
        check(end>now and keep>=end,'Check the trial end and permitted retention dates.')
        # A rolling 24-month starting point is a request cursor, not proof of historical depth.
        point=dt.date.fromisoformat(day(now))
        try:since=point.replace(year=point.year-2)
        except ValueError:since=point.replace(year=point.year-2,day=28)
        settings=dict(end=end,keep=keep,since=since.isoformat(),**dict.fromkeys(FLAGS,True))
    elif same:
        check(not q['retain'])
        settings=dict(end=old['end'],keep=old['keep'],since=day(old['since']) if old.get('since') else '',
                      **{k:old[k] for k in FLAGS})
        if settings['display']:check(old['host']==host)
    else:
        check(not q['retain'])
        settings=dict(end='',keep='',since='',**dict.fromkeys(FLAGS,False))
    settings.update(allowance=None,reset='')
    data={k:q[k] for k in ('op','provider','project','secret','confirm','current')}
    s=assign(c,dict(data,action='save',settings=settings),host,now)
    cached=get(c,'probe:'+s['pin'])
    if not s['included'] and cached:
        state(c,state='Connection checked',reason='Save & Connect to start the included feed.',
              lastSuccess=cached.get('at') if isinstance(cached,dict) else None)
    if q['confirmedUses']:
        put(c,'terms67',dict(at=now,agreement='included-v67',end=s['end'],keep=s['keep'],namespace=s['namespace']))
        for k in CAPS:
            if get(c,'cap:'+k)=='Denied':remove(c,'cap:'+k)
    return s
def connect68(c,q,host,now):
    check(set(q)=={'op','action','provider','current','confirm','project','secret'} and q['confirm'] is True)
    check(type(q['project']) is str and type(q['secret']) is str)
    old=scope(c)
    check(not old or not q['project'].strip() or q['project'].strip()==old['project'],
          'Use the existing project for this connection.')
    check(not old.get('end') or old['end']>now,'Saved provider access expired. Check the project with Roanuz.')
    check(not old.get('keep') or old['keep']>now,'Saved data access expired. Check the project with Roanuz.')
    # The ordinary owner confirmation covers the listed uses. Never infer them from a token.
    d=dt.date.fromisoformat(day(now))
    try:first=d.replace(year=d.year-2)
    except ValueError:first=d.replace(year=d.year-2,day=28)
    since=max(stamp(first.isoformat()),old.get('since') or 0)
    opts=dict.fromkeys(FLAGS,True)
    opts.update(display=bool(host),forecast=bool(host),end=old.get('end',0),keep=old.get('keep',0),
                since=day(since),allowance=None,reset='')
    s=assign(c,dict(q,action='save',settings=opts),host,now,rolling=True)
    put(c,'terms67',dict(at=now,agreement='included-rolling68',namespace=s['namespace'],
                         end=s['end'],keep=s['keep'],window=WINDOW68))
    if old.get('blocked') and old['pin']==s['pin']:
        put(c,'scope',dict(s,blocked=old['blocked']))
    return scope(c)
def owner(c,q):
    import activation,accounts40 as acct,hosting44
    if q.get('action')=='status':
        activation.check(set(q)=={'op','action','provider'})
        return status(c)
    activation.check(q.get('confirm') is True and q.get('action') in ('save','connect67','connect68','pause','resume','hookOn','hookOff','legacyOn','legacyOff','historyStop82','historyResume82'))
    acct.reauth(c,q.get('current'))
    with LOCK,c:
        init(c)
        if q['action'] in ('save','connect67','connect68'):
            p=hosting44.read()['policy']
            save={'connect67':connect67,'connect68':connect68,'save':assign}[q['action']]
            save(c,q,p.get('primary') if p.get('online') else None,time.time())
        else:
            activation.check(set(q)=={'action','op','current','confirm','provider'})
            s=scope(c);check(s)
            if q['action'] in ('hookOn','hookOff'):
                if q['action']=='hookOn':
                    check(s.get('push') and s.get('host') and active_term(s,time.time()) and allowed(s,time.time()))
                    put(c,'webhookBinding72',s['pin'])
                    remove(c,'cap:subscribe');remove(c,'subScan72');remove(c,'seed72')
                    for name,v,_,end,_ in list(listing(c,'websub:')):
                        if v.get('pin')==s['pin'] and v.get('deadline',0)>time.time() and get(c,'summary:'+v['mid'],{}).get('status')!='Completed':
                            remove(c,'task:'+digest(['unsubscribe',[v['mid']]]))
                            if not v.get('ok') and not v.get('pending75'):
                                v.pop('rejected76',None)
                                put(c,name,dict(v,retry=0,stop=False,until=0),end)
                else:
                    remove(c,'webhookBinding72')
                    # Disabling ingestion must not keep receiving previously subscribed matches.
                    for _,v,*_ in listing(c,'websub:'):
                        if (v.get('ok') or v.get('pending75')) and v.get('pin')==s['pin']:enqueue(c,'unsubscribe',[v['mid']],time.time(),0)
            elif q['action'] in ('historyStop82','historyResume82'):
                put(c,'pauseArchive82',q['action']=='historyStop82')
            elif q['action'] in ('legacyOn','legacyOff'):put(c,'legacy72',q['action']=='legacyOn')
            else:put(c,'scope',dict(s,paused=q['action']=='pause'))
        result=status(c)
    WAKE.set()
    return result

class Hold(Exception):pass

class PlayerPayload(ValueError):
    """Only fixed categories may cross the private diagnostic channel."""
    def __init__(self,reason):
        self.reason=reason
        super().__init__(reason)

def player_data(data):
    if type(data) is not dict:raise PlayerPayload('Unexpected envelope')
    if (data.get('error') or data.get('errors') or data.get('good',True) is not True
        or data.get('success',True) is False):
        raise PlayerPayload('Provider error envelope')
    body=data.get('data')
    if body is None:raise PlayerPayload('Empty player data')
    if not isinstance(body,dict):raise PlayerPayload('Unexpected data type')
    if body.get('error') or body.get('errors') or body.get('success') is False or body.get('good') is False:
        raise PlayerPayload('Player error envelope')
    return body

def request(c,s,k,args,token=None,headers=None):
    t=time.time();account=get(c,'account',{})
    current=scope(c)
    if current!=s or not allowed(s,t):raise Hold('Connection inactive')
    if (core.DATA/'server35.flag').exists():
        import live_costs,channels44,worker
        cost=live_costs.budget(c,core.DATA,t)
        if worker.offline() or cost['paused'] or cost['level'] in ('Stop','Review') or channels44.settings().get('pauseCalls'):
            raise Hold('Owner or spending hold')
    if not active_term(s,t) and k not in ('auth','fixtures'):raise Hold('Save & Connect to start the included feed.')
    if account.get('retry',0)>t:raise Hold('Provider backoff')
    left=remaining(s,account,t)
    if left==0:raise Hold('Included allowance exhausted')
    if account.get('reset',0) and account['reset']<=t:
        account.update(left=None,reset=0)
    if left is not None:account['left']=left-1
    route=endpoint(s['project'],k,args)
    head={'Accept':'application/json','Accept-Encoding':'gzip'}
    post=enc({'api_key':s['api']}) if k=='auth' else None
    if k!='auth':head['rs-token']=token
    if k in ('subscribe','unsubscribe'):post=enc(dict(method='web_hook'))
    if post:head['Content-Type']='application/json'
    if headers:head.update(headers)
    with c:
        add(c,'requests');add(c,'purpose.'+k);put(c,'account',account)
        cat='discovery' if k in ('fixtures','featured') else 'reference'
        if k=='history':cat='history'
        if k in ('match','balls','commentary','winning','subscribe','unsubscribe'):
            cat='history' if historical73(c,args[0],t) else 'live'
        add(c,'traffic.'+cat)
        add(c,'traffic.'+day(t)[:7]+'.'+cat)
    try:
        code,h,b,size=http(BASE,route,post,head)
    except Exception:
        with c:add(c,'failures')
        raise
    now=time.time()
    if scope(c)!=s or not allowed(s,now):raise Hold('Settings changed')
    with c:
        add(c,'bytes',size);add(c,'http.'+str(code))
        account.update(lastHTTP=code,at=now)
        for suffix,name in [('remaining','left'),('limit','limit'),('reset','reset')]:
            raw=h.get('x-ratelimit-'+suffix,h.get('x-rate-limit-'+suffix,''))
            if re.fullmatch(r'[0-9]{1,14}',raw):
                val=int(raw)
                if name=='reset' and (val<now or account.get('origin')=='Owner reading'):continue
                if name=='left':
                    account['headerLeft']=val
                    if left is not None:val=min(val,left-1)
                account[name]=val
        if code==429 or 'retry-after' in h:account['retry']=retry(h.get('retry-after'),now)
        put(c,'account',account)
        if code in (403,404) and k!='auth':
            lane='archiveMatch73' if k=='match' and cat=='history' else k
            if code==403 or get(c,'cap:'+lane)!='Denied':
                put(c,'cap:'+lane,'Denied' if code==403 else 'Unavailable for requested resource')
            if k=='match' and code==403:
                # Never persist error bodies, project IDs, provider URLs or tokens.
                reason='HTTP 403'
                if re.search(rb'(?<![A-Za-z0-9])A-403-0(?![A-Za-z0-9])',b[:8192]):reason+=' · A-403-0'
                put(c,'archiveCheck73' if cat=='history' else 'matchCheck73',
                    dict(at=now,result=reason+' · check plan or allowance'))
            if code==404 and k=='rankings':
                import evidence79
                until=min(bound(s,now),now+86400)
                # A categorical 404 for an exact route belongs to this connection.
                # No archive body or private API value is saved. A new project clears these markers.
                if evidence79.rank_error(b) in ('permission','parameters','table absent'):
                    put(c,'rankOff79:'+digest(args),True)
                put(c,'rankMiss73:'+digest(args),until,until)
                put(c,'rankFail79:'+digest(args),dict(scope=list(args),why=evidence79.rank_error(b),at=now),until)
                # A missing table does not invalidate other formats or disciplines.
                if any(e>now for _,_,_,e,_ in listing(c,'rank:')):put(c,'cap:rankings','Partial coverage')
    if code==304:
        if k=='player stats' and not (headers or {}).get('If-None-Match'):
            raise PlayerPayload('No unconditioned body')
        return None,h
    if code==400 and k in ('subscribe','unsubscribe'):
        # Never retain/relay provider bodies, project identifiers or credentials.
        text=b[:16384].decode('utf8','ignore').lower()
        bucket=next((label for word,label in (
            ('already subscribed','already subscribed'),('not configured','endpoint not configured'),
            ('invalid match','invalid match'),('not supported','unsupported'),
            ('not allowed','not allowed'),('not enabled','not enabled'),('expired','expired'))
            if word in text),'request rejected')
        raise Hold('HTTP 400 / '+bucket)
    if code==202 and k in ('subscribe','unsubscribe'):
        # An asynchronous acknowledgement is not an active delivery. Do not
        # retain provider bodies or treat a denied/mismatched response as queued.
        raw=b.strip()
        message=json.loads(raw) if raw.startswith((b'{',b'[')) else {}
        check(type(message)is dict)
        for row in (message,message.get('data')):
            check(row is not False)
            if not isinstance(row,dict):continue
            check(not row.get('error') and not row.get('errors') and row.get('good',True) is not False
                  and row.get('success',True) is not False and row.get('status') is not False
                  and str(row.get('status','')).lower() not in ('error','failed','denied','rejected'))
            check(row.get('match_key',args[0])==args[0] and row.get('matchkey',args[0])==args[0])
        return dict(queued75=True),h
    if code!=200 and not (k in ('subscribe','unsubscribe') and code==201):raise Hold('HTTP '+str(code))
    try:data=json.loads(b)
    except (ValueError,RecursionError):
        if k=='player stats':raise PlayerPayload('Invalid player JSON') from None
        raise
    if k=='player stats':player_data(data)
    check(type(data)is dict and (isinstance(data.get('data'),dict) or (k in ('subscribe','unsubscribe') and data.get('data') is True)) and not data.get('error') and data.get('good',True) is True)
    return data,h

def auth(c,s):
    with LOCK:
        a=get(c,'token',{})
        if a.get('pin')==s['pin'] and a.get('expires',0)>time.time()+30:return a['token']
        try:
            d=request(c,s,'auth',[])[0]['data']
            exp=epoch(d['expires'])
            check(type(d['token']) is str and re.fullmatch(r'[\x21-\x7e]{4,8192}',d['token']) and exp>time.time()+30)
        except Hold as e:
            if str(e) in ('HTTP 401','HTTP 403','HTTP 400'):
                with c:put(c,'scope',dict(s,blocked='Authentication refused. Check project and key.'))
            raise
        with c:put(c,'token',dict(token=d['token'],expires=exp,pin=s['pin']))
        return d['token']

def fetch(c,s,k,args,tag):
    headers={}
    if tag and re.fullmatch(r'[\x20-\x7e]{1,250}',tag):headers['If-None-Match']=tag
    for attempt in range(2):
        token=auth(c,s)
        try:return request(c,s,k,args,token,headers)
        except Hold as e:
            if str(e)!='HTTP 401':raise
            with c:
                if get(c,'token',{}).get('token')==token:remove(c,'token')
                if attempt:put(c,'scope',dict(s,blocked='Access token rejected after refresh. Check account.'))
                else:add(c,'retries')
            if attempt:raise
