"""Explicit, machine-bound public release. Private operation does not depend on a public gate.
Run with the Windows identity owning the private profile. No account creation or API calls here.
"""
import datetime as dt,getpass,hashlib,json,os,platform,re,socket,sqlite3,subprocess,sys,threading,time
from contextlib import closing
from pathlib import Path
import core,tls_settings as tls,beta_edge,owner_password as pw,public35,vault

from version44 import VERSION
FILE='launch43.dpapi'
MODES=('beta','commercial')
LOCK=threading.Lock()
SLOTS38=threading.Condition(LOCK)
ACTIVE={}
WAITING44={}
CACHED={}
REQUIRED=('security','hosting','scope','privacy','delivery','recovery','capacity')
PAID=('merchant','billing','reliability','remote_restore')
LABELS={
 'security':'No unresolved critical or high security findings, including dependency and application review',
 'hosting':'Approved DNS and dedicated local IP. Existing site isolated. Restricted RDP and firewall verified',
 'scope':'Rights confirmed for every public competition, feed, output, historical input and displayed source',
 'privacy':'Operator, customer terms, privacy, retention and support route reviewed',
 'delivery':'Verification and reset emails delivered to a controlled external mailbox on this host',
 'recovery':'Protected backup restored successfully, service restart and signed update rollback rehearsed',
 'capacity':'Attached report is from representative sustained testing on this target host without provider traffic',
 'merchant':'Authorized merchant, fees and KYC approved. Signed capture and refund reconciliation verified',
 'billing':'Commercial rights, tax and cancellation/refund terms approved for this product',
 'reliability':'Commercial prediction reliability, data quality, timing and independent validation signed off',
 'remote_restore':'Current encrypted off-site recovery independently restored and verified'}
def check(ok,description='Public activation unavailable'):
    if not ok:raise ValueError(description)
def bounded(path,limit):
    pw.regular(path)
    with path.open('rb')as f:body=f.read(limit+1)
    check(0<len(body)<=limit)
    return body
def digest(path,limit=1024*1024):
    return hashlib.sha256(bounded(path,limit)).hexdigest()
def machine():
    return platform.node().casefold()
def load_limit(report,hostname):
    """Only accept a passing stage from this host. A populated report is not itself authorization."""
    check(report['version']==VERSION and report['mode']=='isolated-local' and hostname
          and report['machine'].casefold()==hostname.casefold())
    limit=report['verified']
    check(report.get('refused') is True and report.get('revocation_closed') is True
          and report.get('drained')==0 and type(report.get('recovery_ms')) in (int,float)
          and 0<report['recovery_ms']<10000)
    check(type(limit)is int and type(report['sessions'])is int and 1<=limit<=report['sessions'])
    stages=report['stages']
    check(type(stages)is list and 1<=len(stages)<=100)
    accepted=set()
    for s in stages:
        if s.get('verified')is not True:continue
        check(type(s['users'])is int and s['users']>0 and type(s['failure_rate'])in(int,float)
              and 0<=s['failure_rate']<.01 and type(s['sustained_seconds'])in(int,float)
              and 29<=s['sustained_seconds']<86401)
        check(s.get('connections')==s['users'] and type(s.get('feed_calls')) is int
              and s['feed_calls']>=5 and s.get('forecast_publications')==s['feed_calls']
              and s.get('delivered')==s['users']*s['feed_calls'])
        accepted.add(s['users'])
    check(limit in accepted and limit==max(accepted))
    return limit
def pins(data,mode):
    files=[data/tls.CONFIG,data/'mail35.dpapi',data/'load43.json',data.parent/'FILES.sha256']
    if mode=='commercial':files.append(data/'commerce40.dpapi')
    return [digest(p,8*1024**2)for p in files]
def validate(ticket,gateway,now):
    check(ticket['version']==VERSION and ticket['machine']==machine()and ticket['mode']in MODES)
    check(gateway.secure and gateway.beta_host and gateway.beta_host==ticket['host'])
    check(ticket['bind']==beta_edge.address(gateway._profile['beta']['bind']))
    check(ticket['approved']<=now<ticket['until'])
    gates=REQUIRED+(PAID if ticket['mode']=='commercial' else ())
    check(all(ticket['reviews'][k]is True for k in gates))
    check(type(ticket['limit'])is int and type(ticket['tested'])is int and 0<ticket['limit']<=ticket['tested'])
    check(ticket['contact']==contact(ticket['contact']))
    return ticket
