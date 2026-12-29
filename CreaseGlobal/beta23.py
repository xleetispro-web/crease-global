"""Approved accounts never receive a legacy key. Identity includes a revocation generation."""
import re,secrets,time,json,threading,sqlite3
from collections import deque
import core,owner_password as pw,membership,public35,accounts40
attempts=deque()
serial=threading.Lock()
def init(c):
    public35.init(c)
    c.execute("""create table if not exists beta_accounts(id integer primary key autoincrement,name text,email text unique,salt text,verifier text,state text,joined real,last real,generation integer default 1)""")
    c.execute("create table if not exists beta_codes(email text primary key,purpose text,proof text,expires real)")
    c.execute("create table if not exists beta_policy(k integer primary key,capacity integer,auto integer,live integer,weather integer,experimental integer)")
    c.execute("insert or ignore into beta_policy values(1,5,0,0,0,0)")
    c.execute("create table if not exists beta_events(at real,account integer,event text)")
    accounts40.init(c)
def policy(c):
    x=c.execute("select capacity,auto,live,weather,experimental from beta_policy where k=1").fetchone()
    return dict(zip(('capacity','auto','live','weather','experimental'),[x[0],*map(bool,x[1:])]))
def check(v):
    if not v:raise ValueError()
def who(c,identity):
    if not identity.startswith('b:'):return None
    _,i,g=identity.split(':')
    return c.execute("select * from beta_accounts where id=? and generation=? and state='Approved'",(int(i),int(g))).fetchone()
def key(r):return 'b:%s:%s'%(r['id'],r['generation'])
def email(x):
    e=x.strip().lower()
    check(len(e)<=200 and re.fullmatch(r"[a-z0-9._+'-]+@[a-z0-9-]+(?:\.[a-z0-9-]+)+",e))
    return e
def name(x):
    x=' '.join(x.split())
    check(2<=len(x)<=60 and all(a.isalpha() or a in " .'-" for a in x))
    return x
def hashpw(x):
    x=pw.normalize(x)
    check(15<=len(x)<=128 and x.isprintable() and len(set(x))>=5 and x.lower() not in ('password123456789','12345678901234567890'))
    salt=secrets.token_hex(16)
    return salt,pw.derive(x,salt)
def right(r,x):
    result=pw.derive(pw.normalize(x),r['salt'] if r else '00'*16)
    return bool(r and secrets.compare_digest(result,r['verifier']))
def take(c,e,p,code):
    r=c.execute('select proof from beta_codes where email=? and purpose=? and expires>?',(e,p,time.time())).fetchone()
    check(r and secrets.compare_digest(r[0],core.digest(code)))
    c.execute('delete from beta_codes where email=?',(e,))
def seat(c,mail=None,gateway=None):
    import members44
    cap=mail['seats'] if mail else (members44.seats(gateway) or policy(c)['capacity'])
    check(c.execute("select count(*) from beta_accounts where state='Approved'").fetchone()[0]<cap)
def log(c,i,op):
    c.execute('insert into beta_events values(?,?,?)',(time.time(),i,op))
