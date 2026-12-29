"""Owner policy and fixed-purpose Caddy controller. No arbitrary commands, paths or upstreams."""
import hashlib,http.client,ipaddress,json,re,secrets,socket,ssl,subprocess,threading,time
import beta_edge,core,release31,tls_settings as tls,vault

LOCK=threading.RLock()
WAKE=threading.Event()
FLAGS=('online','guests','registration','maintenance','fixtures','scores','forecasts','history','research','canonical')
LIMIT=12
STATE='Waiting for configuration'
RUNNING=None
LOG=[]
RATES={}
RATE_LOCK=threading.Lock()

def check(ok):
    if not ok:raise ValueError('Hosting requirement not met')

def defaults():
    return dict(dict.fromkeys(FLAGS,False),domains={},primary='',bind='',public='',capacity=5,rpm=120,until=0)

from functools import lru_cache
@lru_cache(1)
def _policy_text(path,ciphertext):
    # Cache a single authenticated decryption by exact ciphertext, never a TTL grant.
    # Never cache a mutable policy. Re-read bytes and validate access on every request.
    return vault.transform(ciphertext,False).decode()
def read():
    path=core.DATA/'hosting44.dpapi'
    try:content=path.read_bytes()
    except FileNotFoundError:return dict(policy=defaults(),previous=None,events=[],restart=0)
    return json.loads(_policy_text(path,content))

def write(d):
    release31.write(core.DATA/'hosting44.dpapi',vault.transform(json.dumps(d,allow_nan=False).encode(),True))

def interfaces():
    return sorted({v[4][0] for v in socket.getaddrinfo(socket.gethostname(),None,socket.AF_INET)
                   if not ipaddress.ip_address(v[4][0]).is_loopback and not ipaddress.ip_address(v[4][0]).is_link_local})

def name(s):
    v=beta_edge.host(s)
    check(not v.endswith(('.internal','.localhost','.local','.invalid','.test','.example','.home','.onion')))
    return v

def dns(host,kind):
    # Fixed DNS-over-HTTPS resolver, no user-selected URL or redirect.
    check(kind in ('A','AAAA','TXT'))
    conn=http.client.HTTPSConnection('dns.google',timeout=5)
    try:
        conn.request('GET','/resolve?name='+host+'&type='+kind)
        r=conn.getresponse()
        check(r.status==200)
        doc=json.loads(r.read(65537))
        check(doc['Status']==0)
        return {x['data'].strip('"') for x in doc.get('Answer',[]) if x['type']=={'A':1,'AAAA':28,'TXT':16}[kind]
                and x['name'].lower().rstrip('.')==host}
    finally:conn.close()

def validate(p):
    check(set(p)==set(defaults()) and all(type(p[k])is bool for k in FLAGS))
    check(type(p['capacity'])is int and 1<=p['capacity']<=100000 and type(p['rpm'])is int and 1<=p['rpm']<=6000)
    check(type(p['until'])is int and 0<=p['until']<=time.time()+367*86400)
    check(len(p['domains'])<=LIMIT and (not p['primary'] or p['primary'] in p['domains']))
    for host,x in p['domains'].items():
        name(host)
        check(type(x['enabled'])is bool and re.fullmatch('[a-f0-9]{40}',x['proof']))
    if p['bind']:beta_edge.address(p['bind'])
    if p['public']:check(ipaddress.IPv4Address(beta_edge.address(p['public'])).is_global)
    if p['online']:check(p['primary'] and p['domains'][p['primary']]['enabled'] and p['bind'] and p['public'])

def ownership(p,h):
    import viewer_edge34
    check(p['bind'] in interfaces() and p['public'])
    return (dns(h,'A')=={p['public']} and not dns(h,'AAAA') and
            (viewer_edge34.wildcard(p,h) or 'crease='+p['domains'][h]['proof'] in dns('_crease.'+h,'TXT')))

def names(p):
    return sorted(h for h,x in p['domains'].items() if x['enabled'])

