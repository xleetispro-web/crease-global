"""In-memory, scoped, provider-specific research. Never mutates the production registry."""
import time,math,json,collections as co,hashlib,sqlite3,itertools
from contextlib import closing
from datetime import datetime,timezone
import intake31 as ip,core,providers as p,observation26 as obs,features29 as f,six29 as sx,engine_rules as er

def rights(data,now):
    try:
        a=p.configuration(data/'sportmonks-research31.json')
        p.require(a['owner_approved'] is True and a['retention'] is True and a['internal_model_training'] is True
                  and a['commercial_use'] is False and p.label(a['written_basis']))
        start,end=map(p.instant,(a['start'],a['delete_by']))
        p.require(start<=now<end and 0<end-start and type(a['fixtures'])==list and 0<len(a['fixtures'])<=10000
                  and all(type(i)==int and i>0 for i in a['fixtures']))
        return dict(token=obs.digest(a),ids=set(a['fixtures']),start=start,end=end,
                    transfer=a.get('private_transfer') is True)
    except Exception:return {}

def paired(data,now):
    try:
        cfg=p.configuration(data/'providers.json')
        obs.grant(cfg,now)
        p.approved_credentials(data,cfg)
        if (data/'observations26.db').is_file():return cfg
    except Exception:pass
    return {}

def linked(data,now):
    cfg=paired(data,now)
    if not cfg:return dict(ok=False,count=0)
    with closing(obs.connect(data)) as c:
        n=c.execute('select count(*) from obs where scope=? and until is null and expires>?',(obs.digest(cfg),now)).fetchone()[0]
        return dict(ok=True,count=n)

def authorized(games,a,now):
    if not a or not a['start']<=now<a['end']:return {}
    return {k:g for k,g in games.items() if k in a['ids'] and g['status']=='Completed'
            and g['rows'] and a['start']<=g['changed']<=now-2*ip.DAY and g['time']<=now
            and all(a['start']<=x['start'] and x['format'] in ('T20','ODI') and x['gender'] in ('male','female')
                    and not any(x.get(t) for t in ('revised','follow_on','super_over','gaps'))
                    for x,_ in g['rows'].values())}

def signature(games,a,now):
    return obs.digest(sorted((k,g['changed']) for k,g in authorized(games,a,now).items()))

def enrichment(data,cfg,x,attempts,now):
    # Attach an advanced observation only if received BEFORE the target occurred. Never backdate downloads.
    if not cfg:return {}
    game=next((g for g in cfg['fixtures'] if g['sportmonks']['fixture']==x['id'] and
        g['sportmonks']['venue']==x.get('venue_id') and g['target']==x['target'] and g['format']==x['format']
        and g['gender']==x['gender'] and p.instant(g['start'])==x['start']),None)
    if not game:return {}
    key=(obs.digest(cfg),game['id'],x['innings'])
    with closing(obs.connect(data)) as c:
        latest={r['seq']:r for r in c.execute('select * from obs where scope=? and fixture=? and inning=? and until is null and expires>?',(*key,now))}
    out={}
    for j,(i,a,z,bat,y,legal,w,wide,nb) in enumerate(attempts,1):
        r=latest.get(j)
        if not r:break
        if (r['sm'],r['bat'],r['runs'],r['wicket'],r['extra']=='wide',r['extra']=='no_ball')!=(i,bat,y,w,wide,nb):return {}
        registry=cfg['observations26']['registry']
        for field,role,pid in [('batters','batter',a),('bowlers','bowler',z)]:
            if registry.get(game['sportmonks'][field].get(str(pid)))!=r[role]:return {}
        if j==1:continue
        cut=r['event']
        if any(max(q['received'],q['updated'],q['event'])>=cut for q in (latest[h] for h in range(1,j))):continue
        feat=advanced([latest[h] for h in range(max(1,j-12),j)])
        if feat:out[j-1]=feat
    return out

