"""Private request log and consent-based aggregate measurements. Never collect URLs, parameters or tokens."""
import ipaddress,datetime as dt,json,sqlite3,time,math,hashlib,threading,secrets,re,stat
from contextlib import closing,contextmanager
from urllib.parse import urlsplit
import core
LOCK=threading.Lock()
READY=set()
TRIM={};FAILED=0
FEED38=dict(ok=0,last=None)
VIEWS=('Home','Live','Upcoming','Results','Premium','My Account','Sign in','Sign up','Match','Competition','Privacy')
ROUTES=('/','/api','/api/beta','/api/matches','/api/owner-password','/api/activation','/api/desk','/api/payments/notify','/api/visit','/health','/sitemap.xml','/robots.txt','/privacy')
def check(q):
    if not q:raise ValueError('Invalid request')
def init(c):
    c.execute('create table if not exists portal40(k text primary key,body text)')
    c.execute('create table if not exists blocks40(ip text primary key,until real,at real)')
    c.execute('create table if not exists edits40(at real,reason text)')
def edit(c,reason):
    c.execute("insert into edits40 values(?,?)",(time.time(),reason))
def get(c,k,default=None):
    x=c.execute("select body from portal40 where k=?",(k,)).fetchone()
    return json.loads(x[0]) if x else default
def save(c,k,body):
    c.execute('insert or replace into portal40 values(?,?)',(k,json.dumps(body,allow_nan=False)))
    edit(c,'Changed '+k)
def connect():
    path=core.DATA/'audience40.db'
    try:meta=path.lstat()
    except FileNotFoundError:meta=None
    if meta:check(stat.S_ISREG(meta.st_mode) and not getattr(meta,'st_file_attributes',0)&0x400 and meta.st_nlink==1)
    c=sqlite3.connect(path,timeout=2)
    c.row_factory=sqlite3.Row
    c.execute('pragma trusted_schema=off')
    with LOCK:
        if str(path)not in READY or not meta or not meta.st_size:
            c.executescript("""
            create table if not exists requests(at real,ip text,route text,status integer,account integer,browser text,os text,device text,bot integer);
            create index if not exists reqtime on requests(at);
            create table if not exists views(at real,visitor text,page text,source text,browser text,os text,device text);
            create index if not exists page_time on views(at);
            create index if not exists recent on views(visitor,page,at);
            """)
            READY.add(str(path))
    return c
def client(ua):
    ua=ua[:512].lower()
    def first(options):
        return next((v for k,v in options if k in ua),'Other')
    browser=first([('edg/','Edge'),('firefox/','Firefox'),('fxios','Firefox'),('opr/','Opera'),('chrome/','Chrome'),('crios','Chrome'),('safari/','Safari')])
    os=first([('android','Android'),('iphone','iOS'),('ipad','iPadOS'),('windows','Windows'),('mac os','macOS'),('linux','Linux')])
    device='Tablet'if 'ipad'in ua or 'tablet'in ua or ('android'in ua and 'mobile'not in ua)else 'Mobile' if 'mobile'in ua or 'iphone'in ua else 'Desktop'
    return dict(browser=browser,os=os,device=device)
def audience(env,external):
    # Caller has authenticated the loopback Caddy gateway BEFORE using the replaced header.
    addr=env.get('HTTP_X_CREASE_PEER') if external else env.get('REMOTE_ADDR','127.0.0.1')
    ip=ipaddress.ip_address(addr)
    if getattr(ip,'ipv4_mapped',None):ip=ip.ipv4_mapped
    check('%'not in str(ip))
    env['crease.ip']=str(ip)
    env['crease.client']=client(env.get('HTTP_USER_AGENT',''))
    if not external:return True
    import guest44
    with guest44._reader() as c:
        item=c.execute('select until from blocks40 where ip=?',(str(ip),)).fetchone()
        return not item or (item[0]is not None and item[0]<=time.time())
def mask(ip):
    a=ipaddress.ip_address(ip)
    return str(ipaddress.ip_network((a,24 if a.version==4 else 48),strict=False))
def expiry(c):
    return get(c,'retention',14)
def purge(d,now,days):
    d.execute('delete from requests where at<?',(now-days*86400,))
    d.execute('delete from views where at<?',(now-days*86400,))
