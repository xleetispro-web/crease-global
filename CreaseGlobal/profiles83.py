"""Independent profile outbox over the two existing signed, paired channels.
The raw ticket never acknowledges a biography. Only a committed server receipt can.
"""
import contextlib,sqlite3,threading,time
import career82 as career,history82 as history,roanuz66 as r,rz_match69 as mx,sync35 as wire
from roanuz66 import digest,get,put,remove,check

_lock=threading.Lock()
_focus={}
def viewed(key,t):
    # Only match IDs, never account/client IDs.
    with _lock:
        if len(_focus)>=128:_focus.pop(next(iter(_focus)))
        _focus[key]=t

def roster(m):
    # A change of listing order is not a change of membership. Never merge sides.
    def sides(k):return [sorted(side) for side in (m.get(k) or [])]
    return digest([m.get('id'),mx.cohort(m),sides('squad'),sides('xi')])

def matches(m,mark):
    return mark.get('roster') in (roster(m),digest([m.get('id'),mx.cohort(m),m.get('squad'),m.get('xi')]))

def missing(c,s,priority,t):
    # A disk restore or a withdrawn edition may invalidate a former receipt.
    requested=[]
    for fid in priority[:24]:
        m=get(c,'fixture:'+fid)
        if not m or not (m.get('squad') or m.get('xi')):continue
        mid=r.key(m['mid']);mark=get(c,'generation83:'+mid,{})
        if (mark.get('until',0)<=t or mark.get('policy')!=policy(s) or not matches(m,mark)
            or mark.get('count')!=c.execute("select count(*) from cg_ext_roanuz66 where id glob ? and v_end>?",('bio82:'+mid+':*',t)).fetchone()[0]):
            requested.append(fid)
    return requested

def policy(s):
    return digest([s.get(k) for k in ('namespace','host','saved','end','transfer','display','forecast','included')])

def read(kind,cfg):
    try:return wire.receive(kind,cfg)
    except ValueError:return None # Includes the previous signed manifest. Never unwrap it here.

def validate(c,s,p,t):
    import match71
    mid=r.key(p['mid']);fid=r.key(p['fixture'])
    m=get(c,'fixture:'+fid)
    check(m and m['mid']==mid and m['id']==fid and p['scope']==mx.cohort(m) and p['roster']==roster(m))
    check(m['status']!='Completed' or t-m['start']<7*86400)
    check(0<p['created']<=t+60 and p['created']<p['until']<=p['created']+86400 and t<p['until'])
    check(p['seq']>0 and type(p['seq']) is int and type(p['generation']) is int and p['generation']>=0)
    check(len(p['mapping'])==64 and p['policy']==policy(s))
    check(digest({k:v for k,v in p.items() if k!='id'})==p['id'])
    prev=get(c,'generation83:'+mid,{})
    if prev.get('id')==p['id']:return prev
    if prev and prev.get('watermark',0)>t:
        check(p['seq']>prev['seq'] and p['generation']>=prev['generation'] and p['created']>=prev['created'])
    cap=min(r.bound(s,m['received']),r.retention(s,t),s.get('end') or float('inf'))
    until=min(p['until'],cap)
    check(until>t)
    squad=match71.roster(c,m,t)
    valid={digest(['rz',pid])[:18] for side in (squad.get('squad')or[])+(squad.get('xi')or[]) for pid in side}
    books=p['books']
    check(isinstance(books,dict) and len(books)<=80 and set(books)<=valid)
    for book in books.values():
        check(book['blocks'].get('Formats') and book['last']<book['before']<=r.day(min(m['start'],t)))
        check(book['until']>=until and len(r.enc(book))<=130000 and book['format']==m['format'])
    # An empty withdrawal removes stale mappings but counts as zero detailed profiles.
    career.receive(c,mid,dict(scope=p['scope'],library82=books),until,t)
    row={k:p[k] for k in ('id','scope','policy','roster','seq','generation','mapping','created')}
    row.update(applied=t,until=until,watermark=cap,count=len(books))
    put(c,'generation83:'+mid,row,cap)
    put(c,'bump69',True)
    return row

