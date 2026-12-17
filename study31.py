"""Aggregate historical study and isolated T20 shadow. No third-party ML runtime on the live host."""
import json,gzip,math,hashlib,struct,time
from pathlib import Path
from functools import lru_cache
import behaviour31
@lru_cache(1)
def package():
    b=(Path(__file__).resolve().parent/'study31.json.gz').read_bytes()
    d=json.loads(gzip.decompress(b))
    for k,v in d['hashes'].items():
        if k not in ('behaviour31.py','features29.py','surface29.py','engine_rules.py') or hashlib.sha256(Path(__file__).with_name(k).read_bytes()).hexdigest()!=v:raise ValueError('Feature mismatch')
    return d
def vote(arms,x):
    if len(x)!=78 or not all(math.isfinite(z)for z in x):raise ValueError('Input')
    x=struct.unpack('<78f',struct.pack('<78f',*x))
    scores={};weights={}
    for name,obj in arms.items():
        logit=0.
        for t in obj['trees']:
            while isinstance(t,list):t=t[2 if x[t[0]]<=t[1] else 3]
            logit+=t
        a,b=obj['coeff']
        scores[name]=1/(1+math.exp(-a-b*logit))
        weights[name]=obj['weight']
    if not math.isclose(sum(weights.values()),1) or min(weights.values())<0:raise ValueError('Invalid mix')
    return scores,weights,math.sumprod(scores.values(),weights.values())
def shadow(group,day,s,balls,z,now,state,incumbent):
    if group not in ('T20/male','T20/female') or len(z)!=43 or not state:return {}
    cfg=package()
    if day<=cfg['cut'] or now<cfg['created'] or not 0<incumbent<1:return {}
    seq=behaviour31.Approach()
    for b in balls:seq.add(b)
    inputs=seq.values(s)+z
    scores,weights,q=vote(cfg['arms'][group],inputs)
    return dict(version=cfg['id'],at=now,trained=cfg['created'],through=cfg['cut'],state=state,base=incumbent,
        q=q,inputs=inputs,weights=weights,scores=scores,weight=0,independent=False,source='Cricsheet')
def valid(t,state,issued,q):
    if not t or not state:return False
    return (t.get('state')==state and t.get('weight')==0 and t.get('independent') is False and t.get('base')==q and
        t['trained']<=t['at']<=issued and 0<t['q']<1 and math.isclose(t['q'],sum(t['weights'][k]*v for k,v in t['scores'].items())))
def owner():
    d=package()
    return {k:v for k,v in d.items() if k not in ('arms','hashes')}
