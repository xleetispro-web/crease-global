"""Laptop-only additions to the existing six29 fit. Fixed time splits, never a live deployer."""
import contextlib,datetime,sqlite3,time
import roanuz66 as r,rz_events66 as ev
from roanuz66 import get,put,listing,digest,check
def source(c,row,*,postmatch=False):
    mid=row['mid'];check(not get(c,'prospective71:'+mid),'Protected prospective match');prefix='snap:'+mid+':'
    m=get(c,prefix+'match')['value']
    seq=ev.reconcile(m,[item['value'] for _,item,*_ in listing(c,prefix+'over:')])
    check(digest(seq)==row['sha'] and ev.standard(m))
    if postmatch:
        closed=get(c,prefix+'closed')
        check(m['status']=='Completed' and closed['value']['revision']==digest(m)
              and closed['value']['sha']==row['sha'] and closed['observed']<=time.time()
              and closed['training'] and closed.get('rolling68'))
    else:check(row['day']<row['cut'])
    parts=[((game['team'],period['runs'],period['wickets'],period['legal'],False,False),game['balls'],0)
        for game,period in zip(ev.rows(m,seq),m['periods'],strict=True)]
    lookup={}
    for _,bb,_gap in parts:
        for b in bb:
            for fld in ('batter_id','bowler_id','non_striker_id'):
                pid=b[fld][3:]
                if pid not in lookup:
                    rec=c.execute('select v_body from cg_ext_roanuz66 where id=? and v_end>?',('link:'+pid,time.time())).fetchone()
                    lookup[pid]=r.unpack(rec[0]) if rec else {}
                mapping=lookup[pid]
                check(not mapping.get('conflict'),'Identity conflict')
                # The learner reserves ':' for the separator between two player IDs.
                b[fld]='rz_'+pid
                if mapping.get('permanent') and mapping['asof']<row['day']:b[fld]=mapping['permanent']
    return dict(game='rz:'+mid,cohort=row['group'],day=row['day'],attempts=sum(map(len,seq.values())),ground=m['venue'],competition=m['league']),dict(teams=m['teams']),parts
def inputs78(c,rows,previous=0):
    """Fingerprint actual signed match metadata and usable ID evidence. Never use names as links."""
    keys=[];updated=False
    for v in rows:
        x=get(c,'snap:'+v['mid']+':match')
        check(x and x['training'] and x['keep']>time.time())
        m=x['value'];resolved={}
        for pid in sorted(m['people']):
            row=c.execute('select v_body,v_at from cg_ext_roanuz66 where id=? and v_end>?',('link:'+pid,time.time())).fetchone()
            if row:
                z=r.unpack(row[0])
                if z.get('conflict') or z.get('permanent') and z['asof']<v['day']:
                    resolved[pid]=z.get('permanent')
                    if row[1]>previous:updated=True
        keys.append([v['mid'],v['day'],v['sha'],m['ground'],m['league'],m['ids'],resolved])
    return digest(keys),updated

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
    started=time.time()
    calendar=datetime.date.fromisoformat(cut)
    fit=(calendar-datetime.timedelta(days=160)).isoformat()
    cal=(calendar-datetime.timedelta(days=80)).isoformat()
    end=(calendar-datetime.timedelta(days=7)).isoformat()
    train=[v for v in items if v['day']<=fit]
    if len(train)<8:return 'Need 8 new, archive-distinct fit matches through '+fit+' · '+str(len(train))+' available'
    testKey='tested:'+digest([group,cal,end])
    if get(c,testKey):return 'Evaluation window already consumed. Waiting for a new disjoint holdout.'
    for _,prev,_,expiry,_ in listing(c,'report:'):
        if expiry>started and prev.get('cohort')==group and max(cal,prev['cutoffs'][1])<min(end,prev['cutoffs'][2]):
            return 'Evaluation overlaps an already consumed holdout'
    job=digest([group,cut,f.REV,inputs78(c,[x for x in items if x['day']<=end])[0]])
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
            if get(c,name):
                read_model(c,name)
                continue
            with c:put(c,'work',dict(training='Running',reason=group+' · '+variant),until)
            model=train29.merge(WithDelta(variant=='augmented'),group,fit)
            if not model or not train29.calibrate(model,feed(fit,cal),cal):
                msg='Need 5,000 fit rows and calibration with 8 matches, 2,500 supported rows and 40 wickets.'
                with c:put(c,'failed:'+job,msg,until)
                return msg
            check(time.time()<until)
            with c:
                save_model(c,name,model,until)
                check(read_model(c,name)['total']==model['total'])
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
        report=dict(before=before,after=after,feature=f.REV,started=started,completed=time.time(),
            model=get(c,'candidate:'+job+':augmented')['sha'],historicalRows=before['fit'],cutoffs=[fit,cal,end],cohort=group,job=job,addedMatches=len(train),
            baseline='Phase',addedFitRows=after['fit']-before['fit'],holdout=digest(sorted(a)),
            decision='Research only. Independent prospective evidence and incumbent comparison required.')
        with c:
            put(c,'report:'+job,report,until)
            put(c,testKey,job,until)
            put(c,'work',dict(training='Completed',completed=time.time(),reason=report['decision'],job=job),until)
