"""One persistent v5 queue for the whole service. No upstream work on visitor threads."""
import datetime,random,re,shutil,threading,time,contextlib
import match71 as cx
import reliability78 as reliability
import roanuz66 as r,rz_events66 as ev,rz_match69 as mx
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
    if not get(c,'catchup69') and r.active_term(r.scope(c),t):
        # Seed only recent scorecards that predate the compact card projection.
        for _,v,_,until,_ in listing(c,'fixture:'):
            if until>t and t-86400<=v['start']<=t+172800 and v['format'] in ('ODI','T20') and not get(c,'card:'+v['mid']):
                enqueue(c,'match',[v['mid']],t,2 if v['status']!='Completed' else 4)
        put(c,'catchup69',True)
    if not get(c,'missingCard70') and r.active_term(r.scope(c),t):
        # One bounded repair of recent, visible scorecards. Reuse existing jobs.
        for _,v,_,until,_ in listing(c,'fixture:'):
            if until<=t or v.get('status')!='Completed' or not t-86400<=v['start']<=t:continue
            if v['format'] not in ('T20','ODI') or not v.get('periods'):continue
            if not get(c,'card:'+v['mid']):enqueue(c,'match',[v['mid']],t,3)
        put(c,'missingCard70',True)
    if not get(c,'warm71') and r.active_term(r.scope(c),t):
        for _,v,_,expires,_ in listing(c,'summary:'):
            if expires<=t or v['status']!='Upcoming' or not -7200<v['start']-t<7200:continue
            cx.remember(c,v,t,expires)
            if v['format'] in ('T20','ODI') and v.get('group')=='MG100':
                enqueue(c,'match',[v['mid']],t,1)
                put(c,'pre69:'+v['mid'],dict(mid=v['mid'],revision=v['revision']),min(expires,v['start']))
        put(c,'warm71',True)
    late=c.execute("select count(*) from cg_ext_roanuz66 where id glob 'batch:*' and v_at<?",(t-window,)).fetchone()[0]
    if late:r.state(c,buffer='Offline beyond buffer window. Checking outstanding receipts.',overdue=late)
    else:r.state(c,buffer='Within buffer window',overdue=0)
    lost=c.execute("select count(*) from cg_ext_roanuz66 where id glob 'batch:*' and v_end<=?",(t,)).fetchone()[0]
    if lost:
        add(c,'expiredUnacknowledged',lost)
        r.state(c,overdue=0,buffer='Expired before receipt · check the laptop connection.')
    c.execute("delete from cg_ext_roanuz66 where v_end>0 and v_end<=? and id not glob 'task:*' and id not glob 'infer:*'",(t,))
def advance_history(c,s,args,nxt,t):
    if len(args)==1:enqueue(c,'history',[args[0],'1'],t,6)
    elif nxt:enqueue(c,'history',[args[0],str(nxt)],t,6)
    else:
        prev=(datetime.date.fromisoformat(args[0]+'-01')-datetime.timedelta(days=1)).isoformat()[:7]
        if prev>=day(s['since'])[:7]:enqueue(c,'history',[prev],t,6)

