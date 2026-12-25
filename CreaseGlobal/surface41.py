"""Two origins, disjoint browser capabilities. All trust decisions precede dispatch."""
import io,json,re,sqlite3,time,sys
import core,accounts40,beta23,audience40,membership,shield41

PUBLIC=frozenset('/customer41.js /customer41.css /publicmatch41.js /publicbase41.css /probability41.js /match40.css /Inter.ttf /stadium.jpg'.split())
PUBLIC=PUBLIC|{'/view34.js','/view34.css'}
SHARED=frozenset('/Inter.ttf /publicbase41.css /signin41.js /signin41.css /browser48.js /view34.js /view34.css'.split())
PRIVATE=frozenset('/app.js /style.css /match40.css /stadium.jpg /beta23.js /major-ui.js /forecast17.js /assistant41.js /assistant41.css /shield41.js /arena42.js /arena42.css /providers43.css /providers43.js'.split())
OPS=frozenset('policy35 mail35 signup login profile change delete rename reset unlock40 cancel40 checkout40'.split())
KIND={'js':'text/javascript','css':'text/css','ttf':'font/ttf','jpg':'image/jpeg'}
def slug():
    f=core.DATA/'portal41.txt'
    if not f.exists():return '/admin'
    try:
        value=f.read_text('ascii').strip()
        if re.fullmatch(r'[a-z][a-z0-9-]{3,48}',value) and value not in ('health','privacy','match','competition'):return '/'+value
    except (ValueError,OSError):pass
    raise ValueError('Invalid private route')

def gateway(g,env):
    host=env.get('HTTP_HOST')
    private=host==('localhost:'+str(g.port))
    if private:
        if g.secure or env.get('HTTP_ORIGIN','http://'+host)!='http://'+host:return False
        env['HTTP_HOST']=g.host
        if 'HTTP_ORIGIN'in env:env['HTTP_ORIGIN']=g.origin
    if not g.accepts(env):return False
    env['crease.tls']=bool(g.secure)
    external=bool(g.beta_host and host==g.beta_host)
    # In HTTPS mode the pinned loopback listener is restricted to operations.
    # The public virtual host never carries a management capability.
    env.update({'crease.private':bool(private or (g.secure and not external)),
                'crease.external':external})
    return audience40.audience(env,external) and (not env['crease.private'] or shield41.allowed(env))

def page(s,env,respond):
    p=env['PATH_INFO']
    if p=='/favicon.ico':return respond('204 No Content',b'')
    if p=='/health' and not env['crease.external']:
        import runtime47
        if not runtime47.VERIFIED:runtime47.verify()
        return respond('200 OK',runtime47.health())
    private=env['crease.private']
    if private:
        if p=='/' or p.startswith('/guest/'):
            import guest44
            return guest44.local_view(s.gateway,env,respond)
        prefix=slug()
        path=p.rstrip('/')
        route='/admin'+path[len(prefix):] if path==prefix or path.startswith(prefix+'/') else ''
        if route in s.ADMIN_ROUTES or route=='/admin/assistant':
            status=s.page_access(env)
            if status==403:return respond('403 Forbidden',{})
            reconnect=(route=='/admin/updates' and status==401 and env.get('HTTP_SEC_FETCH_DEST')=='document'
                       and not env.get('HTTP_AUTHORIZATION') and not env.get('QUERY_STRING'))
            if status!=200 and not reconnect and route not in ('','/admin','/admin/login'):return respond('401 Unauthorized',{})
            file='index.html' if status==200 and route else 'signin41.html'
            import runtime47
            page=s.static(file)[0].replace(b'/admin',prefix.encode()).replace(b'__RELEASE__',runtime47.VERSION.encode())
            if reconnect:
                page=page.replace(b'data-destination="'+prefix.encode()+b'"',b'data-destination="'+prefix.encode()+b'/updates"')
            if file=='signin41.html' and env.get('crease.tls') and env.get('crease.browser'):
                page=page.replace(b'<main ',b'<main data-trusted="yes" ',1)
            if file=='signin41.html' and env.get('crease.tls'):
                import instance49
                if instance49.initial():
                    page=page.replace(b'<main ',b'<main data-fresh="yes" ',1)
            return respond('200 OK',page,'text/html')
        if p not in SHARED:
            if p not in PRIVATE and p not in s.ADMIN_ASSETS:return respond('404 Not Found',{})
            role=s.page_access(env)
            if role!=200:return respond('403 Forbidden' if role==403 else '401 Unauthorized',{})
    else:
        if env['crease.external'] and env.get('crease.site',{}).get('guests') and p in ('/','/robots.txt','/sitemap.xml'):
            import guest44
            return guest44.page(env,respond)
        if env['crease.external'] and (p=='/' or p.startswith('/guest/')):
            import guest44
            if env.get('crease.site',{}).get('guests'):return guest44.page(env,respond)
            if p!='/':return respond('404 Not Found',{})
            return guest44.directory(s.gateway.beta_host,respond)
        if env['crease.external'] and p=='/account':p='/'
        if p in ('/','/robots.txt','/sitemap.xml','/privacy') or p.startswith(('/match/','/competition/')):
            import portal40
            return portal40.page(p,env,respond,s.static('customer41.html')[0],s.gateway.beta_host if env['crease.external'] else None)
        if p in ('/site.json','/logo.png','/banner.png'):
            import assistant41
            with core.db() as c:
                if p=='/site.json':return respond('200 OK',assistant41.site(c))
                pic=assistant41.picture(c,'logo' if p=='/logo.png' else 'image')
                return respond('200 OK',pic,'image/png') if pic else respond('404 Not Found',{})
        if p not in PUBLIC:return respond('404 Not Found',{})
    kind=KIND[p.rsplit('.',1)[1]]
    data=s.static(p[1:])[0]
    if private and kind=='text/javascript':
        customer=('https://'+s.gateway.beta_host+'/' if s.gateway.beta_host else s.gateway.origin+'/')
        data=data.replace(b'/admin',prefix.encode()).replace(b'/__customer__',customer.encode('ascii'))
    return respond('200 OK',data,kind)

