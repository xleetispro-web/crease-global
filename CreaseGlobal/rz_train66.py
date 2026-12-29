"""Laptop-only additions to the existing six29 fit. Fixed time splits, never a live deployer."""
import contextlib,datetime,sqlite3,time
import roanuz66 as r,rz_events66 as ev
from roanuz66 import get,put,listing,digest,check
def source(c,row):
    mid=row['mid'];prefix='snap:'+mid+':'
    m=get(c,prefix+'match')['value']
    seq=ev.reconcile(m,[item['value'] for _,item,*_ in listing(c,prefix+'over:')])
    check(digest(seq)==row['sha'] and ev.standard(m) and row['day']<row['cut'])
    parts=[((game['team'],period['runs'],period['wickets'],period['legal'],False,False),game['balls'],0)
        for game,period in zip(ev.rows(m,seq),m['periods'],strict=True)]
    lookup={}
    for _,bb,_gap in parts:
        for b in bb:
            for fld in ('batter_id','bowler_id','non_striker_id'):
                pid=b[fld][3:]
                if pid not in lookup:lookup[pid]=get(c,'link:'+pid,{})
                mapping=lookup[pid]
                check(not mapping.get('conflict'),'Identity conflict')
                if mapping.get('permanent') and mapping['asof']<row['day']:b[fld]=mapping['permanent']
    return dict(game='rz:'+mid,cohort=row['group'],day=row['day'],attempts=sum(map(len,seq.values())),ground=m['venue'],competition=m['league']),dict(teams=m['teams']),parts
def save_model(c,name,model,until):
    import archive29
    blob=archive29.pack(model)
    # Avoid the response size limit for private laptop artifacts.
    chunks=[blob[i:i+1024*1024] for i in range(0,len(blob),1024*1024)]
    for i,p in enumerate(chunks):put(c,name+':'+str(i),p.hex(),until)
    put(c,name,dict(sha=archive29.digest(blob),count=len(chunks)),until)
def read_model(c,name):
    import archive29
    meta=get(c,name)
    blob=b''.join(bytes.fromhex(get(c,name+':'+str(i))) for i in range(meta['count']))
    check(archive29.digest(blob)==meta['sha'])
    return archive29.unpack(blob)
def batch(c,group,items,cut,until):
    import archive29 as ar,train29,features29 as f,world,make_data
    calendar=datetime.date.fromisoformat(cut)
    fit=(calendar-datetime.timedelta(days=160)).isoformat()
    cal=(calendar-datetime.timedelta(days=80)).isoformat()
    end=(calendar-datetime.timedelta(days=7)).isoformat()
    train=[v for v in items if v['day']<=fit]
    if len(train)<8:return 'Need 8 new, archive-distinct fit matches through '+fit+' · '+str(len(train))+' available'
    testKey='tested:'+digest([group,cal,end])
    if get(c,testKey):return 'Evaluation window already consumed. Waiting for a new disjoint holdout.'
    job=digest([group,cut,f.REV,sorted(x['sha'] for x in items)])
    if get(c,'failed:'+job):return get(c,'failed:'+job)
    with contextlib.closing(ar.connect(r.core.DATA,True)) as db,world.database() as src,make_data.database() as pin:
        check(ar.read(db,'progress')['complete'])
        # Shared immutable history is read in place. No copies of the deliveries database.
        upper=db.execute('select max(cut) from shards where cohort=? and cut<=?',(group,fit)).fetchone()[0]
        if not upper:return 'No eligible frozen archive for '+group
        def feed(lo,hi,include=True):
            yield from train29.stream(db,src,pin,group,lo,hi)
            if include:
                for v in items:
                    if lo<v['day']<=hi:yield source(c,v)
        class WithDelta:
            def __init__(self,extra):self.extra=extra
            def execute(self,query,args):
                yield from db.execute(query,(group,upper))
                table=f.empty();n=0
                for g,info,parts in feed(upper,fit,False):
                    f.learn(table,(group,g['game'],g['ground'],g['competition'],(info.get('toss') or {}).get('winner')),parts)
                    n+=sum(len(bb) for _,bb,_ in parts)
                if self.extra:
                    for v in train:
                        g,info,parts=source(c,v)
                        f.learn(table,(group,g['game'],g['ground'],g['competition'],None),parts)
                        n+=sum(len(bb) for _,bb,_ in parts)
                if n:
                    blob=ar.pack(table)
                    yield n,ar.digest(blob),blob
        # Persist each calibrated variant separately. A crash resumes before the first unfinished variant.
        for variant in ('archive','augmented'):
            name='candidate:'+job+':'+variant
            if get(c,name):continue
            with c:put(c,'work',dict(training='Running',reason=group+' · '+variant),until)
            model=train29.merge(WithDelta(variant=='augmented'),group,fit)
            if not model or not train29.calibrate(model,feed(fit,cal),cal):
                msg='Need 5,000 fit rows and calibration with 8 matches, 2,500 supported rows and 40 wickets.'
                with c:put(c,'failed:'+job,msg,until)
                return msg
            check(time.time()<until)
            with c:save_model(c,name,model,until)
        with c:put(c,'work',dict(training='Evaluating',reason=group),until)
        results=[]
        for variant in ('archive','augmented'):
            model=read_model(c,'candidate:'+job+':'+variant)
            result=train29.evaluate(model,feed(cal,end))
            if not result:
                with c:put(c,'failed:'+job,'No supported held-out deliveries',until)
                return 'No supported held-out deliveries'
            summary,details,_=result
            results.append((summary,details))
        (before,b),(after,a)=results
        check({k:v[:3] for k,v in a.items()}=={k:v[:3] for k,v in b.items()})
        check(before['test']==after['test'] and time.time()<until)
        report=dict(before=before,after=after,cutoffs=[fit,cal,end],cohort=group,job=job,addedMatches=len(train),
            baseline='Phase',addedFitRows=after['fit']-before['fit'],holdout=digest(sorted(a)),
            decision='Research only. Independent prospective evidence and incumbent comparison required.')
        with c:
            put(c,'report:'+job,report,until)
            put(c,testKey,job,until)
            put(c,'work',dict(training='Completed',completed=time.time(),reason=report['decision'],job=job),until)
def cycle(c):
    if (r.core.DATA/'server35.flag').exists():return
    groups={};t=time.time()
    for _,v,_,e,n in listing(c,'eligible:'):
        if e>t+3600:groups.setdefault((v['group'],v['cut']),[]).append((v,e,n))
    holds=[]
    for (group,cut),rows in groups.items():
        items=sorted((v for v,e,n in rows),key=lambda v:(v['day'],v['mid']))
        if len(items)<8:holds.append(group+' · '+str(len(items))+'/8 fit matches minimum');continue
        try:reason=batch(c,group,items,cut,min(e for v,e,n in rows))
        except Exception as exc:reason='Research held · '+type(exc).__name__
        if not reason:return
        holds.append(reason)
    if not get(c,'work',{}).get('completed'):
        with c:put(c,'work',dict(training='Waiting',reason=' · '.join(holds)[:300] or 'No eligible complete matches'),t+3600)