def control(c,s,receipt,t,keep):
    if not (s.get('display') and s.get('forecast') and s.get('transfer') and s.get('namespace')
            and r.allowed(s,t) and r.active_term(s,t)):return
    end=min(keep,s.get('end') or keep,t+86400)
    ack=get(c,'applied83',{})
    if ack.get('until',0)<=t or ack.get('policy')!=policy(s):ack={}
    payload=receipt and receipt[1].get('profiles83')
    if payload and isinstance(payload,dict) and payload.get('batch')!=ack.get('batch'):
        entries=payload.get('items',[])
        if (isinstance(entries,list) and 0<len(entries)<=24 and payload.get('batch')==digest(entries)
            and payload.get('policy')==policy(s) and receipt[0]['expires']>t):
            result={}
            with c:
                # Keep the generation marker and aggregate receipt atomic.
                if not c.in_transaction:c.execute('begin immediate')
                for p in entries:
                    c.execute('savepoint apply83')
                    try:
                        row=validate(c,s,p,t)
                        result[p['id']]=dict(count=row['count'],at=row['applied'],until=row['until'])
                    except (KeyError,ValueError,TypeError,AttributeError,IndexError,OverflowError):
                        c.execute('rollback to apply83')
                        if isinstance(p,dict) and isinstance(p.get('id'),str):result[p['id']]=dict(rejected=True)
                    finally:c.execute('release apply83')
                ack=dict(batch=payload['batch'],items=result,policy=policy(s),until=min(end,receipt[0]['expires']))
                put(c,'applied83',ack,ack['until'])
    with _lock:priority=sorted(k for k,v in _focus.items() if t-v<120)
    import player84
    return dict(ack=ack,project=digest(s['namespace']),policy=policy(s),until=end,priority=priority,missing86=missing(c,s,priority,t),
                stats84=player84.telemetry(c),paused=bool(get(c,'pauseArchive82')))

def advertise(cfg,ctrl,t):
    if not ctrl or ctrl['until']<=t+2:return
    current=read('roan66',cfg)
    if current and current[0]['expires']>t+600:
        prior=current[1].get('control83') or {}
        # Avoid writing encrypted heartbeats for every statistical counter.
        if all(prior.get(k)==v for k,v in ctrl.items() if k not in ('until','stats84')):
            if prior.get('stats84')==ctrl.get('stats84') or t-current[0].get('stamp',0)<60:return
    wire.release('roan66',dict(profileOnly83=True,control83=ctrl),cfg,ctrl['until'])

def reconcile(c,ctrl,t):
    queue=get(c,'outbox83')
    if not queue:return
    ack=ctrl.get('ack') or {}
    accepted=ack.get('batch')==queue['batch'] and ack.get('until',0)>t
    if not accepted and queue['policy']==ctrl['policy'] and queue['until']>t+60:
        # A queued retry may have been overtaken by a correction while the peer was offline.
        if all(current(c,p,t) for p in queue['items']):return queue
    with c:
        if accepted:
            count=0
            for p in queue['items']:
                reply=ack['items'].get(p['id'],{})
                if reply.get('count')==len(p['books']) and reply.get('until',0)>t:
                    end=min(p['until'],reply['until'])
                    put(c,'sent83:'+p['mid'],dict(stamp=p['stamp'],count=reply['count'],id=p['id'],
                        created=p['created'],applied=reply['at'],received=t,until=end),end)
                    remove(c,'due83:'+p['mid']);count+=1
                else:
                    put(c,'due83:'+p['mid'],dict(since=t,retry=t+300,stamp=p['stamp'],reason='scope or generation'),p['until'])
            put(c,'last83',dict(batch=queue['batch'],time=t,accepted=count,rejected=len(queue['items'])-count),queue['until'])
        remove(c,'outbox83')

def current(c,p,t):
    snap=get(c,'snap:'+p['mid']+':match')
    if p.get('contract')!=86 or not snap or snap['keep']<=t or roster(snap['value'])!=p['roster']:return False
    links=career.eligible(c,snap['value'],t)
    if digest(sorted((pid,pp,side) for pid,(pp,side,_) in links.items()))!=p['mapping']:return False
    with contextlib.closing(history.open_index(history.path(r.core.ROOT))) as idx:
        return int(history.value(idx,'projection',0))==p['generation']

