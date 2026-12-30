"""Roanuz match / ball push. Ingress only persists. One server collector owns subscriptions and application."""
import contextlib,hashlib,hmac,json,sqlite3,time,zlib
import roanuz66 as r
from roanuz66 import get,put,check,add,remove,digest
PATH='/push/roanuz'
WIRE=480*1024
BODY=3*1024**2
TTL=900

def route(env):
    return env.get('PATH_INFO')==PATH and env.get('REQUEST_METHOD')=='POST' and not env.get('QUERY_STRING')

def enabled(c,s,t):
    return bool(s and s.get('push') and s.get('host') and r.allowed(s,t) and r.active_term(s,t)
                and get(c,'webhookBinding72')==s.get('pin') and s.get('pin'))

def state(c,mid):
    return get(c,'websub:'+mid,{})

def owns(c,mid,t):
    p=state(c,mid)
    return p.get('ok') and p.get('until',0)>t and not p.get('stop')

def delivering(c,mid,t):
    # Subscription success alone cannot suppress the working socket.
    hit=get(c,'hookAt:'+mid,{})
    return bool(owns(c,mid,t) and hit.get('full') and hit.get('at',0)>t-65)

def decode(raw):
    if raw.startswith(b'\x1f\x8b') or raw[:1]==b'x':
        z=zlib.decompressobj(47)
        raw=z.decompress(raw,BODY+1)
        check(len(raw)<=BODY and z.eof and not z.unused_data and not z.unconsumed_tail)
    def unique(pairs):
        data=dict(pairs);check(len(pairs)==len(data));return data
    obj=json.loads(raw.decode('utf8'),object_pairs_hook=unique)
    check(len(r.enc(obj))<=BODY)
    check(type(obj)is dict and obj.get('sport','cricket')=='cricket' and obj.get('good',True) is True and not obj.get('error'))
    d=obj.get('data',obj)
    check(type(d)is dict)
    return obj,d

def identify(obj,d):
    full=all(x in d for x in ('key','teams','status','format','play','players','start_at'))
    if full:mid=r.key(d['key'])
    else:
        check(obj.get('data_kind') in ('match-detail-update','match-related-update'))
        mid=r.key(d.get('matchkey'))
        check(isinstance(d.get('match_push_kind'),str) and 'ts' in d)
        check(d.get('ball') is None or isinstance(d.get('ball'),dict))
    for key in ('matchkey','match_key'):
        check(obj.get(key,mid)==mid and d.get(key,mid)==mid)
    return mid,full

def admit(c,env,now):
    start=time.perf_counter()
    if not (route(env) and env.get('crease.tls') and env.get('crease.external')
            and not env.get('crease.private') and env.get('crease.plan')=='viewer'
            and not env.get('HTTP_ORIGIN') and not env.get('HTTP_COOKIE')):return 403
    s=r.scope(c)
    if not enabled(c,s,now) or s['host']!=env.get('HTTP_HOST'):return 403
    supplied=env.pop('HTTP_RS_API_KEY','')
    if not (isinstance(supplied,str) and supplied and supplied.isascii() and hmac.compare_digest(s['api'],supplied)):return 403
    n=env.get('CONTENT_LENGTH','')
    if not isinstance(n,str) or not n.isdigit() or len(n)>7 or not 0<int(n)<=WIRE:return 413
    if env.get('HTTP_CONTENT_ENCODING','identity').lower() not in ('identity','gzip','deflate'):return 415
    raw=env['wsgi.input'].read(int(n))
    check(len(raw)==int(n))
    obj,d=decode(raw)
    mid,full=identify(obj,d)
    ts=d.get('ts',obj.get('ts'))
    if ts is not None:
        ts=r.epoch(ts)
        if not now-TTL<ts<=now+60:return 409
    h=digest([s['namespace'],mid,d])
    c.execute('begin immediate')
    try:
        if s!=r.scope(c) or not enabled(c,s,now):return 403
        sub=state(c,mid)
        if sub.get('pin')!=s['pin'] or not (owns(c,mid,now) or sub.get('acceptUntil',0)>now):return 403
        if get(c,'webseen:'+h):
            import evidence79
            evidence79.hook(c,s,mid,'duplicates',now)
            add(c,'hookDuplicates');c.commit();return 200
        if c.execute("select count(*) from cg_ext_roanuz66 where id glob 'webjob:*'").fetchone()[0]>=256:return 503
        end=min(now+TTL,r.bound(s,now))
        if end<=now:return 403
        put(c,'webjob:'+h,dict(d=d,mid=mid,at=now,clock=ts,full=full,pin=s['pin']),end)
        put(c,'webseen:'+h,True,r.bound(s,now))
        # Only a new authenticated, scoped callback can promote a queued 202.
        if sub.get('pending75') or sub.get('acceptUntil',0)>now and not sub.get('ok'):
            until=min(sub['deadline'],now+86400,r.bound(s,now))
            if until<=now or sub.get('stop'):return 403
            put(c,'websub:'+mid,dict(sub,ok=True,pending75=False,confirmed75=now,
                until=until,acceptUntil=0,retry=0),r.bound(s,now))
            add(c,'confirmedHooks75')
        import evidence79
        evidence79.hook(c,s,mid,'accepted',now)
        add(c,'webhookAccepted');add(c,'webhookWireBytes',int(n))
        r.state(c,hookAccepted74=now,hookQueueMs74=round((time.perf_counter()-start)*1000,2))
        c.commit()
    finally:
        if c.in_transaction:c.rollback()
    r.WAKE.set()
    return 200