def member(s,env,respond,cookies):
    data=env['wsgi.input'].read(8193)
    if len(data)>8192:return respond('413 Payload Too Large',{})
    try:
        q=json.loads(data,object_pairs_hook=membership.no_duplicates)
        op=q['op']
        if type(op)!=str:raise ValueError()
    except (ValueError,KeyError,TypeError,RecursionError):return respond('400 Bad Request',{})
    if env['crease.private']:
        if s.page_access(env)!=200 or op in OPS-{'policy35'}:return respond('403 Forbidden',{})
    elif op not in OPS:return respond('403 Forbidden',{})
    if env.get('crease.members44'):
        import members44
        if op not in members44.OPS or not members44.valid(env['crease.site']):return respond('403 Forbidden',{})
    if env.get('crease.external'):
        if op=='checkout40' and not env.get('crease.site',{}).get('payments'):return respond('403 Forbidden',{})
        if (op=='signup' or (op=='mail35' and q.get('purpose')!='reset')) and not env.get('crease.site',{}).get('registration'):
            return respond('403 Forbidden',{})
    env['wsgi.input']=io.BytesIO(data)
    if op not in ('login','signup','reset','mail35','change','delete','cancel40'):return beta23.handle(s,env,respond,cookies)
    scope='customer' if op in ('login','signup') else 'customer-reset'
    subject=q.get('email','')
    if op in ('change','delete','cancel40'):
        with s.lock:ident=s.sessions.get(core.digest(membership.session_key(env,s.gateway.secure)),('',))[0]
        if not ident.startswith('b:'):return respond('403 Forbidden',{})
        subject='id-'+ident.split(':')[1]
    ticket=shield41.begin(env,scope,subject)
    ok=False
    def done(status,*args):
        nonlocal ok
        ok=status=='200 OK'
        return respond(status,*args)
    try:return beta23.handle(s,env,done,cookies)
    finally:shield41.finish(ticket,ok)

def control(env,respond):
    import assistant41
    assistant=env['PATH_INFO']=='/api/assistant'
    try:
        size=480*1024 if assistant else 4096
        raw=env['wsgi.input'].read(size+1)
        if len(raw)>size:return respond('413 Payload Too Large',{})
        q=json.loads(raw,object_pairs_hook=membership.no_duplicates)
        if type(q)!=dict:raise ValueError()
        with core.db()as c:
            if assistant:result=assistant41.action(c,q,hooks(c,env))
            elif q.get('action') in ('trustBrowser','forgetBrowser'):
                import browser48
                result=browser48.configure(env,c,q)
            else:
                if q.get('action')!='status':accounts40.reauth(c,q.get('current'))
                if q.get('action') in ('localFactor','unlink','idle','pair'):
                    ticket=shield41.begin(env,'owner')
                    ok=False
                    try:
                        result=shield41.dispatch(env,q)
                        if q['action'] in ('idle','unlink','pair'):
                            s=sys.modules['__main__']
                            if hasattr(s,'trusted_local'):
                                with s.lock:
                                    s.trusted_local.clear()
                                    if not result['idleLock']:
                                        sid=core.digest(membership.session_key(env,s.gateway.secure))
                                        if sid in s.sessions:s.trusted_local.add(sid)
                        ok=True
                    finally:shield41.finish(ticket,ok)
                else:result=shield41.dispatch(env,q)
        return respond('200 OK',result)
    except shield41.Denied as e:return respond(e.status,e.body)
    except assistant41.Invalid as e:return respond('400 Bad Request',dict(error=str(e)[:220]))
    except (TypeError,ValueError,KeyError,RecursionError,PermissionError):return respond('403 Forbidden',dict(error='Request declined. Check your current password and confirmation.'))

def hooks(c,env):
    import desk40,manager35,auto37,offsite38
    def backup():
        offsite38.notify('owner request')
        return 'Encrypted backup requested. Remote transfer requires a configured destination. Check Storage & Backups for the receipt.'
    def restart():
        return 'Automatic learning worker launch check · '+str(auto37.wake().get('status','Pending'))
    def workers():
        info=desk40.summary(c,'EngineHealth')
        rows=info['network'].get('workers',[])
        return ' · '.join(str(w['label'])+' — '+str(w['status'])+' ('+str(w['pending'])+' pending)' for w in rows) or 'No worker receipts available.'
    def training():
        m=manager35.status()
        return f"{m['role']} · {'active' if m.get('active') else 'idle'} · {'paired' if m.get('paired') else 'unpaired'}"
    def brier():
        info=desk40.summary(c,'EngineHealth')
        study=info['network'].get('study',{})
        names=['Gradient Boosting','Bayesian','Sequential','State Bootstrap','Context Intelligence','Sixth Sense','Combined']
        scores=study.get('metrics',[])
        if not scores:return 'No matched study available.'
        return 'Historical wicket risk · '+str(study['positions'])+' test attempts · prior → selected · '+' · '.join(
            f'{name} {row[0]:.8f} → {row[1]:.8f}' for name,row in zip(names,scores))
    def health():
        return 'Application database · '+('online' if c.execute('select 1').fetchone() else 'unavailable')+' · '+training()
    import arena42
    return dict(arena=arena42.question,experiment=arena42.prioritize,workers=workers,restart=restart,train=lambda:desk40.manager(c,'train',env)['message'],
                training=training,brier=brier,backup=backup,health=health)