def recent_fit(c,t):
    """Fit isolated, expiring post-match models only. Never score a game used for fitting."""
    import archive29 as ar,train29,features29 as f
    groups={}
    for _,v,_,e,n in listing(c,'recent:'):
        if e>t+600 and not get(c,'prospective71:'+v['mid']):groups.setdefault(v['group'],[]).append((v,e,n))
    labels=[]
    for name,old,*_ in list(listing(c,'freshFit:')):
        if old['group'] not in groups:
            with c:
                c.execute("delete from cg_ext_roanuz66 where id glob ?",('freshModel:'+old['job']+'*',))
                r.remove(c,name)
    for group,rows in sorted(groups.items()):
        started=time.time()
        try:
            _fit_recent(c,group,rows,labels,ar,train29,f,started)
        except Exception as exc:
            # A malformed cohort must never starve any other cohort.
            with c:put(c,'retry78:'+digest(group),dict(group=group,started=started,failed=time.time(),reason=type(exc).__name__),
                       min(started+600,min(z[1] for z in rows)))
            labels.append(group+' · retry pending · '+type(exc).__name__)
    return ' · '.join(labels)[:450]

def _fit_recent(c,group,rows,labels,ar,train29,f,started):
    rows.sort(key=lambda z:(z[0]['day'],z[0]['mid']))
    until=min(z[1] for z in rows)
    tag='freshFit:'+digest(group)
    job=digest([f.REV,group,[(x['mid'],x['sha']) for x,_,_ in rows]])
    old=get(c,tag,{})
    inputs,changed=inputs78(c,[x for x,_,_ in rows],old.get('completed',0))
    if old and old.get('inputs78')==inputs:job=old['job']
    elif not old or old.get('inputs78') or changed:job=digest([job,inputs])
    elif old['job']==job:
        with c:
            # Legacy model with no newer identity evidence.
            old['inputs78']=inputs;put(c,tag,old,until)
    header=get(c,'freshModel:'+job)
    intact=header and c.execute("select count(*) from cg_ext_roanuz66 where id glob ? and v_end>?",
        ('freshModel:'+job+':*',started)).fetchone()[0]==header['count']
    if old and (old['job']!=job or not intact):
        with c:
            if old['job']==job or old.get('inputs78'):
                c.execute("delete from cg_ext_roanuz66 where id glob ?",('freshModel:'+old['job']+'*',))
            else:
                # Keep the legacy job recoverable only through its original lease.
                lease=c.execute('select v_end from cg_ext_roanuz66 where id=?',(tag,)).fetchone()[0]
                put(c,'replaced78:'+old['job'],dict(old,reason='Updated identity evidence'),min(until,lease))
            r.remove(c,tag)
        old={}
    if not old:
        with contextlib.closing(ar.connect(r.core.DATA,True)) as db:
            check(ar.read(db,'progress')['complete'])
            first=rows[0][0]['day']
            upper=db.execute('select max(cut) from shards where cohort=? and cut<?',(group,first)).fetchone()[0]
            if not upper:
                labels.append(group+' · waiting for frozen history')
                return
            tables=f.empty();count=0
            for item,_,n in rows:
                g,info,parts=source(c,item,postmatch=True)
                check(g['attempts']==n and g['cohort']==group)
                f.learn(tables,(group,g['game'],g['ground'],g['competition'],None),parts)
                count+=n
            class Augmented:
                def execute(self,query,args):
                    yield from db.execute(query,(group,upper))
                    blob=ar.pack(tables)
                    yield count,ar.digest(blob),blob
            model=train29.merge(Augmented(),group,rows[-1][0]['day'])
            if not model:
                labels.append(group+' · need 5,000 fit rows')
                return
            check(time.time()<until and len(model['support'])==6)
            old=dict(job=job,inputs78=inputs,group=group,version=f.REV,through=upper,added=count,matches=len(rows),
                     fit=model['total'],support=model['support'],historical=model['total']-count,started=started,
                     calibration=0,validation=0,decision='Hold until calibrated and independently tested',status='Uncalibrated research only')
            with c:
                name='freshModel:'+job
                save_model(c,name,model,until)
                reopened=read_model(c,name)
                check(reopened['total']==model['total'])
                import six29,math
                state=f.State(group.split('/')[0],1,None)
                scores=six29.raw(reopened,state.features(),state,six29.context('','','',1))[0]
                check(len(scores)==6 and all(math.isfinite(v) and 0<=v<=1 for v in scores))
                old.update(sha=get(c,name)['sha'],completed=time.time(),inference=len(scores))
                put(c,tag,old,until)
                put(c,'job78:'+job,old,until)
                r.remove(c,'retry78:'+digest(group))
    labels.append(group+' · '+str(old['added'])+' new deliveries fitted (research only)')