def handle(env,respond):
    import rz_collector66 as col
    try:
        if not col.enabled():code=503
        else:
            with contextlib.closing(r.nowdb()) as c:
                c.execute('pragma busy_timeout=500')
                code=admit(c,env,time.time())
    except (KeyError,ValueError,AttributeError,TypeError,OverflowError,RecursionError,zlib.error):code=400
    except Exception:code=503
    from http import HTTPStatus
    return respond(str(code)+' '+HTTPStatus(code).phrase,dict(status=code==200))

def apply_one(c,s,now):
    import rz_collector66 as col
    hit=c.execute("select id,v_body,v_end from cg_ext_roanuz66 where id glob 'webjob:*' order by v_at,id limit 1").fetchone()
    if not hit:return False
    k,blob,end=hit
    with r.LOCK,c:
        job=r.unpack(blob);mid=job['mid'];ts=job['clock'];d=job['d']
        if end<=now or not enabled(c,s,now) or s!=r.scope(c) or job['pin']!=s['pin']:
            remove(c,k);add(c,'hookExpired');return True
        remove(c,k)
        prev=get(c,'summary:'+mid,{})
        prior=get(c,'hookAt:'+mid,{})
        use=False
        c.execute('savepoint hook_apply')
        try:
            # Without an event clock a backward step or an ambiguous correction needs authoritative reconciliation.
            if job['full'] and now-job['at']<65 and not (ts and ts<prior.get('clock',0)):
                m=col.ev.summary(d);check(m['mid']==mid)
                def pos(x):return (len(x['periods']),x['periods'][-1]['legal']) if x.get('periods') else (0,0)
                if prev:
                    check(prev['status']!='Completed' or m['status']=='Completed')
                    check(prev['status']!='Live' or m['status']!='Upcoming')
                    check(pos(m)>=pos(prev))
                    if pos(m)==pos(prev) and (m.get('last')!=prev.get('last') or m.get('periods')!=prev.get('periods')) and not (ts and ts>prior.get('clock',0)):raise ValueError()
                    if job['at']<prev.get('received',0):raise ValueError()
                if prev.get('revision')==digest(m) and get(c,'socket:'+mid,{}).get('payload74')==digest(d):
                    add(c,'duplicateTransport74')
                else:
                    col.accept_match(c,s,m,d,job['at'])
                    add(c,'hookFull')
                use=True
                # Only count a queued, due refresh which the full match actually replaced.
                token='task:'+digest(['match',[mid]])
                old=get(c,token)
                priority=c.execute('select v_count from cg_ext_roanuz66 where id=?',(token,)).fetchone()
                periodic=not old or (not old['tries'] and (priority[0]>=2 or not prev) and old['due']<=now+70)
                if m['status']=='Live' and periodic and not get(c,'repair:'+mid):
                    if old and old['due']<=now:
                        import evidence79
                        evidence79.hook(c,s,mid,'dueReplaced',now)
                        add(c,'duePollsReplaced')
                    r.enqueue(c,'match',[mid],now+70,2,True)
                elif m['status']=='Completed':remove(c,token)
        except (ValueError,KeyError,IndexError,TypeError,AttributeError,OverflowError):
            c.execute('rollback to hook_apply');add(c,'hookInvalidFull')
        finally:c.execute('release hook_apply')
        if not use:
            b=d.get('ball') or {}
            if b and (b.get('is_delete') or d.get('push_reason')=='Update'):
                i=b.get('batting_order');n=b.get('over')
                if type(i)is int and 1<=i<=len(prev.get('periods',[])) and type(n)is int and 1<=n<=1000:
                    inn=prev['periods'][i-1]['innings']
                    r.enqueue(c,'balls',[mid,inn+'_'+str(n)],now,1)
            r.enqueue(c,'match',[mid],now,0);add(c,'hookReconcile')
        import evidence79
        evidence79.hook(c,s,mid,'full' if use else 'reconcile',now)
        put(c,'hookAt:'+mid,dict(at=now,clock=max(ts or 0,prior.get('clock',0)),full=use),r.bound(s,now))
        if use:
            add(c,'hookApplied78')
            add(c,'hookMillis78',max(0,round((now-job['at'])*1000)))
            r.state(c,webhookAt=now,mode='Webhook',lastSuccess=now)
        else:r.state(c,hookRecoveryAt74=now)
    return True