def cards(c,s,k,args,d,t):
    rows=ev.calendar(d);valid=0
    for raw in rows:
        try:m=ev.basic(raw)
        except (KeyError,TypeError,ValueError,AttributeError):add(c,'skippedFixtures');continue
        valid+=1
        mid=m['mid'];dist=m['start']-t
        if dist<-86400 and m['status']=='Completed':put(c,'past72:'+mid,True,r.bound(s,t))
        if m['status']!='Completed':watch(c,s,m,t)
        if k=='history' and (m['start']<s['since'] or dist>0):continue
        if -7*86400<=dist<=31*86400 and not get(c,'summary:'+mid):
            prev=get(c,'fixture:'+m['id'])
            if not prev or prev['status']!='Completed':
                put(c,'fixture:'+m['id'],dict(m,received=t),r.bound(s,t))
        if m['status']=='Completed':
            if not (s['since'] and m['start']>=s['since'] or dist>=-86400):continue
            if get(c,'finished:'+mid):continue
            enqueue(c,'match',[mid],t,5 if dist<-86400 else 2)
        elif m['status']=='Live':enqueue(c,'match',[mid],t,0 if m['format'] in ('T20','ODI') else 2)
        elif dist<172800 and dist>-86400:enqueue(c,'match',[mid],t,2)
        elif dist>=172800:enqueue(c,'match',[mid],m['start']-172800,3)
    group=len(args)>1
    nxt=d.get('next_page_key') or (d.get('month') or {}).get('next_page_key')
    if group and nxt:check(str(nxt).isdigit() and int(nxt)>int(args[1]))
    # History and scheduled monthly fixtures share exactly the same v5 resource.
    # Keep only a pagination cursor, not a second copy of a provider response.
    if k=='fixtures' and args and valid==len(rows) and permitted(s,'history',t):
        put(c,'monthCursor:'+digest(args),dict(next=str(nxt) if group and nxt else None),min(t+10800,r.bound(s,t)))
    if group and nxt and k!='history':
        enqueue(c,k,[args[0],str(nxt)],t,3)
    if k=='history':advance_history(c,s,args,nxt,t)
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
                    if not get(c,'rank:'+digest(a)) and not denied73(c,'rankings',a,t):enqueue(c,'rankings',a,t,4)
    return valid
def watch(c,s,m,t):
    if m.get('group')!='MG100' or m['status'] not in ('Live','Upcoming') or m['start']>t+172800:return
    deadline=m['start']+(7*86400 if m['format'] in ('Test','First-class') else 86400)
    if deadline<=t:return
    put(c,'watch72:'+m['mid'],dict(start=m['start'],mid=m['mid'],until=deadline),min(deadline,r.bound(s,t)))

