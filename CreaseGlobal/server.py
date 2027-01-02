import gzip,functools,sys, time, secrets, threading, webbrowser, logging, json, sqlite3
from collections import deque
import core, world, intelligence, worker, audit
from core import ROOT, DATA
wheel=ROOT/'waitress-3.0.2-py3-none-any.whl'
import hashlib
if hashlib.sha256(wheel.read_bytes()).hexdigest()!='c56d67fd6e87c2ee598b76abdd4e96cfad1f24cacdea5078d382b1f9d7b5ed2e':
    raise RuntimeError('Invalid server dependency')
sys.path.insert(0,str(wheel))
from waitress import serve

import membership,tls_settings,surface41,shield41,stream43
import owner_password,beta23,audience40,accounts40
import instance49
instance49.ports()
gateway=tls_settings.load(DATA)
HOST=gateway.host
ORIGIN=gateway.origin
mistakes=deque()
per_session={}
active_until={}
# Only an already authenticated owner session may skip the 30 minute idle lock.
# The ordinary cookie expiration, revocations and 4 h absolute deadline always apply.
trusted_local=set()
browser_sessions={}
def local_idle(sid,env):
    return (sid in trusted_local and env.get('crease.private') is True and not env.get('crease.external')
            and env.get('REMOTE_ADDR')=='127.0.0.1' and shield41.peer(env).is_loopback)
def idle_expired(sid,env,now):
    if sid in browser_sessions:
        if not env.get('crease.tls') or browser_sessions[sid]!=env.get('crease.browser'):
            return True
    return now>=active_until.get(sid,0) and not local_idle(sid,env)
lock=threading.Lock()
requests=deque()
last_sweep=0
launch=None
sessions={}
health={}
ADMIN_ROUTES=frozenset(('/admin','/admin/hosting','/admin/login','/admin/api-setup','/admin/feeds',
    '/admin/news-weather','/admin/validation','/admin/engines','/admin/updates','/admin/training','/admin/players','/admin/records',
    '/admin/analytics','/admin/intelligence','/admin/users','/admin/account/security','/admin/pitch-library','/admin/budget','/admin/roanuz','/admin/archive','/admin/accounts','/admin/operations'))
ADMIN_ASSETS=frozenset(('/activation.js','/engine-health.js','/radar19.js',
    '/desk40.js','/training28.js','/pitch23.js','/news-weather.js','/laboratory.js','/evidence-form.js'))
CONTROL_OPS=frozenset(('backup','verify','add','access','revoke','rotate','settings','news','condition'))

def page_access(env):
    """GET navigations use only the existing HttpOnly cookie. Never consume launch keys."""
    if env.get('HTTP_AUTHORIZATION'):return 401
    request=dict(env,HTTP_X_CREASE_CLIENT='web')
    sid=core.digest(membership.session_key(request,gateway.secure))
    now=time.monotonic()
    with lock:
        pair=sessions.get(sid)
        if not pair or now>=pair[1] or idle_expired(sid,env,now):return 401
    with core.db() as c:
        if not c.execute("select 1 from users where token=? and role='owner'",(pair[0],)).fetchone():return 403
    return 200

def new_session(identity,now):
    # Caller holds lock. The client never chooses the session identifier.
    session=secrets.token_urlsafe(32)
    if len(sessions)>=16384:
        # Public churn cannot evict a privileged control session.
        k=next((k for k,v in sessions.items() if v[0].startswith('b:')),next(iter(sessions)))
        sessions.pop(k,None);active_until.pop(k,None);per_session.pop(k,None)
    sid=core.digest(session)
    sessions[sid]=(identity,now+14400)
    active_until[sid]=now+1800
    return session