def no_retry76(entry,s,match,op):
    return entry.get('pin')==s['pin'] and entry.get('rejected76')==[op,match.get('status'),match.get('start')]

def maintain(c,s,t):
    if not enabled(c,s,t) or get(c,'subScan72',0)>t:return
    with c:
        put(c,'subScan72',t+30)
        for _,entry,_,end,_ in r.listing(c,'websub:'):
            mid=entry['mid']
            m=get(c,'summary:'+mid,{})
            if entry.get('pin')!=s['pin'] or entry.get('stop') or entry.get('retry',0)>t:continue
            if no_retry76(entry,s,m,'unsubscribe'):continue
            if (entry.get('ok') or entry.get('pending75')) and (m.get('status')=='Completed' or t>=entry.get('deadline',0)):
                r.enqueue(c,'unsubscribe',[mid],t,1)
        if get(c,'cap:subscribe')=='Denied':return
        for _,v,_,end,_ in r.listing(c,'watch72:'):
            mid=v['mid']
            if end<=t or t<v['start']-1800:continue
            m=get(c,'summary:'+mid,{})
            if m.get('status')=='Completed':continue
            sub=state(c,mid)
            if no_retry76(sub,s,m,'subscribe'):continue
            if sub.get('stop') or sub.get('retry',0)>t or sub.get('until',0)>t+(0 if sub.get('pending75') else 300):continue
            r.enqueue(c,'subscribe',[mid],t,1)

def subscription(c,s,k,mid,t):
    want=k=='subscribe';old=state(c,mid);m=get(c,'summary:'+mid,{})
    if no_retry76(old,s,m,k):return
    if want and (not enabled(c,s,t) or old.get('retry',0)>t):return
    if want:
        watch=get(c,'watch72:'+mid)
        if not watch or m.get('status')=='Completed' or old.get('stop') or old.get('until',0)>t+(0 if old.get('pending75') else 300):return
        deadline=watch['until']
        if deadline<=t:return
    else:
        if not (old.get('ok') or old.get('pending75')) or old.get('stop') or old.get('pin')!=s['pin']:return
        deadline=old['deadline']
    # Keep durable idempotency state before POST. Subscription API is idempotent per match and method.
    name='websub:'+mid
    current=dict(old,mid=mid,pin=s['pin'],deadline=deadline,acceptUntil=t+60,retry=t+120)
    current.pop('rejected76',None)
    with c:put(c,name,current,r.bound(s,t))
    try:
        payload,_=r.fetch(c,s,k,[mid],None)
        check(payload and payload.get('good',True) is True and not payload.get('error'))
        if payload.get('queued75') is True:
            with c:
                c.execute('begin immediate')
                if s!=r.scope(c):return
                live=state(c,mid)
                if live.get('pin')!=s['pin']:return
                # A callback can win the race with the subscribe response.
                arrived=want and live.get('confirmed75',0)>=t
                until=min(deadline,t+86400,r.bound(s,t)) if want else 0
                waiting=bool(want and not arrived and until>t)
                put(c,name,dict(live,ok=arrived,pending75=waiting,stop=not want,
                    until=until,acceptUntil=until if waiting else 0,retry=0),r.bound(s,t))
                add(c,k+'Queued75');r.state(c,subscriptionError='',lastQueued75=t)
                if want and not enabled(c,s,t):r.enqueue(c,'unsubscribe',[mid],t,0)
            return
        row=payload.get('data')
        check(row is True or isinstance(row,dict) and row and row.get('success',True) is True and row.get('status') is not False)
        if isinstance(row,dict):check(row.get('match_key',mid)==mid)
        until=min(deadline,t+24*3600)
        if want and isinstance(row,dict) and row.get('expires'):until=min(until,r.epoch(row['expires']))
        check(not want or until>t)
    except Exception as exc:
        with c:
            if s!=r.scope(c):return
            delay=21600 if isinstance(exc,r.Hold) and str(exc) in ('HTTP 402','HTTP 403','HTTP 404') else 300
            if isinstance(exc,r.Hold) and str(exc).startswith('HTTP 400 /'):
                current['rejected76']=[k,m.get('status'),m.get('start')]
                add(c,'rejectedHooks76');delay=0
            put(c,name,dict(current,retry=t+delay,acceptUntil=0),r.bound(s,t))
            add(c,'subscriptionFailures');r.state(c,subscriptionError=k+' · '+(str(exc) if isinstance(exc,r.Hold) else 'Invalid or unavailable response'))
        return
    with c:
        if s!=r.scope(c):return
        put(c,name,dict(current,ok=want,pending75=False,stop=not want,until=until if want else 0,acceptUntil=0,retry=0),r.bound(s,t))
        add(c,k+'OK');r.state(c,subscriptionError='',lastSubscription=t)
