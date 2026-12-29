"""One persistent v5 queue for the whole service. No upstream work on visitor threads."""
import datetime,random,re,shutil,threading,time,contextlib
import roanuz66 as r,rz_events66 as ev
from roanuz66 import check,key,put,get,remove,listing,enqueue,add,digest,day
MAX_BUFFER=256*1024*1024
SERIAL=threading.Lock()
def pressure(c):
    n=c.execute("select coalesce(sum(length(v_body)),0) from cg_ext_roanuz66 where id glob 'batch:*'").fetchone()[0]
    return n>=MAX_BUFFER or shutil.disk_usage(r.core.DATA).free<512*1024**2
def bundle(c,s,k,body,t,mid='',original=None):
    end=r.retention(s,t)
    if not s['transfer'] or end<=t:return
    item=dict(schema=66,kind=k,source='Roanuz',mid=mid,value=body,project=s['namespace'],keep=end,
              observed=t,studyStart=s['studyStart'],training=s['training'],original=original)
    if s.get('rolling68'):item['rolling68']=True
    stamp=digest([s['namespace'],k,mid,body,original])
    if get(c,'ack:'+stamp) or get(c,'batch:'+stamp):return
    if pressure(c):
        add(c,'bufferHeld');r.state(c,buffer='Storage pressure. History paused, check the laptop.')
        return
    put(c,'batch:'+stamp,item,end)
def purge(c,t):
    window=r.WINDOW68 if r.scope(c).get('rolling68') else 172800
    late=c.execute("select count(*) from cg_ext_roanuz66 where id glob 'batch:*' and v_at<?",(t-window,)).fetchone()[0]
    if late:r.state(c,buffer='Offline beyond buffer window. Checking outstanding receipts.',overdue=late)
    else:r.state(c,buffer='Within buffer window',overdue=0)
    lost=c.execute("select count(*) from cg_ext_roanuz66 where id glob 'batch:*' and v_end<=?",(t,)).fetchone()[0]
    if lost:
        add(c,'expiredUnacknowledged',lost)
        r.state(c,overdue=0,buffer='Expired before receipt · check the laptop connection.')
    c.execute("delete from cg_ext_roanuz66 where v_end>0 and v_end<=? and id not glob 'task:*' and id not glob 'infer:*'",(t,))
def cards(c,s,k,args,d,t):
    rows=ev.calendar(d);valid=0
    for raw in rows:
        try:m=ev.basic(raw)
        except (KeyError,TypeError,ValueError,AttributeError):add(c,'skippedFixtures');continue
        valid+=1
        mid=m['mid'];dist=m['start']-t
        if k=='history' and (m['start']<s['since'] or dist>0):continue
        if -7*86400<=dist<=31*86400 and not get(c,'summary:'+mid):
            prev=get(c,'fixture:'+m['id'])
            if not prev or prev['status']!='Completed':
                put(c,'fixture:'+m['id'],dict(m,received=t),r.bound(s,t))
        if m['status']=='Completed':
            if not (s['since'] and m['start']>=s['since'] or dist>=-86400):continue
            if get(c,'finished:'+mid):continue
            enqueue(c,'match',[mid],t,5 if dist<-86400 else 2)
        elif m['status']=='Live':enqueue(c,'match',[mid],t,0)
        elif dist<172800 and dist>-86400:enqueue(c,'match',[mid],t,2)
        elif dist>=172800:enqueue(c,'match',[mid],m['start']-172800,3)
    group=len(args)>1
    nxt=d.get('next_page_key') or (d.get('month') or {}).get('next_page_key')
    if group and nxt:
        check(str(nxt).isdigit() and int(nxt)>int(args[1]))
        enqueue(c,k,[args[0],str(nxt)],t,6 if k=='history' else 3)
    elif k=='history':
        prev=(datetime.date.fromisoformat(args[0]+'-01')-datetime.timedelta(days=1)).isoformat()[:7]
        if not group:enqueue(c,k,[args[0],'1'],t,6)
        if group and prev>=day(s['since'])[:7]:enqueue(c,k,[prev],t,6)
    if valid:
        add(c,'fixtureRows',valid)
        if k=='history':r.state(c,historyMonth=args[0])
    if k=='fixtures' and not args and s['included']:
        for days in (0,2):
            month=day(t+days*86400)[:7]
            enqueue(c,k,[month,'1'],t,3)
            if month!=day(t)[:7]:enqueue(c,k,[month],t,3)
    if k=='featured' and s['rankings']:
        for fmt in ('t20','oneday','test'):
            for sex in ('male','female'):
                for role in ('batsman','bowler','all_rounder'):
                    a=[fmt,sex,role]
                    if not get(c,'rank:'+digest(a)):enqueue(c,'rankings',a,t,4)
    return valid
