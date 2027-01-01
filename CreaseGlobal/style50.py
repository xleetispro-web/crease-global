"""Role-scoped appearance. Only validated public policy is projected into HTML."""
import json,time,sqlite3,re,threading,hashlib,base64,math
import core

THEMES=('emerald-gold','obsidian-gold','midnight-sapphire','pearl-platinum')
DEFAULT=dict(version=2,themeId=THEMES[1],introMode='first-session',motionMode='system',
 compactView=False,timeZone='auto',clockFormat='auto',saveData=False,language='hi',favorites=[])
SITE=dict(DEFAULT,disabled=[],motion={k:'soft' for k in THEMES},adminIntro=False,reviewer=True,poster='',revision=0)
LOCK=threading.RLock()
def check(ok):
    if not ok:raise ValueError('Invalid experience setting')

def init(c):
    c.execute('create table if not exists cg_ext_style50 (id text primary key,v_body TEXT,v_stamp REAL)')

def get(c,key):
    row=c.execute('select v_body from cg_ext_style50 where id=?',(key,)).fetchone()
    return json.loads(row[0]) if row else None

def put(c,key,body):
    c.execute('insert or replace into cg_ext_style50 values(?,?,?)',(key,json.dumps(body,allow_nan=False),time.time()))

def policy(c):
    if not c.execute("select 1 from sqlite_master where type='table' and name='cg_ext_style50'").fetchone():return dict(SITE)
    return get(c,'site') or dict(SITE)

def settings(v,site):
    check(type(v)==dict and set(v)==set(DEFAULT) and type(v['version'])==int and v['version']==2)
    check(v['themeId'] in THEMES and v['themeId'] not in site['disabled'])
    check(v['introMode'] in ('first-session','once','off') and v['motionMode'] in ('system','reduced','off'))
    check(v['clockFormat'] in ('auto','12','24') and v['language'] in ('hi','en'))
    check(all(type(v[k])==bool for k in ('compactView','saveData')))
    z=v['timeZone']
    check(type(z)==str and (z in ('auto','UTC') or z in zones()))
    check(type(v['favorites'])==list and len(v['favorites'])<=8 and all(type(t)==str and re.fullmatch(r"[\w .&'-]{1,64}",t) for t in v['favorites']))
    return v

def zones():
    from timezones50 import ZONES
    return ZONES

def personal(c,key,q):
    check(set(q)<={'op','value'} and q.get('op')=='appearance50')
    site=policy(c)
    if 'value' in q:
        value=q['value']
        if value is None:c.execute('delete from cg_ext_style50 where id=?',(key,))
        else:put(c,key,settings(value,site))
    return dict(saved=get(c,key),site=site)

def audit(c,op,detail):
    c.execute('insert into audit values(?,?,?,?)',(time.time(),'owner',op,json.dumps(detail,ensure_ascii=True)))

def centre87(v):
    # Display preferences only. These values are public. No HTML, hosts, URLs or secrets.
    flags={'news','graphs','recent','upcoming','alerts'}
    check(type(v)==dict and set(v)==flags|{'banner','maintenance','featured','hideMatches','hideLeagues','version','minimum'})
    for key in flags:check(type(v[key])==bool)
    for key in ('banner','maintenance'):
        check(type(v[key])==str and v[key].isprintable() and len(v[key])<=150)
    for key in ('featured','hideMatches','hideLeagues'):
        items=v[key]
        check(type(items)==list and len(items)<=12)
        for x in items:
            check(type(x)==str and 0<len(x)<=90 and x.isprintable() and x.strip()==x)
            if key!='hideLeagues':check(bool(re.fullmatch('[a-z0-9]{1,32}',x)))
        check(len(set(items))==len(items))
    check(not set(v['featured']).intersection(v['hideMatches']))
    for key in ('version','minimum'):
        check(type(v[key])==str and re.fullmatch(r'(?:0|[1-9]\d{0,3})(?:\.(?:0|[1-9]\d{0,3})){2}',v[key]))
    check(tuple(map(int,v['minimum'].split('.')))<=tuple(map(int,v['version'].split('.'))))