def password_request(env,respond,cookies):
    global launch
    q={};ticket=None;ok=False
    try:
        q=owner_password.parse(env)
        ticket=shield41.begin(env,'owner-reset' if q['op']=='reset' else 'owner')
        # Bound memory for scrypt without holding the shared request lock.
        with owner_password.mutex:
            now=time.monotonic()
            sid=core.digest(membership.session_key(env,gateway.secure))
            with lock:
                pair=sessions.get(sid)
                active=pair[0] if pair and pair[1]>now and not idle_expired(sid,env,now) else None
            if q['op']=='change' and not active:
                raise owner_password.Denied('Sign in as the owner first.')
            with shield41.verification(env,password_login=q['op']=='login',reset_browser=q['op']!='login'),core.db() as c:
                identity=owner_password.authenticate(c,core.DATA,q,active,now)
            with lock:
                if q['op']!='login':
                    launch=None
                    for k,pair in list(sessions.items()):
                        if pair[0]==identity:
                            sessions.pop(k,None);per_session.pop(k,None);active_until.pop(k,None)
                session=new_session(identity,time.monotonic())
                if env.get('crease.trusted_idle'):
                    trusted_local.intersection_update(sessions)
                    trusted_local.add(core.digest(session))
            cookies.append(('Set-Cookie',membership.cookie(gateway.secure,session,14400,True)))
            ok=True
            accounts40.owner_event(env,q['op'],True)
            return respond('200 OK',{'ok':True})
    except shield41.Denied as exc:return respond(exc.status,exc.body)
    except owner_password.Denied as exc:
        accounts40.owner_event(env,q.get('op') if isinstance(q,dict) else None,False)
        return respond(exc.status,{'error':str(exc)})
    except Exception:
        return respond('503 Service Unavailable',{'error':'Password service unavailable. Check the Windows owner profile.'})
    finally:shield41.finish(ticket,ok)

def monitor():
    import feed
    while True:
        try:
            import wire_commentary, channels44
            channel='feeds'
            if not channels44.due('feeds'):
                time.sleep(3)
                continue
            health.update(feeds=feed.scan(),checked=time.time())
            channels44.observed('feeds','Checked')
            if not channels44.due('wire'):
                time.sleep(3)
                continue
            channel='wire'
            wire=wire_commentary.flush()
            channels44.observed('wire','OK')
            if wire["saved"] or wire["skipped"]:
                health.update(wire=dict(status="Checked",**wire),wire_checked=time.time())
        except Exception:
            channels44.observed(channel,'Error')
            logging.exception('Feed check failed')
        time.sleep(3)

@functools.lru_cache(maxsize=24)
def static(name):
    body=(ROOT/name).read_bytes()
    return body,'"'+hashlib.sha256(body).hexdigest()+'"'

@functools.lru_cache(maxsize=10)
def compressed(name):
    return gzip.compress(static(name)[0],compresslevel=6)
def app(env,start):
    import health47
    with health47.handling():
        return _dispatch_app(env,start)

def _dispatch_app(env,start):
    env=env.copy()
    if env.get('PATH_INFO')=='/api/matches' and env.get('REQUEST_METHOD')=='POST':
        import health47
        # Generate fresh opaque receipts even on rejection. Never echo caller IDs.
        env['crease.match54']=('server','host')
        original=start
        def start(status,headers,*extra):
            rid=health47.match_receipt(env,status)
            return original(status,[*headers,('X-Crease-Request-Id',rid)],*extra)
    try:
        if gateway.secure and env.get('HTTP_HOST')!=gateway.host:
            import launch43
            if not gateway.beta_host or env.get('HTTP_HOST')!=gateway.beta_host:
                return launch43.unavailable(start,'403 Forbidden')
            env['crease.match54']=('launch43','admission')
            return launch43.run(gateway,env,start,serve_request)
        return serve_request(env,start)
    except (RuntimeError,OSError,sqlite3.Error,ValueError,TypeError,KeyError):
        logging.error('HTTP service unavailable · check local dependencies.')
        start('503 Service Unavailable',[('Cache-Control','no-store'),('Content-Type','application/json')])
        return [b'{}']

def serve_request(env,start):
    try:
        if env.get('PATH_INFO')=='/api/matches' and env.get('REQUEST_METHOD')=='POST':
            import timing42
            with timing42.span('Customer API service',scope='server'):return kernel(env,start)
        return kernel(env,start)
    except shield41.Denied as e:
        start(e.status,[('Cache-Control','no-store'),('Content-Type','application/json')])
        return [json.dumps(e.body).encode()]

