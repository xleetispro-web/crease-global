"""Private owner second factor, persistent authentication brakes and local threat notices.
Windows recovery code issuance stays off HTTP. Pairing requires a private local session. No password, recovery
material, raw email, cookie, login body, or full client address is written to the audit feed.
"""
import base64,ctypes,getpass,hashlib,hmac,ipaddress,json,math,os,re,secrets,sqlite3,struct,sys,time
from contextlib import closing,contextmanager
import core,owner_password as password,vault

DB='shield41.db'
TTL=180
PERIOD=30
SCOPES=('owner','owner-reset','customer','customer-reset')
BAD='Check your sign-in details and second factor, or request a fresh code.'
class Denied(ValueError):
    def __init__(self,message=BAD,status='403 Forbidden',wait=None):
        self.status=status
        self.body={'error':message}
        if wait is not None:self.body['retry_after']=max(1,math.ceil(wait))
        super().__init__(message)
def check(test,why=BAD):
    if not test:raise Denied(why)
def peer(env):
    raw=env.get('crease.ip') or env.get('REMOTE_ADDR')
    check(type(raw)is str and '%'not in raw)
    try:p=ipaddress.ip_address(raw)
    except ValueError:raise Denied()from None
    return getattr(p,'ipv4_mapped',None)or p
def mask(p):
    return str(ipaddress.ip_network((p,24 if p.version==4 else 48),strict=False))
def encode(obj):
    return vault.transform(json.dumps(obj,separators=(',',':')).encode(),True)
def decode(blob):
    d=json.loads(vault.transform(blob,False))
    check(d['v']==1 and d['mode'] in ('windows','totp')and type(d['networks'])is list)
    check(d['mode']!='totp' or len(d['seed'])==40)
    return d
def save(c,d):
    # A backup or recovery copy must never restore a remembered browser.
    if c.execute('pragma database_list').fetchone()[2]!=str(path()):
        d=dict(d,local_password=False,idle_off=False)
        d.pop('browser',None)
    c.execute('update state set seal=? where id=1',(encode(d),))
def proof(d,scope,text):
    return hmac.new(bytes.fromhex(d['key']),(scope+'\0'+text).encode(),hashlib.sha256).hexdigest()
def path():
    password.regular(core.DATA,True)
    p=core.DATA/DB
    for suffix in ('','-journal','-wal','-shm'):
        item=p.with_name(p.name+suffix)
        if os.path.lexists(item):password.regular(item)
    return p
def retention():
    try:
        target=core.DATA/'crease.db'
        password.regular(target)
        with closing(sqlite3.connect(target.as_uri()+'?mode=ro',uri=True,timeout=.2))as main:
            main.execute('pragma trusted_schema=off')
            row=main.execute("select body from portal40 where k='retention'").fetchone()
            if row:return min(90,max(1,int(json.loads(row[0]))))
    except (OSError,sqlite3.Error,ValueError,TypeError):pass
    return 14
def install(c):
    for statement in (
        'create table if not exists state(id integer primary key,seal blob,trim real,days integer)',
        'create table if not exists windows(digest text primary key,created real) without rowid',
        """create table if not exists trials(id integer primary key autoincrement,service text,
           addr text,subject text,at real,finished real,success integer,network text)""",
        'create index if not exists trials_addr on trials(service,addr,at)',
        'create index if not exists trials_subject on trials(service,subject,at)',
        'create index if not exists trials_at on trials(at)',
        """create table if not exists notices(id integer primary key,at real,network text,
           service text,kind text,severity integer,seen integer default 0)""",
        'create index if not exists notices_at on notices(at)',
        'create index if not exists notices_seen on notices(severity,seen)',
    ):c.execute(statement)
    if not c.execute('select 1 from state where id=1').fetchone():
        d=dict(v=1,key=secrets.token_hex(32),mode='windows',last=-1,networks=[],recovery=[])
        c.execute('insert into state values(1,?,0,14)',(encode(d),))
@contextmanager
def store():
    with closing(sqlite3.connect(path(),timeout=8))as c,c:
        c.execute('pragma trusted_schema=off')
        c.execute('pragma secure_delete=on')
        c.execute('begin immediate')
        if not c.execute("select 1 from sqlite_master where type='table' and name='state'").fetchone():install(c)
        data,trim,days=c.execute('select seal,trim,days from state where id=1').fetchone()
        now=time.time()
        if trim<now-300:
            days=retention()
            c.execute('delete from trials where at<?',(now-3600,))
            c.execute('delete from windows where created<?',(now-TTL,))
            c.execute('delete from notices where at<?',(now-days*86400,))
            c.execute('update state set trim=?,days=? where id=1',(now,days))
        yield c,decode(data)