# Group overlapping Waitress log writes. Every caller waits for the durable
# commit, including the leader. No background threads, no cross-profile rows.
_writes=threading.Lock()
_batches={}
_commit=threading.Lock()

@contextmanager
def request_journal():
    """Keep the isolated traffic log open while serving. No sessions or model data here."""
    # A new last SQLite connection per batch used to force a synchronous
    # journal teardown. Hold an idle connection, never a read transaction.
    # If another process holds the old journal, retain the existing mode.
    handle=None
    try:
        handle=connect()
        handle.execute('pragma journal_mode=wal').fetchone()
    except (sqlite3.Error,OSError,ValueError):
        if handle is not None:handle.close()
        handle=None
    try:
        yield
    finally:
        if handle is not None:handle.close()

def _store_hits(path,items):
    if path!=core.DATA:raise ValueError('Profile changed')
    now=time.time()
    with closing(connect()) as db,db:
        db.execute('pragma synchronous=FULL')
        if TRIM.get(str(path),0)<now-1800:
            with core.db() as c:days=expiry(c)
            purge(db,now,days)
            TRIM[str(path)]=now
        db.executemany('insert into requests values(?,?,?,?,?,?,?,?,?)',items)

def _write_hit(row):
    path=core.DATA
    if not threading.current_thread().name.startswith('waitress'):
        return _store_hits(path,[row])
    with _writes:
        batch=_batches.get(path)
        lead=batch is None
        if lead:
            batch=dict(rows=[],done=threading.Event(),ok=False)
            _batches[path]=batch
        batch['rows'].append(row)
    if lead:
        try:
            # At most the running worker pool can join this bounded batch.
            # While SQLite is committing, arriving requests join the next
            # batch. No timer on the uncontended hot path, no lost audit rows.
            with _commit:
                with _writes:_batches.pop(path,None)
                _store_hits(path,batch['rows'])
                batch['ok']=True
        finally:
            with _writes:
                if _batches.get(path) is batch:_batches.pop(path)
            batch['done'].set()
    else:
        if not batch['done'].wait(6) or not batch['ok']:raise OSError('Request log unavailable')

def record(env,status):
    global FAILED
    path=env['PATH_INFO']
    if (status==200 and path.startswith('/guest/feed') and env.get('crease.plan')=='viewer'
        and env.get('REQUEST_METHOD')=='GET'):
        # Anonymous background refreshes aren't page visits. Avoid one disk write and IP row per poll.
        with LOCK:
            FEED38['ok']+=1
            FEED38['last']=time.time()
        return
    if 'crease.ip'not in env or path in ('/health','/api/visit')or (path.endswith(('.js','.css','.jpg','.ttf','.ico')) and status<400):return
    if path not in ROUTES:path='/admin'if path.startswith('/admin')else '/match'if path.startswith('/match/')else '/competition'if path.startswith('/competition/')else 'Other'
    now=time.time()
    try:
        d=env['crease.client']
        bot=bool(re.search(r'bot|crawler|spider|headless|python-|curl/',env.get('HTTP_USER_AGENT','')[:512],re.I))
        _write_hit((now,env['crease.ip'],path,status,env.get('crease.account'),d['browser'],d['os'],d['device'],int(bot)))
    except Exception:FAILED+=1
def convert(env,secure):
    global FAILED
    name='__Host-cg_visit' if secure else 'cg_visit'
    cookie=env.get('HTTP_COOKIE','')[:4096]
    found=re.search(r'(?:^|;\s*)'+re.escape(name)+r'=([a-f0-9]{32})(?=;|$)',cookie)
    if not found or env.get('HTTP_SEC_GPC')=='1' or env.get('HTTP_DNT')=='1':return
    try:
        with closing(connect())as d,d:
            d.execute('insert into views select ?,visitor,?,source,browser,os,device from views where visitor=? order by at desc limit 1',
              (time.time(),'Registered',hashlib.sha256(found[1].encode()).hexdigest()))
    except Exception:FAILED+=1
