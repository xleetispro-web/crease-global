"""Offline, shadow-only conditional residuals. No credentials, network or live updates."""
from collections import Counter,defaultdict
from contextlib import contextmanager
from pathlib import Path
from tempfile import NamedTemporaryFile
import hashlib,json,math,os,re
import condition_eval as study

ALGORITHM='joint-offset-1'
LIFE=90*study.DAY
MIN_SUPPORT=6
LIMITS={'context':20,'condition':32,'cross':24,'joint':12,'missing':6}
DIRECT=('condition/','cross/','joint/')
BINARY_FIELDS={'ground_dew','wet_surface','wet_ball','grip','daylight'}
MAX_MODEL=8*1024*1024

def native(obj):
    return json.dumps(obj,allow_nan=False,sort_keys=True,separators=(',',':')).encode()

def digest(data):
    return hashlib.sha256(data).hexdigest()

def signature(features):
    """Joint presence, reported categories and explicit boolean state, never outcome."""
    keys=[]
    for k,x in features.items():
        if not k.startswith('condition/'):continue
        field=k[10:].removeprefix('forecast_')
        keys.append(k+'='+str(int(x)) if field in BINARY_FIELDS else k)
    return digest(native(sorted(keys))) if keys else ''

def _eligible(arm,f):
    if not arm or arm['support'].get(signature(f),0)<MIN_SUPPORT:return False
    for key,x in f.items():
        if key.startswith('condition/'):
            bounds=arm['ranges'].get(key)
            if not bounds or not bounds[0]<=x<=bounds[1]:return False
    return any(k.startswith(DIRECT) and k in f and f[k]!=w[0] and w[2]!=0 for k,w in arm['terms'].items())

def _arm(model,fmt,gender,t):
    return (model or {}).get('groups',{}).get(fmt+'/'+gender,{}).get('targets',{}).get(t)

def supported(model,fmt,gender,features,target):
    return _eligible(_arm(model,fmt,gender,target),features)

def _z(x,center,scale):
    return max(-4.,min(4.,(x-center)/scale))

def used(model,fmt,gender,features,target):
    arm=_arm(model,fmt,gender,target)
    if not _eligible(arm,features):return set()
    return {k for k,(center,scale,w) in arm['terms'].items() if k in features and w and features[k]!=center}

def _logit(p):
    p=min(1-1e-8,max(1e-8,p))
    return math.log(p/(1-p))

def _logistic(x):
    return 1/(1+math.exp(max(-40,min(40,-x))))

def _point(arm,f,t,p):
    delta=arm['offset']+sum(_z(f[k],center,scale)*weight
        for k,(center,scale,weight) in arm['terms'].items() if k in f)
    if t in study.BINARY:
        return _logistic(_logit(p)+delta) if 0<p<1 else p
    return max(0.,p+delta)

def estimate(model,fmt,gender,features,target,baseline):
    """Numerical estimate for the shadow arm. Unsupported states exactly preserve p."""
    arm=_arm(model,fmt,gender,target)
    if not study.score_ok(target,baseline) or not _eligible(arm,features):return baseline
    return _point(arm,features,target,baseline)

def _design(seq):
    """Training-only support counts and scaling. Missing entries are omitted."""
    signatures=defaultdict(set)
    for r in seq:signatures[signature(r['features'])].add(r['game'])
    support={k:len(s) for k,s in signatures.items() if k and len(s)>=MIN_SUPPORT}
    rows=[r for r in seq if signature(r['features']) in support]
    if len(rows)<study.MIN_ROWS[0] or len({r['game'] for r in rows})<study.MIN_GAMES[0]:return None
    moments={}
    for r in rows:
        for k,x in r['features'].items():
            if k not in moments:
                if len(moments)>=4096:return None
                moments[k]=[0,0.,0.,x,x,set()]
            m=moments[k]
            m[0]+=1;m[1]+=x;m[2]+=x*x
            if x<m[3]:m[3]=x
            if x>m[4]:m[4]=x
            if len(m[5])<MIN_SUPPORT:m[5].add(r['game'])
    ranges={k:[v[3],v[4]] for k,v in moments.items() if k.startswith('condition/')}
    ranked=defaultdict(list)
    for k,(n,a,b,lo,hi,games) in moments.items():
        if len(games)<MIN_SUPPORT or n<20:continue
        center=a/n
        var=max(0.,b/n-center**2)
        if var<1e-12:
            # Sparse one-hot categories contribute only where present.
            if n==len(rows) or b==0:continue
            center,var=0.,b/n
        if var<1e-12:continue
        ranked[k.partition('/')[0]].append((-n,k,center,math.sqrt(var)))
    cols=[]
    for family,quota in LIMITS.items():
        # Interleave interactions by field so an abundant first field cannot fill the entire budget.
        queue=sorted(ranked[family])
        if family in ('cross','joint'):
            rank=Counter()
            ranked_terms=[]
            for item in queue:
                key=item[1].split('*')[0]
                priority=item[1].split('*')[-1]
                rank[key]+=1
                preferred=priority in ('pair_rate','pair_out','venue_rate','bat_form','bowl_form','spell')
                ranked_terms.append((not preferred,rank[key],item))
            queue=[item for _,_,item in sorted(ranked_terms)]
        for _,k,mu,sd in queue[:quota]:
            values=[(i,_z(r['features'][k],mu,sd)) for i,r in enumerate(rows) if k in r['features']]
            cols.append((k,mu,sd,values))
    if not any(k.startswith(DIRECT) for k,_,_,_ in cols):return None
    return rows,support,ranges,cols

