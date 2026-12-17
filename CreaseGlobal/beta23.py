"""Approved accounts never receive a legacy key. Identity includes a revocation generation."""
import re,secrets,time,json,threading
from collections import deque
import core,owner_password as pw,membership,public35
attempts=deque()
serial=threading.Lock()
def init(c):
    public35.init(c)
    c.execute("""create table if not exists beta_accounts(id integer primary key autoincrement,name text,email text unique,salt text,verifier text,state text,joined real,last real,generation integer default 1)""")
    c.execute("create table if not exists beta_codes(email text primary key,purpose text,proof text,expires real)")
    c.execute("create table if not exists beta_policy(k integer primary key,capacity integer,auto integer,live integer,weather integer,experimental integer)")
    c.execute("insert or ignore into beta_policy values(1,5,0,0,0,0)")
    c.execute("create table if not exists beta_events(at real,account integer,event text)")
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
def seat(c):
    check(c.execute("select count(*) from beta_accounts where state='Approved'").fetchone()[0]<policy(c)['capacity'])
def log(c,i,op):
    c.execute('insert into beta_events values(?,?,?)',(time.time(),i,op))
def manage(c,q):
    op=q['op']
    if op=='users':
        return dict(policy=policy(c),users=[dict(r) for r in c.execute('select id,name,email,state,joined,last from beta_accounts order by id desc')],
            audit=[dict(r) for r in c.execute('select * from beta_events order by rowid desc limit 20')],
            codes=[dict(r) for r in c.execute('select email,purpose,expires from beta_codes where expires>?',(time.time(),))])
    if op=='policy':
        check(type(q['capacity'])==int and 1<=q['capacity']<=25 and q['capacity']>=c.execute("select count(*) from beta_accounts where state='Approved'").fetchone()[0])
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
        code=secrets.token_urlsafe(32)
        c.execute('insert or replace into beta_codes values(?,?,?,?)',(e,op,core.digest(code),time.time()+(900 if i else 86400)))
        log(c,i,op)
        return dict(token=code)
    if op=='erase':
        check(r['state'] in ('Suspended','Declined','Delete requested'))
        c.execute('delete from beta_accounts where id=?',(i,))
    else:
        state={'approve':'Approved','restore':'Approved','suspend':'Suspended','decline':'Declined','revoke':r['state']}[op]
        if state=='Approved' and r['state']!='Approved':seat(c)
        c.execute('update beta_accounts set state=?,generation=generation+1 where id=?',(state,i))
    c.execute('delete from beta_codes where email=?',(e,))
    log(c,i,op)
    return {}
def member(c,q,r,mail=None):
    op=q['op']
    def fields(s):
        check(set(q)=={'op',*s.split()} and all(isinstance(v,str) and len(v)<=256 for v in q.values()))
    if op in ('signup','login','reset'):
        fields(dict(signup='name email password code',login='email password',reset='email password code')[op])
        e=email(q['email'])
        u=c.execute('select * from beta_accounts where email=?',(e,)).fetchone()
        if op=='signup':
            check(c.execute('select count(*) from beta_accounts').fetchone()[0]<(mail['seats'] if mail else 100))
            n=name(q['name'])
            salt,h=hashpw(q['password'])
            state='Pending'
            if mail:
                take(c,e,'mail-signup',q['code'])
                state='Approved'
            elif q['code']:
                take(c,e,'invite',q['code'])
                if policy(c)['auto']:seat(c);state='Approved'
            if not u:
                i=c.execute('insert into beta_accounts(name,email,salt,verifier,state,joined) values(?,?,?,?,?,?)',(n,e,salt,h,state,time.time())).lastrowid
                log(c,i,state)
            return {},None
        if op=='login':
            check(right(u,q['password']) and u['state']=='Approved')
            c.execute('update beta_accounts set last=? where id=?',(time.time(),u['id']))
            return {},key(u)
        take(c,e,'mail-reset' if mail else 'recover',q['code'])
        check(u)
        r=u
    else:
        check(r)
        if op=='profile':return dict(name=r['name'],email=r['email']),None
        if op=='rename':
            fields('name')
            c.execute('update beta_accounts set name=? where id=?',(name(q['name']),r['id']))
            return {},None
        fields('current password' if op=='change' else 'current')
        check(right(r,q['current']))
    i=r['id']
    if op=='delete':
        c.execute("update beta_accounts set state='Delete requested',generation=generation+1 where id=?",(i,))
    else:
        check(op in ('change','reset'))
        c.execute('update beta_accounts set salt=?,verifier=?,generation=generation+1 where id=?',(*hashpw(q['password']),i))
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
                ident=pair[0] if pair and pair[1]>now and server.active_until.get(sid,0)>now else ''
                if not membership.limit(server.requests,now,1600):return respond('429 Too Many Requests',{})
            if op in ('signup','login','reset','change','delete','mail35') and not membership.limit(attempts,now,24):
                return respond('429 Too Many Requests',dict(error='Wait a minute before retrying.'))
            with core.db() as c:
                owner=bool(not env.get('crease.external') and ident and c.execute("select 1 from users where role='owner' and token=?",(ident,)).fetchone())
                r=who(c,ident)
                cfg=public35.settings(server.gateway) if env.get('crease.external') else None
                if op=='policy35':return respond('200 OK',dict(mail35=bool(cfg)))
                if op in ('signup','login','reset','mail35') and cfg:
                    peer=env.get('HTTP_X_CREASE_PEER','127.0.0.1')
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
                    result,login=member(c,q,r,cfg)
                    c.commit()
                    if login:
                        with server.lock:
                            session=server.new_session(login,time.monotonic())
                        cookies.append(('Set-Cookie',membership.cookie(server.gateway.secure,session,14400)))
                elif not owner:return respond('403 Forbidden',{})
                elif op in ('updates31','deploy31'):
                    import release31
                    if op=='deploy31':
                        check(set(q)=={'op','approval'} and type(q['approval'])is str)
                        release31.request(core.ROOT,q['approval'])
                    else:check(set(q)=={'op'})
                    result=release31.report(core.ROOT)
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
                elif op=='sessions':
                    with server.lock:
                        ids=[k for k,p in server.sessions.items() if p[0]==ident and k!=sid and p[1]>now and server.active_until.get(k,0)>now]
                        if q.get('end') is True:
                            for k in ids:
                                server.sessions.pop(k,None);server.per_session.pop(k,None);server.active_until.pop(k,None)
                            ids=[]
                    result=dict(others=len(ids))
                else:result=manage(c,q)
            return respond('200 OK',result)
    except (ValueError,KeyError,TypeError,UnicodeError,OverflowError,RecursionError,AttributeError):
        return respond('400 Bad Request',dict(error='Check your details, approval, code expiry and beta capacity.'))
    except Exception:return respond('503 Service Unavailable',dict(error='Temporarily unavailable.'))