def verified(p):
    return bool(p['primary'] in names(p) and all(0<=time.time()-p['domains'][h]['verified']<86400 for h in names(p)))

def certificate(p,h):
    # Never connect to a caller-supplied remote IP, even after DNS verification.
    check(h in names(p) and p['bind'] in interfaces())
    import viewer_edge34,issuer37
    ctx=issuer37.viewer_context() if viewer_edge34.mode(p) else ssl.create_default_context()
    with socket.create_connection((p['bind'],443),timeout=4) as raw:
        with ctx.wrap_socket(raw,server_hostname=name(h)) as sock:
            expiry=ssl.cert_time_to_seconds(sock.getpeercert()['notAfter'])
            sock.sendall(('GET / HTTP/1.1\r\nHost: '+h+'\r\nConnection: close\r\n\r\n').encode('ascii'))
            status=int(sock.recv(512).split()[1])
            check(status in (200,308,503))
            return expiry,status

def public_config(p,proof):
    import viewer_edge34
    validate(p)
    check(re.fullmatch('[A-Za-z0-9_-]{40,128}',proof) and p['primary'] in names(p))
    if viewer_edge34.mode(p):
        return viewer_edge34.config(p,proof,tls.INTERNAL,p['primary'])
    ip=beta_edge.address(p['bind'])
    body='{\n admin off\n persist_config off\n auto_https disable_redirects\n skip_install_trust\n servers {\n protocols h1 h2\n }\n}\n'
    for h in names(p):
        body+='https://'+name(h)+' {\n bind '+ip+'\n tls {\n  issuer acme {\n   disable_http_challenge\n  }\n }\n'
        if h!=p['primary'] and p['canonical']:
            body+=' redir https://'+name(p['primary'])+'{uri} 308\n'
        else:
            if h!=p['primary']:
                body+=' redir /account https://'+name(p['primary'])+'/account 302\n'
            body+=beta_edge.routes(name(p['primary']),proof,guest_only=h!=p['primary'])
        body+='}\n'
    return body.encode('ascii')

def attach(g,p=None):
    if not g.secure or (g.beta_host and not getattr(g,'managed44',False)):return
    p=p or read()['policy']
    validate(p)
    g.managed44=True
    g.beta_host=p['primary'] if verified(p) else None
    if g.beta_host:
        g._profile['beta']=dict(host=g.beta_host,bind=p['bind'],managed44=True)
    else:g._profile.pop('beta',None)

def authorize(g,p):
    import launch43
    return (getattr(g,'managed44',False) and verified(p) and p['primary']==g.beta_host and
            p['bind']==g._profile['beta']['bind'] and launch43.profile(g))

def command(g,p,action):
    check(action in ('run','validate') and g.secure)
    path,digest=g._profile['files']['proxy']
    exe=tls.safe_file(path)
    check(exe.suffix.lower()=='.exe' and tls.sha(exe)==digest)
    return [str(exe),action,'--config','-','--adapter','caddyfile'],public_config(p,g._proof)

def preflight(g,p):
    check(verified(p) and p['bind'] in interfaces())
    args,body=command(g,p,'validate')
    check(subprocess.run(args,input=body,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
            timeout=15,creationflags=subprocess.CREATE_NO_WINDOW).returncode==0)

def key(p):
    guest=p['domains'].get(p['primary'],{}).get('viewer34',{}).get('digest','')
    a=(p['domains'].get(p['primary'],{}).get('viewer34') or {}).get('members44')
    if a:guest+=hashlib.sha256(json.dumps(a,sort_keys=True).encode()).hexdigest()
    return hashlib.sha256(json.dumps([p['primary'],names(p),p['bind'],p['public'],p['canonical'],guest]).encode()).hexdigest()

def record(event):
    global STATE
    with LOCK:
        STATE=event
        LOG.append(dict(at=time.time(),event=event))
        del LOG[:-40]

