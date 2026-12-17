"""Offline-trained, frozen research branch. Only prior competition-adjusted venue scores
and dated statistical player development are eligible. No commentary-derived coefficients."""
import math,json,hashlib
from pathlib import Path
from functools import lru_cache
import engine_rules as er
VERSION='pitch-shadow-1'
ACTIONS=('current','next','2','3','5','6','10','12','15','innings')
def prior(m,ground,players,balls):
    n=sum(b['legal'] for b in balls)
    who,_,bowler=er.next_pair(balls[-1],n,er.rules(m['format']))
    a=players.get(who) or [0,0,0]; z=players.get(bowler) or [0,0,0]
    reg,local,wreg,wlocal=ground['x']
    return [reg,local,wreg,wlocal,local*n/120,local*a[2],a[0],z[1],a[0]*n/120,z[1]*n/120]
def shift(p,x,beta):
    if not 0<p<1:return p
    return er.sigmoid(er.logit(p)+math.sumprod(x,beta))
@lru_cache(maxsize=1)
def artifact():
    data=(Path(__file__).parent/'pitch_fit.json').read_bytes()
    a=json.loads(data)
    if a['version']!=VERSION:raise ValueError('Model schema')
    return a,hashlib.sha256(data).hexdigest()
def compute(m,b,base,vid):
    hold=lambda why:dict(status='Withheld',reason=why)
    if m.get('format')!='T20' or m.get('target') or m.get('number',1)!=1 or any(m.get(k) for k in ('revised','interrupted','super_over','reason')):
        return hold('Pilot requires a standard T20 first innings.')
    if not b or not vid:return hold('A confirmed ground and delivery prefix are required.')
    a,sha=artifact()
    if m['date']<=a['through']:return hold('Prefix predates the frozen pilot cutoff.')
    g=m['gender'];ground=a['grounds'].get(g,{}).get(vid)
    if not ground:return hold('No matched historical ground and country prior in this cohort.')
    import engine_global as eg
    st=eg.state(b,er.rules('T20'),None)
    if not st or st[5] or not 5<=st[1]<=109:return hold('Outside sampled resources or a free hit.')
    x=prior(m,ground,a['players'][g],b)
    if not all(math.isfinite(v) for v in x) or not any(x[:4]):return hold('Insufficient regional and ground evidence.')
    return dict(status='Experimental',version=VERSION,sha=sha,through=a['through'],ground=ground,x=x,inputs=a['columns'],
                forecasts={k:dict(before=base[k],after=shift(base[k],x,w) if k=='wicket' else max(st[0] if k=='innings' else 0,base[k]+math.sumprod(w,x)),
                contributions=dict(zip(a['columns'],[t*s for t,s in zip(x,w,strict=True)]))) for k,w in a['models']['B'].items()
                if k in base and type(base[k]) in (float,int) and math.isfinite(base[k])},
                hidden='Physical pitch, wetness, spin, style and news lack authorized dated labels. Player evolution is tested separately.')