def owner(c,q):
    import accounts40
    op=q['op']
    if op=='appearance50':
        if 'value' in q:audit(c,'Personal appearance',{'previous':get(c,'owner'),'next':q['value'] if q['value'] is None else settings(q['value'],policy(c))})
        return personal(c,'owner',q)
    if op=='citation50':return citation(c,q)
    if op=='media50':
        with LOCK:
            check(not any(t.name=='BrandMedia50' for t in threading.enumerate()))
            threading.Thread(name='BrandMedia50',target=warm,daemon=True).start()
        return overview(c)
    if op=='diagnose50':
        check(set(q)=={'op'})
        return diagnostic(c)
    if op=='branding50':
        check(set(q)=={'op'})
        return overview(c)
    check(op in ('publish50','undo50','poster50') and q.get('confirm') is True)
    accounts40.reauth(c,q.get('current'))
    c.execute('begin immediate')
    old=policy(c)
    check(q.get('revision')==old['revision'])
    if op=='poster50':
        import assistant41
        raw=assistant41.png(base64.b64decode(q['file'],validate=True),'image')
        sha=hashlib.sha256(raw).hexdigest()
        put(c,'poster:'+sha,base64.b64encode(raw).decode('ascii'))
        v=dict(old,poster=sha)
    else:
        v=get(c,'undo') if op=='undo50' else q['value']
    check(type(v)==dict and set(v) in (set(SITE),set(SITE)|{'centre87'}))
    if 'centre87' in v:centre87(v['centre87'])
    check(type(v['disabled'])==list and len(v['disabled'])<=3 and all(i in THEMES[1:] for i in v['disabled']))
    check(type(v['motion'])==dict and set(v['motion'])==set(THEMES) and all(i in ('off','soft','full') for i in v['motion'].values()))
    check(type(v['reviewer'])==bool and type(v['adminIntro'])==bool)
    check(v['poster'] in ('',old['poster']) or op in ('undo50','poster50'))
    check(v['timeZone']=='auto' and not v['favorites'])
    settings({k:v[k] for k in DEFAULT},v)
    new=dict(v,revision=old['revision']+1)
    put(c,'undo',old);put(c,'site',new)
    # Retain exactly the published image and its one-step undo, outside the assistant draft GC.
    c.execute("delete from cg_ext_style50 where id glob 'poster:*' and id not in (?,?)",
              ('poster:'+old['poster'],'poster:'+new['poster']))
    audit(c,'Branding & Experience',dict(old=old,new=new))
    return overview(c)

def overview(c):
    return dict(media=len(cache),citations=[dict(number=r[0],label=str(r[1])+' · '+str(r[2])+' · '+str(r[3]),approved=bool(get(c,'citation:'+str(r[0])))) for r in c.execute("select number,match,category,subject from news where published>? order by published desc limit 12",(time.time()-172800,))],site=policy(c),undo=bool(get(c,'undo')),test=get(c,'diagnostic'),live=get(c,'live'),
        history=[dict(at=t,actor=a,**json.loads(b)) for t,a,b in c.execute("select stamp,user,detail from audit where action='Branding & Experience' order by rowid desc limit 5")])

def reasons53(doc):
    reasons=[str(x)[:180] for x in doc.get('limitations',[]) if x]
    for key,value in doc.get('rows',{}).items():
        if value.get('warning'):reasons.append(str(key)+' · '+str(value['warning'])[:180])
    return reasons[:22]

def evidence(doc):
    """Only called following seal validation or an in-process historical calculation."""
    if doc.get('review_status') not in ('WARNING','CHECKS PASSED'):return
    state=doc['state']; proof=doc['proof']; engines=proof['engines']
    rows=[x for x in engines if x.get('status')=='Executed' and type(x.get('wicket')) in (float,int) and 0<=x['wicket']<=1]
    if len(rows)!=5 or len(set(x['id'] for x in rows))!=5:return
    high=max(rows,key=lambda x:x['wicket']);low=min(rows,key=lambda x:x['wicket'])
    spread=high['wicket']-low['wicket']
    if not math.isclose(spread,doc['disagreements']['wicket'],abs_tol=1e-7):return
    return dict(role='Reviewer',weight=0,forecast=doc['forecast_id'],version=doc['version'],asOf=doc['generated_at'],
        status=doc['review_status'],count=len(rows),observed=[state['score'],state['wickets'],state['legal']],
        spread=spread,limits=[low['name'],high['name']],ms=doc['review_ms'])