def kernel(env,start):
    global launch,last_sweep
    cookies=[]
    web=env.get('HTTP_X_CREASE_CLIENT')=='web'
    def respond(status,value,kind='application/json'):
        data=value if isinstance(value,bytes) else json.dumps(value,allow_nan=False,separators=(',',':'),ensure_ascii=False).encode()
        if kind=='text/html' and status=='200 OK' and b'<head>' in data:
            import style50
            role='owner' if env.get('crease.private') and b'/app.js' in data else 'signin' if env.get('crease.private') and b'/signin41.js' in data else 'account' if b'/customer41.js' in data else 'visitor'
            data=style50.page(data,role)
        cache='no-store'
        extra=cookies+[('X-Frame-Options','DENY'),('Cross-Origin-Opener-Policy','same-origin'),('Permissions-Policy','camera=(), microphone=(), geolocation=()'),('Cross-Origin-Resource-Policy','same-origin')]
        if gateway.secure:extra.append(('Strict-Transport-Security','max-age=86400'))
        if not env.get('crease.index'):extra.append(('X-Robots-Tag','noindex, nofollow'))
        if status=='200 OK' and not env.get('crease.private') and kind not in ('image/png','application/json','text/html','text/plain','application/xml'):
            _,etag=static({'/play/app.css':'playapp.css','/play/app.js':'playapp.js'}.get(path,path[1:]))
            cache='private, max-age=86400' if kind in ('image/jpeg','font/ttf') else 'private, no-cache'
            extra.append(('ETag',etag))
            if env.get('HTTP_IF_NONE_MATCH')==etag:status,data='304 Not Modified',b''
        if len(data)>1100 and kind not in ('image/jpeg','image/png') and not (isinstance(value,dict) and (value.get('token') or value.get('session') or cookies)):
            extra.append(('Vary','Accept-Encoding'))
            if 'gzip' in env.get('HTTP_ACCEPT_ENCODING',''):
                data=compressed(path[1:]) if path in ('/customer41.js','/customer41.css','/Inter.ttf','/publicbase41.css','/view34.css','/view34.js') else gzip.compress(data,compresslevel=2)
                extra.append(('Content-Encoding','gzip'))
        audience40.record(env,int(status[:3]))
        connect="connect-src 'self'" + (" http://127.0.0.1:8766" if not gateway.secure and not env.get('crease.private') else '')
        start(status,extra+[('Content-Type',kind+'; charset=utf-8'),('Cache-Control',cache),
          ('X-Content-Type-Options','nosniff'),('Referrer-Policy','no-referrer'),
          ('Content-Security-Policy',"default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'; form-action 'self'; worker-src 'none'; "+connect)])
        return [data]
    env['crease.match54']=('server','surface')
    path=env['PATH_INFO']
    try:
        if not surface41.gateway(gateway,env):return respond('403 Forbidden',{})
    except (ValueError,TypeError,sqlite3.Error):return respond('403 Forbidden',{})
    external=env['crease.external']
    private=env['crease.private']
    env['crease.match54']=('server','plan')
    if external and not env.get('crease.plan'):return respond('403 Forbidden',{})
    if external and path=='/push/roanuz':
        import rz_push72
        return rz_push72.handle(env,respond)
    if external and path=='/api/payments/notify':
        if not env.get('crease.site',{}).get('payments'):return respond('403 Forbidden',{})
        return accounts40.notify(env,respond)
    env['crease.match54']=('server','headers')
    if not private and env.get('HTTP_AUTHORIZATION'):return respond('403 Forbidden',{})
    if path in ('/play','/api/play/v1') or path.startswith('/play/'):
        import playroute
        return playroute.handle(sys.modules[__name__],env,respond)
    if env['REQUEST_METHOD']=='GET':
        if path.startswith('/guest/ui50/') or path=='/favicon.ico':
            import style50
            return style50.asset(env,start)
        return surface41.page(sys.modules[__name__],env,respond)
    if env['REQUEST_METHOD']!='POST':return respond('404 Not Found',{})
    if path not in ('/api/beta','/api','/api/matches','/api/visit'):
        if not private or path not in ('/api/activation','/api/owner-password','/api/browser48','/api/desk','/api/assistant','/api/shield41','/api/arena','/api/providers43'):
            return respond('403 Forbidden',{})
    if not web and private and not env.get('HTTP_AUTHORIZATION') and path!='/api/owner-password':return respond('401 Unauthorized',{})
    if (not web and not (private and path=='/api' and env.get('HTTP_AUTHORIZATION'))) or env.get('QUERY_STRING'):
        return respond('403 Forbidden',{})
    env['crease.match54']=('server','origin')
    if web and (env.get('HTTP_ORIGIN')!=('https://'+gateway.beta_host if external else ORIGIN) or env.get('CONTENT_TYPE','').split(';')[0].lower()!='application/json'):
        return respond('403 Forbidden',{'error':'Invalid request origin or type'})
    if env.get('HTTP_SEC_FETCH_SITE')=='cross-site':return respond('403 Forbidden',{})
    now=time.monotonic()
    if path=='/api/visit':
        if not web or env.get('HTTP_AUTHORIZATION') or env.get('QUERY_STRING'):return respond('403 Forbidden',{})
        with lock:
            if not membership.limit(requests,now,1600):return respond('429 Too Many Requests',{})
        try:
            q=json.loads(env['wsgi.input'].read(513),object_pairs_hook=membership.no_duplicates)
            return respond('200 OK',audience40.visit(q,env,cookies,gateway.secure))
        except (ValueError,KeyError,TypeError,sqlite3.Error,RecursionError):return respond('400 Bad Request',{})
    if path=='/api/beta':return surface41.member(sys.modules[__name__],env,respond,cookies)
    if path in ('/api/owner-password','/api/browser48'):
        with lock:
            if not membership.limit(requests,now,1600):
                return respond('429 Too Many Requests',{'error':'Please pause requests'})
        if path=='/api/browser48':
            import browser48
            return browser48.login(sys.modules[__name__],env,respond,cookies)
        return password_request(env,respond,cookies)
    with lock:
        if not membership.limit(requests,now,1600):return respond('429 Too Many Requests',{'error':'Please pause requests'})
        env['crease.match54']=('server','session')
        token=membership.session_key(env,gateway.secure)
        if now-last_sweep>=15:
            last_sweep=now
            for k in list(browser_sessions):
                if k not in sessions:browser_sessions.pop(k,None)
            for k in list(sessions):
                if sessions[k][1]<=now or (k not in trusted_local and active_until.get(k,now+1)<=now):
                    del sessions[k];per_session.pop(k,None);active_until.pop(k,None)
        sid=core.digest(token)
        if sid in sessions and (sessions[sid][1]<=now or idle_expired(sid,env,now)):
            sessions.pop(sid,None);per_session.pop(sid,None);active_until.pop(sid,None)
        if sid in sessions:
            if not membership.limit(per_session.setdefault(sid,deque()),now,300):
                return respond('429 Too Many Requests',{'error':'Session request limit reached'})
            active_until[sid]=now+1800
        else:
            if private and not token and 'crease_local=' in env.get('HTTP_COOKIE',''):return respond('403 Forbidden',{})
            if not env.get('HTTP_AUTHORIZATION') or not token:return respond('401 Unauthorized',{})
            while mistakes and mistakes[0]<=now-60:mistakes.popleft()
            if len(mistakes)>=20:return respond('429 Too Many Requests',{'error':'Wait before trying again'})
        identity=sessions.get(sid,(sid,))[0]
    env['crease.match54']=('server','role')
    if not private and not identity.startswith('b:'):return respond('403 Forbidden',{})
    if private and identity.startswith('b:'):return respond('403 Forbidden',{})
    if identity==sid:
        if path!='/api':return respond('403 Forbidden',{})
        ticket=shield41.begin(env,'owner')
        ok=False
        try:
            with core.db()as c:
                row=c.execute("select role from users where token=?",(identity,)).fetchone()
                if not row:return respond('401 Unauthorized',{})
                if row[0]=='owner':shield41.factor(env)
                elif row[0]!='viewer':return respond('403 Forbidden',{})
                ok=True
        finally:shield41.finish(ticket,ok)
    if identity.startswith('b:'):
        env['crease.match54']=('server','same_origin')
        if not web or env.get('HTTP_AUTHORIZATION') or env.get('QUERY_STRING') or env.get('HTTP_SEC_FETCH_SITE','same-origin')!='same-origin':
            return respond('403 Forbidden',{})
        import guest44,health47
        env['crease.match54']=('beta23','approval_or_generation')
        with health47.timing('Member check'),guest44._reader() as c:
            person=beta23.who(c,identity)
            if not person:return respond('401 Unauthorized',{})
            env['crease.account']=person['id']
            activity=c.execute('select activity from account40 where id=?',(person['id'],)).fetchone()
            flags=beta23.policy(c)
        if activity and (not activity[0] or activity[0]<time.time()-300):
            with core.db() as c:accounts40.touch(c,person['id'])
        try:
            env['crease.match54']=('server','payload')
            q=json.loads(env['wsgi.input'].read(4097),object_pairs_hook=membership.no_duplicates)
            if path=='/api' and isinstance(q,dict) and q.get('op')=='appearance50':
                if env.get('crease.members44'):
                    import members44
                    if not members44.valid(env['crease.site']):return respond('403 Forbidden',{})
                import style50
                with core.db() as c:
                    if not beta23.who(c,identity):return respond('401 Unauthorized',{})
                    return respond('200 OK',style50.personal(c,'member-'+str(person['id']),q))
            if path=='/api' and q=={'op':'logout'}:
                with lock:
                    sessions.pop(sid,None);per_session.pop(sid,None);active_until.pop(sid,None)
                cookies.append(('Set-Cookie',membership.cookie(gateway.secure,'',0)))
                return respond('200 OK',{})
            if env.get('crease.members44'):
                import members44
                site=env['crease.site']
                env['crease.match54']=('members44','policy')
                if not members44.valid(site):return respond('403 Forbidden',{})
                # Reuse only a read-only handle for member read projections. Each
                # access decision is still rechecked, including after rendering.
                with guest44._reader() as c:
                    env['crease.match54']=('beta23','approval_or_generation')
                    person=beta23.who(c,identity)
                    if not person:return respond('401 Unauthorized',{})
                    if path=='/api' and q=={'op':'home'}:
                        d=accounts40.summary(c,person)
                        import connections62,hosting44
                        current=connections62.effective(hosting44.read()['policy'],c)
                        d.update(checkout=False,ads=False,members44=True,push43=False,live=bool(current.get('fixtures') and current.get('scores')),account=person['name'],
                                 tier='Premium' if d['premium'] else 'Free')
                        return respond('200 OK',d)
                    env['crease.match54']=('members44','action')
                    if path!='/api/matches' or not isinstance(q,dict):return respond('403 Forbidden',{})
                    kind=q.get('action')
                    label='Player profile' if kind in ('find54','profile54') else 'Replay' if kind in ('tour47','replay44') else 'Member match'
                    with health47.timing(label):
                        data=members44.answer(c,person,q,site,trace=env)
                    if not data:return respond('403 Forbidden',{})
                    if not beta23.who(c,identity):
                        env['crease.match54']=('beta23','account_changed')
                        return respond('403 Forbidden',{})
                    if not members44.valid(site):
                        env['crease.match54']=('members44','policy_changed')
                        return respond('403 Forbidden',{})
                    return respond('200 OK',data)
            if path=='/api' and q=={'op':'home'}:
                with core.db()as c:
                    plan=accounts40.summary(c,person)
                    if not plan['premium']:plan['ads']=audience40.get(c,'sponsor',False)
                return respond('200 OK',dict(account=person['name'],push43=bool(stream43.GLOBAL),live=flags['live'],tier='Premium'if plan['premium']else 'Free',**plan))
            if path=='/api/matches' and isinstance(q,dict):
                import public20,timing42
                if q.get('action')=='paint' and flags['live']:
                    timing42.acknowledge(sid,q.get('ref'))
                    return respond('200 OK',{})
                if not flags['live'] or q.get('action')!='matchCentre':
                    env['crease.match54']=('server','live_disabled' if not flags['live'] else 'request')
                    return respond('403 Forbidden',{})
                with core.db()as c:access=accounts40.access(c,person,q.get('fixture'))
                out=stream43.matches(q,flags,access)
                with core.db() as c:
                    if not beta23.who(c,identity):
                        env['crease.match54']=('beta23','account_changed')
                        return respond('403 Forbidden',{})
                    if flags!=beta23.policy(c):
                        env['crease.match54']=('server','policy_changed')
                        return respond('403 Forbidden',{})
                    accounts40.restrict(c,person,out,q)
                if env.get('HTTP_X_CREASE_MEASURE')=='yes':
                    timing42.offer(sid,out)
                return respond('200 OK',out)
            return respond('403 Forbidden',{})
        except PermissionError:return respond('403 Forbidden',{})
        except (KeyError,TypeError,ValueError,RecursionError,OverflowError,AttributeError):
            return respond('400 Bad Request',{})
    if path in ('/api/activation','/api/matches','/api/desk','/api/assistant','/api/shield41','/api/arena','/api/providers43'):
        # Account keys and launch links are for login. Only an established browser session may manage secrets.
        if (not web or env.get('HTTP_AUTHORIZATION') or env.get('QUERY_STRING') or
                env.get('HTTP_SEC_FETCH_SITE','same-origin')!='same-origin'):
            return respond('403 Forbidden',{'error':'Use the owner setup page.'})
        with lock:
            if sid not in sessions or sessions[sid][0]!=identity:
                return respond('401 Unauthorized',{'error':'Sign in again.'})
        with core.db() as c:
            if not c.execute("select 1 from users where token=? and role='owner'",(identity,)).fetchone():
                return respond('403 Forbidden',{'error':'Owner access required.'})
        if path=='/api/providers43':
            import providers43
            return providers43.handle(env,respond)
        if path=='/api/arena':
            import arena42
            return arena42.handle(env,respond)
        if path in ('/api/assistant','/api/shield41'):return surface41.control(env,respond)
        if path=='/api/desk':
            import desk40
            return desk40.handle(env,respond,gateway)
        if path=='/api/matches':
            try:
                import public20
                raw=env['wsgi.input'].read(4097)
                if len(raw)>4096:return respond('413 Payload Too Large',{})
                q=json.loads(raw,object_pairs_hook=membership.no_duplicates)
                if type(q)!=dict:raise ValueError()
                return respond('200 OK',public20.handle(q,owner=True))
            except (ValueError,TypeError,RecursionError,KeyError,AttributeError,OverflowError):
                return respond('400 Bad Request',{'error':'Invalid match request.'})
            except Exception:
                logging.exception('Read-only match data unavailable')
                return respond('503 Service Unavailable',{'error':'Match data temporarily unavailable.'})
        import activation
        status,reply=activation.request(env,health)
        return respond(status,reply)
    try:
        raw=env['wsgi.input'].read(4097)
        if len(raw)>4096:return respond('413 Payload Too Large',{})
        q=json.loads(raw,object_pairs_hook=membership.no_duplicates)
        core.require(isinstance(q,dict) and all(
            type(v)==int if k in ('pos','stake','page','number','monthly_cents','daily_requests','viewer_simulator') else isinstance(v,str) and len(v)<={'competition':220,'link':600,'summary':320,'subject':90,'speaker':100,'fixture':250,'venue':120,'bowler':120}.get(k,80)
            for k,v in q.items()))
        with core.db() as c:
            read=q.get('op') in ('search','card','coverage','research','directory','profile','upcoming','audit')
            view=q.get('op','view')=='view'
            c.execute('begin' if read or view else 'begin immediate')
            if view and not c.execute('select 1 from matches m join predictions p using(id,pos) where m.id=?',(q.get('id','ipl24'),)).fetchone():
                c.rollback()
                c.execute('begin immediate')
            u=c.execute("select name,role from users where token=? and role in ('owner','viewer')",(identity,)).fetchone()
            if not u:
                with lock:mistakes.append(now)
                return respond('401 Unauthorized',{'error':'Access key required'})
            if q.get('op')=='logout':
                with lock:
                    sessions.pop(sid,None);per_session.pop(sid,None);active_until.pop(sid,None)
                if web and u['role']=='owner' and env.get('crease.browser'):
                    import browser48
                    browser48.logout()
                if web:cookies.append(('Set-Cookie',membership.cookie(gateway.secure,'',0,True)))
                return respond('200 OK',{})
            privileged=q.get('op') in CONTROL_OPS or q.get('panel') in ('Admin','Engines')
            if (privileged or q.get('op') in ('next','open')) and u['role']!='owner':
                return respond('403 Forbidden',{'error':'Owner access required.'})
            membership.check(c,u,q)
            if read:
                op=q['op']
                if op=='search':result=world.search(q)
                if op in ('directory','profile'):
                    import directory
                    result=directory.query(q) if op=='directory' else directory.profile(q)
                if op=='card':
                    import oversight
                    result=world.scorecard(q.get('game',''),q.get('number',1))
                    if not result['game']['reason']:
                        result['pre']=oversight.preview(dict(result['game'],teams=result['info']['teams']))
                if op=='upcoming':
                    import operations,oversight
                    page=q.get('page',0)
                    core.require(0<=page<100)
                    rows=operations.fixtures(core.DATA)
                    result=dict(items=oversight.upcoming(rows[page*20:page*20+20]),page=page,total=len(rows))
                if op=='audit':
                    import horizon_audit
                    result=dict(metrics=horizon_audit.metrics(c))
                if op=='coverage':result=world.coverage_page(q)
                if op=='research':result=dict(world.research(),ledger=audit.metrics(c))
                return respond('200 OK',result)
            invalidate=None
            if u['role']=='owner' and q.get('op') in ('access','rotate','revoke'):
                invalidate=c.execute("select token from users where name=? and role='viewer'",(q.get('name'),)).fetchone()
            if q.get('op')=='home':
                core.require(set(q)<={'op','panel'})
                result=dict(account=u['name'],owner=u['role']=='owner',tier=membership.check(c,u,q),panel='Home')
            else:result=core.action(c,u,q)
        if q.get('op') in ('news','condition'):
            import live_validation
            live_validation.publish(result['id'])
        if invalidate:
            with lock:
                for k,pair in list(sessions.items()):
                    if pair[0]==invalidate[0]:
                        sessions.pop(k,None);per_session.pop(k,None);active_until.pop(k,None)
        if identity==sid:
            with lock:
                session=new_session(identity,now)
            if web:cookies.append(('Set-Cookie',membership.cookie(gateway.secure,session,14400,True)))
            else:result['session']=session
        if q.get('op')=='home':return respond('200 OK',result)
        import operations
        panel=q.get('panel','')
        if not panel:result['fixtures']=operations.fixtures(core.DATA)
        if result['owner'] and panel=='Admin':
            import source_health
            result['health']=dict(health,distribution43=stream43.status(),resources=operations.health(core.DATA),sourceStats=source_health.report(core.DATA,time.time()))
        import evidence
        if panel in ('','Sources','Intelligence','Admin'):
            import sports_news
            result['evidence']=evidence.read(core.DATA,result['id'])[:150] if result['status']=='Live' else []
            if panel=='Sources':
                result['reliability']=sports_news.reliability(result['newsBoard'])
                for r in result['evidence']:
                    r.update(sports_news.triage(r['title']))
                    import contextual
                    r['review']=contextual.suggest(r['title'])
            else:result['modules']=intelligence.status(result)
        if not privileged:
            for field in ('settings','usage','backupProof','access','users','audit','predictionLog',
                          'size','chain','health','token','conditionTraining'):
                result.pop(field,None)
        return respond('200 OK',result)
    except membership.Denied as e:return respond('403 Forbidden',{'error':str(e)})
    except (RecursionError,UnicodeError):return respond('400 Bad Request',{'error':'Invalid encoding or structure'})
    except sqlite3.IntegrityError:return respond('409 Conflict',{'error':'Already recorded'})
    except KeyError:return respond('400 Bad Request',{'error':'Missing field'})
    except ValueError as e:return respond('400 Bad Request',{'error':str(e)[:120]})
    except Exception:
        logging.exception('Request failed')
        return respond('500 Server Error',{'error':'Service error. Check local log.'})

