"""Frozen historical competition residual for prospective comparison only."""
import hashlib,json,time,math,gzip,functools,datetime
from pathlib import Path
import horizons,features29
@functools.lru_cache(1)
def card():
    raw=(Path(__file__).resolve().parent/'residual30.json.gz').read_bytes()
    return json.loads(gzip.decompress(raw)),hashlib.sha256(raw).hexdigest()
def estimate(m,prefix,reference,state):
    try:
        if not state or type(reference) not in (int,float) or not math.isfinite(reference):return {}
        d,version=card();now=time.time()
        day=datetime.date.fromisoformat(m['date'])
        if not d['trained']<=now or not d['cut']<day.isoformat() or day.year!=int(d['cut'][:4]):return {}
        if any(m.get(k) for k in ('interrupted','revised','super_over','reason')):return {}
        limit=horizons.rules(m['format'])[0]
        if not limit or (prefix and not prefix[-1]['legal']):return {}
        n=sum(b['legal'] for b in prefix)
        label={0:'Start',limit//4:'Quarter',limit//2:'Half',3*limit//4:'Three quarters'}.get(n)
        if not label:return {}
        group=features29.key(m['format'],m['gender'])
        inning=2 if m.get('target') is not None else 1
        if m.get('number',inning)!=inning:return {}
        index=hashlib.sha256(json.dumps([group,inning,label,m['competition']],separators=(',',':')).encode()).hexdigest()
        n,change=d['stats'].get(index,(0,None))
        if n<5 or change is None:return {}
        proposed=reference+change
        if not math.isfinite(proposed) or proposed<sum(b['runs'] for b in prefix):return {}
        if inning==2 and proposed>m['target']+5:return {}
        return dict(state=state,base=reference,value=proposed,change=change,n=n,landmark=label,
            cut=d['cut'],version=version,trained=d['trained'],issued=now,weight=0)
    except (OSError,ArithmeticError,KeyError,TypeError,ValueError,IndexError):return {}
def eligible(t,expected,state,issued):
    return bool(t and state and t.get('state')==state and t.get('weight')==0 and t.get('base')==expected
        and t['trained']<=t['issued']<=issued and t['n']>=5 and t['value']==expected+t['change'])
