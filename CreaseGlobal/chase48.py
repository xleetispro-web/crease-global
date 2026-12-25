"""Authoritative score arithmetic for revised chases. No DLS estimates or statistical overrides."""
import hashlib,json
import engine_rules,situation_state

def positive(v):
    if type(v) in (str,int,float) and str(v).removesuffix('.0').isascii() and str(v).removesuffix('.0').isdigit():
        n=int(str(v).removesuffix('.0'))
        if 0<n<2000:return n

def read(f):
    if f.get('super_over') or f.get('innings')!=2 or not (f.get('revised') or f.get('rpc_target') or f.get('rpc_overs')):return
    rows=[r for r in f.get('periods',[]) if r.get('innings')==2]
    if len(rows)!=1:return
    p=rows[0]
    fmt=f.get('format')
    cfg=engine_rules.LIMITS.get(fmt)
    target=positive(f.get('rpc_target'))
    raw=f.get('rpc_overs')
    unit=cfg[1] if cfg else None
    maximum=situation_state.overs(raw,unit) if cfg and fmt!='Hundred' else None
    used=situation_state.overs(p.get('overs'),unit) if unit else None
    runs,lost=p.get('runs'),p.get('wickets')
    out=dict(target=target,remaining=None,required=None,status='Awaiting revised terms')
    if (not target or not cfg or not maximum or maximum>cfg[0] or used is None or used>maximum
        or type(lost)!=int or not 0<=lost<=10 or type(runs)!=int or not 0<=runs<2000):return out
    left=maximum-used
    need=max(0,target-runs)
    out.update(remaining=left,required=need,limit=maximum,unit=unit)
    phase=(f.get('provider_status') or '').strip().casefold()
    if f.get('status')!='Live' or phase!='2nd innings':
        out.update(status='Awaiting official result' if f.get('status')=='Completed' else 'Play interrupted')
        return out
    if not left or not need or lost==10:
        out.update(status='Awaiting official result')
        return out
    if f.get('changed') or f.get('gaps') or f.get('repair_reason'):
        out.update(status='Confirming correction')
        return out
    balls=f.get('events') or []
    if balls and (any(type(b.get('legal'))!=bool or type(b.get('runs'))!=int or b['runs']<0 for b in balls)
         or sum(b['legal'] for b in balls)!=used or sum(b['runs'] for b in balls)!=runs or
         sum(bool(b.get('wicket')) for b in balls)!=lost):
        out.update(status='Confirming delivery record')
        return out
    # Standalone scoreboard calculation. It does not assert a complete delivery prefix.
    periods={'over':unit-(used%unit),'next':unit,'2':2*unit,'3':3*unit,'5':5*unit,
             '6':6*unit,'10':10*unit,'12':12*unit,'15':15*unit}
    # At a boundary the current over still consumes one full unit before the next one.
    available={k:v for k,v in periods.items() if v+(unit-used%unit if k=='next' else 0)<=left}
    rev=json.dumps([f.get('id'),fmt,phase,f.get('revision'),target,maximum,used,runs,lost,
                    len(balls),f.get('stamp')],separators=(',',':'),allow_nan=False)
    out.update(status='Revised chase',rate=need*unit/left,windows=available,
               revision=hashlib.sha256(rev.encode()).hexdigest()[:20])
    return out

def simulate(need,left,lost,unit,draw,paths):
    """Offline experiment only. draw receives the state before an attempt."""
    if not (0<need<2000 and 0<left<=300 and 0<=lost<10 and unit in (5,6) and 1<=paths<=5000):
        raise ValueError('Invalid revised state')
    full=0;additional=[];tied=0
    for _ in range(paths):
        n=w=r=0
        for attempt in range(4*left+40):
            run,legal,wicket=draw(need-r,left-n,lost+w)
            if type(run)!=int or not 0<=run<=30 or type(legal)!=bool or type(wicket)!=bool:
                raise ValueError('Invalid simulated attempt')
            n+=legal;w+=wicket
            r+=run
            if n>=left or w+lost>=10 or r>=need:break
            if n==unit:break
        else:raise ValueError('Illegal-delivery sequence exceeded bound')
        additional.append(r)
        full+=int(need<=r)
        tied+=int(r==need-1 and (n==left or w+lost==10))
    return sorted(additional),full,tied