def manage(g,q,*,connection=None):
    action=q.get('action','status')
    with LOCK:
        d=read()
        p=d['policy']
        old=json.loads(json.dumps(p))
        if action!='status':
            check(q.get('confirm') is True and (not g.beta_host or getattr(g,'managed44',False)))
            rows=p['domains']
            if action in ('add','edit','remove','primary','enable','disable','verify','test'):
                h=name(q['host'])
                if action!='add':check(h in rows)
                if action in ('add','edit'):
                    new=h if action=='add' else name(q['new'])
                    check(new not in rows)
                    if action=='edit':
                        del rows[h]
                        if p['primary']==h:p.update(primary='',online=False)
                    rows[new]=dict(proof=secrets.token_hex(20),enabled=False,verified=0)
                elif action=='remove':
                    del rows[h]
                    if p['primary']==h:p.update(primary='',online=False)
                elif action=='primary':
                    check(rows[h]['enabled'])
                    p.update(primary=h,online=False)
                elif action=='disable':
                    rows[h]['enabled']=False
                    if p['primary']==h:p.update(primary='',online=False)
                elif action in ('enable','verify'):
                    try:ok=ownership(p,h)
                    except Exception:ok=False
                    rows[h]['verified']=int(time.time()) if ok else 0
                    if ok and action=='enable':rows[h]['enabled']=True
                    if not ok:action='DNS or ownership pending'
                else:
                    try:
                        expiry,status=certificate(p,h)
                        rows[h].update(expiry=expiry,http=status)
                        action='TLS verified'
                    except Exception:
                        rows[h].update(expiry=0,http=None)
                        action='HTTPS unavailable'
            elif action in ('publishOpen40','holdOpen40'):
                import viewer_edge34,open_results40
                check(p['online'] and p['guests'] and not p['fixtures'] and viewer_edge34.ticket(g,p))
                a=rows[p['primary']]['viewer34']
                if action=='publishOpen40':
                    if not open_results40.preflight():raise ValueError('The signed Cricsheet archive could not be verified.')
                    a['open40']=dict(scope=a['digest'],at=time.time(),version=1,until=p['until'])
                else:a.pop('open40',None)
            elif action=='members44':
                import members44
                members44.update(g,p,q)
            elif action=='scope43':
                import viewer_edge34
                viewer_edge34.rescope(g,p,q,connection=connection)
            elif action=='publishGuest':
                import viewer_edge34
                viewer_edge34.launch(g,p,q)
            elif action=='save':
                cfg=q['settings']
                check(set(cfg)==set(defaults())-{'domains','primary'})
                p.update(cfg)
                validate(p)
                check(not p['bind'] or p['bind'] in interfaces())
                if (old['public'],old['bind'])!=(p['public'],p['bind']):
                    check(not p['online'])
                    for x in rows.values():x.update(verified=0,expiry=0,http=None)
                if p['online']:
                    ticket=authorize(g,p)
                    check(ticket and p['capacity']<=ticket['limit'])
                    if p['guests']:check(time.time()<p['until']<=ticket['until'])
                    preflight(g,p)
            elif action=='close':
                p.update(online=False,registration=False)
            elif action=='backup':d['previous']=old
            elif action=='rollback':
                check(d['previous'])
                p=d['policy']=d['previous']
                p.update(online=False,registration=False)
                for x in p['domains'].values():x['verified']=0
            elif action=='restart':
                check(p['online'] and authorize(g,p) and time.time()-d['restart']>60)
                preflight(g,p)
                d['restart']=time.time()
            else:raise ValueError()
            validate(p)
            if action in ('close','rollback','primary','disable','edit','remove','save'):
                for x in p['domains'].values():
                    for cap in ('open40','members44'):(x.get('viewer34') or {}).pop(cap,None)
            if action in ('add','edit','remove','enable','disable','primary','save','rollback','publishGuest','scope43','publishOpen40','holdOpen40'):d['previous']=old
            d['events']=(d['events']+[dict(at=time.time(),event=action)])[-60:]
            write(d)
            WAKE.set()
        import certificate36,viewer_edge34
        diagnostics=certificate36.evidence(key(p)) if p['online'] and viewer_edge34.mode(p) else []
        import open_results40
        import capacity40
        import members44
        return dict(members44=members44.grant(p),samples40=capacity40.status(),open40=open_results40.permit(p),policy=p,addresses=interfaces(),status=STATE,certificate36=diagnostics,events=sorted(d['events']+LOG,key=lambda e:e['at'],reverse=True),
                    backup=bool(d['previous']),approved=bool(authorize(g,p)),action=action)

