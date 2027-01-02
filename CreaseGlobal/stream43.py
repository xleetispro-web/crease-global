"""Bounded, session-bound score stream. A single event loop shares published public
views, never model calls or provider fetches. The TLS edge owns public connections.
"""
import asyncio,collections,concurrent.futures,hashlib,ipaddress,json,logging,os,re,sqlite3,threading,time
from contextlib import closing
import core,beta23,accounts40,membership,public20
PORT=8766
MAX=12000
KEYS=64
GLOBAL=None
def init(c):
    for q in ('create index if not exists state43 on beta_accounts(state,id,generation)',
              'create index if not exists unlocked_match43 on unlocked40(fixture,account)',
              'create index if not exists paid43 on orders40(status,expires,account,start)',
              'create index if not exists status43 on major_fixtures(status,start,id)'):
        c.execute(q)
def pack(v):return json.dumps(v,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
def valid(x):
    if not x:raise ValueError('Invalid stream')
def headers(raw,host):
    valid(0<len(raw)<=8192 and raw.endswith(b'\r\n\r\n'))
    lines=raw[:-4].decode('latin1').split('\r\n')
    guest=re.fullmatch(r'GET /guest/events(?:\?match=([1-9][0-9]{0,14}))? HTTP/1\.1',lines[0])
    match=re.fullmatch(r'GET /api/stream/([1-9][0-9]{0,15}) HTTP/1\.1',
                       'GET /api/stream/1 HTTP/1.1' if guest else lines[0])
    valid(match and int(match[1])<2**53 and len(lines)<66)
    env={'REMOTE_ADDR':'127.0.0.1'}
    for line in lines[1:]:
        name,sep,val=line.partition(':')
        valid(sep and re.fullmatch('[a-zA-Z0-9-]{1,80}',name) and all(ord(v)>=32 and ord(v)!=127 for v in val))
        k='HTTP_'+name.upper().replace('-','_')
        valid(k not in env)
        env[k]=val.strip()
    valid(not {'HTTP_TRANSFER_ENCODING','HTTP_AUTHORIZATION','HTTP_UPGRADE','HTTP_EXPECT','HTTP_TRAILER'}&env.keys())
    valid(env.get('HTTP_CONTENT_LENGTH','0')=='0')
    valid(env.get('HTTP_HOST')==host and 'text/event-stream'in env.get('HTTP_ACCEPT','').split(','))
    if guest and guest[1]:env['crease.match52']=guest[1]
    return (None if guest else int(match[1])),env
def authenticate(server,raw):
    g=server.gateway
    host=g.beta_host if g.secure else '127.0.0.1:'+str(PORT)
    valid(host)
    fixture,env=headers(raw,host)
    valid(fixture is not None)
    origin='https://'+host if g.secure else g.origin
    valid(env.get('HTTP_ORIGIN')==origin and env.get('HTTP_SEC_FETCH_SITE','same-origin') in
          (('same-origin',) if g.secure else ('same-origin','same-site')))
    if not g.secure:env['HTTP_HOST']=g.host
    valid(g.accepts(env))
    addr=env.get('HTTP_X_CREASE_PEER') if g.secure else '127.0.0.1'
    ip=ipaddress.ip_address(addr)
    env['HTTP_X_CREASE_CLIENT']='web'
    token=membership.session_key(env,g.secure)
    valid(token)
    sid=core.digest(token)
    now=time.monotonic()
    with server.lock:
        item=server.sessions.get(sid)
        valid(item and item[0].startswith('b:') and min(item[1],server.active_until.get(sid,0))>now)
    _,account,generation=item[0].split(':')
    return sid,int(account),int(generation),str(getattr(ip,'ipv4_mapped',None)or ip),fixture,origin
def read_db():
    d=sqlite3.connect((core.DATA/'crease.db').as_uri()+'?mode=ro',uri=True,timeout=.65)
    d.row_factory=sqlite3.Row
    d.execute('pragma query_only=on')
    d.execute('pragma cache_size=-2048')
    return d
class AccountView:
    """One pooled read connection and one indexed account snapshot per changed DB generation.
    No private fields or credential verifiers selected. Recheck time boundaries even on an idle database."""
    def __init__(self):
        self.db=None;self.current=None;self.until=0;self.built=0
    def read(self):
        if self.db is None:self.db=read_db()
        c=self.db
        now=time.time()
        c.execute('begin')
        try:
            v=c.execute('pragma data_version').fetchone()[0]
            if v==self.current and now<self.until:return self.result
            flags=beta23.policy(c)
            free=accounts40.terms(c)['free']
            people={r[0]:(r[1],r[2]or 0)for r in c.execute("""select a.id,a.generation,x.granted from beta_accounts a
              left join account40 x on x.id=a.id where a.state='Approved'""")}
            until=now+10
            for i,start,expiry in c.execute("select account,start,expires from orders40 where status='Paid' and expires>?",(now,)):
                if start>now:until=min(until,start)
                elif i in people:people[i]=people[i][0],max(people[i][1],expiry)
            unlock=collections.defaultdict(set)
            for i,f in c.execute('select account,fixture from unlocked40'):unlock[i].add(f)
            blocked={ip for ip,end in c.execute('select ip,until from blocks40') if end is None or end>now}
            self.current=v;self.until=until
            self.result=(people,unlock,blocked,flags,free)
            self.built+=1
            return self.result
        finally:c.rollback()
    def close(self):
        if self.db:self.db.close()
class LiveView:
    """One shared projection per version and entitlement class, with bounded freshness."""
    def __init__(self):
        self.db=None;self.cache={};self.builds=0
    def read(self,fixtures,flags):
        if self.db is None:self.db=read_db()
        # The fixture cursor and customer projection use distinct read transactions.
        # A provider commit between them must not disconnect every subscriber.
        # Rebuild on a changed witness, never reuse an older eligible frame.
        for attempt in range(3):
            self.changed=False
            result=self._read(fixtures,flags)
            if not self.changed:break
        return result
    def _read(self,fixtures,flags):
        c=self.db
        import major_live
        result={}
        if not flags['live'] or major_live._view(c,time.time())[0]!='Connected':
            self.cache.clear();return result
        import gateway52
        cfg=major_live._ctl(c)
        wake=gateway52.tick(c)
        for k in fixtures:
            quick=gateway52.quick(c,k,cfg,time.time()) if wake else None
            if quick:
                # Member frames still pass the per-session unlock check in publish().
                f=public20.fixture(quick)
                f.update(batting=[],bowling=[],commentary=[],reason=quick['reason'])
                views={}
                for allowed in (True,False):
                    view={'major':dict(enabled=True,detail=f.copy())}
                    public20.restrict(view,dict(unlocked=allowed))
                    body=pack(view['major']['detail'])
                    views[allowed]=(hashlib.sha256(body).digest(),body)
                self.cache.pop(k,None)
                result[k]=(quick['freshUntil'],views)
                continue
            row=c.execute("""select f.received,json_extract(f.detail,'$.stamp'),f.status,x.seq,x.eligible,p.issued,
               (select last_live from major_ctl where k=1) from major_fixtures f
               left join sm_cursor x on x.fixture=f.id left join sm_publication p on p.seq=x.seq where f.id=?""",(k,)).fetchone()
            now=time.time()
            if not row or row[2]!='Live' or not all(type(x)in(int,float) and -2<=now-x<90 for x in row[:2]):continue
            version=(tuple(row),flags['experimental'],flags['weather'])
            item=self.cache.get(k)
            if not item or item[0]!=version or now>=item[1]:
                data=public20.beta(dict(action='matchCentre',fixture=k,filter='Live',page=1),
                    live=True,weather=flags['weather'],experimental=flags['experimental'],
                    access=dict(premium=True,unlocked=True))
                self.builds+=1
                major=data['major'];f=major.get('detail')
                if not major.get('enabled') or not f or f.get('status')!='Live' or f.get('id')!=k:continue
                if f.get('received')!=row[0] or f.get('stamp')!=row[1]:
                    self.changed=True
                    continue
                deadline=min(row[0]+90,row[1]+90,f.get('valid_until') or now+90)
                if deadline<=time.time():continue
                views={}
                for allowed in (True,False):
                    view={'major':dict(major,detail=f.copy())}
                    public20.restrict(view,dict(unlocked=allowed))
                    # No other fixtures, query results, usage ledgers or account data in a live frame.
                    detail=view['major']['detail']
                    body=pack(detail)
                    valid(len(body)<=196608)
                    views[allowed]=(hashlib.sha256(body).digest(),body)
                # A score can precede the publication witness or the end of a sync sweep.
                # Suppress old forecasts immediately. Recheck the held state on the next tick.
                ttl=5 if f.get('review') else .4
                item=self.cache[k]=version,min(now+ttl,deadline),deadline,views
            result[k]=item[2:]
        for k in set(self.cache)-set(result):self.cache.pop(k,None)
        return result
    def close(self):
        if self.db:self.db.close()

class Peer:
    __slots__=('sid','i','gen','ip','fixture','output','sent','last','opened','ready','origin')
    def __init__(self,cred,out):
        self.sid,self.i,self.gen,self.ip,self.fixture,self.origin=cred
        self.output=out;self.sent=None;self.last=self.opened=time.monotonic();self.ready=False
    def write(self,raw):
        if self.output.is_closing() or self.output.transport.get_write_buffer_size()>262144:
            raise BufferError()
        self.output.write(raw)
    def open(self):
        if self.ready:return
        self.write(('HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nCache-Control: private, no-store, no-transform\r\n'
                    'X-Accel-Buffering: no\r\nConnection: close\r\nX-Content-Type-Options: nosniff\r\n'
                    'Access-Control-Allow-Origin: '+self.origin+'\r\nAccess-Control-Allow-Credentials: true\r\nVary: Origin\r\n\r\n').encode('ascii'))
        self.ready=True
class Hub:
    def __init__(self,server):
        self.http=PublicCache()
        self.server=server;self.live=LiveView();self.auth=AccountView()
        self.gate=collections.Counter();self.peers=set();self.sids=collections.Counter()
        self.reconnect=collections.OrderedDict()
        self.pool=concurrent.futures.ThreadPoolExecutor(1,thread_name_prefix='PublishedScores')
        self.stats=collections.Counter();self.durations=collections.deque(maxlen=512)
        self.limit=0 if server.gateway.secure else MAX
        self.checked=0;self.listener=None;self.pending=0
        self.subs={};self.snapshots={};self.fresh=set()
        self.play_topics={};self.visitors={};self.visitor_counts78=collections.Counter();self.last_change=None;self.last_probe=0.;self.last_ping=0.
    def limit_now(self):
        if not self.server.gateway.secure:return MAX
        import launch43
        limit=launch43.stream_limit(self.server.gateway)
        if limit and getattr(self.server.gateway,'managed44',False):
            import hosting44
            try:
                p=hosting44.read()['policy']
                if not p['online'] or p['maintenance'] or not hosting44.verified(p) or hosting44.key(p)!=hosting44.RUNNING:return 0
                limit=min(limit,p['capacity'])
                # HTTP admission stays separate. Only low-cost guest change notifications,
                # never the per-account stream, can use the free cohort listener allowance.
                import members44,viewer_edge34
                import open_results40
                if (p.get('fixtures') or open_results40.permit(p)) and members44.grant(p) and viewer_edge34.ticket(self.server.gateway,p):
                    limit=members44.CAP
                import gateway52
                with closing(read_db()) as c:cfg=gateway52.policy(c)
                limit=min(limit,cfg['capacity']) if cfg['stream'] else 0
            except Exception:return 0
        return max(0,min(MAX,limit))
    async def start(self):
        self.finished=asyncio.Event();self.closed=False
        self.listener=await asyncio.start_server(self.accept,'127.0.0.1',PORT,limit=8192,backlog=1024)
        self.timer=asyncio.create_task(self.pump())
    async def close(self):
        self.closed=True
        if self.listener:self.listener.close()
        self.timer.cancel()
        for group,task in list(self.play_topics.values()):
            for writer in tuple(group):writer.close()
            task.cancel()
        for writer in self.visitors:writer.close()
        for p in tuple(self.peers):self.drop(p)
        loop=asyncio.get_running_loop()
        for v in (self.auth,self.live):await loop.run_in_executor(self.pool,v.close)
        self.pool.shutdown();self.http.close();self.finished.set()
    def drop(self,p):
        if p not in self.peers:return
        self.peers.remove(p)
        self.gate[p.fixture]-=1;self.sids[p.sid]-=1
        if not self.gate[p.fixture]:del self.gate[p.fixture]
        if not self.sids[p.sid]:del self.sids[p.sid]
        p.output.close()
    async def accept(self,r,w):
        peer=None
        try:
            if self.pending>=768 or len(self.peers)+len(self.visitors)+sum(len(v[0]) for v in self.play_topics.values())>=self.limit:raise OverflowError()
            self.pending+=1
            try:raw=await asyncio.wait_for(r.readuntil(b'\r\n\r\n'),4)
            finally:self.pending-=1
            if raw.startswith(b'GET /play/change/'):
                import playroute
                return await playroute.stream(self,raw,r,w)
            if raw.startswith((b'GET /guest/events ',b'GET /guest/events?')):
                return await self.visitor(raw,r,w)
            if self.server.gateway.secure and self.server.gateway.beta_host:
                import hosting44,viewer_edge34
                if getattr(self.server.gateway,'managed44',False) and viewer_edge34.mode(hosting44.read()['policy']):
                    raise ValueError('Member stream unavailable')
            sid,i,g,ip,f,origin=cred=authenticate(self.server,raw)
            if len(self.peers)>=self.limit or self.sids[sid]>=3 or (f not in self.gate and len(self.gate)>=KEYS):
                raise OverflowError()
            if len(self.reconnect)>2*MAX:self.reconnect.popitem(last=False)
            self.reconnect.move_to_end(sid) if sid in self.reconnect else None
            if not membership.limit(self.reconnect.setdefault(sid,collections.deque()),time.monotonic(),12):
                raise OverflowError()
            peer=Peer(cred,w)
            self.peers.add(peer);self.gate[f]+=1;self.sids[sid]+=1
            self.stats['connected']+=1
            await r.read(1)
        except (ValueError,asyncio.IncompleteReadError,asyncio.LimitOverrunError,TimeoutError,OverflowError,ConnectionError,OSError) as e:
            self.stats['denied']+=1
            if peer is None and not w.is_closing():
                code=b'503 Service Unavailable' if isinstance(e,OverflowError)else b'403 Forbidden'
                w.write(b'HTTP/1.1 '+code+b'\r\nContent-Length: 0\r\nCache-Control: no-store\r\nConnection: close\r\n\r\n')
        finally:
            if peer:self.drop(peer)
            w.close()
    def website_access(self,env=None):
        import hosting44,viewer_edge34
        g=self.server.gateway
        if env is not None:
            p=hosting44.access(g,env)
        else:
            p=hosting44.read()['policy']
        valid(p and viewer_edge34.ticket(g,p) and hosting44.key(p)==hosting44.RUNNING
              and not p['maintenance'] and p.get('guests') and p.get('online'))
        return p
    def guest_access(self,env=None):
        p=self.website_access(env)
        import connections62
        p=connections62.effective(p)
        import guest44,rz_live66
        with closing(read_db()) as c:rz=bool(rz_live66.grant(c,p,time.time()))
        if env and env.get('crease.match52'):
            legacy=p.get('fixtures') and p.get('scores') and 'sportmonks' in p.get('sources34',())
            valid(p.get('stream') and (legacy or rz and guest44.rz_id71(env['crease.match52'])))
        if not p.get('fixtures') and not rz:
            # Calendar viewers never observe a private fixture change, timing or ID.
            import open_results40
            valid(open_results40.permit(p))
            if env is None:
                with closing(read_db()) as c:
                    if not c.execute("select 1 from sqlite_master where name='cg_ext_open43'").fetchone():return ('open',)
                    return ('open',*c.execute("select max(v_end),count(*) from cg_ext_open43").fetchone())
            return
        if env is None:
            with closing(read_db()) as c:
                row,mark=(None,0),None
                if p.get('fixtures') and 'sportmonks' in viewer_edge34.sources(p):
                    row=c.execute("select max(received),count(*) from major_fixtures where status='Live'").fetchone()
                    mark=c.execute("select max(seq) from sm_publication").fetchone()[0]
                import gateway52,guest44
                cfg=guest44._source(c,time.time()) if p.get("fixtures") else None
                wake=gateway52.tick(c) if cfg and p.get('scores') and 'sportmonks' in viewer_edge34.sources(p) else None
                extra=None
                import rz_live66
                if rz_live66.grant(c,p,time.time()):
                    hit=c.execute("select v_at from cg_ext_roanuz66 where id='bump69'").fetchone()
                    extra=hit[0] if hit else None
            return (hosting44.key(p),*row,mark,wake,(cfg or {}).get('enabled'),(cfg or {}).get('last_live'),extra)
    async def visitor(self,raw,r,w):
        # Calendar subscribers get hints only. A numeric topic requires a current score grant.
        g=self.server.gateway
        valid(g.secure and g.beta_host)
        match,env=headers(raw,g.beta_host)
        valid(match is None and g.accepts(env) and
              (env.get('HTTP_ORIGIN')=='https://'+g.beta_host or env.get('HTTP_SEC_FETCH_SITE')=='same-origin'))
        addr=str(ipaddress.ip_address(env.get('HTTP_X_CREASE_PEER','')))
        await asyncio.get_running_loop().run_in_executor(self.pool,self.guest_access,env)
        if len(self.visitors)+len(self.peers)+sum(len(v[0]) for v in self.play_topics.values())>=self.limit or self.visitor_counts78[addr]>=5:raise OverflowError()
        key=env.get('crease.match52')
        if key:
            if key not in self.subs.values() and len(set(self.subs.values()))>=64:raise OverflowError()
            self.subs[w]=key
            self.fresh.add(w)
            if env.get('HTTP_LAST_EVENT_ID'):self.stats['resume52']+=1
        self.visitors[w]=addr;self.visitor_counts78[addr]+=1
        try:
            w.write(b'HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nCache-Control: no-store\r\nX-Content-Type-Options: nosniff\r\nConnection: close\r\n\r\nretry: 8000\n\n')
            await asyncio.wait_for(w.drain(),3)
            await r.read(1)
        finally:
            self.visitors.pop(w,None)
            self.visitor_counts78[addr]-=1
            if not self.visitor_counts78[addr]:del self.visitor_counts78[addr]
            self.subs.pop(w,None);self.fresh.discard(w)
    def batch52(self,keys):
        # Only projections already approved by the *same* public GET handler.
        import hosting44,guest44,viewer_edge34
        g=self.server.gateway
        p=hosting44.read()['policy']
        valid(viewer_edge34.ticket(g,p) and hosting44.key(p)==hosting44.RUNNING and guest44.permitted(p,time.time())
              and p.get('stream',True))
        import connections62,rz_live66
        effective=connections62.effective(p)
        legacy=(p.get('fixtures') and p.get('scores') and 'sportmonks' in viewer_edge34.sources(p)
                and effective.get('scores') and effective.get('fixtures'))
        with closing(read_db()) as c:rz=rz_live66.grant(c,effective,time.time())
        valid(legacy or rz)
        public=dict(p,payments=False,stream=True,sources34=viewer_edge34.sources(p))
        out={}
        for k in keys:
            env={'crease.site':public,'PATH_INFO':'/guest/feed/'+k}
            code,body=guest44.page(env,lambda code,body:(code,body))
            if code=='200 OK' and body.get('match',{}).get('id')==k and not body.get('openData'):
                card=body['match']
                if card.get('source66')=='Roanuz':
                    if not (rz and guest44.rz_card71(card)):continue
                    body=dict(body,until=min(body['until'],rz.get('end') or body['until'],rz.get('keep') or body['until']))
                elif not legacy:continue
                out[k]=body
        if rz:
            with closing(read_db()) as c:valid(rz==rz_live66.grant(c,effective,time.time()))
        valid(p==hosting44.read()['policy'] and viewer_edge34.ticket(g,p) and guest44.permitted(p,time.time()))
        return out

    async def pulse_guest(self,start):
        if not self.visitors:
            self.snapshots.clear()
            return
        if start-self.last_probe<(.075 if self.subs else .42):return
        self.last_probe=start
        loop=asyncio.get_running_loop()
        try:
            valid(len(self.visitors)<=self.limit)
            stamp=await loop.run_in_executor(self.pool,self.guest_access)
            changed=stamp!=self.last_change
            ping=start-self.last_ping>=15
            if not (changed or ping or self.fresh):return
            keys=set(self.subs.values())
            packets={}
            if keys:
                latest=await loop.run_in_executor(self.pool,self.batch52,keys)
                from gateway52 import frames
                for k,body in latest.items():
                    state,full,delta=frames(body,self.snapshots.get(k))
                    if len(full)>262144:continue
                    self.snapshots[k]=state
                    packets[k]=(full,delta,body['until'],bool(body['match'].get('forecast')))
                self.snapshots={k:v for k,v in self.snapshots.items() if k in packets}
        except Exception:
            for w in tuple(self.visitors):w.close()
            self.snapshots.clear()
            return
        if ping:self.last_ping=start
        self.last_change=stamp
        import gateway52
        if packets:gateway52.sample('projection to dispatch',1000*(time.monotonic()-start))
        for w in tuple(self.visitors):
            k=self.subs.get(w)
            msg=None
            if w.is_closing() or w.transport.get_write_buffer_size()>8192:
                self.stats['slow52']+=1;w.close();continue
            if k:
                if k not in keys:continue
                if k not in packets or time.time()>=packets[k][2]:w.close();continue
                full,delta,_,forecast=packets[k]
                msg=full if w in self.fresh else delta
                self.fresh.discard(w)
                if msg:self.stats['forecast52' if forecast else 'score52']+=1
            elif changed:msg=b'data: refresh\n\n'
            if not msg and ping:msg=b': ping\n\n'
            if msg:
                self.stats['sent52']+=1;self.stats['bytes52']+=len(msg)
                w.write(msg)
    def prepare(self,fixtures):
        result=self.auth.read()
        live=self.live.read(fixtures,result[3])
        # Refresh after projection so commits during expensive first fetch cannot inherit an earlier grant.
        again=self.auth.read()
        if again[3]!=result[3]:live={}
        return again,live
    async def pump(self):
        loop=asyncio.get_running_loop()
        while True:
            start=time.monotonic()
            try:
                if start-self.checked>=3:
                    self.limit=await loop.run_in_executor(self.pool,self.limit_now);self.checked=start
                await self.pulse_guest(start)
                if self.peers:
                    people=list(self.peers)
                    (accounts,unlock,blocks,policy,free),live=await loop.run_in_executor(self.pool,self.prepare,set(self.gate))
                    self.publish(people,accounts,unlock,blocks,policy,free,live)
                    self.stats['checks']+=1
                self.durations.append((time.monotonic()-start)*1000)
            except Exception as exc:
                self.stats['errors']+=1
                logging.warning('Shared score service held (%s)',type(exc).__name__)
                self.live.cache.clear()
                for p in tuple(self.peers):self.drop(p)
            await asyncio.sleep(max(.04,(.10 if self.subs else .20 if self.peers else .45)-(time.monotonic()-start)))
    def publish(self,peers,accounts,unlock,blocks,policy,free,live):
        t=time.monotonic();now=time.time();frames={}
        with self.server.lock:
            approved={s:k[0]for s in self.sids if (k:=self.server.sessions.get(s))
                  and min(k[1],self.server.active_until.get(s,0))>t}
        for p in peers:
            if p not in self.peers:continue
            user=accounts.get(p.i)
            if (len(self.peers)>self.limit or not user or user[0]!=p.gen or p.ip in blocks or
                approved.get(p.sid)!='b:%d:%d'%(p.i,p.gen) or not policy['live'] or p.fixture not in live):
                self.drop(p);continue
            ends,views=live[p.fixture]
            premium=user[1]>now
            seen=unlock.get(p.i,())
            unlocked=premium or p.fixture in seen
            expiry=user[1]if premium else None
            mark,blob=views[unlocked]
            state=(mark,premium,expiry,max(0,free-len(seen)))
            if ends<=time.time() or (expiry and expiry<=time.time()):
                self.drop(p);continue
            try:
                p.open()
                if p.sent!=state:
                    if state not in frames:
                        frames[state]=b'data: {"detail":'+blob+b',"plan":'+pack(dict(premium=premium,
                           expires=expiry,remaining=state[-1]))+b'}\n\n'
                    p.write(frames[state]);p.sent=state;p.last=t
                    self.stats['updates']+=1
                elif t-p.last>=10:
                    p.write(b': heartbeat\n\n');p.last=t
            except (BufferError,ConnectionError,OSError,RuntimeError):self.stats['slow']+=1;self.drop(p)
    def report(self):
        import timing42
        return dict(visitors=len(self.visitors),subscriptions=len(self.subs),active=len(self.peers),limit=self.limit,fixtures=len(self.gate),stats=dict(self.stats),
            http_builds=self.http.builds,http_hits=self.http.hits,builds=self.live.builds,access_reads=self.auth.built,cycle_ms=timing42.percentiles(list(self.durations)),
            last_check_s=round(time.monotonic()-self.checked,2) if self.checked else None)
def status():
    return GLOBAL.report()if GLOBAL else dict(active=0,limit=0,stats={})
def start(server):
    # A separate local listener keeps long-lived responses out of synchronous WSGI workers.
    ready=threading.Event()
    def supervise():
        global GLOBAL
        async def service():
            global GLOBAL
            hub=Hub(server)
            await hub.start();GLOBAL=hub;ready.set()
            try:await asyncio.shield(hub.timer)
            except asyncio.CancelledError:
                if hub.closed:await hub.finished.wait()
                else:raise
            finally:GLOBAL=None
        while True:
            try:asyncio.run(service());return
            except Exception as e:logging.warning('Stream unavailable (%s). Using standard refresh.',type(e).__name__)
            time.sleep(10)
    threading.Thread(target=supervise,daemon=True,name='CreaseScorePush').start()
    if server.gateway.beta_host and not ready.wait(6):
        raise RuntimeError('Shared listener unavailable. Public hosting held.')

class PublicCache:
    """One bounded pool per gateway. Commit generation invalidates every cached view, including corrections."""
    def __init__(self):
        self.lock=threading.RLock()
        self.stripes=[threading.Lock()for _ in range(8)]
        self.views=collections.OrderedDict()
        self.reader=None;self.version=None;self.hits=0;self.builds=0
    def close(self):
        with self.lock:
            if self.reader:self.reader.close()
            self.reader=None;self.views.clear()
    def epoch(self):
        if not self.reader:
            self.reader=sqlite3.connect((core.DATA/'crease.db').as_uri()+'?mode=ro',uri=True,timeout=.65,check_same_thread=False)
            self.reader.execute('pragma query_only=on')
        value=self.reader.execute('pragma data_version').fetchone()[0]
        if value!=self.version:self.views.clear();self.version=value
        return value
    def project(self,q,flags,access):
        args=dict(live=flags['live'],weather=flags['weather'],experimental=flags['experimental'])
        key=pack([q,args])
        with self.stripes[hash(key)%len(self.stripes)]:
            with self.lock:
                version=self.epoch()
                item=self.views.get(key)
                if item and item[0]>time.monotonic():
                    self.hits+=1
                    self.views.move_to_end(key)
                    return public20.restrict(json.loads(item[1]),access)
            data=public20.beta(q,**args,access=dict(premium=True,unlocked=True))
            payload=pack(data)
            detail=data.get('major',{}).get('detail') or {}
            ttl=min(1.,float(detail.get('valid_until')or time.time()+1)-time.time())
            with self.lock:
                self.builds+=1
                if version==self.epoch() and 0<ttl and len(payload)<=150000:
                    self.views[key]=(time.monotonic()+ttl,payload)
                    if len(self.views)>64:self.views.popitem(last=False)
            return public20.restrict(data,access)
def matches(q,flags,access):
    hub=GLOBAL
    if not hub:return public20.beta(q,live=flags['live'],weather=flags['weather'],experimental=flags['experimental'],access=access)
    return hub.http.project(q,flags,access)