if __name__=='__main__':
    import runtime47
    runtime47.verify()
    import github44
    update_pending = github44.before_workers()
    if gateway.beta_host:
        # Bind the owned SSE socket before the proxy can forward subscriber cookies.
        stream43.start(sys.modules[__name__])
    with gateway.service():
        core.init()
        github44.verify_startup()
        if not update_pending:
            threading.Thread(target=github44.monitor,daemon=True).start()
        with core.db()as db43:stream43.init(db43)
        if not gateway.beta_host:
            stream43.start(sys.modules[__name__])
            if gateway.secure:
                import hosting44
                threading.Thread(target=hosting44.monitor,args=(gateway,),daemon=True).start()
        from logging.handlers import RotatingFileHandler
        logging.basicConfig(handlers=[RotatingFileHandler(DATA/'server.log',maxBytes=2000000,backupCount=3)],level=logging.INFO,format='%(asctime)s %(levelname)s %(message)s')
        if not update_pending:
            import maintenance,live_validation
            threading.Thread(target=live_validation.monitor,daemon=True).start()
            threading.Thread(target=maintenance.monitor,args=(health,),daemon=True).start()
            threading.Thread(target=worker.monitor,args=(health,),daemon=True).start()
            threading.Thread(target=monitor,daemon=True).start()
        if '--silent' not in sys.argv:
            def open_private():
                if gateway.ready(timeout=8):webbrowser.open(ORIGIN+'/')
            threading.Thread(target=open_private,daemon=True).start()
        print('Crease running at',ORIGIN,flush=True)
        with audience40.request_journal():
            import health47
            serve(app,host='127.0.0.1',port=tls_settings.INTERNAL,max_request_body_size=491521,threads=health47.THREADS,connection_limit=256,channel_timeout=30,max_request_header_size=16384)
    