def failure(c,category):
    try:
        prior=get(c,'live') or {}
        put(c,'live',dict(prior,attempt=time.time(),status='Error',error=category))
    except (ValueError,TypeError,sqlite3.Error):pass

def witness(c,doc):
    # Never block the prediction transaction if ancillary telemetry is unavailable.
    try:
        d=evidence(doc)
        if not d:return failure(c,"IncompleteReview")
        put(c,'live',dict(last=d['asOf'],attempt=time.time(),version=d['version'],ms=d['ms'],inputs=5,status=d['status'],schema='review17',error=None,reasons53=reasons53(doc)))
    except (LookupError,ValueError,TypeError,sqlite3.Error) as exc:failure(c,type(exc).__name__)

def diagnostic(c):
    import ai_health
    previous=get(c,'diagnostic') or {}
    at=time.time()
    check(at-previous.get('attempt',0)>10)
    result=dict(attempt=at,last=previous.get('last'),scope='Historical replay',status='Error',schema='review17',weight=0)
    try:
        d=ai_health.replay()
        check(not d.get('error'))
        doc=d['review']
        item=evidence(doc)
        check(item and len(d['engines'])==5 and all(x['status']=='PASS' for x in d['engines']))
        result.update(status='Passed',reviewStatus=doc['review_status'],reasons53=reasons53(doc),last=time.time(),version=doc['version'],inputs=item['count'],spread=item['spread'],
            ms=doc['review_ms'],modules=len(d['modules']),wicket=doc['proof']['selected']['wicket'],
            engines=[{k:r.get(k) for k in ('value','name','weight','us')} for r in d['engines']],
            candidate={k:d.get('sixth',{}).get(k) for k in ('status','version','value','weight','through')})
    except Exception as exc:result['error']=type(exc).__name__
    result['elapsed']=round((time.time()-at)*1000,2)
    put(c,'diagnostic',result)
    audit(c,'Reviewer self-test',{'status':result['status']})
    return overview(c)

def page(body,role):
    import html
    if b'</head>' not in body:return body
    try:
        with core.db() as c:s=policy(c)
    except (sqlite3.Error,ValueError,OSError):s=SITE
    config=html.escape(json.dumps(s,separators=(',',':')),quote=True)
    prefix='/guest/ui50/'
    tags=('<link rel="icon" href="'+prefix+'small87.webp"><link rel="manifest" href="'+prefix+'manifest.json">'
          '<meta property="og:image" content="'+prefix+'crease87.webp"><link rel="stylesheet" href="'+prefix+'look50.css">'
          '<script src="'+prefix+'look50.js" data-surface="'+role+'" data-site="'+config+'"></script>')
    return body.replace(b'</head>',tags.encode()+b'</head>',1)


MEDIA={'desktop': ('crease-intro-desktop.mp4', '304d4b3f48c08f9416fbf629c41a4a1b0b8adbd8e8e433c394c796899f8b8633', 2692068), 'mobile': ('crease-intro-mobile.mp4', '4c1a5164555e24dae812a28d3fa257e287036f3ea197d40b97e5c58c6888dca6', 2706783), 'icon-admin-dashboard-128.webp': ('icon-admin-dashboard-128.webp', '5be553256b1e205b6d292145159d7e832ed90dda5acea2f7c2648add85ee5691', 5026), 'icon-dew-128.webp': ('icon-dew-128.webp', 'f289db726f22d8f000489a6753ab7daa2b9876eaf740c90bb99c60e9ea75ba2d', 3726), 'icon-user-dashboard-128.webp': ('icon-user-dashboard-128.webp', '4d3eab39bc020c523972a98daebb3e6c67ec1f04be6d0b4df57e9bef36ea26ef', 5394), 'icon-weather-128.webp': ('icon-weather-128.webp', '9e9d58f83d29944373385259455b9ee6f5063e7816fe90c0f454b0122c9bb4d2', 4914), 'icon-wicket-128.webp': ('icon-wicket-128.webp', '5117b7385aa9eb7c3864fdcb5fd58cda5b9789101b1810fc1a15b46c99dd98c8', 5600)}