def profile(gateway):
    """Check the release, target identity, approval expiry and protected configuration pins."""
    if not gateway or not gateway.beta_host:return
    data=core.DATA;path=data/FILE
    try:
        if getattr(gateway,'managed44',False):
            import hosting44,viewer_edge34
            policy=hosting44.read()['policy']
            if viewer_edge34.mode(policy):return viewer_edge34.ticket(gateway,policy)
        if not path.is_file() or (data/tls.REVIEW).exists() or not (data/'server35.flag').is_file():return
        now=time.time();key=(str(path),gateway.beta_host)
        stamp=path.stat().st_mtime_ns
        with LOCK:
            saved=CACHED.get(key)
            if saved and saved[0]==stamp and saved[1]<=now<saved[1]+2:
                return validate(saved[2],gateway,now)
        pw.regular(path);check(path.stat().st_size<=16384)
        t=validate(json.loads(vault.read(path)),gateway,now)
        check(t['pins']==pins(data,t['mode']))
        check(bool(public35.settings(gateway)))
        with LOCK:CACHED[key]=(stamp,now,t)
        return t
    except Exception:return
def stream_limit(gateway):
    p=profile(gateway)
    return p['limit'] if p else 0
def commercial(gateway):
    p=profile(gateway)
    return bool(p and p['mode']=='commercial')
def admit(gateway,env):
    return bool(gateway.beta_host and env.get('HTTP_HOST')==gateway.beta_host and gateway.accepts(env) and profile(gateway))
def unavailable(start,status='503 Service Unavailable'):
    start(status,[('Cache-Control','no-store'),('Retry-After','15'),('Content-Type','application/json'),
                  ('X-Content-Type-Options','nosniff'),('X-Frame-Options','DENY'),('Referrer-Policy','no-referrer')])
    return [b'{"error":"Public service is not available right now."}']
def run(gateway,env,start,serve_request):
    """Limit actual simultaneous public HTTP requests, independent of the separate stream gate.
    The application returns complete WSGI lists. It never produces the event stream here.
    """
    if not gateway.beta_host or env.get('HTTP_HOST')!=gateway.beta_host:return serve_request(env,start)
    if not gateway.accepts(env):return unavailable(start,'403 Forbidden')
    import hosting44
    env.pop('crease.viewer38',None)
    env.pop('crease.throttled54',None)
    import health47
    began=time.monotonic()
    with health47.timing('Hosting'):
        settings=hosting44.access(gateway,env)
    if not settings:
        retry=env.pop('crease.throttled54',None)
        if retry:
            health47.observed(began,began,0,0,429)
            start('429 Too Many Requests',[('Cache-Control','no-store'),('Retry-After',str(retry)),
                ('Content-Type','application/json'),('X-Content-Type-Options','nosniff'),
                ('X-Frame-Options','DENY'),('Referrer-Policy','no-referrer')])
            return [b'{"error":"Too many requests. Retry after the current minute."}']
        return unavailable(start)
    ticket=env.pop('crease.viewer38',None)
    if ticket is None:ticket=profile(gateway)
    if not ticket:return unavailable(start)
    if ticket['mode']=='viewer' or settings.get('stream'):
        import viewer_edge34
        import members44
        env.pop('crease.members44',None)
        if ticket['mode']!='viewer' or not settings.get('stream'):return unavailable(start,'403 Forbidden')
        import rz_push72
        if rz_push72.route(env):env.pop('HTTP_COOKIE',None)
        elif env['PATH_INFO'] in ('/play','/api/play/v1') or env['PATH_INFO'].startswith('/play/'):
            import playroute
            if not playroute.route(env,settings):return unavailable(start,'403 Forbidden')
        elif viewer_edge34.allowed(env):env.pop('HTTP_COOKIE',None)
        elif members44.route(settings,env):
            settings=dict(settings,registration=env['crease.members44']['registration'])
        else:return unavailable(start,'403 Forbidden')
    env['crease.site']=settings
    host=gateway.beta_host
    admission_start=time.monotonic()
    with SLOTS38:
        def room():return ACTIVE.get(host,0)<min(ticket['limit'],settings['capacity'])
        busy=not room()
        queue=WAITING44.setdefault(host,[])
        if ticket['mode']=='viewer' and (busy or queue):
            if len(queue)>=64:busy=True
            else:
                item=object();queue.append(item)
                try:
                    busy=not SLOTS38.wait_for(lambda:queue[0] is item and room(),timeout=1.5) or time.time()>=ticket['until']
                finally:
                    queue.remove(item)
                    SLOTS38.notify_all()
        if not busy:ACTIVE[host]=ACTIVE.get(host,0)+1
        active=ACTIVE.get(host,0)
        waiting=len(queue)
    admitted=time.monotonic()
    if busy:
        health47.observed(began,began+(admitted-admission_start),active,waiting,503)
        return unavailable(start)
    status_code=500
    def record(status,*args):
        nonlocal status_code
        status_code=int(status.split()[0])
        return start(status,*args)
    try:
        if ticket['mode']=='viewer':
            # If an owner changed rights while a request waited, do not serve its old scope.
            if not viewer_edge34.ticket(gateway,hosting44.read()['policy']) or hosting44.key(settings)!=hosting44.RUNNING:
                return unavailable(start)
        env['crease.plan']=ticket['mode']
        env['crease.support']=ticket['contact']
        return serve_request(env,record)
    finally:
        health47.observed(began,began+(admitted-admission_start),active,waiting,status_code)
        with SLOTS38:
            ACTIVE[host]-=1
            SLOTS38.notify_all()