def _classes(rows,target):
    # Positives from one match are not independent observations.
    if target not in study.BINARY:return True
    return all(len({r['game'] for r in rows if r['actual'][target]==level})>=6
               and sum(r['actual'][target]==level for r in rows)>=20 for level in (0,1))

def _fit(design,target,conditional):
    """Ridge coordinate updates with a fixed curvature majorant for log loss."""
    rows,support,ranges,cols=design
    binary=target in study.BINARY
    cols=[v for v in cols if conditional or
          (v[0].startswith('context/') and not v[0].startswith('context/lead_min/'))]
    cols=[('',0.,1.,[(i,1.) for i in range(len(rows))])]+cols
    per=Counter(r['game'] for r in rows)
    # Each match has a total weight of one, even with several hundred deliveries.
    weights=[1/per[r['game']] for r in rows]
    scores=[_logit(r['base'][target]) if binary else r['base'][target] for r in rows]
    labels=[r['actual'][target] for r in rows]
    ridge=1.0
    curvature=.25 if binary else 1.
    denom=[ridge+curvature*sum(weights[i]*x*x for i,x in values) for *_,values in cols]
    beta=[0.]*len(cols)
    for _ in range(8):
        for j,(_,_,_,values) in enumerate(cols):
            if binary:
                grad=sum(weights[i]*x*(labels[i]-_logistic(scores[i])) for i,x in values)
            else:
                grad=sum(weights[i]*x*(labels[i]-scores[i]) for i,x in values)
            step=(grad-ridge*beta[j])/denom[j]
            beta[j]+=step
            for i,x in values:scores[i]+=step*x
    return dict(offset=beta[0],terms={k:[mu,sd,beta[j]] for j,(k,mu,sd,_) in enumerate(cols) if k},
                support=support,ranges=ranges,rows=len(rows),games=len(per))

def _records(rows,target,arm,control):
    records=[]
    count=0
    supported_games=set()
    for row in rows:
        base=row['base']
        b=base[target]
        f=row['features']
        enabled=_eligible(arm,f)
        if enabled:
            count+=1
            supported_games.add(row['game'])
        p=_point(arm,f,target,b) if enabled else b
        a=_point(control,f,target,b) if enabled else b
        def pair(v):return (v,study.interval(base,target,v-b))
        preds={'base':pair(b),'without_conditions':pair(a),'conditional':pair(p)}
        records.append((row,preds))
    return records,dict(rows=count,matches=len(supported_games))

def freeze_fields(m,features,base,candidate,model):
    """Paired diagnostics on fitted offsets before downstream path simulation. Never published."""
    import condition_features
    from engine_rules import canonical
    if not model or model.get('operational') is not False or candidate.get('status')!='Shadow':return {}
    pairs={}
    for t,fields in (candidate.get('support') or {}).get('fields',{}).items():
        if t=='match' or t not in study.TARGETS or not study.score_ok(t,base.get(t)):continue
        arm=_arm(model,canonical(m['format']),m['gender'],t)
        if not _eligible(arm,features):continue
        full=_point(arm,features,t,base[t])
        if not study.score_ok(t,full):continue
        for field in fields:
            disabled={k for k,w in arm['terms'].items() if k in features and features[k]!=w[0]
                      and w[2] and field in condition_features.public(k)}
            if not disabled:continue
            off={k:v for k,v in features.items() if k not in disabled}
            omitted=_point(arm,off,t,base[t])
            if study.score_ok(t,omitted):pairs.setdefault(field,{})[t]=[full,omitted]
    return pairs