def note(c,network,service,kind,severity=0):
    now=time.time()
    if severity and c.execute('select 1 from notices where at>? and service=? and network=? and kind=? and seen=0 limit 1',
                             (now-60,service,network,kind)).fetchone():return
    c.execute('insert into notices(at,network,service,kind,severity)values(?,?,?,?,?)',
              (now,network,service,kind,severity))
def matches(d,p):
    items=d['networks']
    return not items or any(p in ipaddress.ip_network(x) for x in items)
def allowed(env):
    """Only after gateway validation. A broken protected profile always fails closed."""
    try:
        p=peer(env)
        if env.get('crease.external'):return False
        db=path()
        if not db.exists():return True
        with closing(sqlite3.connect(db.as_uri()+'?mode=ro',uri=True,timeout=1))as c:
            c.execute('pragma trusted_schema=off')
            d=decode(c.execute('select seal from state where id=1').fetchone()[0])
            ok=matches(d,p)
            if ok and d.get('browser') and p.is_loopback and env.get('REMOTE_ADDR')=='127.0.0.1':
                import browser48
                b=browser48.current(d)
                if b:env['crease.browser']=b['uid']
        if not ok:
            with store()as (c,_):note(c,mask(p),'owner','Outside trusted networks',1)
        return ok
    except Exception:return False

def delay(n,threshold):
    return 0 if n<threshold else min(300,2**min(n-threshold+1,9))
def begin(env,scope,subject=''):
    """Reserve an attempt atomically. Denied attempts never extend an active lockout."""
    check(scope in SCOPES)
    admin=scope.startswith('owner')
    p=peer(env)
    if admin:check(not env.get('crease.external'))
    if admin:subject='owner'
    else:
        check(isinstance(subject,(int,str)))
        subject=str(subject).strip().casefold()[:256]
    with store()as (c,d):
        if admin:check(matches(d,p))
        now=time.time();since=now-900
        addr=proof(d,'peer',str(p));account=proof(d,'identity',subject)
        # Explicit password-reset requests get a separate volume limit even when SMTP returns a neutral success.
        latest=c.execute('select max(finished) from trials where service=? and subject=? and success=1 and at>?',
                         (scope,account,since)).fetchone()[0] or since
        def stats(key,value,start,other):
            return c.execute('''select count(*),coalesce(sum(finished is null and at>?),0),
               coalesce(sum(success=0),0),count(distinct case when success=0 then '''+other+''' end),
               max(case when success=0 then finished end),min(at)
               from trials where service=? and '''+key+'=? and at>?',
               (now-60,scope,value,start)).fetchone()
        _,queued,errors,networks,last,_=stats('subject',account,latest,'addr')
        count,inflight,bad,targets,recent,first=stats('addr',addr,since,'subject')
        wait=max(0,(last or 0)+delay(errors,3)-now,(recent or 0)+delay(bad,6)-now)
        label='Progressive sign-in delay'
        if networks>=4 and last+180>now:
            label='Failed sign-ins across networks';wait=max(wait,last+180-now)
        if targets>=5 and recent+180>now:
            label='Multiple accounts attempted';wait=max(wait,recent+180-now)
        if queued>=3 or inflight>=8:
            label='Concurrent sign-in limit';wait=max(wait,3)
        if scope.endswith('-reset'):
            sent,oldest=c.execute('select count(*),min(at) from trials where service=? and subject=? and at>?',
                                  (scope,account,now-600)).fetchone()
            if sent>=6:label='Reset request limit';wait=max(wait,oldest+600-now)
        if count>=(24 if scope.endswith('-reset')else 90):
            label='Request volume limit';wait=max(wait,first+900-now)
        if wait>0:
            note(c,mask(p),scope,label,1)
            ticket=None
        else:
            ticket=c.execute('insert into trials(service,addr,subject,at,network) values(?,?,?,?,?)',
                           (scope,addr,account,now,mask(p))).lastrowid
    if ticket is None:
        raise Denied('Please wait before trying again.','429 Too Many Requests',wait)
    return ticket
def finish(ticket,ok):
    if ticket is None:return
    check(type(ticket)is int and type(ok)is bool)
    with store()as (c,d):
        v=c.execute('select service,network from trials where id=? and finished is null',(ticket,)).fetchone()
        if not v:return
        scope,network=v
        c.execute('update trials set finished=?,success=? where id=?',(time.time(),int(ok),ticket))
        if scope.startswith('owner'):note(c,network,scope,'Access granted'if ok else 'Access denied',int(not ok))