def contact(raw):
    import beta23
    e=beta23.email(raw)
    check(not e.endswith(('.invalid','.test','.example','.localhost')))
    return e
def host_checks(root):
    """Read-only machine probe. Nothing here installs a task, service, firewall rule or certificate."""
    shell=Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
    r=subprocess.run([str(shell),'-NoLogo','-NoProfile','-NonInteractive','-File',str(root/'Hosting43.ps1'),'-Action','Check'],
       timeout=40,cwd=root,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
       creationflags=subprocess.CREATE_NO_WINDOW)
    check(r.returncode==0 and len(r.stdout)<8192)
    return json.loads(r.stdout.decode('utf-8-sig'))
def preflight(data,gateway,mode,host=None):
    import accounts40,bootstrap,shield41,offsite38
    check(mode in MODES)
    checks={}
    def test(label,fn):
        try:
            result=fn()
            checks[label]=bool(result)
            return result
        except Exception:checks[label]=False
    def release():
        bootstrap.verify_app(data.parent)
        return True
    def secure():
        check(gateway.secure and gateway.beta_host)
        beta_edge.address(gateway._profile['beta']['bind'])
        if getattr(gateway,'managed44',False):
            import hosting44
            hosting44.preflight(gateway,hosting44.read()['policy'])
        else:gateway.validate()
        return True
    def owner():
        p=data/'crease.db';pw.regular(p)
        with closing(sqlite3.connect(p.as_uri()+'?mode=ro',uri=True,timeout=4))as c:
            c.execute('pragma trusted_schema=off')
            check(accounts40.configured(c))
            check(c.execute('select live from beta_policy where k=1').fetchone()[0]==1)
            check(c.execute('pragma quick_check(1)').fetchone()[0]=='ok')
        return True
    def factor():
        db=data/shield41.DB
        pw.regular(db)
        with closing(sqlite3.connect(db.as_uri()+'?mode=ro',uri=True,timeout=4))as c:
            c.execute('pragma trusted_schema=off')
            d=shield41.decode(c.execute('select seal from state where id=1').fetchone()[0])
        return d['mode']=='totp' and bool(d['recovery'])
    test('Release integrity',release)
    test('Server role and completed restore review',lambda:(data/'server35.flag').is_file()and not (data/tls.REVIEW).exists())
    test('Dedicated binding, TLS pins and reverse-proxy validation',secure)
    test('Private process health',lambda:gateway.secure and gateway.ready())
    test('Password, SQLite integrity and live redistribution switch',owner)
    test('Authenticator and recovery kit enrolled',factor)
    test('Protected SMTP setup and mailbox proof',lambda:public35.settings(gateway))
    test('Protected encrypted backup receipt',lambda:offsite38.report().get('sha'))
    if host is None:host=test('Windows security probe',lambda:host_checks(data.parent))or {}
    for name in ('Server2025','Nla','Firewall','PrivateAcl','InternalPorts','Service','Recovery','LowPrivilege','Boot','Guard'):
        test('Windows '+name,lambda:host.get(name)is True)
    capacity=test('Local verified sustained capacity',lambda:load_limit(json.loads(bounded(data/'load43.json',8*1024**2)),machine()))
    if mode=='commercial':
        test('Protected merchant configuration',lambda:accounts40.config(gateway,notifications=True))
        test('Current remote encrypted object readback',lambda:offsite38.report().get('remote_confirmed')is True)
    return dict(mode=mode,technical=all(checks.values()),checks=checks,capacity=capacity or 0,
                required=list(REQUIRED+(PAID if mode=='commercial'else ())))