def board(c,s,m,t):
    mid=m['mid'];before=get(c,'summary:'+mid)
    if before and before['status']=='Completed' and m['status']!='Completed':return
    change=not before or before['revision']!=digest(m)
    ttl=r.bound(s,t)
    visible=m['start']>=t-7*86400
    if change:
        if s['transfer']:bundle(c,s,'match',m,t,mid)
        add(c,'matchChanges')
        if m['status']=='Live':r.state(c,lastChange=t)
    if m['xi']:put(c,'cap:lineup','Confirmed XI received')
    if any(m['squad']):put(c,'cap:squad','Player list received')
    if visible:
        put(c,'fixture:'+m['id'],dict(m,received=t),ttl)
    if get(c,'summary:'+mid,{}).get('revision')!=digest(m) and m['status']!='Live':
        remove(c,'live:'+mid)
    put(c,'summary:'+mid,dict(m,received=t,revision=digest(m)),ttl)
    if m['status']=='Live':
        put(c,'live:'+mid,dict(mid=mid,group=m['group']),min(ttl,t+1900))
        r.state(c,updated=t)
    else:remove(c,'live:'+mid)
    if m['group']!='MG100' or not m['periods'] or m['status']=='Upcoming':
        if m['status']=='Completed':put(c,'finished:'+mid,'Scorecard only',r.retention(s,t) or ttl)
        return
    if change:remove(c,'view:'+m['id'])
    if change or not get(c,'complete:'+mid):
        reconcile(c,s,mid,t)
def fetch_page(c,mid,cursor,t,priority):
    enqueue(c,'balls',[mid,cursor],t,priority)