def access(g,env):
    p=read()['policy']
    validate(p)
    if not p['online'] or p['maintenance'] or not verified(p) or key(p)!=RUNNING or g.beta_host!=p['primary']:return
    addr=str(ipaddress.ip_address(env['HTTP_X_CREASE_PEER']))
    minute=int(time.time()//60)
    with RATE_LOCK:
        if RATES.get('minute')!=minute:
            RATES.clear()
            RATES['minute']=minute
        if RATES.get(addr,0)>=p['rpm']:
            env['crease.throttled54']=60-int(time.time()%60)
            return
        if len(RATES)>20000:return
        RATES[addr]=RATES.get(addr,0)+1
    import viewer_edge34
    if viewer_edge34.mode(p):
        ticket=viewer_edge34.ticket(g,p)
        if not ticket:return
        env['crease.viewer38']=ticket
        return dict(p,payments=False,stream=True,sources34=viewer_edge34.sources(p))
    return dict(p,payments=False,stream=False)

def inspect_domains(p,live):
    for h in names(p):
        x=p['domains'][h]
        now=time.time()
        if now-x.get('checked',0)<(3600 if x.get('expiry') else 120):continue
        changes={'checked':now}
        try:
            if now-x['verified']>6*3600:
                changes['verified']=int(now) if ownership(p,h) else 0
                if not changes['verified']:record('DNS verification lost')
            if live:
                expiry,status=certificate(p,h)
                changes.update(expiry=expiry,http=status)
                if expiry-now<14*86400:record('Certificate renewal needs attention')
                elif h==p['primary']:record('Trusted HTTPS · HTTP '+str(status))
        except Exception:
            changes.update(expiry=0,http=None)
            record('DNS or TLS check pending')
        with LOCK:
            d=read()
            if key(d['policy'])==key(p) and d['policy']['domains'].get(h)==x:
                d['policy']['domains'][h].update(changes)
                write(d)

def monitor(g):
    """Own only the child in this job. The web process has no service-control privileges."""
    global RUNNING
    import stream43
    while True:
        try:
            d=read()
            p=d['policy']
            attach(g,p)
            if not p['online'] or not authorize(g,p):
                if p['domains']:inspect_domains(p,False)
                if STATE!='Closed · awaiting activation':record('Closed · awaiting activation')
                WAKE.wait(30)
                WAKE.clear()
                continue
            # Do not forward customer cookies until this process owns the stream listener.
            hub=stream43.GLOBAL
            check(hub is not None and hub.listener.is_serving())
            args=[str(core.ROOT/'runtime/python.exe'),'-B',str(core.ROOT/'edge44.py')]
            body=(g._proof+' '+key(p)+'\n').encode('ascii')
            child=subprocess.Popen(args,cwd=core.ROOT,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                                   creationflags=subprocess.CREATE_NO_WINDOW)
            try:
                with tls.job(child):
                    child.stdin.write(body)
                    child.stdin.close()
                    RUNNING=key(p)
                    record('Hosting broker started · awaiting HTTPS verification')
                    while True:
                        WAKE.wait(10)
                        WAKE.clear()
                        check(child.poll() is None and stream43.GLOBAL is hub and hub.listener.is_serving())
                        current=read()
                        policy=current['policy']
                        if (not policy['online'] or key(policy)!=RUNNING or current['restart']!=d['restart']
                            or not authorize(g,policy)):break
                        inspect_domains(policy,True)
            finally:
                RUNNING=None
                if child.poll() is None:child.terminate()
                child.wait(timeout=10)
                child.stdin.close()
        except Exception as exc:
            record('Public listener held · '+type(exc).__name__)
            WAKE.wait(60)
            WAKE.clear()
