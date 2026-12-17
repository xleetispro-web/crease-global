"""Owner diagnostics for the frozen wicket policy. No network, writes or policy edits.

Inputs must be the exact metadata and mapped prefix passed to ai_checks.run.
Archive examples corroborate training membership. No raw example is fed back to the scorer.
"""
import hashlib, json, math, re, sqlite3
from datetime import date
from functools import lru_cache
from pathlib import Path
import engine_rules as er, engine_global as eg, make_data

ROOT=Path(__file__).resolve().parent
VERSION='wicket-records-1'
KEYS=('gradient','bayesian','sequential','state','context')
VECTOR=('progress_bin','within_unit','wickets','pace_bin','required_bin','free_hit',
        'previous_wicket','previous_dot','previous_boundary')
ARCHIVE_ERRORS=(KeyError,IndexError,ValueError,TypeError,ImportError,OSError,sqlite3.Error)
class Invalid(ValueError):pass
def require(ok,reason):
    if not ok:raise Invalid(reason)

def _stable(x):
    return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def _digest(b):return hashlib.sha256(b).hexdigest()
def _same(x,y):
    return (type(x) in (int,float) and type(y) in (int,float) and math.isfinite(x) and
            math.isfinite(y) and math.isclose(x,y,rel_tol=0,abs_tol=1e-10))

@lru_cache(10)
def _sha(name):
    with (ROOT/name).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def _other_models(m,balls,p):
    """Separate run/checkpoint features from the five next-attempt wicket votes."""
    out={}
    exp=p.get('expanded') or {}
    approved={k:r for k,r in exp.get('horizons',{}).items() if r.get('status')=='Enabled'}
    if approved:
        import horizons as hz
        group=hz.group(m)
        require(exp['group']==group and exp['version']==hz.VERSION,'Wrong horizon model')
        actual=hz.forecast(m,balls)
        for k,r in approved.items():
            a=actual['horizons'].get(k,{})
            require(a.get('status')=='Enabled' and all(a.get(j)==r.get(j) for j in
                    ('candidates','value','weights','prior_weight')),'Run horizon estimate or weight mismatch')
        s=hz.State(m)
        for b in balls:s.add((b['runs'],int(b['legal']),int(b['wicket']),int(bool(b.get('noball')))))
        x,stage,b,q,c=s.features()
        model=hz.load(group)
        def pick(*keys):
            return next((k for k in keys if k in model['table']),'pooled')
        out['horizons']=dict(version=hz.VERSION,group=group,sha256=_sha('horizon_'+group+'.json.gz'),
            attempts=model['train_events'],innings=model['train_innings'],through='2022-12-29',
            active=list(approved),features=list(x),lookups=dict(bayesian=pick(b,stage),
                sequence=pick(q,q[:-2]+q[-1],stage),state=pick(c,c.rsplit('/',1)[0],stage),
                context=[pick(k) for k in hz.context(m)]),
            policy='2023 weights, 2024 calibration. Counts per lookup not retained. Separate from wicket votes.')
    match=p.get('match') or {}
    if match.get('status')=='Enabled':
        import match_forecast as mf
        actual=mf.forecast(m,balls)
        require(actual['status']=='Enabled' and all(actual[k]==match.get(k) for k in
            ('group','version','method','team1','team2','win1','win2','tie')),'Match policy mismatch')
        db=mf.models()[match['group']]['timeline']
        day=date.fromisoformat(m['date']).toordinal()
        names=['t'+match['team1'],'t'+match['team2'],'g','v'+str(m.get('venue') or '')]
        if m.get('scope') in ('International','Domestic'):names.append('s'+m['scope'])
        receipts={}
        for key in names:
            row=mf.lookup(db,key,day,None)
            receipts[key]=(dict(available=date.fromordinal(row[0]).isoformat(),
                    matches=row[-1] if key.startswith('t') else None) if row else None)
        out['match']=dict(version=mf.VERSION,group=match['group'],method=match['method'],
            sha256=_sha('match_models.json.gz'),lookups=receipts,
            policy='Two-day settlement. Missing timeline rows use priors. Not every retrieved field enters the selected method.')
    return out

@lru_cache(1)
def _metadata():
    info=json.loads((ROOT/'engine_validation.json').read_bytes())
    review=json.loads((ROOT/'wicket_review.json').read_bytes())
    sha=_digest((ROOT/'engine_models.json.gz').read_bytes())
    require(sha==review['models_sha256'] and info['source_sha256']==review['archive_sha256'],
            'Wicket model or training source differs from the reviewed version')
    return info,review,sha