def visit(q,env,cookies,secure):
    check(type(q)==dict and set(q)<={'page','consent','source'} and q['page']in VIEWS and type(q['consent'])is bool)
    check(q.get('source','Direct')in ('Direct','Internal','Referral','Search'))
    name='__Host-cg_visit' if secure else 'cg_visit'
    cookie=env.get('HTTP_COOKIE','')[:4096]
    found=re.search(r'(?:^|;\s*)'+re.escape(name)+r'=([a-f0-9]{32})(?=;|$)',cookie)
    ok=q['consent']and env.get('HTTP_SEC_GPC')!='1' and env.get('HTTP_DNT')!='1'
    code=found[1] if found else secrets.token_hex(16)
    visitor=hashlib.sha256(code.encode()).hexdigest()
    if not ok or not found:
        cookies.append(('Set-Cookie',name+'='+(code if ok else '')+'; Path=/; SameSite=Strict; HttpOnly; Max-Age='+('2592000'if ok else '0')+('; Secure'if secure else '')))
    with closing(connect())as d,d:
        if not ok:
            if found:d.execute('delete from views where visitor=?',(visitor,))
            return dict(accepted=False)
        client=env['crease.client'];now=time.time()
        if d.execute('select 1 from views where visitor=? and page=? and at>?',(visitor,q['page'],now-10)).fetchone():return dict(accepted=True)
        # Only a coarse category (never full hostname, path or query) survives.
        source=q.get('source','Direct')
        if env.get('HTTP_REFERER'):
            try:
                ref=urlsplit(env['HTTP_REFERER'][:1024]).hostname or ''
                if ref==env.get('HTTP_HOST','').split(':')[0]:source='Internal'
                elif re.search(r'(^|\.)(google|bing|duckduckgo)\.',ref):source='Search'
                elif ref:source='Referral'
            except ValueError:pass
        d.execute('insert into views values(?,?,?,?,?,?,?)',(now,visitor,q['page'],source,client['browser'],client['os'],client['device']))
    return dict(accepted=True)
def change(c,q):
    op=q['op'];now=time.time()
    check(q.get('confirm')is True)
    if op=='retention':
        days=q['days'];check(type(days)is int and 1<=days<=90)
        save(c,'retention',days)
        with closing(connect())as d,d:purge(d,now,days)
        return
    ip=ipaddress.ip_address(q['ip']);check(str(ip)==q['ip'] and not ip.is_loopback and not ip.is_unspecified and not ip.is_multicast and '%'not in str(ip))
    if op=='block':
        hours=q['hours'];check(type(hours)is int and 0<=hours<=8760)
        c.execute('insert or replace into blocks40 values(?,?,?)',(str(ip),now+hours*3600 if hours else None,now))
    else:
        check(op=='unblock')
        c.execute('delete from blocks40 where ip=?',(str(ip),))
    edit(c,op+' network '+mask(str(ip)))
def report(c,full=False):
    now=time.time();limit=expiry(c)
    def ip(x):return x if full else mask(x)
    with closing(connect())as d,d:
        purge(d,now,limit)
        views=[list(d.execute("select count(*),count(distinct visitor) from views where at>=? and page!='Registered'",(now-days*86400,)).fetchone())for days in (1,7,30,limit)]
        converted=d.execute("select count(distinct visitor) from views where page='Registered'").fetchone()[0]
        online=d.execute('select count(distinct visitor) from views where at>?',(now-300,)).fetchone()[0]
        groups={k:list(map(list,d.execute('select '+k+',count(*) n from views where page<>"Registered" group by 1 order by n desc limit 15')))for k in ('browser','device','os','source','page')}
        logs=[dict(row,ip=ip(row['ip']))for row in d.execute('select * from requests order by rowid desc limit 60')]
        bots,issues=d.execute('select coalesce(sum(bot),0),coalesce(sum(status>=400),0) from requests').fetchone()
    blocked=[[ip(k),v]for k,v in c.execute('select ip,until from blocks40 where until is null or until>?',(now,))]
    n=c.execute("select count(*)from beta_accounts where joined>=?",(now-limit*86400,)).fetchone()[0]
    return dict(retention=limit,windows=views,online=online,groups=groups,logs=logs,bots=bots,issues=issues,blocked=blocked,full=full,
       converted=converted,failed=FAILED,registrations=n,audit=list(map(list,c.execute('select at,reason from edits40 order by rowid desc limit 20'))))
