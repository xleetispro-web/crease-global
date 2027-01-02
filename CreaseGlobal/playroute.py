"""Public Play routes without provider, subscription or owner capabilities."""
import re,time,json,sqlite3,contextlib,asyncio,ipaddress,threading
from http import HTTPStatus
from urllib.parse import parse_qsl
import core,playdb as db
from playrules import Problem,require,valid
base='/api/play/v1'
public=re.compile(r'/play(?:/|/(?:app\.js|app\.css|redeem)|/(?:matches|tv|overlay|manage|players|teams|grounds|tournaments)/CR-[MTGPL]-[0-9]{8})?')
def path():return core.DATA/'play.db'
class PublicReads:
    """One read-only SQLite connection per serving process. Never share identity data."""
    def __init__(self):
        self.lock=threading.Lock()
        self.c=None
        self.file=None
        self.key=None
        self.snapshots={}
        self.hits=0
        self.checked=0
    def close(self):
        with self.lock:
            if self.c is not None:self.c.close()
            self.c=None
            self.key=self.file=None
            self.snapshots.clear()
    def query(self,p,q,encoded=False):
        require(q.get('op') in ('revision','record') and re.fullmatch(r'CR-M-[0-9]{8}',q.get('id','')))
        began=time.monotonic_ns()
        k=(q['op'],q['id'])
        with self.lock:
            # A reader already in the queue can share a visibility check made AFTER
            # it arrived. Later requests always observe a new data_version check.
            if self.file and self.file[0]==p and began<self.checked and k in self.snapshots:
                self.hits+=1
                raw=self.snapshots[k]
                return raw if encoded else json.loads(raw)
            checked=time.monotonic_ns()
            try:st=p.stat()
            except FileNotFoundError:raise Problem('Play is paused',404)
            identity=(p,st.st_dev,st.st_ino)
            if self.file!=identity:
                if self.c is not None:self.c.close()
                self.file=None
                self.c=sqlite3.connect(p.resolve().as_uri()+'?mode=ro',uri=True,check_same_thread=False,timeout=.1,isolation_level=None)
                self.c.row_factory=sqlite3.Row
                self.c.execute('pragma query_only=on')
                self.c.execute('pragma trusted_schema=off')
                self.file=identity
                self.key=None
            c=self.c
            key=(c.execute('pragma data_version').fetchone()[0],int(time.time()))
            self.checked=checked
            if key!=self.key:
                self.key=key
                self.snapshots.clear()
            if k in self.snapshots:
                self.hits+=1
                raw=self.snapshots[k]
                return raw if encoded else json.loads(raw)
            try:
                c.execute('begin')
                # Any writer, including another process and owner takedowns, advances this
                # connection's data_version. Check inside the same read transaction.
                key=(c.execute('pragma data_version').fetchone()[0],int(time.time()))
                if key!=self.key:
                    self.snapshots.clear()
                    self.key=key
                answer=db.Play(c).go(q)
                if len(self.snapshots)>=32:self.snapshots.pop(next(iter(self.snapshots)))
                raw=self.snapshots[k]=db.enc(answer).encode()
            finally:c.rollback()
        return raw if encoded else json.loads(raw)

anonymous=PublicReads()
def route(e,settings):
    p=e['PATH_INFO']
    if not settings.get('guests') or settings.get('maintenance') or not settings.get('online'):return False
    if e.get('HTTP_AUTHORIZATION') or e['HTTP_HOST']!=settings.get('primary'):return False
    if e['REQUEST_METHOD']=='GET' and public.fullmatch(p):return True
    if p!=base:return False
    import members44
    m=members44.grant(settings)
    if not m:e.pop('HTTP_COOKIE',None)
    return e['REQUEST_METHOD']=='GET' or bool(m and e['REQUEST_METHOD']=='POST')
def identity(s,e,owner,q,write):
    import membership,accounts40,beta23
    if owner:
        require(e['crease.private'] and not e['crease.external'] and s.page_access(e)==200)
        if write:
            try:
                with core.db() as c:accounts40.reauth(c,q.pop('current',''))
            except Exception:raise Problem('Confirm owner credentials',403)
        return '', '',True,write
    if e['crease.external']:
        import members44
        if not members44.grant(e['crease.site']):return '','',False,False
    key=membership.session_key(dict(e,HTTP_X_CREASE_CLIENT='web'),s.gateway.secure)
    if not key:return '','',False,False
    sid=core.digest(key)
    with s.lock:
        pair=s.sessions.get(sid);now=time.monotonic()
        if not pair or pair[1]<=now or s.idle_expired(sid,e,now):return '','',False,False
    with core.db() as c:
        row=beta23.who(c,pair[0])
        if row and accounts40.verified(c,row['id']):return 'member:'+str(row['id']),sid,False,False
    return '','',False,False