ORIGIN='https://raw.githubusercontent.com/xleetispro-web/crease-global/76ec2b4c8aee6bc6dda51d6190afc18fc3b83e2f/Operations/Media50/'
cache={}
retry={}
def load(tag):
    import urllib.request,worker
    if tag in cache or time.monotonic()<retry.get(tag,0):return
    name,sha,size=MEDIA[tag]
    directory=core.DATA/'public-media50'
    path=directory/name
    if directory.is_symlink() or directory.is_junction() or path.is_symlink():return
    if path.is_file() and path.stat().st_size==size:
        data=path.read_bytes()
        if hashlib.sha256(data).hexdigest()==sha:
            cache[tag]=data
            return
    if worker.offline():return
    class Fixed(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*a,**kw):return None
    retry[tag]=time.monotonic()+300
    try:
        with urllib.request.build_opener(Fixed()).open(ORIGIN+name,timeout=10) as r:
            body=r.read(size+1)
            if len(body)==size and hashlib.sha256(body).hexdigest()==sha:
                import release31
                directory.mkdir(exist_ok=True)
                release31.write(path,body)
                cache[tag]=body
    except (OSError,ValueError):pass

def warm():
    # Bounded static fetch. No customer identifiers, provider traffic or dynamic paths.
    for tag in MEDIA:
        try:load(tag)
        except (ValueError,OSError,RuntimeError):retry[tag]=time.monotonic()+300

def asset(env,start):
    path=env['PATH_INFO'].rsplit('/',1)[1]
    status='200 OK'
    def send(code,body,typ,extra=(),ttl=0):
        start(code,[('Content-Type',typ),('X-Content-Type-Options','nosniff'),('Cross-Origin-Resource-Policy','same-origin'),
            ('Content-Security-Policy',"default-src 'none'; frame-ancestors 'none'"),('Content-Length',str(len(body))),
            ('Cache-Control','public,max-age='+str(ttl) if ttl else 'no-store'),*extra])
        return [body]
    def empty():return send('404 Not Found',b'','text/plain')
    if path in ('look50.css','look50.js'):
        import server
        data,etag=server.static(path)
        typ='text/css' if path.endswith('css') else 'text/javascript'
        if env.get('HTTP_IF_NONE_MATCH')==etag:
            start('304 Not Modified',[('ETag',etag),('Cache-Control','public,max-age=300')]);return []
        headers=[('ETag',etag),('Vary','Accept-Encoding')]
        if 'gzip' in env.get('HTTP_ACCEPT_ENCODING',''):
            data=server.compressed(path);headers.append(('Content-Encoding','gzip'))
        return send(status,data,typ+'; charset=utf-8',headers,300)
    if path=='manifest.json':
        return send(status,json.dumps(dict(name='Crease Global',short_name='Crease',start_url='/',display='standalone',
             icons=[dict(src='/guest/ui50/small87.webp',sizes='320x320',type='image/webp')])).encode(),'application/manifest+json',ttl=3600)
    if path in ('mark.svg','favicon.ico','small87.webp','crease87.webp'):
        import brand87
        name='crease87.webp' if path=='crease87.webp' else 'small87.webp'
        return send(status,brand87.asset(name),'image/webp',ttl=604800)
    if path=='poster.png':
        with core.db() as c:
            sha=policy(c)['poster']
            if sha:
                try:
                    buf=base64.b64decode(get(c,'poster:'+sha),validate=True)
                    if hashlib.sha256(buf).hexdigest()==sha:return send(status,buf,'image/png')
                except (TypeError,ValueError,sqlite3.Error):pass
        return empty()
    tag=path.removesuffix('.mp4') if path in ('mobile.mp4','desktop.mp4') else path if path.endswith('.webp') else ''
    if path=='energy87.mp4':
        import brand87
        data=brand87.asset(path)
    else:
        if tag not in MEDIA or tag not in cache:return empty()
        data=cache[tag]
    if tag.endswith('.webp'):return send(status,data,'image/webp',ttl=604800)
    headers=[('Accept-Ranges','bytes')]
    size=len(data)
    if 'HTTP_RANGE' in env:
        m=re.fullmatch(r'bytes=(\d{0,10})-(\d{0,10})',env['HTTP_RANGE'])
        if not m or not any(m.groups()):return send('416 Range Not Satisfiable',b'','text/plain',[('Content-Range',f'bytes */{size}')])
        a,b=m.groups()
        lo=int(a) if a else max(0,size-int(b))
        hi=min(size-1,int(b)) if a and b else size-1
        if hi<lo:return send('416 Range Not Satisfiable',b'','text/plain',[('Content-Range',f'bytes */{size}')])
        status='206 Partial Content'
        headers.append(('Content-Range',f'bytes {lo}-{hi}/{size}'))
        data=data[lo:hi+1]
    return send(status,data,'video/mp4',headers,604800)