@lru_cache(1)
def _listed():
    """Use the actual README manifest and engine_train membership rules, not games.reason."""
    import engine_train
    _,review,_=_metadata()
    with make_data.database() as db:
        src=dict(db.execute('select name,sha from sources'))
        require(src['all_json.zip']==review['archive_sha256'] and src['world.db']==review['catalogue_sha256'],
                'Archive provenance mismatch')
        sha,body=db.execute("select sha,body from notice where name='README.txt'").fetchone()
    require(len(body)<8_000_000 and sha==_digest(body),'Training archive manifest mismatch')
    class Manifest:
        def read(self,k):return body
    # Retain only training dates to exclude any list of evaluation or subsequent records.
    return {k:d for d,k in engine_train.games(Manifest()) if d<'2023-01-01'}

@lru_cache(24)
def _training_game(key):
    import engine_train
    raw=make_data.raw(key)
    parts=engine_train.parse(json.loads(raw),key)
    if parts[0]['date']!=_listed().get(key) or not engine_train.eligible(parts):return None
    return parts,_digest(raw)

@lru_cache(512)
def _witness(group,role,value):
    """Bounded, cached example search. Missing witnesses never imply zero exposure."""
    fmt,gender=group.split('/')
    common=(fmt,gender)
    base=""" where g.format=? and g.gender=? and g.date<'2023-01-01' """
    order=' order by g.date desc,g.id desc limit 4'
    if role in ('bat','bowl','pair'):
        sql='select g.id from stats s join games g on g.id=s.id'+base+' and s.pid=?'
        args=common+(value.split(':')[0],)
        if role=='pair':
            sql+=' and exists(select 1 from stats t where t.pid=? and t.id=s.id and t.attempts>0)'
            args+=(value.split(':')[1],)
        else:sql+=(' and s.attempts>0' if role=='bowl' else ' and s.b>0')
    elif role in ('venue','event','team'):
        sql='select g.id from games g'+base+' and '+dict(venue='g.venue=?',event='g.competition=?',
                                                        team='(g.team1=? or g.team2=?)')[role]
        args=common+((value,value) if role=='team' else (value,))
    else:
        sql='select g.id from games g'+base
        args=common
    with make_data.database(ROOT/'world.db') as db:
        candidates=[r[0] for r in db.execute(sql+order,args)]
    for key in candidates:
        if key not in _listed():continue
        try:record=_training_game(key)
        except ARCHIVE_ERRORS:continue
        if not record:continue
        parts,sha=record
        count=0;first=None
        for num,row in enumerate(parts,1):
            if (row['format'],row['gender'])!=common:continue
            for position,t in enumerate(row['balls'],1):
                if role=='phase':eligible=t.get('phase')==value
                elif role=='bat':eligible=t.get('batter_id')==value
                elif role=='bowl':eligible=t.get('bowler_id')==value
                elif role=='pair':eligible=(t.get('batter_id'),t.get('bowler_id'))==tuple(value.split(':'))
                else:eligible=row['competition' if role=='event' else role]==value
                if eligible:
                    count+=1
                    if first is None:first=(num,position)
        if first:
            return dict(role=role,key=value,match_id=key,date=parts[0]['date'],innings=first[0],
                        attempt=first[1],attempts_in_match=count,sha256=sha)
    return None

def _history(group,model,phase,pair,ctx,warn):
    db=model['stats'];a,_,b=pair
    roles=[('phase',phase,phase),('bat',a,'bat'+str(a)),('bowl',b,'bowl'+str(b)),
           ('pair',f'{a}:{b}',f'{a}:{b}')]
    roles.extend((k.split(':',1)[0],k.split(':',1)[1],k) for k in ctx)
    examples=[];missing=[]
    for role,value,key in roles:
        if not value or key not in db:continue
        try:sample=_witness(group,role,value)
        except ARCHIVE_ERRORS:sample=None
        if sample:examples.append(dict(sample))
        else:missing.append(role)
    if missing:warn.append('No corroborating training example in bounded lookup for '+', '.join(missing))
    return dict(examples=examples,unresolved_examples=missing,
        training='Original eligible matches dated before 2023. Examples are one-based attempts including illegal balls.',
        retrieved='Frozen model aggregates and trees only. Support counts overlap across lookups.',
        display_only='The example records, dashboard form, scoresheets and ground summaries are not fed back to this wicket policy.',
        missing='Absent keys use broader priors. Pair and context keys below five training attempts were discarded.',
        examples_policy='Each example passed archive digest, manifest date and original match eligibility checks. Up to four candidate games per key.')