def reconcile(c,s,mid,t):
    m=get(c,'summary:'+mid)
    if not m:return
    live=m['status']=='Live'
    priority=1 if live else 5
    prefix='over:'+mid+':'
    pages=[x for _,x,*_ in listing(c,prefix)]
    if not pages:
        fetch_page(c,mid,'FIRST-OVER',t,priority);return
    by={(p['innings'],p['over']):p for p in pages}
    try:
        seq=ev.reconcile(m,pages)
        if live and m['last'] and m['current'] in seq:
            check(seq[m['current']] and seq[m['current']][-1]['id']==m['last'])
    except ValueError:
        remove(c,'complete:'+mid);remove(c,'view:'+m['id']);remove(c,'infer:'+mid)
        attempt=get(c,'repair:'+mid,{})
        n=attempt.get('n',0) if attempt.get('rev')==m['revision'] else 0
        cursor=None;choices=[]
        for period in m['periods']:
            inn=period['innings'];items=[p for p in pages if p['innings']==inn]
            span=max(1,(period['legal']+5)//6)
            for num in range(1,span+1):
                p=by.get((inn,num))
                if not p:
                    cursor=inn+'_'+str(num);break
                if num<span and sum(e['legal'] for e in p['balls'])<6:
                    cursor=inn+'_'+str(num);break
            if cursor:break
            bb=[b for p in items for b in p['balls']]
            if any(sum(b[k] for b in bb)!=period[k2] for k,k2 in [('runs','runs'),('legal','legal'),('wicket','wickets')]):
                choices.extend(inn+'_'+str(j) for j in range(max(span,len(items)),0,-1))
        if not cursor and choices:cursor=choices[n%len(choices)]
        if not cursor:
            last=m['periods'][-1];cursor=last['innings']+'_'+str(max(1,(last['legal']+5)//6))
        if attempt.get('rev')==m['revision'] and attempt.get('cursor')==cursor and n>=3:
            add(c,'heldGaps');r.state(c,gap='Unresolved over. Predictions held until a new revision.')
            return
        if n>=max(6,len(pages)+3):
            add(c,'heldGaps');return
        put(c,'repair:'+mid,dict(rev=m['revision'],cursor=cursor,n=n+1),r.bound(s,t))
        fetch_page(c,mid,cursor,t+min(90,5*n) if n and cursor==attempt.get('cursor') else t,priority)
        return
    remove(c,'repair:'+mid)
    rev=digest([m['revision'],seq]);ttl=r.bound(s,t)
    prev=get(c,'complete:'+mid)
    if prev==rev:return
    put(c,'complete:'+mid,rev,ttl)
    if m['status']=='Completed' and all(p['done'] for p in m['periods']):
        if not get(c,'finished:'+mid):add(c,'completed')
        put(c,'finished:'+mid,rev,r.retention(s,t) or ttl)
        bundle(c,s,'closed',dict(revision=m['revision'],sha=digest(seq),size=sum(map(len,seq.values()))),t,mid)
    if live or get(c,'pending:'+mid):
        put(c,'infer:'+mid,dict(rev=rev,mid=mid),ttl)
def over(c,s,k,args,d,t):
    mid=args[0];m=get(c,'summary:'+mid)
    if not m:
        enqueue(c,'match',[mid],t,2);return False
    p=ev.page(d);cursor=p['innings']+'_'+str(p['over'])
    check(len(args)==1 or args[1]==cursor or args[1]=='FIRST-OVER' and p['over']==1 and p['innings']==m['periods'][0]['innings'])
    if k=='commentary':
        rows=[{a:b[a] for a in ('key','comment','shot_type','delivery_line','bowling_speed','updated_time') if a in b} for b in d['over']['balls']]
        if any(b.get('comment') for b in rows):
            bundle(c,s,'commentary',rows,t,mid);return True
        return False
    name='over:'+mid+':'+cursor
    old=get(c,name,{});ids={x['id']:x for x in old.get('balls',[])}
    fresh={x['id']:x for x in p['balls']}
    if any(fresh[i]['updated']<ids[i]['updated'] for i in fresh.keys()&ids.keys()):
        add(c,'obsoletePages');return False
    deleted=len(ids.keys()-fresh.keys());new=len(fresh.keys()-ids.keys())
    corrected=sum(ids[i]!=fresh[i] for i in fresh.keys()&ids.keys())
    if deleted or corrected or new or not old:
        add(c,'corrections',corrected);add(c,'deleted',deleted)
        if deleted or corrected:
            # Immutable forecasts stay intact. Mark target revisions separately.
            for _,item,*_ in list(listing(c,'result:')):
                if item.get('mid')==mid and item['delivery'] in ids and item['hash']!=digest(fresh.get(item['delivery'])):
                    put(c,'withdrawn:'+item['revision'],dict(reason='Target corrected or deleted',at=t),r.bound(s,t))
        # Count distinct identities once even if a deleted delivery reappears.
        first=0
        for event_id in fresh.keys()-ids.keys():
            marker='seen:'+digest([mid,p['innings'],event_id])
            if not get(c,marker):
                first+=1;put(c,marker,True,r.retention(s,t) or r.bound(s,t))
        add(c,'unique',first)
        remove(c,'view:'+m['id']);remove(c,'infer:'+mid)
        if s['transfer']:
            raw=d if s['commentary'] else None
            bundle(c,s,'over',p,t,mid,raw)
    add(c,'duplicates',len(fresh)-new-corrected)
    put(c,name,p,r.bound(s,t))
    if s['commentary'] and not any(b.get('comment') for b in d['over']['balls']):
        enqueue(c,'commentary',[mid,cursor],t,5)
    if p['next'] and p['next']!=cursor and not get(c,'over:'+mid+':'+p['next']):
        fetch_page(c,mid,p['next'],t,1 if m['status']=='Live' else 5)
    else:reconcile(c,s,mid,t)
    return bool(fresh)
def embedded(c,s,m,related,t):
    inn=m['current'];n=m['periods'][-1]['legal'];num=(n+5)//6
    if not n or not related[m['last']]['team_score']['ball_count']:return
    old=[v for _,v,*_ in listing(c,'over:'+m['mid']+':')]
    if any(p['innings']==inn and p['over']>num for p in old):return
    group=[b for b in related.values() if b.get('innings')==inn and b.get('overs') and b['overs'][0]==num-1]
    if not group or m['last'] not in {b['key'] for b in group}:return
    cursor=inn+'_'+str(num)
    candidate=dict(over=dict(index=dict(innings=inn,over_number=num),balls=group))
    page=ev.page(candidate)
    prev=[p for p in old if p['innings']!=inn or p['over']!=num]
    ev.reconcile(m,[*prev,page])
    if page['balls'][-1]['id']!=m['last']:return
    over(c,s,'balls',[m['mid'],cursor],candidate,t)
    if get(c,'complete:'+m['mid']):
        for a in (cursor,'FIRST-OVER'):
            remove(c,'task:'+digest(['balls',[m['mid'],a]]))
        add(c,'embeddedOverHits')
def accept(c,s,k,args,d,t):
    if k in ('fixtures','featured','history'):ok=cards(c,s,k,args,d,t)
    elif k=='match':
        m=ev.summary(d);check(m['mid']==args[0])
        board(c,s,m,t);ok=True
        # Use the Match API's embedded recent deliveries when the resulting prefix reconciles.
        related=(d.get('play') or {}).get('related_balls') or {}
        if m['status']=='Live' and m['group']=='MG100' and m.get('last') in related and m.get('current'):
            try:embedded(c,s,m,related,t)
            except (KeyError,TypeError,IndexError,ValueError):add(c,'partialEmbedded')
    elif k=='rankings':
        check([d['format'],d['gender'],d['role']]==args and d['association']['key']=='c__board__icc__c2ab7ee61')
        ok=d.get('ranks') and r.epoch(d['release_date'])<=t and all(v['rank']>0 and key(v['player']['key']) for v in d['ranks'])
        if ok:
            put(c,'rank:'+digest(args),d,r.bound(s,t))
            bundle(c,s,'rankings',d,t)
    else:ok=over(c,s,k,args,d,t)
    if ok:put(c,'cap:'+k,'Data received')
    elif not get(c,'cap:'+k):put(c,'cap:'+k,'Empty or unconfirmed')
    return bool(ok)
def interval(c,k,args,t):
    if k=='featured':return 3600
    if k=='fixtures' and not args:return 10800
    if k!='match':return
    m=get(c,'summary:'+args[0])
    if not m:return
    if m['status']=='Upcoming':return min(max(60,m['start']-t),3600 if m['start']-t<86400 else 10800)
    if m['status']=='Live':
        if m['group']!='MG100':return 900
        return 60 if get(c,'socket:'+m['mid'],{}).get('last',0)>t-60 else 5
def permitted(s,k,t):
    return (r.active_term(s,t)
        and (k!='rankings' or s['rankings']) and (k!='history' or s['since'] and s['transfer'])
        and (k!='commentary' or s['commentary'] and s['transfer']))
def perform(c,s,code,job,priority,t):
    k,args=job['k'],job['args']
    meta=get(c,'etag:'+code,{})
    probe=k=='fixtures' and not args and not get(c,'probe:'+s['pin'])
    if not permitted(s,k,t) and not probe:return
    if get(c,'cap:'+k)=='Denied':return
    if meta.get('next',0)>t:
        with c:enqueue(c,k,args,meta['next'],priority,True)
        return
    try:
        data,h=r.fetch(c,s,k,args,meta.get('etag'))
        now=time.time()
        with r.LOCK,c:
            if s!=r.scope(c) or not r.allowed(s,now):return
            remove(c,code)
            if probe and not permitted(s,k,t):
                # A key-only connection test never queues or persists match content.
                check(data is not None)
                valid=bool(ev.calendar(data['data']))
                put(c,'probe:'+s['pin'],dict(at=now,fixtures=valid))
                r.state(c,state='Connection checked',reason='Save & Connect to start the included feed.',lastSuccess=now)
                return
            if data is None:
                add(c,'cacheHits')
                if k=='match' and (m:=get(c,'summary:'+args[0])):
                    m['received']=now;put(c,'summary:'+args[0],m,r.bound(s,now))
                    if get(c,'fixture:'+m['id']):put(c,'fixture:'+m['id'],m,r.bound(s,now))
            else:accept(c,s,k,args,data['data'],now)
            if probe:put(c,'probe:'+s['pin'],True)
            ttl=interval(c,k,args,now)
            age=re.search(r'max-age=(\d+)',h.get('cache-control',''),re.I)
            hint=(data or {}).get('cache') or {}
            seconds=max(int(age[1]) if age else 0,int(hint.get('max_age') or 0),5 if k in ('balls','match') else 0)
            if k in ('match','fixtures','featured','balls'):
                put(c,'etag:'+code,dict(next=now+seconds,etag=h.get('etag') or (meta.get('etag') if data is None else None)),r.bound(s,now))
            if ttl and permitted(s,k,now):
                enqueue(c,k,args,now+max(ttl,seconds),0 if k=='match' and ttl<=900 else 2)
            if not permitted(s,k,t):
                r.state(c,state='Needs attention',reason='Connection checked. Save & Connect to start the included feed.')
            elif any(get(c,'cap:'+name)=='Data received' for name in ('fixtures','match','featured')):
                r.state(c,state='Connected',reason='',lastSuccess=now)
            else:r.state(c,state='Connecting',reason='Authenticated. Waiting for non-empty match data.')
    except Exception as exc:
        with r.LOCK,c:
            if r.scope(c)!=s:return
            what=str(exc) if isinstance(exc,r.Hold) else type(exc).__name__
            add(c,'failedJobs')
            account=get(c,'account',{})
            if what in ('HTTP 403','HTTP 404','HTTP 400','HTTP 402') or job['tries']>=6 and priority>=3:
                remove(c,code)
                if what=='HTTP 402':put(c,'scope',dict(s,blocked='Account access requires review. No purchase made.'))
            else:
                job['tries']+=1;add(c,'retries')
                due=max(time.time()+min(3600,2**min(12,job['tries']))+random.random(),account.get('retry',0))
                job.update(due=due);put(c,code,job,due,priority)
            r.state(c,lastError=k+' · '+what,failedAt=time.time())
            if k in ('fixtures','featured','match') or what=='HTTP 429':
                r.state(c,state='Needs attention',reason=k+' · '+what)
def step(c):
    t=time.time();s=r.scope(c)
    if not s:return 15
    if t-get(c,'swept',0)>300:
        with c:purge(c,t);put(c,'swept',t)
    if not r.allowed(s,t):return 30
    acc=get(c,'account',{})
    if acc.get('retry',0)>t or r.remaining(s,acc,t)==0:
        with c:r.state(c,state='Needs attention',reason='Allowance exhausted' if r.remaining(s,acc,t)==0 else 'Provider backoff')
        return 30
    late=get(c,'health',{}).get('overdue')
    backlog=bool(late or pressure(c))
    with c:
        for code,b,n in c.execute("select id,v_body,v_count from cg_ext_roanuz66 where id glob 'task:*' and v_end<=? order by v_count,v_end limit 24",(t,)).fetchall():
            job=r.unpack(b);k=job['k']
            if (not permitted(s,k,t) and not(k=='fixtures' and not job['args'] and not get(c,'probe:'+s['pin']))) or get(c,'cap:'+k)=='Denied':
                remove(c,code);continue
            if backlog and n>=4:continue
            break
        else:return 1
    perform(c,s,code,job,n,t)
    return 0.3
def enabled():
    import channels44,worker
    return not (worker.offline() or channels44.paused('providers') or channels44.settings().get('pauseCalls'))
def run(stop):
    if not SERIAL.acquire(False):return
    try:
        while not stop.is_set():
            delay=10
            try:
                with contextlib.closing(r.nowdb()) as c:
                    if not r.scope(c):delay=15
                    elif enabled():delay=step(c)
                    elif r.scope(c):
                        with c:purge(c,time.time())
            except Exception:delay=10
            r.WAKE.wait(delay);r.WAKE.clear()
    finally:SERIAL.release()
def start(stop):
    import rz_live66,rz_socket66,rz_archive66
    for f in (run,rz_live66.run,rz_socket66.run,rz_archive66.server):
        threading.Thread(target=f,args=(stop,),name='Roanuz-'+f.__module__,daemon=True).start()