def board(c,s,m,t,card=None):
    mid=m['mid'];before=get(c,'summary:'+mid)
    if before and before['status']=='Completed' and m['status']!='Completed':return
    change=not before or before['revision']!=digest(m)
    ttl=r.bound(s,t)
    visible=m['start']>=t-7*86400
    if visible:cx.remember(c,m,t,ttl)
    extra=None;changed_card=False
    if card and (s['display'] or s['transfer']):
        # No change to the score revision or model inputs for a commentary/card-only edit.
        stamp=digest(card)
        changed_card=stamp!=get(c,'cardHash:'+mid)
        if changed_card or change or get(c,'card:'+mid,{}).get('expires',0)<=t:
            put(c,'cardHash:'+mid,stamp,ttl)
            put(c,'card:'+mid,dict(value=card,revision=digest(m),observed=t,expires=ttl),ttl)
            add(c,'cardsExtracted')
        if s['commentary']:extra={'scorecard':card}
    if change or changed_card:
        import player84
        player84.invalidate(c,mid)
    if s['transfer'] and (change or changed_card and extra):
        bundle(c,s,'match',m,t,mid,extra)
    watch(c,s,m,t)
    if change:
        add(c,'matchChanges')
        if m['status']=='Live':r.state(c,lastChange=t)
    else:add(c,'unchanged78')
    if m['xi']:put(c,'cap:lineup','Confirmed XI received')
    if any(m['squad']):put(c,'cap:squad','Player list received')
    if visible:
        put(c,'fixture:'+m['id'],dict(m,received=t),ttl)
        if change and m['status']=='Live':
            # First accepted provider receipt of this revision. Never advance on a heartbeat.
            put(c,'timing83:'+mid,dict(received=t,applied=time.time(),revision=digest(m)),ttl)
    if get(c,'summary:'+mid,{}).get('revision')!=digest(m) and m['status']!='Live':
        remove(c,'live:'+mid)
    put(c,'summary:'+mid,dict(m,received=t,revision=digest(m)),ttl)
    if m['status']=='Live':
        put(c,'live:'+mid,dict(mid=mid,group=m['group']),min(ttl,t+1900))
        r.state(c,updated=t)
    else:remove(c,'live:'+mid)
    if m['status']=='Upcoming' and m['format'] in ('T20','ODI') and s.get('forecast') and t<m['start']<=t+172800:
        if change or not get(c,'before69:'+mid):put(c,'pre69:'+mid,dict(mid=mid,revision=digest(m)),min(ttl,m['start']))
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
    # An actual pending publication should not wait behind historical imports
    # as soon as the provider changes status from live to completed.
    attempt=get(c,'repair:'+mid,{})
    n=attempt.get('n',0) if attempt.get('rev')==m['revision'] else 0
    terminal=(m['status']=='Completed' and m['phase']=='result' and
              m['periods'] and m['current']==m['periods'][-1]['innings'])
    final=(m['status']=='Completed' and get(c,'pending:'+mid) and
           0<=t-m['start']<86400 and n<3)
    priority=(1 if m['format'] in ('T20','ODI') else 3) if live or final else 5
    prefix='over:'+mid+':'
    pages=[x for _,x,*_ in listing(c,prefix)]
    if not pages:
        fetch_page(c,mid,'FIRST-OVER',t,priority);return
    by={(p['innings'],p['over']):p for p in pages}
    try:
        seq=ev.reconcile(m,pages)
        if (live or terminal) and m['last'] and m['current'] in seq:
            check(seq[m['current']] and seq[m['current']][-1]['id']==m['last'])
    except ValueError:
        remove(c,'complete:'+mid);remove(c,'view:'+m['id']);remove(c,'infer:'+mid)
        cursor=None;choices=[]
        for period in m['periods']:
            inn=period['innings'];items=[p for p in pages if p['innings']==inn]
            span=max(1,(period['legal']+5)//6)
            for num in range(1,span+1):
                p=by.get((inn,num))
                if not p:
                    cursor=inn+'_'+str(num);break
                # If the final over is demonstrably short, retry that over
                # only. Repeated result packets must not fan out to prior overs.
                expected=min(6,max(0,period['legal']-6*(num-1)))
                if sum(e['legal'] for e in p['balls'])!=expected:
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
    if reliability.terminal(m,seq):
        if not all(p['done'] for p in m['periods']):add(c,'confirmedEnds78')
        if not get(c,'finished:'+mid):add(c,'completed')
        put(c,'finished:'+mid,rev,r.retention(s,t) or ttl)
        bundle(c,s,'closed',dict(revision=m['revision'],sha=digest(seq),size=sum(map(len,seq.values()))),t,mid)
    if live or get(c,'pending:'+mid) or get(c,'coverage71:'+mid):
        put(c,'infer:'+mid,dict(rev=rev,mid=mid),ttl)
def over(c,s,k,args,d,t,defer=False):
    mid=args[0];m=get(c,'summary:'+mid)
    if not m:
        enqueue(c,'match',[mid],t,2);return False
    p=ev.page(d);cursor=p['innings']+'_'+str(p['over'])
    check(len(args)==1 or args[1]==cursor or args[1]=='FIRST-OVER' and p['over']==1 and p['innings']==m['periods'][0]['innings'])
    note='commentSeen:'+digest([mid,cursor])
    text78='commentText78:'+digest([mid,cursor])
    noteRows=[{a:b[a] for a in ('key','comment','shot_type','delivery_line','bowling_speed','updated_time') if a in b} for b in d['over']['balls']] if s.get('commentary') and s.get('transfer') else []
    if k=='commentary':
        if get(c,'over:'+mid+':'+cursor,{}).get('balls')!=p['balls']:return False
        mx.store_over(c,s,mid,p,d['over']['balls'],t)
        put(c,note,digest(p['balls']),r.bound(s,t))
        rows=[{a:b[a] for a in ('key','comment','shot_type','delivery_line','bowling_speed','updated_time') if a in b} for b in d['over']['balls']]
        if any(b.get('comment') for b in rows):
            if get(c,text78)!=digest(rows):bundle(c,s,'commentary',rows,t,mid)
            put(c,text78,digest(rows),r.bound(s,t))
            return True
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
            for _,item,*_ in listing(c,'result:'):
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
    mx.store_over(c,s,mid,p,d['over']['balls'],t)
    if s['commentary'] and s['transfer'] and fresh:
        signature=digest(p['balls'])
        if any(b.get('comment') for b in d['over']['balls']):
            remove(c,'task:'+digest(['commentary',[mid,cursor]]))
            if get(c,note)!=signature or get(c,text78)!=digest(noteRows):
                put(c,text78,digest(noteRows),r.bound(s,t))
                if old and old.get('balls')==p['balls']:
                    rows=[{a:b[a] for a in ('key','comment','shot_type','delivery_line','bowling_speed','updated_time') if a in b} for b in d['over']['balls']]
                    bundle(c,s,'commentary',rows,t,mid)
                add(c,'inlineCommentOvers')
                put(c,note,signature,r.bound(s,t))
        elif get(c,note)!=signature:enqueue(c,'commentary',[mid,cursor],t,5)
    if defer:return bool(fresh)
    # Recheck uncommitted highlights only once the preceding API page has arrived.
    pending=get(c,'tail:'+mid)
    if pending and pending['revision']==m.get('revision') and pending['expires']>t and cursor==pending['after']:
        remove(c,'tail:'+mid)
        if reuse(c,s,m,pending['balls'],t):return bool(fresh)
    if p['next'] and p['next']!=cursor and not get(c,'over:'+mid+':'+p['next']):
        # Finish a regulation scorecard before starting more partial ones.
        fetch_page(c,mid,p['next'],t,(1 if m['format'] in ('T20','ODI') else 3) if m['status']=='Live' else 4 if ev.standard(m) else 5)
    else:reconcile(c,s,mid,t)
    return bool(fresh)
def embedded(c,s,m,related,t):
    # A Match response may contain multiple whole overs OR just selected highlights.
    # Never turn a partial over into a deletion, infer an extra or fill a gap from totals.
    mid=m['mid'];inn=m['current']
    if not m['periods'] or inn!=m['periods'][-1]['innings']:return
    if related[m['last']].get('innings')!=inn:return
    groups={}
    for ref,b in related.items():
        if not isinstance(b,dict) or b.get('key')!=ref:continue
        pos=b.get('overs')
        if not isinstance(pos,list) or not pos or type(pos[0])is not int or not 0<=pos[0]<10000:continue
        if b.get('innings')!=inn:continue
        groups.setdefault(pos[0]+1,[]).append(b)
    existing={(v['innings'],v['over']):v for _,v,*_ in listing(c,'over:'+mid+':')}
    pages={};legal=m['periods'][-1]['legal']
    for num,group in sorted(groups.items()):
        idx=(inn,num)
        candidate=dict(over=dict(index=dict(innings=inn,over_number=num),balls=group))
        p=ev.page(candidate)
        if not p['balls'] or sum(e['legal'] for e in p['balls'])!=min(6,max(0,legal-6*(num-1))):continue
        old=existing.get(idx,{})
        fresh={e['id']:e for e in p['balls']}
        if any(e['id'] not in fresh or e['updated']>fresh[e['id']]['updated'] for e in old.get('balls',[])):continue
        if p['balls']==old.get('balls'):continue
        existing[idx]=p;pages[num]=candidate
    if not pages:return
    try:seq=ev.reconcile(m,existing.values())
    except ValueError:
        # This cache is private and short-lived. It can never publish/settle a partial over.
        if s['transfer'] and s['commentary'] and min(pages)>1 and len(r.enc(related))<=256*1024:
            until=min(t+75,r.bound(s,t))
            put(c,'tail:'+mid,dict(revision=digest({k:v for k,v in m.items() if k not in ('revision','received')}),
                after=inn+'_'+str(min(pages)-1),expires=until,balls=related),until)
        raise
    if not seq[inn] or seq[inn][-1]['id']!=m['last']:return
    remove(c,'tail:'+mid)
    for num,candidate in pages.items():
        cursor=inn+'_'+str(num)
        over(c,s,'balls',[mid,cursor],candidate,t,defer=True)
        remove(c,'task:'+digest(['balls',[mid,cursor]]))
    reconcile(c,s,mid,t)
    if get(c,'complete:'+mid):
        remove(c,'task:'+digest(['balls',[mid,'FIRST-OVER']]))
        add(c,'embeddedOverHits',len(pages))
        return True

def reuse(c,s,m,related,t):
    try:return embedded(c,s,m,related,t)
    except (KeyError,TypeError,IndexError,ValueError,AttributeError,OverflowError):
        add(c,'partialEmbedded')
        return False

def accept_match(c,s,m,d,t):
    mid=m['mid'];prev=get(c,'summary:'+mid)
    if prev and prev['status']=='Completed' and m['status']!='Completed':return
    play=d.get('play') or {};related=play.get('related_balls') or {}
    card=None
    if s['transfer'] or s['display']:
        try:
            card=ev.support(d,m)
            if len(r.enc(card))>512*1024:
                card=None;add(c,'largeOptionalCards')
        except (KeyError,TypeError,ValueError,IndexError,OverflowError):add(c,'badOptionalCards')
    board(c,s,m,t,card)
    mx.provider_check(c,s,m,t)
    # A result packet can contain the final delivery before the separate
    # over endpoint. Use the same complete-over validator for the last packet.
    if (m['status'] in ('Live','Completed') and m['group']=='MG100' and m.get('current')
        and isinstance(related,dict) and m.get('last') in related):
        reuse(c,s,m,related,t)
def accept(c,s,k,args,d,t):
    if k in ('fixtures','featured','history'):ok=cards(c,s,k,args,d,t)
    elif k=='match':
        m=ev.summary(d);check(m['mid']==args[0])
        accept_match(c,s,m,d,t);ok=True
    elif k=='winning':
        series=mx.series(d)
        if series:put(c,'comparison69:'+args[0],dict(series,received=t),r.bound(s,t))
        ok=bool(series)
    elif k=='rankings':
        check([d['format'],d['gender'],d['role']]==args and d['association']['key']=='c__board__icc__c2ab7ee61')
        ok=d.get('ranks') and r.epoch(d['release_date'])<=t and all(v['rank']>0 and key(v['player']['key']) for v in d['ranks'])
        if ok:
            remove(c,'rankFail79:'+digest(args));remove(c,'rankMiss73:'+digest(args));remove(c,'rankOff79:'+digest(args))
            put(c,'rank:'+digest(args),d,r.bound(s,t))
            bundle(c,s,'rankings',d,t)
    else:ok=over(c,s,k,args,d,t)
    lane='archiveMatch73' if k=='match' and r.historical73(c,args[0],t) else k
    if ok:
        partial=k=='rankings' and (any(e>t for _,_,_,e,_ in listing(c,'rankMiss73:')) or any(listing(c,'rankOff79:')))
        put(c,'cap:'+lane,'Partial coverage' if partial else 'Data received')
    elif not get(c,'cap:'+k):put(c,'cap:'+k,'Empty or unconfirmed')
    return bool(ok)
def interval(c,k,args,t):
    if k=='featured':return 3600
    if k=='fixtures' and not args:return 10800
    if k!='match':return
    m=get(c,'summary:'+args[0])
    if not m:return
    import rz_push72 as hook
    if hook.owns(c,args[0],t) and hook.enabled(c,r.scope(c),t):
        if m['status']=='Upcoming':return 180
        if m['status']=='Live' and hook.delivering(c,args[0],t):return 70
    if m['status']=='Upcoming':
        delta=m['start']-t
        if m.get('group')=='MG100' and m['format'] in ('T20','ODI') and -7200<delta<3600:
            return 15 if -600<delta<180 else 90 if delta>0 else 120
        return min(max(60,delta),3600 if delta<86400 else 10800)
    if m['status']=='Live':
        if m['group']!='MG100':return 900
        # Keep socket notifications active. Stumps is a scheduled overnight pause.
        if m.get('phase')=='stumps':return 300
        return 60 if get(c,'socket:'+m['mid'],{}).get('last',0)>t-60 else 5
def permitted(s,k,t):
    return (r.active_term(s,t)
        and (k!='winning' or s.get('forecast')) and (k!='rankings' or s['rankings']) and (k!='history' or s['since'] and s['transfer'])
        and (k!='commentary' or s['commentary'] and s['transfer']))
def denied73(c,k,args,t):
    if k=='rankings' and (get(c,'rankOff79:'+digest(args)) or get(c,'rankMiss73:'+digest(args),0)>t):return True
    if k in ('match','balls','commentary','winning') and (get(c,'cap:archiveMatch73')=='Denied' or get(c,'cap:history')=='Denied'):
        if r.historical73(c,args[0],t):return True
        # If provenance has aged out, do not guess that a leftover job is live.
        if not get(c,'fixture:'+ev.ident(args[0])) and not get(c,'summary:'+args[0]):return True
        if k=='match' and get(c,'cap:archiveMatch73')=='Denied':
            current=get(c,'fixture:'+ev.ident(args[0])) or get(c,'summary:'+args[0],{})
            if current.get('status')=='Completed':return True
    return get(c,'cap:'+k)=='Denied'

def one_check73(c,s,t):
    # One compatibility check for the unscoped flag written by <=20.72.
    # Only a previously successful, still retained, in-window MG100 match can qualify.
    if (get(c,'cap:match')!='Denied' or get(c,'matchCheck73') or not s.get('rolling68')
            or not s.get('display') or not r.active_term(s,t) or not r.allowed(s,t)
            or get(c,'matchScan73',0)>t or r.bound(s,t)<=t):return False
    options=[]
    for _,m,_,end,_ in listing(c,'fixture:'):
        if (end<=t or m.get('status') not in ('Upcoming','Live') or m.get('group')!='MG100'
                or m.get('format') not in ('T20','ODI')):continue
        mid=m['mid'];delta=m['start']-t
        if not (-10800<=delta<=21600) or get(c,'finished:'+mid) or r.historical73(c,mid,t):continue
        if get(c,'terminal72:'+mid,0)>t:continue
        code='task:'+digest(['match',[mid]])
        if get(c,'etag:'+code,{}).get('next',0)>t or get(c,code,{}).get('due',0)>t:continue
        row=c.execute("select v_body from cg_ext_roanuz66 where id=? and v_end>?",('summary:'+mid,t)).fetchone()
        if not row:continue
        prev=r.unpack(row[0])
        if (prev.get('mid')!=mid or not prev.get('revision') or prev.get('group')!='MG100'
                or prev.get('status')=='Completed' or prev.get('ids')!=m.get('ids')
                or prev.get('start')!=m['start'] or prev.get('received',0)>t-60):continue
        options.append((m['status']!='Live',abs(delta),mid,code))
    if not options:
        with c:put(c,'matchScan73',t+120)
        return False
    _,_,mid,code=min(options)
    with r.LOCK,c:
        if r.scope(c)!=s or get(c,'matchCheck73') or get(c,'cap:match')!='Denied':return False
        # Commit before I/O. A restart may not spend a second match request.
        put(c,'matchCheck73',dict(at=t,result='Check started · no confirmation yet'))
        if get(c,'cap:archiveMatch73')!='Data received':put(c,'cap:archiveMatch73','Denied')
        remove(c,code)
    perform(c,s,code,dict(k='match',args=[mid],tries=0),0,t,check73=True)
    return True

def perform(c,s,code,job,priority,t,*,check73=False):
    k,args=job['k'],job['args']
    meta=get(c,'etag:'+code,{})
    probe=k=='fixtures' and not args and not get(c,'probe:'+s['pin'])
    if not permitted(s,k,t) and not probe:return
    if check73:
        check(k=='match' and len(args)==1 and get(c,'cap:match')=='Denied'
              and get(c,'matchCheck73',{}).get('at')==t and not r.historical73(c,args[0],t))
    elif denied73(c,k,args,t):return
    if k in ('subscribe','unsubscribe'):
        import rz_push72
        rz_push72.subscription(c,s,k,args[0],t)
        with c:remove(c,code)
        return
    if k=='history' and args:
        hit=c.execute('select v_body from cg_ext_roanuz66 where id=? and v_end>?',('monthCursor:'+digest(args),t)).fetchone()
        if hit:
            with r.LOCK,c:
                if r.scope(c)!=s or not permitted(s,k,t):return
                remove(c,code)
                advance_history(c,s,args,r.unpack(hit[0])['next'],t)
                add(c,'sharedFixturePages')
            return
    if k=='match' and not check73 and not job.get('tries') and args:
        import rz_push72
        # A full push can supersede periodic refreshes only. Do not delay
        # explicit repairs, notifications, onboarding, partials or corrections.
        hit=get(c,'hookAt:'+args[0],{})
        current=get(c,'summary:'+args[0],{})
        if (priority>=2 and current.get('status')=='Live' and hit.get('full')
            and rz_push72.delivering(c,args[0],t) and get(c,'complete:'+args[0])
            and not get(c,'repair:'+args[0]) and hit.get('at',0)>=current.get('received',0)):
            with c:
                enqueue(c,k,args,max(hit['at']+70,meta.get('next',0)),priority,True)
                add(c,'coveredRefresh78')
            return
    if meta.get('next',0)>t:
        with c:enqueue(c,k,args,meta['next'],priority,True)
        return
    try:
        validator=meta.get('etag')
        if k=='match' and (s.get('display') or s.get('transfer')):
            # A pre-upgrade validator covers the remote object, not our projection.
            # Respect max-age and the scheduler but request a body if none is usable.
            card=get(c,'card:'+args[0],{})
            old=get(c,'summary:'+args[0],{})
            if card.get('expires',0)<=t or card.get('revision')!=old.get('revision'):
                validator=None
        started=time.time()
        if check73:
            # Use normal account/quota controls but no conditional 304 and no 401 retry.
            data,h=r.request(c,s,k,args,r.auth(c,s))
            checked=ev.summary(data['data'])
            previous=get(c,'summary:'+args[0],{})
            check(checked['mid']==args[0] and checked['ids']==previous.get('ids') and
                  checked['group']=='MG100' and checked['format']==previous.get('format') and
                  checked['start']==previous.get('start') and checked['status'] in ('Live','Upcoming'))
        else:data,h=r.fetch(c,s,k,args,validator)
        now=time.time()
        with r.LOCK,c:
            if s!=r.scope(c) or not r.allowed(s,now):return
            remove(c,code)
            if check73:
                put(c,'cap:match','Data received')
                put(c,'matchCheck73',dict(at=now,result='HTTP 200 · verified match'))
                remove(c,'seed72')
                r.state(c,state='Connected',reason='',lastSuccess=now)
                add(c,'matchRecovered73')
            pushed=get(c,'hookAt:'+args[0],{}) if k=='match' else {}
            if k=='match' and (get(c,'socket:'+args[0],{}).get('accepted',0)>started or
                               pushed.get('full') and pushed['at']>started):
                # A newer full push won the race while this GET was in flight.
                enqueue(c,k,args,now+60,1);add(c,'supersededResponses');return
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
                # Only quoted HTTP validators are safe for conditional requests.
                etag=h.get('etag')
                if not etag and isinstance(hint.get('etag'),str) and re.fullmatch(r'(W/)?"[!#-~]{1,230}"',hint['etag']):
                    etag=hint['etag']
                put(c,'etag:'+code,dict(next=now+seconds,etag=etag or (meta.get('etag') if data is None else None)),r.bound(s,now))
            if ttl and permitted(s,k,now):
                active=get(c,'summary:'+args[0],{}) if k=='match' else {}
                fast=active.get('status')=='Live' and active.get('format') in ('T20','ODI')
                enqueue(c,k,args,now+max(ttl,seconds),0 if fast else 2)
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
            if check73:
                put(c,'cap:match','Denied')
                if what!='HTTP 403' or '403' not in get(c,'matchCheck73',{}).get('result',''):
                    put(c,'matchCheck73',dict(at=time.time(),result=what+' · no automatic retry'))
            if check73 or what in ('HTTP 403','HTTP 404','HTTP 400','HTTP 402') or job['tries']>=6 and priority>=3:
                remove(c,code)
                if k=='match' and what in ('HTTP 400','HTTP 404'):put(c,'terminal72:'+args[0],t+3600,t+3600)
                if what=='HTTP 402':
                    if k=='winning':put(c,'cap:winning','Unavailable in project')
                    else:put(c,'scope',dict(s,blocked='Account access requires review. No purchase made.'))
            else:
                job['tries']+=1;add(c,'retries')
                due=max(time.time()+min(3600,2**min(12,job['tries']))+random.random(),account.get('retry',0))
                job.update(due=due);put(c,code,job,due,priority)
            r.state(c,lastError=k+' · '+what,failedAt=time.time())
            if k in ('fixtures','featured','match') or what=='HTTP 429':
                r.state(c,state='Needs attention',reason=k+' · '+what)
def recover72(c,s,t):
    # Repair missing queue entries only. Never move an existing retry, provider hold or cache clock forward.
    if get(c,'seed72',0)>t-300 or not r.active_term(s,t):return
    with c:
        for _,m,_,end,_ in listing(c,'fixture:'):
            if end<=t or m['status'] not in ('Live','Upcoming'):continue
            mid=m['mid']
            watch(c,s,m,t)
            if m['status']=='Upcoming' and abs(m['start']-t)>7200:continue
            if m['start']<t-(7*86400 if m['format'] in ('Test','First-class') else 86400):continue
            if get(c,'finished:'+mid) or get(c,'terminal72:'+mid,0)>t:continue
            if not get(c,'task:'+digest(['match',[mid]])):
                enqueue(c,'match',[mid],max(t,m.get('received',0)+60),1)
                add(c,'recoveredSchedules')
        for name in ('featured','fixtures'):
            if not get(c,'task:'+digest([name,[]])) and get(c,'cap:'+name)!='Denied':enqueue(c,name,[],t,2)
        put(c,'seed72',t)

def step(c):
    t=time.time();s=r.scope(c)
    if not s:return 15
    if t-get(c,'swept',0)>300:
        with c:purge(c,t);put(c,'swept',t)
    if not r.allowed(s,t):return 30
    import rz_push72 as hook
    if hook.apply_one(c,s,t):return .01
    recover72(c,s,t)
    hook.maintain(c,s,t)
    acc=get(c,'account',{})
    if acc.get('retry',0)>t or r.remaining(s,acc,t)==0:
        with c:r.state(c,state='Needs attention',reason='Allowance exhausted' if r.remaining(s,acc,t)==0 else 'Provider backoff')
        return 30
    if one_check73(c,s,t):return .3
    late=get(c,'health',{}).get('overdue')
    backlog=bool(late or pressure(c))
    with c:
        for code,b,n in c.execute("select id,v_body,v_count from cg_ext_roanuz66 where id glob 'task:*' and v_end<=? order by v_count,v_end limit 24",(t,)).fetchall():
            job=r.unpack(b);k=job['k']
            if (not permitted(s,k,t) and not(k=='fixtures' and not job['args'] and not get(c,'probe:'+s['pin']))) or denied73(c,k,job['args'],t):
                remove(c,code);continue
            if backlog and n>=4:continue
            if (k=='history' or n>=5) and get(c,'pauseArchive82'):continue
            break
        else:job=None
    if (job is None or n>=5) and not backlog and not get(c,'pauseArchive82'):
        import player84
        try:
            if player84.idle(c,s,t):return .32
        except (KeyError,TypeError,ValueError,AttributeError,OverflowError,OSError):
            with c:add(c,'playerErrors84');put(c,'delay84',t+60,t+60)
    if job is None:return 1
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
            except Exception as exc:
                delay=10
                try:
                    with contextlib.closing(r.nowdb()) as err,err:
                        r.state(err,collectorError=type(exc).__name__,errorAt=time.time())
                except Exception:pass
            r.WAKE.wait(delay);r.WAKE.clear()
    finally:SERIAL.release()
def start(stop):
    import rz_live66,rz_socket66,rz_archive66
    for f in (run,rz_live66.run,rz_socket66.run,rz_archive66.server):
        threading.Thread(target=f,args=(stop,),name='Roanuz-'+f.__module__,daemon=True).start()