def advanced(rows):
    contact=[r['contact'] for r in rows if r['contact']]
    shots=[r['shot'] for r in rows if r['shot']]
    pace=[r['variation'] for r in rows if r['variation']]
    coords=[(r['px'],r['py']) for r in rows if r['px'] is not None and r['py'] is not None]
    if not(contact or shots or pace or coords):return None
    # No assumed units, pitch zones or negative labels for missing fields.
    return [float(bool(contact)),contact.count('play_miss')/max(1,len(contact)),
        sum(x in ('inside_edge','outside_edge') for x in contact)/max(1,len(contact)),
        float(bool(shots)),shots.count('defensive')/max(1,len(shots)),float(bool(pace)),
        pace.count('slower')/max(1,len(pace)),float(bool(coords)),
        len(set(coords))/max(1,len(coords))]

def history(profiles,x,s):
    bat,bowl,ground=profiles
    group=(x['format'],x['gender']);a,_,z=s.pair
    def rates(table,k,run,w=None):
        t=table.get((group,k))
        if not t or not t['attempts']:return [0.,0.,0.]
        n=t['attempts']
        return [1.,t[run]/n,t[w]/n]
    return rates(bat,int(a) if a else None,'runs','dots')+rates(bowl,int(z) if z else None,'team_runs','team_wickets')+rates(ground,x.get('venue_id'),'runs','wickets')

def examples(data,games,cfg,now,commentary=None):
    out=co.defaultdict(list);previous={};skipped=0
    def day(v):return next(iter(v[1]['rows'].values()))[0]['date']
    for d,g in itertools.groupby(sorted(games.items(),key=day),day):
        batch=dict(g)
        # Only earlier, closed fixtures actually available before this match qualify for prior profiles.
        for fid,item in batch.items():
            x=next(iter(item['rows'].values()))[0]
            profiles=ip.profiles({k:v for k,v in previous.items() if max(v['changed'],v.get('available',0))<x['start']})
            group=f.key(x['format'],x['gender'])
            cur=sx.current(data,group,d)
            if not cur or cur[1]['through']>=d:continue
            version,m,_,_=cur
            for n,(x,rows) in item['rows'].items():
                try:
                    plus=enrichment(data,cfg,x,rows,now)
                except (KeyError,ValueError,TypeError,sqlite3.Error):plus={};skipped+=1
                notes={}
                if commentary is not None and cfg and (data/'commentary32.json').is_file():
                    import field32
                    try:notes=field32.join(data,x,rows,now)
                    except Exception:skipped+=1
                state=f.State(x['format'],n,x['target'])
                site=sx.context(x['venue'],x['league'],x['batting_team'],n)
                sample=[];bypos=[]
                for j,(b,r) in enumerate(zip(x['events'],rows,strict=True)):
                    if j and not state.free:
                        try:v=state.features()
                        except ValueError:sample=[];break
                        if v[1] in m['dist']:
                            votes=sx.adjust(sx.raw(m,v,state,site)[0],m['coeff'])
                            sample.append((d,fid,r[6],votes,history(profiles,x,state),plus.get(j)))
                            if notes:bypos.append((j,sample[-1]))
                    state.update(dict(b,batter_id=str(r[1]) if r[1] else None,bowler_id=str(r[2]) if r[2] else None))
                out[group,version].extend(sample)
                if commentary is not None:
                    for j,item in bypos:
                        if sample and j in notes:commentary[group,version].append((*item[:5],notes[j]))
        previous.update(batch)
    return out,skipped

def candidate(rows,advanced_arm):
    # Per-engine offset logistic calibration. Separate coefficients, no cross-engine borrowing.
    import train29
    def xx(r):return [1.]+r[4]+(r[5] if advanced_arm else [])
    coeff=[]
    for j in range(6):
        # Fit on earlier dates only. Fixed L2 regularization, no holdout search.
        pts=[(er.logit(r[3][j]),xx(r),r[2]) for r in rows]
        width=len(pts[0][1]);w=[0.]*width
        scale=1/(10+sum(math.sumprod(x,x) for _,x,_ in pts)*.25)
        for _ in range(36):
            grad=[-10*u for u in w]
            for z,x,y in pts:
                e=y-er.sigmoid(z+math.sumprod(w,x))
                for k,a in enumerate(x):grad[k]+=e*a
            w=[a+scale*b for a,b in zip(w,grad)]
        coeff.append(w)
    return coeff