def _participants(m,balls,pair,live,warn):
    last=balls[-1] if balls else {}
    for ids in [pair,tuple(last.get(k) for k in ('batter_id','non_striker_id','bowler_id'))]:
        known=[i for i in ids if i is not None]
        require(all(isinstance(i,str) and re.fullmatch('[0-9a-f]{8}',i) for i in known),'Invalid registry ID')
        require(len(known)==len(set(known)),'Contradictory participant identities')
        if m.get('xi_confirmed') is True:
            for i,pid in enumerate(ids):
                xi=m.get('bowling_xi' if i==2 else 'batting_xi')
                if xi and pid and len(xi)==11 and all(xi):require(pid in xi,'Identity outside confirmed team')
    for name,pid in zip(('striker_id','non_striker_id','current_bowler_id'),pair):
        if m.get(name) and pid:require(m[name]==pid,'Confirmed participant disagrees with model input')
    # The original archive registry can validate replay identity without consulting
    # any subsequent ball, score, outcome or post-match form. Never fill missing IDs.
    registry={}
    if not live and m.get('match_id') and m.get('lineups'):
        import world
        try:registry=world.raw(str(m['match_id']))['info']['registry']['people']
        except ARCHIVE_ERRORS:warn.append('Original replay registry unavailable for identity check')
    seen={}
    for event in balls:
        for role in ('batter','non_striker','bowler'):
            name,pid=event.get(role),event.get(role+'_id')
            if not name or not pid:continue
            require(seen.setdefault(name,pid)==pid,'Contradictory identity in observed deliveries')
            if registry:require(registry.get(name)==pid,'Registry identity disagrees with replay')

def _support(model,observed,pair,ctx):
    db=model['stats'];v,phase,seq,state=observed;a,_,b=pair
    def row(key,m):
        n,w=db.get(key,(None,None))
        return dict(key=key,attempts=n,wickets=w,prior_strength=m,
                    retained=bool(n),direct_weight=n/(n+m) if n else 0.)
    components=[{},dict(batter=row('bat'+str(a),150),bowler=row('bowl'+str(b),150),
                       pair=row(f'{a}:{b}',80)),
                dict(last_token=row(phase+seq[-1],80),last_two=row(seq,120)),
                dict(state=row(state,250)),dict(zip(('venue','team','competition'),(row(k,400) for k in ctx)))]
    fallback=[[] for _ in KEYS]
    if not a:fallback[1].append('Striker ID unavailable')
    if not b:fallback[1].append('Bowler ID unavailable')
    for ix in range(1,5):
        for label,entry in components[ix].items():
            if not entry['retained']:fallback[ix].append(label+' lookup absent, broader prior used')
    return components,fallback,row(phase,200)

def _ablate(model,obs,pair,ctx,votes,method,phase_dist,free,need,actual):
    """Remove a single lookup or term at a time using fixed weights and calibration."""
    stats=model['stats']
    phase=er.smooth(stats,obs[1],model['rate'],200)
    a,_,b=pair
    pooled=(phase+er.smooth(stats,'bat'+str(a),phase,150)+er.smooth(stats,'bowl'+str(b),phase,150))/3
    def predict(test):
        q=er.aggregate(model,test) if method=='ensemble' else test[{'boost':0,'bayes':1,'bootstrap':3}[method]]
        d=eg.adjust(phase_dist,free,q)
        if need:d=eg.cap(d,need)
        return eg.probabilities(d)['wicket']
    require(_same(predict(votes),actual),'Policy arithmetic could not be reproduced')
    rows={}
    def capture(key,i,q):
        alt=list(votes);alt[i]=q
        prob=predict(alt)
        rows[key]=dict(engine=KEYS[i],without_vote=q,vote_delta=votes[i]-q,
                       without_final=prob,delta=actual-prob)
    capture('direct_pair',1,pooled)
    capture('both_player_ids',1,phase)
    capture('last_two_tokens',2,phase)
    capture('state_lookup',3,phase)
    capture('all_context_keys',4,phase)
    others=[er.smooth(stats,k,phase,400) for k in ctx]
    for i,key in enumerate(('venue','team','competition')):
        copy=others[:];copy[i]=phase
        capture(key,4,sum(copy)/3)
    # Neutralize the stumps using one coordinate. Keep intercept and other fitted terms.
    x=obs[0]
    for index in (2,3,4):
        q=er.sigmoid(model['trees'][0]+sum(l if x[j]<=cut else r
                 for j,cut,l,r in model['trees'][1:] if j!=index))
        capture('gradient_'+VECTOR[index],0,q)
    return dict(scope='Full minus masked lookup or stump terms at this prefix. Fixed weights and cricket rules. Model behavior only.',tests=rows)