def _field_metrics(t,pairs,arm):
    """Frozen holdout sensitivity, only where the original joint signature has support."""
    import condition_features
    terms={k:condition_features.public(k) for k,w in arm['terms'].items() if w[2]}
    results={}
    for field in sorted(set().union(*terms.values())):
        remove={k for k,names in terms.items() if field in names}
        retained=[];omitted=[];days=set();games=set()
        for row,pred in pairs:
            f=row['features']
            if remove.isdisjoint(f) or not _eligible(arm,f):continue
            y=row['actual'][t]
            retained.append((y,pred['conditional'][0],None))
            off={k:v for k,v in f.items() if k not in remove}
            omitted.append((y,_point(arm,off,t,row['base'][t]),None))
            days.add(row['day']);games.add(row['game'])
        if retained:
            def summary(seq):
                return {k:v for k,v in study.measures(t,seq).items() if k in ('brier','log_loss','MAE','bias','ECE')}
            results[field]=dict(rows=len(retained),days=len(days),matches=len(games),
                                with_feature=summary(retained),without_feature=summary(omitted))
    return results

def _accept(metrics,support,target):
    # Precommitted validation-only selection. No final holdout statistic is read here.
    if support['matches']<study.MIN_GAMES[1] or support['rows']<study.MIN_ROWS[1]:return False
    measure='log_loss' if target in study.BINARY else 'MAE'
    candidate=metrics['conditional']
    for competitor in ('base','without_conditions'):
        if not candidate[measure]<metrics[competitor][measure]:return False
        if target in study.BINARY and candidate['brier']>metrics[competitor]['brier']:return False
        if metrics['vs_'+competitor]['mean']<=0:return False
    return True

def _group(parts):
    train,valid,test=parts
    report=dict(splits=dict(zip(study.PARTS,map(study.sizes,parts))),targets={})
    model={'targets':{},'persistence':study.persistence(train,valid)}
    candidates={}
    for t in study.TARGETS:
        training=[r for r in train if study.paired(r,t)]
        validation=[r for r in valid if study.paired(r,t)]
        final_counts=study.sizes([r for r in test if study.paired(r,t)])
        meta=report['targets'][t]=dict(training=study.sizes(training),validation=study.sizes(validation),
                                        holdout=final_counts,selected=False)
        if (not study.enough([meta['training'],meta['validation'],final_counts]) or not _classes(training,t)):
            meta['reason']='Insufficient split support or observed training classes.'
            continue
        design=_design(training)
        if not design or not _classes(design[0],t):
            meta['reason']='Too few supported joint states or no variable condition terms.'
            continue
        arm=_fit(design,t,True)
        control=_fit(design,t,False)
        paired,support=_records(validation,t,arm,control)
        metrics=study.metrics(t,paired)
        meta.update(validation=metrics,support=support,terms=len(arm['terms']))
        accepted=_accept(metrics,support,t)
        meta.update(selected=accepted,reason='Validation gain. Shadow only.' if accepted else
                    'Validation did not improve on both controls, or support was too limited.')
        if accepted:model['targets'][t]=arm
        candidates[t]=(arm,control)
    # All selections are frozen before the first final outcome is scored.
    report['persistence']={field:dict(rates=rates,
            validation=study.transition_metrics(valid,field,rates),
            holdout=study.transition_metrics(test,field,rates))
        for field,rates in model['persistence'].items()}
    for t,(arm,control) in candidates.items():
        rows=[r for r in test if study.paired(r,t)]
        pairs,support=_records(rows,t,arm,control)
        meta=report['targets'][t]
        meta.update(holdout=study.metrics(t,pairs),holdout_support=support,
                    diagnostics=study.diagnostics(t,pairs),field_comparison=_field_metrics(t,pairs,arm))
    report['prospective']={t:study.prospective(t,test) for t in study.TARGETS}
    report['selected']=list(model['targets'])
    return model,report

def _folder(data):
    folder=Path(data)
    for child in ('models','conditions'):
        folder=folder/child
        if folder.is_symlink() or folder.is_junction():raise ValueError('Invalid model directory.')
    return folder

def _stamp(now):
    if not study.number(now) or not 0<now<253402300800:raise ValueError('Invalid condition study time.')
    return float(now)

def _bytes(path,limit):
    if path.is_symlink() or not path.is_file() or path.stat().st_size>limit:
        raise ValueError('Missing, linked or oversized condition study file.')
    return path.read_bytes()