def candidates(c,ctrl,t):
    # Cache only eligibility for the large set of archived seasons. Skip their DPAPI blobs on later ticks.
    known=get(c,'catalog83',{})
    index={};rows=[];expires=ctrl['until']
    for slot,changed,end in c.execute("select id,v_at,v_end from cg_ext_roanuz66 where id glob 'snap:*:match' and v_end>?",(t+90,)):
        mid=slot[5:-6];expires=min(expires,end)
        if known.get(mid)==changed:
            index[mid]=changed;continue
        row=get(c,slot)
        if not row or digest(row['project'])!=ctrl['project']:continue
        m=row['value']
        if m['status']=='Completed' and m['start']<=t-604800:
            index[mid]=changed;continue
        if m['mid']!=mid or not (m.get('xi') or m.get('squad')):continue
        end=min(end,row['keep'],ctrl['until'],t+86400)
        due=get(c,'due83:'+mid,{})
        rank=(0 if m['id'] in ctrl.get('priority',[]) else 1) if m['status']=='Live' else (
             2 if m['status']=='Upcoming' and m['start']<=t+172800 else 3 if m['status']=='Completed' else 4)
        rows.append((rank,abs(m['start']-t),m,end,due))
    if known!=index:
        with c:put(c,'catalog83',index,expires)
    return rows

def build(c,ctrl,t):
    file=history.path(r.core.ROOT)
    if not file.is_file():return
    with contextlib.closing(history.open_index(file)) as idx:
        if history.value(idx,'paused')=='1' or not history.value(idx,'cutoff'):return
        generation=int(history.value(idx,'projection',0))
        version=[history.value(idx,k)for k in ('version','rules','cutoff')]
    work=[]
    for rank,delta,m,end,due in candidates(c,ctrl,t):
        mid=m['mid'];links=career.eligible(c,m,t)
        mapping=digest(sorted((pid,pp,side) for pid,(pp,side,_) in links.items()))
        stamp=digest([86,version,generation,ctrl['policy'],roster(m),mapping,r.day(min(t,m['start']))])
        sent=get(c,'sent83:'+mid,{})
        repair=m['id'] in ctrl.get('missing86',[]) and t-sent.get('received',0)>=300
        if not repair and sent.get('stamp')==stamp and (sent.get('until',0)>t+300 or sent.get('until',0)>=end-1):continue
        if due.get('stamp')==stamp and due.get('retry',0)>t:continue
        since=due.get('since',t)
        if due.get('stamp')!=stamp:
            with c:put(c,'due83:'+mid,dict(stamp=stamp,since=since),end)
        work.append((rank if t-since<900 else -1,since,delta,mid,m,end,stamp,mapping))
    parts=[];size=0;start=time.monotonic()
    seq=max(time.time_ns(),get(c,'clock83',0)+1)
    for _,__,___,mid,m,end,stamp,mapping in sorted(work):
        if len(parts)>=12 or time.monotonic()-start>12:break
        try:
            with c:
                books=career.cached(c,m,t) or {}
                if not books and not get(c,'sent83:'+mid,{}).get('count'):
                    put(c,'due83:'+mid,dict(stamp=stamp,since=t,retry=t+1800,reason='no verified history'),end)
                    continue
                until=min([end]+[b['until'] for b in books.values()])
                if until<=t+90:continue
                p=dict(contract=86,mid=mid,fixture=m['id'],scope=mx.cohort(m),policy=ctrl['policy'],roster=roster(m),
                    generation=generation,mapping=mapping,seq=seq,created=t,until=until,stamp=stamp,books=books)
                p['id']=digest(p)
                size+=len(r.enc(p))
                if size>r.MAX-4096:
                    if parts:break
                    put(c,'due83:'+mid,dict(stamp=stamp,since=t,retry=t+1800,reason='profile byte limit'),end)
                    continue
                parts.append(p)
        except (OSError,ValueError,KeyError,TypeError,sqlite3.Error,IndexError) as exc:
            with c:put(c,'due83:'+mid,dict(stamp=stamp,since=t,retry=t+300,reason=type(exc).__name__),end)
    if not parts:return
    out=dict(batch=digest(parts),policy=ctrl['policy'],items=parts,until=min(p['until'] for p in parts))
    with c:
        put(c,'clock83',seq)
        put(c,'outbox83',out,out['until'])
    return out