def handle(s,e,respond):
    p=e['PATH_INFO'];private=e['crease.private'];write=e['REQUEST_METHOD']=='POST'
    try:
        require(not e.get('HTTP_AUTHORIZATION') and e['REQUEST_METHOD'] in ('GET','POST'))
        if e['crease.external']:require(route(e,e['crease.site']))
        if private:require(s.page_access(e)==200)
        if p!=base:
            require(not write and (private and p=='/play/owner' or public.fullmatch(p)) and not e.get('QUERY_STRING'),'Page unavailable',404)
            if not private:require(db.enabled(path()),'Play is paused',404)
            name,kind={'/play/app.js':('playapp.js','text/javascript'),'/play/app.css':('playapp.css','text/css')}.get(p,('playapp.html','text/html'))
            return respond('200 OK',s.static(name)[0],kind)
        if write:
            origin='https://'+s.gateway.beta_host if e['crease.external'] else s.ORIGIN
            require(e.get('HTTP_ORIGIN')==origin and e.get('HTTP_SEC_FETCH_SITE','same-origin')=='same-origin'
                and e.get('HTTP_X_CREASE_CLIENT')=='web' and not e.get('QUERY_STRING') and not e.get('HTTP_TRANSFER_ENCODING')
                and e.get('CONTENT_TYPE','').split(';')[0].lower()=='application/json')
            n=int(e.get('CONTENT_LENGTH') or '0')
            require(0<n<=65536,'Limit 64 KiB',413)
            q=json.loads(e['wsgi.input'].read(n))
            valid(type(q)==dict and type(q.get('op'))==str and q['op'] not in db.READ)
        else:
            raw=e.get('QUERY_STRING','')
            valid(len(raw)<=512)
            q=dict(parse_qsl(raw,max_num_fields=3,strict_parsing=True))
            valid(q.keys()<={'op','query','id'} and q.get('op') in db.READ)
        account,sid,owner,step=identity(s,e,private,q,write)
        if (not write and not account and not sid and not owner and q['op'] in ('record','revision')
            and re.fullmatch(r'CR-M-[0-9]{8}',q.get('id',''))):
            data=anonymous.query(path(),q,encoded=True)
        else:data=db.dispatch(path(),account,sid,q,owner,step)
        return respond('200 OK',data)
    except Problem as x:return respond(str(x.code)+' '+HTTPStatus(x.code).phrase,x.body)
    except (ValueError,TypeError,KeyError,RecursionError):return respond('400 Bad Request',dict(error='Check request'))
    except sqlite3.Error:return respond('503 Service Unavailable',dict(error='Score store busy. Retry the same request.'))

def revision(i):
    if not path().is_file():return None
    with contextlib.closing(sqlite3.connect(path().resolve().as_uri()+'?mode=ro',uri=True,timeout=.08)) as c:
        r=c.execute("select rev from games join objects using(id) where id=? and public=1 and exists(select 1 from options where k='play_enabled' and v=1)",(i,)).fetchone()
        return r[0] if r else None

async def stream(hub,raw,r,w):
    from stream43 import headers,valid
    g=hub.server.gateway
    token=re.match(rb'GET /play/change/(CR-M-[0-9]{8}) HTTP/1\.1\r\n',raw)
    valid(token and g.secure and g.beta_host)
    i=token[1].decode()
    _,e=headers(b'GET /guest/events HTTP/1.1\r\n'+raw[token.end():],g.beta_host)
    valid(g.accepts(e) and (e.get('HTTP_ORIGIN')=='https://'+g.beta_host or e.get('HTTP_SEC_FETCH_SITE')=='same-origin'))
    addr=str(ipaddress.ip_address(e.get('HTTP_X_CREASE_PEER','')))
    loop=asyncio.get_running_loop()
    await loop.run_in_executor(hub.pool,hub.website_access,e)
    first=await loop.run_in_executor(hub.pool,revision,i)
    valid(first is not None)
    valid(len(hub.peers)+len(hub.visitors)+sum(len(v[0]) for v in hub.play_topics.values())<hub.limit)
    valid(sum(len(a[0]) for a in hub.play_topics.values())<min(64,hub.limit//4) and hub.visitor_counts78[addr]<5)
    if i not in hub.play_topics:
        valid(len(hub.play_topics)<12)
        hub.play_topics[i]=[set(),None]
        hub.play_topics[i][1]=asyncio.create_task(watch(hub,i,first))
    visitors,task=hub.play_topics[i];visitors.add(w);hub.visitor_counts78[addr]+=1
    try:
        w.write(b'HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nCache-Control: no-store\r\nX-Content-Type-Options: nosniff\r\nConnection: close\r\n\r\nretry: 3500\n\n'+f'data: {first}\n\n'.encode())
        await asyncio.wait_for(w.drain(),2)
        await r.read(1)
    finally:
        visitors.discard(w);hub.visitor_counts78[addr]-=1
        if not hub.visitor_counts78[addr]:del hub.visitor_counts78[addr]
        if not visitors and hub.play_topics.get(i,[None])[0] is visitors:
            hub.play_topics.pop(i);task.cancel()
async def watch(hub,i,prev):
    writers=hub.play_topics[i][0];loop=asyncio.get_running_loop()
    next_check=0;ping=loop.time()+10
    try:
        while writers and not hub.closed:
            t=loop.time()
            if t>=next_check:
                await loop.run_in_executor(hub.pool,hub.website_access)
                next_check=t+8
            rev=await loop.run_in_executor(hub.pool,revision,i)
            if rev is None:return
            if hub.limit<4 or sum(len(v[0]) for v in hub.play_topics.values())>min(64,hub.limit//4):return
            if rev!=prev or t>=ping:
                for w in tuple(writers):
                    if w.transport.get_write_buffer_size()>4096:w.close()
                    else:w.write(f'data: {rev}\n\n'.encode())
                prev=rev;ping=t+10
            await asyncio.sleep(.24)
    except (OSError,ValueError,sqlite3.Error):
        return
    finally:
        for w in tuple(writers):w.close()