def totp(seed,step):
    raw=hmac.new(seed,struct.pack('>Q',step),hashlib.sha1).digest()
    offset=raw[-1]&15
    value=int.from_bytes(raw[offset:offset+4],'big')&0x7fffffff
    return f'{value%1000000:06d}'
def counter(seed,code,last):
    step=int(time.time()//PERIOD)
    for index in (step,step-1,step+1):
        if index>last and hmac.compare_digest(totp(seed,index),code):return index
    raise Denied()
def reserve(c,d,code,network):
    check(type(code)is str and len(code)<=36 and code.isascii())
    code=code.replace(' ','').replace('-','').upper()
    if re.fullmatch('[0-9]{8}',code):
        import instance49
        if instance49.windows_code(c,d,code):return
        check(c.execute('delete from windows where digest=? and created between ? and ?',
                        (proof(d,'desktop',code),time.time()-TTL,time.time())).rowcount==1)
        return
    check(d['mode']=='totp')
    if re.fullmatch('[0-9]{6}',code):
        d['last']=counter(bytes.fromhex(d['seed']),code,d['last'])
    else:
        check(re.fullmatch('[A-Z2-7]{20}',code))
        token=proof(d,'recovery',code)
        check(any(hmac.compare_digest(token,t)for t in d['recovery']))
        d['recovery'].remove(token)
        note(c,network,'owner','Emergency recovery code used',1)
    save(c,d)
@contextmanager
def verification(env,password_login=False,reset_browser=False):
    """A reservation is durable only after the primary credential is accepted."""
    check(not env.get('crease.external'))
    p=peer(env)
    with store()as (c,d):
        check(matches(d,p))
        local=password_login and env.get('crease.private') is True and p.is_loopback and env.get('REMOTE_ADDR')=='127.0.0.1'
        if local:env['crease.trusted_idle']=d.get('idle_off') is True
        if not (local and d.get('local_password') is True):
            reserve(c,d,env.get('HTTP_X_CREASE_FACTOR'),mask(p))
        if reset_browser and d.pop('browser',None):save(c,d)
        yield
def factor(env):
    with verification(env):pass
    return True
def status(c,d):
    import browser48
    browser=browser48.current(d)
    rows=[dict(at=at,network=ip,scope=scope,event=kind,warning=bool(level),seen=bool(seen))
          for at,ip,scope,kind,level,seen in c.execute(
          'select at,network,service,kind,severity,seen from notices order by id desc limit 60')]
    return dict(browserUntil=browser['start']+browser48.lifetime(browser) if browser else None,
        idleLock=not d.get('idle_off'),mandatory=d.get('local_password') is not True,method='Authenticator' if d['mode']=='totp' else 'Windows',
      remaining=len(d['recovery']),networks=d['networks'],retention=c.execute('select days from state').fetchone()[0],
      alerts=c.execute('select count(*) from notices where severity>=1 and seen=0').fetchone()[0],events=rows,
      failed=c.execute('select count(*) from trials where success=0 and at>?',(time.time()-900,)).fetchone()[0])
def parse_networks(raw,p):
    check(type(raw)is str and len(raw)<=1600 and '%' not in raw,'Use valid IP addresses or CIDR networks.')
    try:items={ipaddress.ip_network(t)for t in re.split(r'[\s,]+',raw) if t}
    except ValueError:raise Denied('Use individual addresses or canonical CIDR networks.')from None
    check(len(items)<=32 and all(x.prefixlen and not x.is_multicast for x in items),
          'Use up to 32 specific trusted networks.')
    check(not items or any(p in net for net in items),'Include the address of your current connection.')
    return sorted(map(str,items))
def dispatch(env,q):
    """Caller verifies active owner, exact origin, CSRF and password reauthentication on writes."""
    check(not env.get('crease.external')and type(q)is dict and q.get('op')=='shield41')
    p=peer(env);action=q.get('action')
    with store()as (c,d):
        check(matches(d,p))
        if action=='status':
            check(set(q)=={'op','action'})
        else:
            fields={'op','action','confirm','current'}
            extra={'pair':{'factor','seed','digits','kit'},'allowlist':{'networks'},'localFactor':{'mandatory','factor'},'unlink':{'factor'},'idle':{'factor','locked'}}
            check(action in ('ack','allowlist','localFactor','unlink','idle','pair')and set(q)==fields|extra.get(action,set()))
            check(q['confirm']is True and type(q['current'])is str and bool(q['current']))
            if action in ('pair','localFactor','unlink','allowlist'):d.pop('browser',None)
            if action=='pair':
                check(env.get('crease.private') is True and p.is_loopback and env.get('REMOTE_ADDR')=='127.0.0.1')
                check(d['mode']=='windows')
                reserve(c,d,q['factor'],mask(p))
                check(type(q['seed']) is str and re.fullmatch('[A-Z2-7]{32}',q['seed']))
                check(type(q['digits']) is str and re.fullmatch('[0-9]{6}',q['digits']))
                seed=base64.b32decode(q['seed'])
                first=counter(seed,q['digits'],-1)
                kit=q['kit']
                check(type(kit) is list and len(kit)==10 and all(type(v) is str and re.fullmatch('[A-Z2-7]{20}',v) for v in kit) and len(set(kit))==10)
                d.update(mode='totp',enrolled50=int(time.time()),last=first,idle_off=False,local_password=False,seed=seed.hex(),
                         recovery=[proof(d,'recovery',v) for v in kit])
                c.execute('delete from windows')
                save(c,d)
                note(c,mask(p),'owner','Local authenticator enabled',1)
            elif action=='localFactor':
                check(env.get('crease.private') is True and p.is_loopback and env.get('REMOTE_ADDR')=='127.0.0.1')
                check(type(q['mandatory']) is bool and q['mandatory']==(d.get('local_password') is True))
                reserve(c,d,q['factor'],mask(p))
                d['local_password']=not q['mandatory']
                save(c,d)
                note(c,mask(p),'owner','Local password login '+('enabled' if d['local_password'] else 'disabled'),1)
            elif action=='idle':
                check(env.get('crease.private') is True and p.is_loopback and env.get('REMOTE_ADDR')=='127.0.0.1')
                check(type(q['locked']) is bool and q['locked']==bool(d.get('idle_off')))
                reserve(c,d,q['factor'],mask(p))
                d['idle_off']=not q['locked']
                save(c,d)
                note(c,mask(p),'owner','Local admin idle lock '+('on' if q['locked'] else 'off'),1)
            elif action=='unlink':
                check(env.get('crease.private') is True and p.is_loopback and env.get('REMOTE_ADDR')=='127.0.0.1')
                check(d['mode']=='totp')
                # Existing owner session, password and throttling have already been checked.
                import instance49,browser48
                code=q['factor']
                if not (type(code) is str and re.fullmatch('[0-9]{8}',code) and browser48.local(env)
                        and instance49.windows_code(c,d,code,unlink=True)):
                    reserve(c,d,code,mask(p))
                d.pop('enrolled50',None)
                d.pop('seed',None)
                d.update(mode='windows',last=-1,recovery=[],local_password=False,idle_off=False)
                c.execute('delete from windows')
                save(c,d)
                note(c,mask(p),'owner','Authenticator removed. Windows factor required.',1)
            elif action=='ack':
                c.execute('update notices set seen=1 where severity>=1')
                note(c,mask(p),'owner','Reviewed security notices')
            else:
                d['networks']=parse_networks(q['networks'],p)
                save(c,d)
                note(c,mask(p),'owner','Changed trusted networks',1)
        return status(c,d)

def local_owner(current=None):
    """Validate this Windows profile's protected owner binding. No HTTP caller issues codes."""
    password.regular(core.DATA,True)
    main=core.DATA/'crease.db'
    password.regular(main)
    with closing(sqlite3.connect(main.as_uri()+'?mode=ro',uri=True,timeout=5))as db:
        db.execute('pragma trusted_schema=off')
        owner=password.owner(db,core.DATA)
        if current is not None:
            check(type(current)is str and 1<=len(current)<=128)
            doc=password.read(core.DATA,owner)
            check(password.matches(doc,password.normalize(current)),'Check the current owner password.')
def issue_local():
    local_owner()
    with store()as (c,d):
        check(d['mode']=='windows','Use the linked authenticator or a recovery code.')
        return issue_code(c,d)
def issue_code(c,d):
    now=time.time()
    c.execute('delete from windows where created<?',(now-TTL,))
    check(c.execute('select count(*) from windows').fetchone()[0]<8,
        'Use an existing code or wait three minutes before requesting another.')
    for _ in range(3):
        code=f'{secrets.randbelow(10**8):08d}'
        if c.execute('insert or ignore into windows values(?,?)',(proof(d,'desktop',code),now)).rowcount:
            note(c,'Windows','owner','Local second factor issued')
            return code
    raise Denied()
def enroll(current,seed,digits,previous=''):
    """Invoked only from a Windows desktop. Activate after seeing the first authenticator response."""
    check(type(current)is str)
    local_owner(current)
    check(type(seed)is bytes and len(seed)==20 and type(digits)is str and bool(re.fullmatch('[0-9]{6}',digits)))
    first=counter(seed,digits,-1)
    with store()as (c,d):
        if d['mode']=='totp':reserve(c,d,previous,'Windows')
        # Replacing the TOTP invalidates *all* prior fallback proofs, including unexpired desktop codes.
        kit=[base64.b32encode(secrets.token_bytes(13)).decode('ascii')[:20]for _ in range(10)]
        d.update(seed=seed.hex(),mode='totp',last=first,idle_off=False,local_password=False,recovery=[proof(d,'recovery',v)for v in kit])
        c.execute('delete from windows')
        save(c,d)
        note(c,'Windows','owner','Authenticator linked and recovery kit changed',1)
        return ['-'.join(code[i:i+5]for i in range(0,len(code),5))for code in kit]
def unlock(current):
    """Emergency console-only access recovery, not a browser login. Retains both factors."""
    check(type(current)is str)
    local_owner(current)
    with store()as (c,d):
        c.execute("delete from trials where service in ('owner','owner-reset')")
        d['networks']=[]
        d.pop('browser',None)
        save(c,d)
        note(c,'Windows','owner','Cleared owner delays and trusted networks from Windows',1)
def recover(current):
    """One expiring desktop factor after TOTP loss. Does not remove authenticator protection."""
    check(type(current)is str)
    local_owner(current)
    with store()as (c,d):
        check(d['mode']=='totp','Run Owner security.cmd without arguments for a Windows code.')
        if d.pop('browser',None):save(c,d)
        note(c,'Windows','owner','Emergency local second factor issued',1)
        return issue_code(c,d)
def dialog(text,error=False):
    ctypes.windll.user32.MessageBoxW(None,text,'Crease Global  |  Owner security',0x10010 if error else 0x10040)
def code_dialog(code):
    # No console output, clipboard, temporary plaintext or query string. The caller is a private Windows desktop.
    dialog('Your Windows sign-in code is    '+code[:4]+'  '+code[4:]+'\n\n'
           'Use it in the second factor field within three minutes. It works once.\n'
           'This code is separate from the password reset code. Never share either.')
def desktop():
    import bootstrap
    try:
        check(core.DATA==(bootstrap.ROOT/'private').resolve())
        bootstrap.verify_app()
        if not sys.argv[1:]:
            code_dialog(issue_local())
            return 0
        check(sys.argv[1:]in (['setup'],['recover'],['unlock'])and sys.stdin.isatty()and sys.stdout.isatty())
        action=sys.argv[1]
        current=getpass.getpass('Current owner password > ')
        local_owner(current)
        if action=='recover':
            if input('Issue an emergency one-use Windows sign-in code? Type RECOVER > ')=='RECOVER':
                code_dialog(recover(current))
        elif action=='unlock':
            if input('Reset owner delays and clear trusted networks? Both factors remain mandatory. Type UNLOCK > ')=='UNLOCK':
                unlock(current)
                dialog('Access restrictions reset. Sign in normally, then review the trusted networks.')
        else:
            with store()as (_,d):linked=d['mode']=='totp'
            previous=getpass.getpass('Current second factor or recovery code > ')if linked else ''
            seed=secrets.token_bytes(20)
            secret=base64.b32encode(seed).decode('ascii')
            dialog('In your authenticator, add a time-based account named Crease Global.\n'
                   'Select 6 digits, SHA-1 and a 30-second period.\n\n'
                   'Setup key, shown only here\n\n'+'  '.join(secret[i:i+4]for i in range(0,32,4))+
                   '\n\nNever share this key. Close this window and enter a fresh code in the console.')
            digits=getpass.getpass('New authenticator code > ')
            kit=enroll(current,seed,digits,previous)
            dialog('Authenticator linked. Save these single-use recovery codes offline now.\n'
                   'Previous recovery codes have expired. You cannot display this list again.\n\n'+
                   '\n'.join(kit)+'\n\nWait for the next authenticator code before signing in.')
        return 0
    except Denied as e:dialog(str(e),True)
    except Exception:dialog('Could not verify this Windows installation. No login was granted.',True)
    return 1
if __name__=='__main__':raise SystemExit(desktop())