def _trace(m,balls,p,features,execution):
    warn=[]
    fmt=er.canonical(m['format']);group=fmt+'/'+m['gender']
    day=date.fromisoformat(m['date']).isoformat()
    cfg=er.rules(fmt);target=m['target']
    require(not any(m.get(k) for k in ('revised','super_over','interrupted','declared')),'Unsupported match state')
    require(m.get('number',1+int(bool(target)))==1+int(bool(target)),'Innings and target disagree')
    require(isinstance(balls,(list,tuple)) and len(balls)<=750,'Invalid delivery count')
    info,review,sha=_metadata()
    ref=info['partitions'].get(group);choice=review['groups'].get(group)
    require(ref and choice and day>='2024-01-01','No historical model eligible for this date or cohort')
    live=m.get('origin')=='Live' or p.get('source')=='Sportmonks'
    prospective=live or day>review['through'] and p.get('wicket_method',p.get('method'))!='ensemble'
    require(not live or day>review['through'],'Live date precedes review cutoff')
    opts={k:m.get(k) for k in ('gender','date','competition','venue','team')}
    rerun=[]
    marker=er.observer.set(rerun)
    try:prepared=eg.prepare(balls,fmt,target,None,**opts,prospective=prospective)
    finally:er.observer.reset(marker)
    require(isinstance(prepared,tuple) and len(rerun)==5,'No eligible next-attempt forecast')
    checked,state,cfg,pair,model,_,distributions=prepared
    score,n,lost,_,_,free,sequence=state
    _participants(m,balls,pair,live,warn)
    obs=er.features(cfg,n,score,lost,target,sequence,free)
    phase=obs[1]
    ctx=er.context_keys(opts['venue'] or (balls[-1].get('venue') if balls else None),opts['team'],opts['competition'])
    require(model['n']==ref['train_events'] and model['weights']==ref['weights'] and model['platt']==ref['platt'],
            'Model metadata mismatch')
    if execution and execution.get('state_id') and m.get('state_id'):
        require(m['state_id']==execution['state_id'],'Execution state mismatch')
    if execution and execution.get('version'):
        require(execution['version']==eg.VERSION,'Execution version mismatch')
    original=execution.get('engines') if execution else None
    if not original:warn.append('No original engine timings supplied. Timings are from diagnostic re-execution.')
    else:require(len(original)==5,'Original engine trace incomplete')
    actual=p['engines'];method=checked['wicket_method'];final=checked['probs']['wicket']
    require(len(actual)==5 and p.get('wicket_method',p.get('method'))==method,'Method or engine count mismatch')
    require(_same(p.get('wicket',p.get('probs',{}).get('wicket')),final),'Published wicket probability disagrees')
    require(p.get('verified',True) is True and p.get('checked',True) is True and not p.get('abstained'),
            'Forecast did not clear internal checks')
    if 'training_events' in p:require(p['training_events']==model['n'],'Training support mismatch')
    for key in ('raw_wicket','ensemble_wicket'):
        if p.get(key) is not None:require(_same(p[key],checked[key]),'Pre-rule selection mismatch')
    for k in ('engine_spread','disagreement'):
        expected=checked[k] if 'probs' in p else checked['engine_spread']
        if k in p:require(_same(p[k],expected),'Disagreement mismatch')
    support,fallback,phase_support=_support(model,obs,pair,ctx)
    engines=[]
    for i,(v,t,r) in enumerate(zip(actual,checked['engines'],rerun,strict=True)):
        require(v['name']==t['name'] and _same(v['weight'],t['weight']) and _same(v['wicket'],t['wicket']),
                'Engine vote or weight mismatch')
        orig=original[i] if original else r
        require(not orig.get('error') and _same(orig['value'],r['value']) and _stable(orig['inputs'])==_stable(r['inputs']),
                'Original engine trace disagrees with replay')
        require(_same(orig['us'],orig['us']) and orig['us']>=0,'Invalid execution timing')
        if fallback[i]:warn.append(t['name']+' used broader support')
        engines.append(dict(id=KEYS[i],name=t['name'],status='Executed',wicket=t['wicket'],
            weight=t['weight'],effective_weight=t['weight'],blend_weight=model['weights'][i],
            inputs=r['inputs'],support=support[i],fallback=fallback[i],us=orig['us'],
            timing='original' if original else 're-execution'))
    historical=_history(group,model,phase,pair,ctx,warn)
    historical.update(phase=phase_support,cohort_rate=model['rate'],feature_names=list(VECTOR),
                      active_ids=dict(striker=pair[0],non_striker=pair[1],bowler=pair[2]))
    if features:
        historical['separate_shadow']=dict(version=features.get('version'),status=features.get('status'),
                 reason='Situation features are separate from these five baseline votes.')
    selection=choice['reason'] if prospective else 'Frozen stack and calibration from disjoint 2023 windows.'
    meta=dict(version=eg.VERSION,sha256=sha,dataset='Cricsheet all_json.zip',source_sha256=info['source_sha256'],
        partition=group,format=fmt,category=m['gender'],through='2022-12-31',matches=ref['matches']['train'],
        attempts=model['n'],stack_attempts=model['stack_n'],calibration_start=model['calibration_start'],
        calibration_attempts=model['calibration_n'],available=model['available'],platt=list(model['platt']),
        review=review['version'] if prospective else None,review_through=review['through'] if prospective else None)
    votes=[e['wicket'] for e in engines]
    selected=dict(method=method,wicket=final,pre_rules=checked['raw_wicket'],verified=True,
        spread=checked['engine_spread'],reason=selection,
        raw_blend=sum(x*w for x,w in zip(votes,model['weights'])),calibrated=er.aggregate(model,votes))
    decision=execution.get('decision') if execution else None
    if decision:
        require(decision['method']==method and decision['partition']==group
                and _same(decision['final'],final) and _same(decision['selected'],selected['pre_rules'])
                and _same(decision['raw'],selected['raw_blend']) and _same(decision['calibrated'],selected['calibrated'])
                and decision['effective']==[e['weight'] for e in engines],
                'Published selection trace mismatch')
    need=target-score if target else None
    sensitivity=_ablate(model,obs,pair,ctx,votes,method,distributions[phase],free,need,final)
    pair_n=support[1]['pair']['attempts'];venue_n=support[4]['venue']['attempts']
    history=f"{group} through 2022 · {meta['matches']:,} matches, {meta['attempts']:,} training attempts."
    direct=f'{pair_n:,} retained pair attempts' if pair_n else 'No retained pair lookup'
    ground=f'{venue_n:,} retained venue attempts' if venue_n else 'No retained venue lookup'
    summary=f'{history} {direct}. {ground}.'
    snapshot=dict(date=day,innings=1+int(bool(target)),phase=phase,legal=n,score=score,wickets=lost,
        target=target,free_hit=free,attempts=len(balls),state_id=m.get('state_id'),prefix_sha256=_digest(_stable(balls)))
    historical['separate_models']=_other_models(m,balls,p)
    return dict(version=VERSION,status='WARNING' if warn else 'CHECKS PASSED',reasons=warn,
        scope='Next attempt team wicket only',summary=summary,records_used=[history,direct,ground],
        state=snapshot,model=meta,engines=engines,historical=historical,sensitivity=sensitivity,selected=selected)

def trace(m,balls,p,features=None,*,execution=None):
    """Return an independent, bounded diagnostic. Never downgrade an ineligible forecast to eligible."""
    result=dict(version=VERSION,status='NOT REVIEWED',summary='No supported wicket forecast supplied.',
        records_used=[],engines=[],model={},historical={},sensitivity={},selected={'verified':False},state={})
    if not p or not isinstance(p,dict) or p.get('abstained') or p.get('complete'):
        return dict(result,reasons=[result['summary']])
    try:
        data=_trace(m,balls,p,features,execution)
        _stable(data)
        return data
    except (Invalid,KeyError,ValueError,TypeError,IndexError,AttributeError,ArithmeticError,OSError,sqlite3.Error) as exc:
        why=str(exc) if isinstance(exc,Invalid) else 'Unverifiable inputs or artifact ('+type(exc).__name__+')'
        return dict(result,status='BLOCKED',summary=why,reasons=[why])