def manage(c,q,gateway=None):
    op=q['op']
    if op=='users':
        return dict(policy=policy(c),users=[dict(r) for r in c.execute('select id,name,email,state,joined,last from beta_accounts order by id desc')],
            audit=[dict(r) for r in c.execute('select * from beta_events order by rowid desc limit 20')],
            codes=[dict(r) for r in c.execute('select email,purpose,expires from beta_codes where expires>?',(time.time(),))])
    if op=='policy':
        check(type(q['capacity'])==int and 1<=q['capacity']<=25 and q['capacity']>=c.execute("select count(*) from beta_accounts a left join account40 b using(id) where a.state='Approved' and b.verified is null").fetchone()[0])
        flags=[q[k] for k in ('auto','live','weather','experimental')]
        check(all(type(x)==bool for x in flags) and q['confirm'] is True)
        c.execute('update beta_policy set capacity=?,auto=?,live=?,weather=?,experimental=? where k=1',(q['capacity'],*flags))
        log(c,0,'Policy '+str(flags)+' cap '+str(q['capacity']))
        return {}
    if op in ('invite','cancel'):
        e=email(q['email'])
        if op=='cancel':
            c.execute('delete from beta_codes where email=?',(e,))
            log(c,0,'Cancelled code')
            return {}
        check(not c.execute('select 1 from beta_accounts where email=?',(e,)).fetchone())
        i=0
    else:
        i=q['id']
        check(type(i)==int)
        r=c.execute('select * from beta_accounts where id=?',(i,)).fetchone()
        check(r)
        e=r['email']
    if op in ('invite','recover'):
        if op=='recover':check(r['state']=='Approved' and not accounts40.verified(c,i))
        code=secrets.token_urlsafe(32)
        c.execute('insert or replace into beta_codes values(?,?,?,?)',(e,op,core.digest(code),time.time()+(900 if i else 86400)))
        log(c,i,op)
        return dict(token=code)
    if op=='erase':
        check(r['state'] in ('Suspended','Blocked','Declined','Delete requested'))
        accounts40.erase(c,i)
        c.execute('delete from beta_accounts where id=?',(i,))
    else:
        state={'approve':'Approved','restore':'Approved','suspend':'Suspended','block':'Blocked','decline':'Declined','revoke':r['state']}[op]
        if op=='approve':check(r['state']=='Pending')
        if op=='decline':check(r['state']=='Pending')
        if op=='restore':check(r['state'] in ('Suspended','Blocked','Declined'))
        if state=='Approved' and r['state']!='Approved':
            seat(c,public35.settings(gateway) if accounts40.verified(c,i) else None,gateway)
        c.execute('update beta_accounts set state=?,generation=generation+1 where id=?',(state,i))
    c.execute('delete from beta_codes where email=?',(e,))
    log(c,i,op)
    return {}
def member(c,q,r,mail=None,env=None):
    if env is None:env={}
    op=q['op']
    def fields(s):
        check(set(q)=={'op',*s.split()} and all(isinstance(v,str) and len(v)<=256 for v in q.values()))
    if op in ('signup','login','reset'):
        fields(dict(signup='name email password code',login='email password',reset='email password code')[op])
        e=email(q['email'])
        u=c.execute('select * from beta_accounts where email=?',(e,)).fetchone()
        cohort=env.get('crease.members44')
        instant=bool(cohort and cohort['mode']=='instant' and cohort['registration']
                     and env.get('crease.external') and not mail)
        if op=='signup':
            import members44
            limit=mail['seats'] if mail else (members44.CAP if cohort else 100)
            if cohort:
                check(not q['code'] or mail)
                check(c.execute("select count(*) from beta_accounts where state in ('Approved','Pending')").fetchone()[0]<min(members44.CAP,limit))
            else:check(c.execute('select count(*) from beta_accounts').fetchone()[0]<limit)
            n=name(q['name'])
            salt,h=hashpw(q['password'])
            state='Pending'
            if instant:
                check(not u)
                state='Approved'
            elif mail:
                take(c,e,'mail-signup',q['code'])
                state='Approved'
            elif q['code']:
                take(c,e,'invite',q['code'])
                if policy(c)['auto']:seat(c);state='Approved'
            if not u:
                i=c.execute('insert into beta_accounts(name,email,salt,verifier,state,joined) values(?,?,?,?,?,?)',(n,e,salt,h,state,time.time())).lastrowid
                accounts40.registered(c,i,bool(mail),env)
                env['crease.registered']=True
                log(c,i,state)
                if instant:
                    env['crease.account']=i
                    c.execute('update beta_accounts set last=? where id=?',(time.time(),i))
                    accounts40.login(c,env,i,'Login')
                    log(c,i,'Instant free signup')
                    return dict(signedIn=True),key(c.execute('select * from beta_accounts where id=?',(i,)).fetchone())
            return {},None
        if op=='login':
            check(right(u,q['password']))
            if u['state']=='Pending' and instant:
                # A correct password is mandatory. No verification or paid access is granted.
                import members44
                since=cohort.get('pending_since')
                i=u['id']
                check(since and 0<since<=u['joined']<=cohort['at'])
                check(not accounts40.verified(c,i) and not accounts40.endrow(c,i,time.time()))
                check(not c.execute('select 1 from orders40 where account=?',(i,)).fetchone())
                check(c.execute("select count(*) from beta_accounts where state='Approved'").fetchone()[0]<members44.CAP)
                check(c.execute("update beta_accounts set state='Approved',generation=generation+1 where id=? and generation=? and state='Pending'",
                                (i,u['generation'])).rowcount==1)
                c.execute('delete from beta_codes where email=?',(e,))
                log(c,i,'First free sign-in')
                u=c.execute('select * from beta_accounts where id=?',(i,)).fetchone()
            check(u['state']=='Approved')
            c.execute('update beta_accounts set last=? where id=?',(time.time(),u['id']))
            accounts40.login(c,env,u['id'],'Login')
            accounts40.touch(c,u['id'])
            env['crease.account']=u['id']
            return {},key(u)
        take(c,e,'mail-reset' if mail else 'recover',q['code'])
        check(u and u['state']=='Approved' and (mail or not accounts40.verified(c,u['id'])))
        r=u
    else:
        check(r)
        if op=='profile':return accounts40.profile(c,r),None
        if op=='rename':
            fields('name')
            c.execute('update beta_accounts set name=? where id=?',(name(q['name']),r['id']))
            log(c,r['id'],'Rename')
            return {},None
        fields('current password' if op=='change' else 'current')
        check(right(r,q['current']))
    i=r['id']
    if op=='delete':
        c.execute("update beta_accounts set state='Delete requested',generation=generation+1 where id=?",(i,))
    else:
        check(op in ('change','reset'))
        check(not right(r,q['password']))
        c.execute('update beta_accounts set salt=?,verifier=?,generation=generation+1 where id=?',(*hashpw(q['password']),i))
        if op=='reset' and mail:
            c.execute('update account40 set verified=coalesce(verified,?) where id=?',(time.time(),i))
    c.execute('delete from beta_codes where email=?',(r['email'],))
    log(c,i,op)
    return {},None