def persist(d):
    path=core.DATA/FILE
    if os.path.lexists(path):pw.regular(path)
    tmp=path.with_suffix('.new')
    check(not os.path.lexists(tmp),'Review incomplete launch write first')
    vault.write(path,json.dumps(d,separators=(',',':')))
    with LOCK:CACHED.clear()
def verify_owner():
    import accounts40,shield41
    env={'crease.ip':'127.0.0.1'}
    ticket=shield41.begin(env,'owner');ok=False
    try:
        current=getpass.getpass('Current password > ')
        env['HTTP_X_CREASE_FACTOR']=getpass.getpass('Second factor > ')
        with shield41.verification(env),core.db()as c:accounts40.reauth(c,current)
        ok=True
    finally:shield41.finish(ticket,ok)
def main(action):
    import bootstrap
    check(core.DATA==(core.ROOT/'private').resolve()and action in ('check','beta','commercial','pause'))
    check(sys.stdin.isatty() and sys.stdout.isatty() or action=='check')
    data=core.DATA;gateway=tls.load(data)
    import hosting44
    hosting44.attach(gateway)
    if action=='pause':
        verify_owner()
        persist({'mode':'paused'})
        print('Public admission disabled. Restart the private service to close its public listener.')
        return
    mode='beta'if action=='check'else action
    report=preflight(data,gateway,mode)
    for key,ok in report['checks'].items():print('PASS 'if ok else 'HOLD ',key)
    print('Verified upper bound',report['capacity'],'· Public mode', (profile(gateway)or{}).get('mode','closed'))
    if action=='check':
        import accounts40,offsite38
        print('Commercial merchant profile',bool(accounts40.config(gateway,notifications=True)))
        print('Current remote backup readback',offsite38.report().get('remote_confirmed')is True)
        print('Passing local checks does not authorize launch. Review the deployment and data permissions first.')
        return
    check(report['technical'],'Public activation blocked. Resolve the held checks first.')
    state=pins(data,mode)
    address=beta_edge.address(gateway._profile['beta']['bind'])
    if not profile(gateway):beta_edge.available(address)
    print('Proposed public mode',mode,'on',gateway.beta_host,'at',address)
    for item in report['required']:print(' -',LABELS[item])
    limit=int(input('Concurrent limit, at or below the verified target result > '))
    email=contact(input('Published support and privacy email > ').strip())
    expiry=dt.date.fromisoformat(input('Last approved service date in UTC (YYYY-MM-DD) > '))
    until=dt.datetime.combine(expiry+dt.timedelta(days=1),dt.time.min,dt.timezone.utc).timestamp()
    check(input('Confirm all listed reviews by typing the approved public hostname > ')==gateway.beta_host)
    verify_owner()
    ticket=dict(host=gateway.beta_host,mode=mode,bind=address,version=VERSION,approved=time.time(),
       until=until,contact=email,machine=machine(),pins=state,tested=report['capacity'],limit=limit,
       reviews=dict.fromkeys(report['required'],True))
    check(state==pins(data,mode))
    persist(validate(ticket,gateway,time.time()))
    print('Authorization recorded. Restart only this service and verify the public TLS site and streams.')
if __name__=='__main__':
    try:main(sys.argv[1] if len(sys.argv)==2 else 'check')
    except Exception as e:print('No public approval granted.',str(e)if type(e)is ValueError else type(e).__name__);raise SystemExit(1)
