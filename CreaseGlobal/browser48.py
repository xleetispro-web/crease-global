"""Opt-in private browser sign-in. No enrollment from an unauthenticated request."""
import json, re, secrets, time
import accounts40, core, membership, owner_password as pw, shield41 as guard

TTL = 7*86400
DAYS = (7,30,90)
PENDING = {}  # challenge -> (monotonic deadline, enrollment), guarded by pw.mutex
check = guard.check


def local(env):
    return (env.get('crease.private') is True and not env.get('crease.external')
            and env.get('crease.tls') is True and env.get('REMOTE_ADDR') == '127.0.0.1'
            and str(guard.peer(env)) == '127.0.0.1'
            and env.get('HTTP_SEC_FETCH_SITE') == 'same-origin'
            and not env.get('HTTP_AUTHORIZATION'))


def binding(db):
    owner = pw.owner(db,core.DATA)
    record = pw.read(core.DATA,owner)['password']
    return owner, core.digest(owner + ':' + record['salt'])


def grant(q,env,bound):
    days=q.get('days',7)
    check(type(days) is int and days in DAYS)
    return dict(key=q['publicKey'],uid=secrets.token_hex(16),start=time.time(),
                bound=bound,origin=env['HTTP_ORIGIN'],days=days)


def lifetime(b):
    days=b.get('days',7)
    check(type(days) is int and days in DAYS)
    return days*86400


def configure(env, db, q):
    # The ordinary owner session and control origin checks have already passed.
    check(local(env) and q.get('op') == 'shield41' and q.get('confirm') is True)
    enroll = q['action'] == 'trustBrowser'
    fields = {'op','action','current','confirm'}
    if enroll and 'days' in q:fields.add('days')
    check(set(q) == (fields | {'publicKey','factor'} if enroll else fields))
    ticket = guard.begin(env,'owner')
    ok = False
    try:
        before = binding(db)
        accounts40.reauth(db,q['current'])
        with pw.mutex, guard.store() as (c,d):
            p = guard.peer(env)
            check(guard.matches(d,p) and binding(db) == before)
            if enroll:
                check(d.get('local_password') is True)
                key = q['publicKey']
                check(type(key) is str and re.fullmatch('[0-9a-f]{64}',key))
                guard.reserve(c,d,q['factor'],guard.mask(p))
                d['browser'] = grant(q,env,before[1])
            else:
                d.pop('browser',None)
            guard.save(c,d)
            guard.note(c,guard.mask(p),'owner',
                       'Private browser authorized for '+str(d['browser']['days'])+' days' if enroll else 'Private browser revoked',1)
            result = guard.status(c,d)
        ok = True
        return result
    finally:
        guard.finish(ticket,ok)


def current(d):
    b = d.get('browser')
    if b and d.get('local_password') is True and 0 <= time.time()-b['start'] < lifetime(b):
        return b


def logout():
    with guard.store() as (c,d):
        if d.pop('browser',None):
            guard.save(c,d)
            guard.note(c,'Local','owner','Private browser forgotten at sign-out')


def message(origin,challenge):
    return ('Crease Global private browser login v1\n'+origin+'\n'+challenge).encode('ascii')


def login(s,env,respond,cookies):
    ticket = None
    ok = False
    try:
        check(local(env))
        raw = env['wsgi.input'].read(1025)
        check(len(raw)<=1024)
        q = json.loads(raw,object_pairs_hook=membership.no_duplicates)
        check(type(q) is dict)
        with pw.mutex:
            if q.get('op')=='onboard':
                import instance49
                ticket=guard.begin(env,'owner-reset')
                instance49.onboard(env,q)
                ok=True
                return respond('200 OK',dict(ok=True))
            now = time.monotonic()
            for h,(deadline,_) in list(PENDING.items()):
                if deadline<=now:
                    del PENDING[h]
            if q == {'op':'challenge'}:
                check(len(PENDING)<64)
                nonce = secrets.token_hex(32)
                PENDING[nonce] = (now+45,env.get('crease.browser'))
                return respond('200 OK',dict(challenge=nonce))
            check(set(q)=={'op','challenge','signature'} and q['op']=='prove')
            check(re.fullmatch('[0-9a-f]{64}',q['challenge']) and re.fullmatch('[0-9a-f]{128}',q['signature']))
            ticket = guard.begin(env,'owner')
            deadline,uid = PENDING.pop(q['challenge'],(0,None))
            check(uid and deadline>time.monotonic())
            with guard.store() as (c,d), core.db() as db:
                b = current(d)
                check(b and b['uid']==uid and b['origin']==env['HTTP_ORIGIN'] and guard.matches(d,guard.peer(env)))
                owner,bound = binding(db)
                check(bound == b['bound'])
                import crypto40
                crypto40.authenticate(bytes.fromhex(b['key']),message(b['origin'],q['challenge']),
                                      bytes.fromhex(q['signature']))
                guard.note(c,guard.mask(guard.peer(env)),'owner','Signed in with private browser')
                remaining = min(14400,int(b['start']+lifetime(b)-time.time()))
                check(remaining>0)
            with s.lock:
                now = time.monotonic()
                session = s.new_session(owner,now)
                sid = core.digest(session)
                s.sessions[sid] = (owner,now+remaining)
                s.browser_sessions[sid] = uid
                if d.get('idle_off') is True:s.trusted_local.add(sid)
            cookies.append(('Set-Cookie',membership.cookie(True,session,remaining,True)))
            ok = True
            return respond('200 OK',dict(ok=True))
    except guard.Denied as exc:
        return respond(exc.status,exc.body)
    except (ValueError,KeyError,TypeError,RecursionError):
        return respond('403 Forbidden',{})
    finally:
        guard.finish(ticket,ok)