def handle(server,env,respond,cookies):
    if env.get('HTTP_X_CREASE_CLIENT')!='web' or env.get('HTTP_AUTHORIZATION') or env.get('QUERY_STRING') or env.get('HTTP_SEC_FETCH_SITE','same-origin')!='same-origin':
        return respond('403 Forbidden',{})
    try:
        raw=env['wsgi.input'].read(8193)
        check(len(raw)<=8192)
        q=json.loads(raw,object_pairs_hook=membership.no_duplicates)
        op=q['op']
        check(isinstance(op,str))
        sid=core.digest(membership.session_key(env,server.gateway.secure))
        with serial:
            now=time.monotonic()
            with server.lock:
                pair=server.sessions.get(sid)
                ident=pair[0] if pair and pair[1]>now and (server.active_until.get(sid,0)>now or (hasattr(server,'local_idle') and server.local_idle(sid,env))) else ''
                if not membership.limit(server.requests,now,1600):return respond('429 Too Many Requests',{})
                if ident:
                    if not membership.limit(server.per_session.setdefault(sid,deque()),now,300):
                        return respond('429 Too Many Requests',{})
                    server.active_until[sid]=now+1800
            if op in ('signup','login','reset','change','delete','mail35','cancel40','checkout40') and not membership.limit(attempts,now,24):
                return respond('429 Too Many Requests',dict(error='Wait a minute before retrying.'))
            with core.db() as c:
                if ident and env.get('crease.private',False)==ident.startswith('b:'):return respond('403 Forbidden',{})
                owner=bool(env.get('crease.private') and not env.get('crease.external') and ident and c.execute("select 1 from users where role='owner' and token=?",(ident,)).fetchone())
                r=who(c,ident)
                if r:
                    env['crease.account']=r['id']
                    accounts40.touch(c,r['id'])
                    c.commit()
                cfg=public35.settings(server.gateway) if env.get('crease.external') else None
                cohort=env.get('crease.members44')
                if cohort:
                    import members44
                    if op not in members44.OPS:return respond('403 Forbidden',{})
                    if (cohort['mode']=='mail')!=bool(cfg) or (not cfg and (core.DATA/'mail35.dpapi').exists()):
                        return respond('503 Service Unavailable',{})
                    if op=='unlock40':
                        p=env['crease.site']
                        if not (p.get('scores') and p.get('forecasts') and p.get('fixtures')):return respond('403 Forbidden',{})
                        view=members44.answer(c,r,dict(action='matchCentre',fixture=q.get('fixture')),p) if r else None
                        if not view or not (view['match'].get('locked') or view['access']['allowed']):return respond('403 Forbidden',{})
                if op=='policy35':return respond('200 OK',dict(mail35=bool(cfg),instant=bool(cohort and cohort['mode']=='instant'),
                    registration=bool(env.get('crease.site',{}).get('registration'))))
                if op in ('signup','login','reset','mail35') and cfg:
                    peer=accounts40.peer(env)
                    e=email(q['email'])
                    ok=public35.allow(c,'mail' if op=='mail35' else 'identity',e,peer)
                    if op=='mail35':
                        check(set(q)=={'op','purpose','email'} and q['purpose'] in ('signup','reset'))
                        if ok:public35.mail(c,cfg,e,q['purpose'])
                        return respond('200 OK',dict(ok=True))
                    if not ok:return respond('429 Too Many Requests',{})
                if op=='mail35':return respond('403 Forbidden',{})
                if op in ('signup','login','reset','profile','change','delete','rename'):
                    if not r and op not in ('signup','login','reset'):return respond('403 Forbidden',{})
                    try:
                        result,login=member(c,q,r,cfg,env)
                        if cohort and op=='profile':result['checkout']=False
                    except ValueError:
                        if op=='login':
                            c.rollback()
                            e=email(q.get('email',''))
                            u=c.execute('select id from beta_accounts where email=?',(e,)).fetchone()
                            accounts40.login(c,env,u[0] if u else None,'Failed')
                            c.commit()
                        raise
                    c.commit()
                    if env.get('crease.registered'):
                        import audience40
                        audience40.convert(env,server.gateway.secure)
                    if login:
                        with server.lock:
                            session=server.new_session(login,time.monotonic())
                        cookies.append(('Set-Cookie',membership.cookie(server.gateway.secure,session,14400)))
                elif op in ('unlock40','cancel40','checkout40'):
                    if not r:return respond('403 Forbidden',{})
                    if op=='unlock40':
                        check(set(q)=={'op','fixture'})
                        try:result=accounts40.unlock(c,r,q['fixture'],member_site=env['crease.site'] if cohort else None)
                        except ValueError:
                            c.rollback()
                            return respond('400 Bad Request',dict(error='Check eligibility or remaining free matches.'))
                    elif op=='cancel40':
                        check(set(q)=={'op','current'} and right(r,q['current']))
                        result=accounts40.cancel(c,r)
                    else:
                        check(set(q)=={'op'} and cfg and policy(c)['live'] and accounts40.verified(c,r['id']))
                        purchase=r
                elif not owner:return respond('403 Forbidden',{})
                elif op=='users40':result=accounts40.users(c,q,server.gateway)
                elif op=='manage40':result=accounts40.manage(c,q,server.gateway)
                elif op=='gating44':
                    import gating44,channels44
                    result=gating44.summary(c,core.DATA)
                    result['paused']=channels44.paused('gating44')
                elif op=='hosting44':
                    import hosting44
                    if q.get('action','status')!='status':accounts40.reauth(c,q.get('current'))
                    result=None
                elif op=='source44':
                    import activation_sources,rss_live
                    accounts40.reauth(c,q.get('current'))
                    kind,name,action=q['kind'],q['name'],q['action']
                    check(q.get('confirm') is True)
                    if kind=='rss' and action=='remove':
                        rss_live.remove44(name)
                        message='Preferences removed'
                    elif action=='check':
                        check(kind in ('news','commentary','weather') and type(name)is str and activation_sources.NAME.fullmatch(name))
                        message='Policy check requested'
                    else:
                        message=activation_sources.manage44(core.DATA,kind,name,action,q.get('key',''))
                    log(c,0,action+' '+kind+' '+name)
                    result=dict(message=message)
                elif op=='budget47':
                    import live_costs,providers43
                    accounts40.reauth(c,q.get('current'))
                    check(q.get('confirm') is True)
                    c.execute('begin immediate')
                    check(q['month']==live_costs.month(time.time()))
                    providers43.init(c)
                    providers43.ceiling(c,q)
                    c.execute('update live_controls set target=?',(live_costs.check(q['target'],50,10000),))
                    log(c,0,'Monthly cap '+str(q['cap'])+' INR, alert '+str(q['alert'])+'%')
                    result={'ok':True}
                elif op in ('channels44','hold44','manage44'):
                    import channels44
                    if op!='channels44':
                        accounts40.reauth(c,q.get('current'))
                    result=channels44.control(q)
                    if op=='channels44':
                        import activation_sources,rss_live
                        import runtime47,pipeline47
                        result['pipeline']=pipeline47.status(c,time.time())
                        result['runtime']=runtime47.report()
                        result['resources']=channels44.resources()
                        import activation,meteo_live
                        result['venues']=list(meteo_live.CATALOG)
                        result['keys']={n:activation.key_state(core.DATA,n) for n in (*activation.NAMES,'gemini')}
                        status=activation_sources.status(core.DATA)
                        result['sources']=[dict(item,kind=k) for k,v in status.items() for item in v['items'] if item['name']]
                        with rss_live.LOCK:
                            result['sources']+=[dict(kind='rss',name=k,ids=[],enabled=v.get('enabled')) for k,v in
                                activation_sources.read(core.DATA/'reader-rss.json').items() if k in rss_live.SOURCES]
                    if op!='channels44':
                        log(c,0,result['history'][-1]['action']+' '+q['channel'])
                elif op=='github44':
                    import github44
                    if q.get('action')=='status':
                        result=github44.report()
                        import history53
                        try:result['history53']=history53.rows(core.ROOT,result)
                        except (ValueError,OSError,KeyError,TypeError):result['history53']=[]
                    elif q.get('action')=='check':
                        check(set(q)=={'op','action'})
                        result=github44.command(q)
                    else:
                        accounts40.reauth(c,q.get('current'))
                        result=github44.command(q)
                        log(c,0,'GitHub release '+q['action'])
                elif op in ('updates31','deploy31'):
                    import release31
                    if op=='deploy31':
                        check(set(q)<={'op','approval','current'} and type(q['approval'])is str)
                        accounts40.legacy_guard(c,q)
                        release31.request(core.ROOT,q['approval'])
                        log(c,0,'Software change requested')
                    else:check(set(q)=={'op'})
                    try:result=release31.report(core.ROOT)
                    except (ValueError,OSError,sqlite3.Error,KeyError):
                        if op!='updates31':raise
                        import shutil
                        result=dict(ok=False,installed='Unverified',status='Check the package manifest and installation database',
                                    history=[],free=shutil.disk_usage(core.ROOT).free//1048576)
                elif op=='players33':
                    import players33
                    check(all(type(v)==str for v in q.values()))
                    result=players33.report(q)
                elif op=='control39':
                    import control39
                    result=control39.lookup(q)
                elif op=='time38':
                    import owner38
                    result=owner38.lookup(q)
                elif op=='training':
                    import feedback28
                    result=feedback28.report(c,core.DATA,q)
                elif op=='components':
                    import components23
                    result=components23.report(q)
                elif op=='pitch':
                    import pitch23
                    result=pitch23.report(q)
                elif op in ('sessions','security40'):
                    if op=='security40':check(set(q)=={'op'})
                    if q.get('end') is True:
                        accounts40.legacy_guard(c,q)
                        log(c,0,'Revoke other owner sessions')
                    with server.lock:
                        ids=[k for k,p in server.sessions.items() if p[0]==ident and k!=sid and p[1]>now and server.active_until.get(k,0)>now]
                        if q.get('end') is True:
                            for k in ids:
                                server.sessions.pop(k,None);server.per_session.pop(k,None);server.active_until.pop(k,None)
                            ids=[]
                    result=accounts40.security(c,len(ids)) if op=='security40' else dict(others=len(ids))
                else:
                    if op!='users':
                        accounts40.legacy_guard(c,q)
                        if accounts40.configured(c) and op in ('erase','suspend','decline','block','revoke'):check(q.get('confirm')is True)
                    result=manage(c,q,server.gateway)
        # Slow provider IO never holds the auth mutex or the session lock.
        if op=='hosting44':
            try:result=hosting44.manage(server.gateway,q)
            except (OSError,ValueError) as exc:
                if q.get('action')!='publishGuest':raise
                note=str(exc)
                if not note.startswith(('Port 80 ','Port 443 ','Close the current','Select a local','Keep the current','Enable one verified','DNS does','Verify written','Forecasts require','Choose a future','Launch from the')):
                    note='Check the dedicated IP, public DNS, local HTTPS profile and Caddy verification. No new listener was approved.'
                return respond('400 Bad Request',dict(error=note))
            if result['action']!='status':
                with core.db() as c:log(c,0,'Hosting '+result['action'])
        if op=='source44' and action=='check':
            result=dict(message=activation_sources.manage44(core.DATA,kind,name,action))
        if op=='checkout40':
            with core.db()as c:
                result=accounts40.checkout(c,purchase,server.gateway)
        return respond('200 OK',result)
    except (ValueError,KeyError,TypeError,UnicodeError,OverflowError,RecursionError,AttributeError):
        if env.get('crease.members44'):return respond('400 Bad Request',dict(error='Check the details and try again.'))
        return respond('400 Bad Request',dict(error='Check your details, approval, code expiry and beta capacity.'))
    except Exception:return respond('503 Service Unavailable',dict(error='Temporarily unavailable.'))