def reports(c,fixture,now):
    """Only expressly cleared public links. Private text, AI output and participant IDs stay private."""
    import sports_news
    import urllib.parse
    rows=c.execute("""select n.*,s.v_body from news n join cg_ext_style50 s on s.id='citation:'||n.number
      where n.published>? and n.published<=n.received and n.received<=? order by n.published desc limit 100""",(now-172800,now))
    seen=set();out=[];keys={}
    for r in rows:
        grant=json.loads(r['v_body'])
        if grant['fixture']!=str(fixture) or not grant['at']<=now<grant['until'] or not re.fullmatch('live-major-'+str(fixture)+'-[1-4]',r['match']):continue
        url=urllib.parse.urlsplit(r['url'])
        if url.scheme!='https' or not url.hostname or url.username or url.query or url.fragment:continue
        k=r['match']
        if k not in keys:keys[k]=sports_news.read(c,k,now)
        if keys[k]['overflow']:continue
        item=next((i for i in keys[k]['reports'] if i['link']==r['url'] and i['subject']==r['subject'] and i['claim']==r['claim']),None)
        if not item or item['status']=='Superseded':continue
        sig=(r['category'],r['subject'].casefold(),r['claim'])
        if sig in seen or r['url'] in seen:continue
        seen.update((sig,r['url']))
        out.append(dict(url=r['url'],source=url.hostname,published=r['published'],seen=r['received'],category=r['category'],
            status='Opinion' if item['opinion'] else item['status']))
        if len(out)>=5:break
    return out

def citation(c,q):
    import accounts40
    check(type(q['number']) is int and q['number']>0 and q['confirm'] is True)
    accounts40.reauth(c,q['current'])
    key='citation:'+str(q['number'])
    if q.get('revoke') is True:
        c.execute('delete from cg_ext_style50 where id=?',(key,))
    else:
        now=time.time()
        check(q['rights'] is True and 0<q['until']-now<=172800 and 4<=len(q['ref'].strip())<=160)
        check(re.fullmatch(r'[1-9]\d{0,14}',q['fixture']) and c.execute('select 1 from major_fixtures where id=?',(int(q['fixture']),)).fetchone())
        row=c.execute('select match from news where number=?',(q['number'],)).fetchone()
        check(row and re.fullmatch('live-major-'+q['fixture']+'-[1-4]',row[0]))
        check(c.execute('select 1 from news where number=? and published>? and published<=received and received<=?',(q['number'],now-172800,now)).fetchone())
        put(c,key,dict(fixture=q['fixture'],at=now,until=q['until'],ref=q['ref']))
    audit(c,'Fixture link',dict(key=key,revoked=bool(q.get('revoke'))))
    return overview(c)