def votes(row,coeff):
    if not coeff:return row[3]
    x=[1.]+row[4]+(row[5] if len(coeff[0])>1+len(row[4]) else [])
    return [er.sigmoid(er.logit(v)+math.sumprod(w,x)) for w,v in zip(coeff,row[3],strict=True)]

def compare(rows,plus):
    import adaptive30,loop29,train29
    dates=sorted({r[0] for r in rows})
    item=dict(eligible=len(rows),used=0,test=0,games=len(set(r[1] for r in rows)),engines=[],decision='Collecting')
    if len(dates)<4:return item
    d1,d2=dates[len(dates)*6//10],dates[len(dates)*8//10]
    fit=[r for r in rows if r[0]<d1]
    blend=[r for r in rows if d1<=r[0]<d2]
    test=[r for r in rows if r[0]>=d2]
    if not adaptive30.ready(fit) or len(blend)<400 or min(sum(r[2] for r in s) for s in (fit,blend))<12:return item
    ref=candidate(fit,False) if plus else None
    arm=candidate(fit,plus)
    def weights(model):
        gram=[[0.]*6 for _ in range(6)];rhs=[0.]*6
        for r in blend:
            q=votes(r,model)
            for j,u in enumerate(q):
                rhs[j]+=u*r[2]
                for k,v in enumerate(q):gram[j][k]+=u*v
        return train29.mixture(gram,rhs)
    w0,w1=weights(ref),weights(arm)
    item.update(used=len(fit)+len(blend),trained=len(fit),blend=len(blend),test=len(test),split=[d1,d2],weights=w1)
    paired=[(r,votes(r,ref),votes(r,arm)) for r in test]
    for j,name in enumerate((*f.NAMES,'Combined')):
        result=[]
        for r,a,b in paired:
            q=b[j] if j<6 else math.sumprod(w1,b)
            prev=a[j] if j<6 else math.sumprod(w0,a)
            result.append((r[0],r[1],q,prev,prev,r[2]))
        loss=lambda q,y:-math.log(max(1e-12,q if y else 1-q))
        delta=sum((q-y)**2-(prev-y)**2 for _,_,q,prev,_,y in result)/len(result)
        ll=sum(loss(q,y)-loss(prev,y) for _,_,q,prev,_,y in result)/len(result)
        gate=loop29.decision(result)
        selection='Shadow challenger' if gate['action']=='Promote research model' else 'Keep incumbent'
        item['engines'].append([name,delta,ll,selection])
    item['decision']=item['engines'][-1][-1]
    return item

def rebuild(data,games,a,now,cfg):
    groups=[];source=authorized(games,a,now)
    commentary=co.defaultdict(list)
    stream,skipped=examples(data,source,cfg,now,commentary)
    for (name,v),rows in stream.items():
        for source,part,plus in [('Sportmonks',rows,False),('Sportradar',[r for r in rows if r[5]],True)]:
            groups.append(dict(compare(part,plus),provider=source,cohort=name,version=v[:12]))
    for (name,v),rows in commentary.items():
        groups.append(dict(compare(rows,True),provider='Commentary',cohort=name,version=v[:12]))
    return dict(groups=groups,token=a['token'],signature=signature(games,a,now),status='Retrospective only',at=now,withheld=skipped)

def monitor(stop):
    import major_live,worker,channels44
    last=None
    while not stop.is_set() and not worker.offline():
        try:
            with core.db() as c:
                now=time.time()
                enabled=major_live.enabled(major_live._ctl(c),now)
                if enabled and last is None:ip.hydrate(c)
                paused=c.execute('select paused from live_controls').fetchone()[0]
            with ip.LOCK:
                if not enabled:
                    ip.BOX.update(ip.empty());last=None
                ip.prune(now);games=ip.BOX['fixtures'].copy()
            grant=rights(core.DATA,now)
            a=grant if enabled and not paused else {}
            cfg=paired(core.DATA,now) if a else {}
            if (core.DATA/'server35.flag').exists():
                # Transport is handled by relay38 before expiry. Do not start a
                # second long-lived card store on the inference-only host.
                if (core.DATA/'research31.db').exists():buffer(core.DATA,{},grant,now)
                last='inference-only' if enabled else None
                stop.wait(60)
                continue
            store=buffer(core.DATA,games if a else {},grant,now) if a or not grant else {}
            import field32
            active=field32.binding(core.DATA,now) if a else None
            stamp=(signature(store,a,now),a.get('token'),obs.digest(cfg),active,int(now//ip.DAY))
            with ip.LOCK:
                if stamp!=last:ip.BOX['refit']={}
            if a and stamp!=last and not (core.DATA/'server35.flag').exists():
                if not channels44.due('incremental'):
                    stop.wait(60)
                    continue
                result=rebuild(core.DATA,store,a,now,cfg)
                result.update(signature=signature(games,a,now),paired_key=obs.digest(cfg),comment_key=active)
                if a==rights(core.DATA,time.time()) and cfg==paired(core.DATA,time.time()):
                    with ip.LOCK:ip.BOX['refit']=result
                channels44.observed('incremental','OK')
            last=stamp if enabled else None
        except Exception:
            with ip.LOCK:ip.BOX['refit']={}
            ip.error();last=None
        stop.wait(60)

def buffer(data,games,a,now):
    """Closed scores only, never raw wire rows. Optional licensed retention outlives the display cache."""
    import vault,zlib,base64
    path=data/'research31.db'
    if not path.exists() and not a:return {}
    p.require(not path.is_symlink() and not path.is_junction() and (not path.exists() or path.is_file() and path.stat().st_nlink==1))
    def minimal(g):
        keep='id venue_id venue league league_id team_ids date format gender start innings target batting_team'.split()
        balls='bat extras runs wicket legal wide noball'.split()
        rows={}
        for n,(x,items) in g['rows'].items():
            v={k:x.get(k) for k in keep}
            v['events']=[{k:b[k] for k in balls if k in b} for b in x['events']]
            rows[n]=(v,items)
        return dict(rows=rows,status='Completed',time=g['time'],changed=g['changed'])
    with closing(sqlite3.connect(path,timeout=2)) as db,db:
        db.execute('pragma secure_delete=ON')
        db.execute('pragma trusted_schema=OFF')
        db.execute('create table if not exists approved31(id integer primary key,scope text,expiry real,changed real,payload blob)')
        db.execute('delete from approved31 where expiry<=? or scope<>?',(now,a.get('token','')))
        if not a:return {}
        ok=authorized(games,a,now)
        known=dict(db.execute('select id,changed from approved31'))
        for i in known.keys() & games.keys():
            if i not in ok:db.execute('delete from approved31 where id=?',(i,))
        for i,g in ok.items():
            if known.get(i)==g['changed']:continue
            doc=dict(scope=a['token'],game=i,summary=minimal(g))
            data31=base64.b64encode(zlib.compress(json.dumps(doc,allow_nan=False,separators=(',',':')).encode()))
            db.execute('insert or replace into approved31 values(?,?,?,?,?)',(i,a['token'],a['end'],g['changed'],vault.transform(data31,True)))
        bank={}
        for i,blob in db.execute('select id,payload from approved31 where scope=? and expiry>?',(a['token'],now)):
            d=json.loads(zlib.decompress(base64.b64decode(vault.transform(blob,False),validate=True)))
            p.require(i==d['game'] and i in a['ids'] and d['scope']==a['token'])
            v=d['summary'];v['rows']={int(n):r for n,r in v['rows'].items()}
            bank[i]=v
        return bank
