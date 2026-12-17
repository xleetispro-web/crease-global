"""Fail-closed arithmetic checks shared by the live bridge and the owner replay."""
from math import isclose, log, log1p, exp, fsum, isfinite
import time
import engine_rules as er,engine_global as eg,horizons as hz,over_forecast,match_forecast,oversight,integrity

def same(a,b):
    return isclose(a,b,rel_tol=0,abs_tol=1e-10)

def decision(p,m):
    key=er.canonical(m['format'])+'/'+m['gender']
    model=eg.models()[key]
    engines=p['engines']
    weights=model['weights']
    if (len(engines)!=5 or tuple(v['name'] for v in engines)!=eg.NAMES
        or len(weights)!=5 or not oversight.mass(weights) or not all(0<=v['wicket']<=1 for v in engines)):
        raise ValueError('Engine verification failed')
    raw=fsum(a*b['wicket'] for a,b in zip(weights,engines,strict=True))
    clipped=max(1e-8,min(1-1e-8,raw))
    a,b=model['platt']
    if not all(isfinite(x) for x in (a,b)):raise ValueError('Bad calibration')
    calibrated=1/(1+exp(-min(35,max(-35,a+b*(log(clipped)-log1p(-clipped))))))
    label=p['wicket_method']
    if label=='ensemble':
        selected=calibrated
        applied=weights
    else:
        j={'boost':0,'bayes':1,'bootstrap':3}.get(label)
        if j is None:raise ValueError('Unreviewed decision')
        selected=engines[j]['wicket']
        applied=[int(i==j) for i in range(5)]
    if (not same(selected,p['raw_wicket']) or not same(selected,p['ensemble_wicket'])
        or not all(same(x['weight'],w) for x,w in zip(engines,applied,strict=True))):
        raise ValueError('Weighted result mismatch')
    return dict(partition=key,version=eg.VERSION,training=model['n'],blend=weights,effective=applied,
                raw=raw,platt=[a,b],calibrated=calibrated,method=label,selected=selected,
                final=p['probs']['wicket'],spread=p['engine_spread'])

def verify_mixes(m,balls,p,supplement):
    """Independently sum candidate contributions and the stored base rate, using the correct score offset."""
    primary=p['expanded']
    if not primary.get('horizons'):return {}
    state=hz.State(m)
    for b in balls:state.add((b['runs'],int(b['legal']),int(b['wicket']),int(bool(b.get('noball')))))
    spans=state.spans()
    base=hz.load(hz.group(m))['table']['']
    checks={}
    for block in (primary,supplement):
        for key,r in block.get('horizons',{}).items():
            if r.get('status')!='Enabled':continue
            ok=False
            try:
                w=r['weights']; A=r['prior_weight']; candidates=r['candidates']
                if not (len(candidates)==len(w)==5 and oversight.mass(w) and 0<=A<=1):
                    raise ValueError()
                if key=='ball':
                    if not all(set(x)==set(hz.BINS) for x in [r['value'],*candidates]):raise ValueError()
                    ok=all(same(r['value'][k],(1-A)*fsum(u[k]*v for u,v in zip(candidates,w,strict=True))+A*base[j])
                           for j,k in enumerate(hz.BINS))
                else:
                    prior=0
                    if A:
                        j=hz.HORIZONS.index('current' if key=='current_total' else key)
                        span=spans[j]
                        cap=state.target-state.score+6 if state.target else 10*span
                        prior=base[13] if j==7 else max(0,min(cap,span*base[j+6]))
                        if key=='innings':prior+=state.score
                        if key=='current_total':prior+=r['scored']
                    expected=(1-A)*fsum(u*v for u,v in zip(candidates,w,strict=True))+A*prior
                    ok=same(expected,r['value'])
            except (ValueError,KeyError,ArithmeticError,TypeError,IndexError):pass
            if not ok:
                r.update(value=None,candidates=[],status='Withheld',low=None,high=None,reason='Candidate calculation failed')
            checks[key]=ok
    if checks.get('current') is False and 'current_total' in checks:
        supplement['horizons']['current_total'].update(value=None,candidates=[],status='Withheld',low=None,high=None,reason='Remainder unavailable')
        checks['current_total']=False
    return checks

def run(m,balls,prospective,trace):
    """Never rescore or bypass abstentions. Only the owner replay can use the retrospective branch."""
    opts={k:m[k] for k in ('gender','date','competition','venue','team')}
    def measure(key,fn,*a,**kw):
        start=time.perf_counter_ns()
        try:return fn(*a,**kw)
        except Exception as exc:
            trace['error']=key+' / '+type(exc).__name__
            raise
        finally:trace.setdefault('us',{})[key]=(time.perf_counter_ns()-start)/1000
    trace.update(engines=[],version=eg.VERSION,at=time.time())
    token=er.observer.set(trace['engines'])
    try:
        delivery=eg.forecast
        if eg.path_probe.get() is not None and delivery.__module__=='engine_global':
            import inference42
            delivery=inference42.forecast
        p=measure('delivery',delivery,balls,m['format'],m['target'],prospective=prospective,**opts)
    finally:er.observer.reset(token)
    if (p.get('verified') is not True or p.get('complete') or p.get('abstained')
            or not integrity.valid(p,m,balls) or len(p['engines'])!=5):
        trace['hold']='Not eligible or failed internal validation'
        return None
    trace['decision']=measure('decision',decision,p,m)
    p['clock']=oversight.clock(balls)
    p['expanded']=measure('horizons',hz.forecast,m,balls)
    if not m['target']:p['match']=measure('match',match_forecast.forecast,m,balls)
    review=measure('checks',oversight.inspect,p,m,balls)
    supplement=measure('rolling',over_forecast.forecast,m,balls,p)
    trace['mix']=measure('mix',verify_mixes,m,balls,p,supplement)
    if not review['checked'] or (prospective and p['expanded'].get('scope')!='Post-test research'):
        trace['hold']='Wrong review window or missing approval'
        return None
    return p,supplement