def _write(path,data):
    if path.is_symlink():raise ValueError('Invalid study destination.')
    temp=None
    try:
        with NamedTemporaryFile(dir=path.parent,delete=False,prefix='building-') as f:
            temp=Path(f.name)
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp,path)
    finally:
        if temp is not None:temp.unlink(missing_ok=True)

@contextmanager
def _writer(folder):
    folder.mkdir(parents=True,exist_ok=True)
    path=folder/'training.lock'
    if path.is_symlink():raise ValueError('Invalid writer lock.')
    # The OS releases the byte-range lock on exit, including after a worker crash.
    with path.open('a+b') as f:
        if f.tell()==0:f.write(b'.');f.flush()
        f.seek(0)
        if os.name=='nt':
            import msvcrt
            msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        yield

def _pin(v):return type(v) is str and bool(re.fullmatch('[a-f0-9]{64}',v))

def _saved(folder,name,default):
    p=folder/name
    if not p.exists():return default
    v=json.loads(_bytes(p,16*1024*1024))
    if digest(native(v['payload']))!=v['sha256']:raise ValueError('Condition study integrity mismatch.')
    return v['payload']

def _save(folder,name,payload):
    data=native({'payload':payload,'sha256':digest(native(payload))})
    if len(data)>16*1024*1024:raise ValueError('Condition history is too large. Preserve this study.')
    _write(folder/name,data)

def _state(folder):
    state=_saved(folder,'state.json',dict(active=None,previous=None))
    if not isinstance(state,dict) or not all(v is None or _pin(v) for v in (state['active'],state['previous'])):
        raise ValueError('Invalid shadow model state.')
    return state

def _verify(model):
    if (model['algorithm']!=ALGORITHM or model['operational'] is not False or
            not all(study.number(model[k]) for k in ('trained','expires')) or
            not model['trained']<model['expires']<=model['trained']+LIFE or
            not model['authorizations'] or not all(map(_pin,model['authorizations'])) or
            not model['groups'] or model['version']!=_version(model)):
        raise ValueError('Invalid shadow artifact.')
    for name,group in model['groups'].items():
        if (name not in {f+'/'+g for f in study.FORMATS for g in ('male','female')} or not group['targets']):
            raise ValueError('Invalid model group.')
        for field,item in group['persistence'].items():
            if (field not in study.FIELDS or type(item['n']) is not int or item['n']<60 or
                not all(study.number(item[k]) and 0<=item[k]<=1 for k in ('wet','dry','survival'))):
                raise ValueError('Invalid survival parameters.')
        for t,arm in group['targets'].items():
            if (t not in study.TARGETS or not study.number(arm['offset']) or not arm['terms'] or
                arm['games']<study.MIN_GAMES[0] or arm['rows']<study.MIN_ROWS[0] or not arm['ranges'] or
                not arm['support'] or not all(_pin(k) and type(v) is int and v>=MIN_SUPPORT for k,v in arm['support'].items())):
                raise ValueError('Invalid support.')
            for k,(center,scale,w) in arm['terms'].items():
                if not (k.startswith(tuple(x+'/' for x in LIMITS)) and all(map(study.number,(center,scale,w))) and scale>0):
                    raise ValueError('Invalid shadow coefficient.')
            for k,(lo,hi) in arm['ranges'].items():
                if not k.startswith('condition/') or not study.number(lo) or not study.number(hi) or lo>hi:
                    raise ValueError('Invalid condition range.')

def _version(model):
    return ALGORITHM+'-'+digest(native({k:v for k,v in model.items() if k!='version'}))[:20]

def _model(folder,pin,now):
    if not _pin(pin):return None
    blob=_bytes(folder/('model-'+pin+'.json'),MAX_MODEL)
    if digest(blob)!=pin:raise ValueError('Shadow model integrity mismatch.')
    model=json.loads(blob)
    _verify(model)
    return model if model['trained']<=now<model['expires'] else None

FAILURES=(OSError,ValueError,KeyError,TypeError,AttributeError,OverflowError,RecursionError,IndexError)

def load(data,now):
    """Fail closed. The journal must also recheck the policy token for this match."""
    try:
        folder=_folder(data)
        return _model(folder,_state(folder)['active'],_stamp(now))
    except FAILURES:return None