def pump(c,cfg,source,t):
    if not (cfg.get('role')=='Laptop' and cfg.get('transfer') and source and source[0]['expires']>t):return
    ctrl=source[1].get('control83')
    if not ctrl or ctrl.get('paused') or ctrl['until']<=t+90:return
    if not _lock.acquire(False):return
    try:
        packet=reconcile(c,ctrl,t) or build(c,ctrl,t)
        if not packet:return
        receipt=read('receipt66',cfg)
        body=dict(profileOnly83=True);until=packet['until']
        if receipt:
            if (receipt[1].get('profiles83') or {}).get('batch')==packet['batch']:return
            if receipt[1].get('ticket'):
                body=dict(receipt[1]);until=min(until,receipt[0]['expires'])
        body['profiles83']=packet
        if until>time.time():wire.release('receipt66',body,cfg,until)
    finally:_lock.release()

def enrich(c,s,m,x,t):
    import learning78
    active=x.get('active69') or {}
    bat=active.get('striker');bowl=active.get('bowler')
    mid=m['mid']
    mark=get(c,'generation83:'+mid,{}) if s.get('transfer') and s.get('forecast') else {}
    if (mark.get('until',0)>t and mark.get('policy')==policy(s) and matches(m,mark)):
        x['edition83']=mark['id'][:20]
        if bat and bowl:
            book=get(c,'bio82:'+mid+':'+bat,{})
            if book.get('until',0)>t and book.get('scope')==mark['scope']:
                p=book['payload']
                rows=[v[2:8] for v in p.get('duels',[]) if len(v)==9 and v[0]=='Batting' and v[8]==bowl]
                form={k:[v[0],v[3],v[4]] for k,v in p['blocks'].get('Recent',[]) if k in ('Last 5 matches','Here')}
                x['history83']=dict(pair=[bat,bowl],rows=rows,form=form,before=p['before'],circuit=p['circuit'],end=mark['until'])
    notes=x.get('notes69') or []
    if s.get('forecast') and s.get('commentary') and bat and bowl and m.get('status')=='Live':
        counts={};seen=set();confirmed=[]
        for note in notes[:12]:
            tag=note.get('tag')
            if not tag or tag in seen:continue
            seen.add(tag)
            if not (note.get('hasText') and note.get('bowler83')==bowl and note.get('innings83')==m.get('current')
                    and 0<(note.get('available83') or 0)<=t):continue
            if (not any(note.get(k) for k in ('out','nb','wide')) and
                    learning78.fact86(note['words'],note.get('runs'))):
                confirmed.append(note['runs'])
                continue
            _,labels=learning78.observation83(note['words'])
            for term in labels:counts.setdefault(term,set()).add(note['tag'])
        if len(confirmed)>=2:
            x['comment86']=dict(bowler=bowl,attempts=len(confirmed),zeros=confirmed.count(0),
                revision=x.get('revision52'),weight=0)
        if counts:
            best=max(counts,key=lambda k:len(counts[k]))
            x['pattern83']=dict(term=best,count=len(counts[best]),bowler=bowl,weight=0)
    fc=x.get('forecast') or {}
    w=x.get('weather49') or {}
    # Do not key by read time, viewer, collector heartbeat or unverified prose.
    x['state83']=digest([mx.identity(m),x.get('revision52'),x.get('active69'),m.get('target'),
        x.get('edition83'),fc.get('version'),fc.get('id'),fc.get('reference52'),policy(s),
        [b.get('revision83') for b in notes],w.get('hours'),x.get('weatherNote69',{}).get('text'),
        x.get('sheet69'),x.get('direct71'),x.get('pattern83'),x.get('comment86')])