def cycle(c):
    if (r.core.DATA/'server35.flag').exists():return
    groups={};t=time.time()
    # Scan only compact row stamps. Any input change, revocation or expiry invalidates the shortcut.
    snapshot=digest(list(map(tuple,c.execute("select id,v_at,v_end,v_count from cg_ext_roanuz66 where ((id glob 'eligible:*' and v_end>?) or (id glob 'recent:*' and v_end>?) or id glob 'prospective71:*' or id glob 'freshFit:*' or id glob 'link:*') order by id",(t+3600,t+600)).fetchall())))
    marker=get(c,'trainingScan72',{})
    if marker.get('version')==78 and marker.get('snapshot')==snapshot and marker['next']>t and get(c,'work'):return
    for _,v,_,e,n in listing(c,'eligible:'):
        if e>t+3600 and not get(c,'prospective71:'+v['mid']):groups.setdefault((v['group'],v['cut']),[]).append((v,e,n))
    holds=[];classes=[]
    try:recent=recent_fit(c,t)
    except Exception as exc:recent='Recent fit held · '+type(exc).__name__
    for (group,cut),rows in groups.items():
        items=sorted((v for v,e,n in rows),key=lambda v:(v['day'],v['mid']))
        fit=(datetime.date.fromisoformat(cut)-datetime.timedelta(days=160)).isoformat()
        usable=sum(x['day']<=fit for x in items)
        classes.append(dict(group=group,cutoff=fit,ready=usable,total=len(items),required=8))
        if usable<8:
            holds.append(group+' · '+str(usable)+'/8 through '+fit+' ('+str(len(items))+' eligible)')
            continue
        try:reason=batch(c,group,items,cut,min(e for v,e,n in rows))
        except Exception as exc:reason='Research held · '+type(exc).__name__
        if reason:holds.append(group+' · '+reason)
    with c:put(c,'trainingScan72',dict(version=78,snapshot=snapshot,next=t+300),t+300)
    result=get(c,'work',{})
    if not result.get('completed'):
        reports=[(v,until) for _,v,_,until,_ in listing(c,'report:') if until>t and v.get('completed')]
        if reports:
            last,end=max(reports,key=lambda p:p[0]['completed'])
            result=dict(training='Completed',completed=last['completed'],job=last['job'],reason=last['decision'])
            with c:put(c,'work',result,end)
    if result.get('completed'):
        if result.get('recent68','')!=recent:
            expires=c.execute("select v_end from cg_ext_roanuz66 where id='work'").fetchone()[0]
            with c:put(c,'work',dict(result,recent68=recent,cohorts78=classes),expires)
    else:
        with c:put(c,'work',dict(training='Waiting',recent68=recent,cohorts78=classes,reason=' · '.join(holds)[:300] or 'No eligible complete matches'),t+3600)