def _summary(state,model):
    s=dict(state.get('latest') or {})
    s.update(active=bool(model),operational=False,version=model['version'] if model else None,
             active_targets=sum(len(g['targets']) for g in model['groups'].values()) if model else 0)
    s.setdefault('status','Blocked')
    s.setdefault('reason','No eligible condition study has run.')
    if state.get('active') and not model:
        s.update(status='Blocked',reason='The retained shadow model expired or has a future training date.')
    return s

def status(data,now):
    try:
        folder=_folder(data)
        state=_state(folder)
        return _summary(state,_model(folder,state['active'],_stamp(now)))
    except FAILURES:
        return dict(active=False,operational=False,version=None,active_targets=0,status='Blocked',
                    reason='Condition study integrity or read check failed.')

def _run(folder,rows,now):
    state=_state(folder)
    if state.get('latest',{}).get('stamp',0)>now:raise ValueError('Condition study clock moved backwards.')
    groups,excluded=study.collect(rows,now)
    locks=_saved(folder,'reserved.json',None)
    if locks is None:
        if state.get('latest') or any(folder.glob('report-*.json')):raise ValueError('Missing holdout reservation history.')
        locks={}
    report=dict(algorithm=ALGORITHM,stamp=now,operational=False,excluded=excluded,groups={})
    eligible=sum(map(len,groups.values()))
    selections={}
    for name,seq in sorted(groups.items()):
        parts=study.partition(seq,locks.get(name,{}))
        counts=list(map(study.sizes,parts))
        if not study.enough(counts):
            report['groups'][name]=dict(splits=dict(zip(study.PARTS,counts)),selected=[],
                reason='Insufficient separate matches, days or rows. Prior final days cannot be reused.')
            continue
        selections[name]=parts
        locks[name]=study.reserve(locks.get(name,{}),parts[2])
    # Reserve before any test labels are scored. A crash cannot expose the same test twice.
    _save(folder,'reserved.json',locks)
    trained={}
    approvals=set()
    expires=now+LIFE
    for name,parts in selections.items():
        group,details=_group(parts)
        report['groups'][name]=details
        if group['targets']:
            trained[name]=group
            for seq in parts[:2]:
                for r in seq:
                    approvals.add(r['authorization'])
                    if r.get('use_until') is not None:expires=min(expires,r['use_until'])
    model=None
    if trained:
        model=dict(algorithm=ALGORITHM,operational=False,groups=trained,trained=now,expires=expires,
                   authorizations=sorted(approvals))
        model['version']=_version(model)
        _verify(model)
        content=native(model)
        if len(content)>MAX_MODEL:raise ValueError('Shadow artifact size limit.')
        pin=digest(content)
        _write(folder/('model-'+pin+'.json'),content)
        if not _model(folder,pin,now):raise ValueError('Expired model.')
        state['previous']=state['active']
        state['active']=pin
        report['version']=model['version']
        status_text,reason='Shadow','Passed chronological validation against both controls. Experimental only.'
    elif selections:
        status_text,reason='Withheld','No target passed the training support and paired validation checks.'
    else:
        status_text,reason='Blocked',('Waiting for a new independent training, validation and final split.'
                                   if eligible else 'No authorized, settled condition and outcome pairs.')
    raw=native(report)
    name='report-'+digest(raw)+'.json'
    _write(folder/name,raw)
    latest=dict(status=status_text,reason=reason,stamp=now,eligible_rows=eligible,
                excluded=excluded,evaluated_groups=len(selections),report='models/conditions/'+name)
    state['latest']=latest
    _save(folder,'state.json',state)
    return _summary(state,model or _model(folder,state['active'],now))

def refresh(data,rows,now):
    """Intended only for the separate weekly worker. Return a compact status summary."""
    folder=_folder(data)
    with _writer(folder):
        return _run(folder,rows,_stamp(now))

def rollback(data,now):
    """Reinstate the preceding eligible shadow, otherwise disable. Preserve every report."""
    folder=_folder(data)
    with _writer(folder):
        now=_stamp(now)
        state=_state(folder)
        if state.get('latest',{}).get('stamp',0)>now:raise ValueError('Condition study clock moved backwards.')
        if not state.get('latest') and not state.get('active'):return _summary(state,None)
        try:prior=_model(folder,state['previous'],now)
        except FAILURES:prior=None
        state['active']=state['previous'] if prior else None
        state['previous']=None
        state['latest']=dict(status='Rolled back',stamp=now,reason='Reactivated previous shadow model.'
            if prior else 'Shadow disabled. No eligible previous model.')
        _save(folder,'state.json',state)
        return _summary(state,prior)
