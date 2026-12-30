"""One TLS Socket.IO namespace via Engine.IO v4 polling, without a WS downgrade."""
import base64,json,random,threading,time,contextlib,urllib.parse
import roanuz66 as r,rz_collector66 as collector
HOST='socket.sports.roanuz.com'
PATH='/v5/websocket/?EIO=4&transport=polling'
NS='/cricket,'
class Rejoin(Exception):pass
class Denied(Exception):pass
def targets(c,s):
    t=time.time()
    if not (collector.enabled() and s and s.get('push') and r.active_term(s,t) and
        r.scope(c)==s and r.allowed(s,t) and r.get(c,'cap:push')!='Denied' and
        r.get(c,'token',{}).get('expires',0)>t+35):return set()
    account=r.get(c,'account',{})
    if (r.core.DATA/'server35.flag').exists():
        import live_costs
        budget=live_costs.budget(c,r.core.DATA,t)
        if budget['paused'] or budget['level'] in ('Stop','Review'):return set()
    if account.get('retry',0)>t or r.remaining(s,account,t)==0:return set()
    import rz_push72 as hook
    using=hook.enabled(c,s,t)
    return {i['mid'] for _,i,_,end,_ in r.listing(c,'live:') if end>t and not (using and hook.delivering(c,i['mid'],t))}
def decode(value):
    if isinstance(value,bytes):
        if value.startswith(b'\x1f\x8b'):value=r.inflate(value,31)
        value=value.decode('utf-8')
    if type(value)is str:value=json.loads(value)
    r.check(type(value)is dict)
    return value
def notice(c,s,joined,message):
    data=decode(message)
    body=data.get('data') or data
    mid=r.key(body.get('match_key') or body.get('key') or data.get('match_key'))
    r.check(mid in joined)
    stamp=r.digest(data);now=time.time()
    with r.LOCK,c:
        if s!=r.scope(c) or not r.allowed(s,now) or not r.get(c,'live:'+mid):raise Rejoin()
        import rz_push72 as hook
        if hook.enabled(c,s,now) and hook.delivering(c,mid,now):raise Rejoin()
        r.add(c,'socketMessages')
        if r.get(c,'socket:'+mid,{}).get('hash')==stamp:
            r.add(c,'duplicateNotices');return
        accepted=0
        if all(x in body for x in ('key','teams','status','format','play','players','start_at')):
            m=collector.ev.summary(body);r.check(m['mid']==mid)
            prev=r.get(c,'summary:'+mid)
            if prev and prev['periods'] and m['periods'] and (len(prev['periods']),prev['periods'][-1]['legal'])>(len(m['periods']),m['periods'][-1]['legal']):
                r.enqueue(c,'match',[mid],now,0)
            elif prev and (prev['status']=='Completed' and m['status']!='Completed' or
                    prev['status']=='Live' and m['status']=='Upcoming' or
                    prev.get('periods')==m.get('periods') and prev.get('last')!=m.get('last')):
                r.enqueue(c,'match',[mid],now,0)
            else:
                collector.accept_match(c,s,m,body,now)
                accepted=now
                if m['status']=='Live' and r.get(c,'complete:'+mid):
                    code='task:'+r.digest(['match',[mid]])
                    job=r.get(c,code)
                    if job and not job['tries'] and job['due']<now+60:
                        if job and job['due']<=now:r.add(c,'duePollsReplaced')
                        r.enqueue(c,'match',[mid],now+60,1,True)
        else:
            r.enqueue(c,'match',[mid],now,0)
        r.put(c,'socket:'+mid,dict(last=now,hash=stamp,accepted=accepted,payload74=r.digest(body) if accepted else None),now+90)
        r.put(c,'cap:push','Joined and received a match message')
        r.state(c,mode='Socket',pushAt=now)
    r.WAKE.set()
def session(c,s,stop):
    wanted=targets(c,s)
    if not wanted:return
    route=PATH;joined=set();auth=r.get(c,'token')['token']
    def packet(text=None,timeout=35):
        code,h,b,size=r.http(HOST,route,None if text is None else text.encode(),{'Content-Type':'text/plain;charset=UTF-8'},timeout)
        with c:
            r.add(c,'socketHTTP');r.add(c,'socketBytes',size)
            if code==429:
                a=r.get(c,'account',{});a['retry']=r.retry(h.get('retry-after'),time.time());r.put(c,'account',a)
        if code in (401,403):raise Denied()
        r.check(code==200)
        if text is not None:r.check(b==b'ok')
        return b.decode('utf8')
    hello=packet(timeout=10);r.check(hello.startswith('0'))
    hs=json.loads(hello[1:])
    route+='&sid='+urllib.parse.quote(r.key(hs['sid']),safe='')
    timeout=min(70,max(5,(int(hs['pingInterval'])+int(hs['pingTimeout']))/1000))
    with c:r.state(c,transport='Secure handshake. Waiting for room acknowledgement.')
    try:
        packet('40'+NS)
        connected=False;binary=False;start=time.time()
        while not stop.is_set() and targets(c,s)==wanted:
            for msg in packet(timeout=timeout).split('\x1e'):
                if stop.is_set() or targets(c,s)!=wanted:raise Rejoin()
                if msg=='2':packet('3');continue
                if msg.startswith(('1','41','44')):raise Rejoin()
                if msg.startswith('40'+NS) and not connected:
                    connected=True
                    for mid in sorted(wanted):
                        packet('42'+NS+r.enc(['connect_to_match',dict(token=auth,match_key=mid)]).decode())
                        with c:r.add(c,'subscriptions')
                    continue
                if msg.startswith('451-'+NS):
                    data=json.loads(msg[4+len(NS):])
                    r.check(data==['on_match_update',{'_placeholder':True,'num':0}])
                    binary=True;continue
                if binary and msg.startswith('b'):
                    binary=False;notice(c,s,joined,base64.b64decode(msg[1:],validate=True));continue
                r.check(connected and msg.startswith('42'+NS))
                name,data=json.loads(msg[2+len(NS):])
                if name=='on_error':raise Denied()
                if name=='on_match_joined':
                    mid=r.key(decode(data)['key']);r.check(mid in wanted)
                    joined.add(mid)
                    with c:r.state(c,transport='Room acknowledged. Waiting for first valid update.',joined=len(joined))
                elif name=='on_match_update':notice(c,s,joined,data)
            if time.time()-start>40 and joined!=wanted:raise Rejoin()
    finally:
        try:packet('41'+NS+'\x1e1',5)
        except Exception:pass
        with c:r.state(c,mode='REST fallback',joined=0)
def run(stop):
    failure=0
    while not stop.is_set():
        try:
            with contextlib.closing(r.nowdb()) as c:
                s=r.scope(c)
                if not targets(c,s):stop.wait(5);continue
                try:session(c,s,stop);failure=0
                except Denied:
                    with c:
                        if r.scope(c)==s:
                            r.put(c,'cap:push','Denied')
                            r.state(c,transport='Match push unavailable. Using REST for permitted matches.')
                    failure+=1
                except Exception:
                    with c:
                        r.add(c,'reconnects');r.state(c,transport='Connection interrupted. REST fallback.')
                    failure+=1
        except Exception:failure+=1
        stop.wait(min(120,2**min(failure,7))+random.random())
