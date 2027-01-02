"""Read-only historical tables. No provider access, credential access or production weight."""
import json,gzip,math,hashlib,statistics,time
from functools import lru_cache
from pathlib import Path
from contextlib import closing
import core,archive29 as ar,features29 as f
@lru_cache(1)
def artifact():
    root=Path(__file__).resolve().parent
    data=json.loads(gzip.decompress((root/'study30.json.gz').read_bytes()))
    if any(hashlib.sha256((root/k).read_bytes()).hexdigest()!=v for k,v in data['code'].items()):raise ValueError('Stale replay code')
    return data
@lru_cache(1)
def historical():
    # Immutable 20.10 evaluation tables, display only. Never authorize a
    # challenger or model with these records. artifact() still requires exact code.
    raw=(Path(__file__).resolve().parent/'study30.json.gz').read_bytes()
    if hashlib.sha256(raw).hexdigest()!='d603cc3e9e4922567a7972e7ed448a6c29c0318298261306ef99a901e4603207':
        raise ValueError('Unknown scorebook')
    d=json.loads(gzip.decompress(raw))
    return {k:d[k] for k in ('cut','windows','proof','audit','versions')}
def customer(state):
    try:
        group=f.key(state['format'],state['category'])
        w=historical()['windows']['groups'].get(group) or {}
        b=w.get('ball') or {}
        if b.get('n',0)<500:return {}
        return dict(group=group,n=b['n'],hit=b['hit'],ece=b['ece'],through=historical()['cut'],scope='Historical archive 20.10',
          errors={k:[v['mae'],v['n'],v['within5']] for k,v in w.items() if k in ('next','2','3','5','innings') and v.get('n',0)>=500})
    except (ValueError,KeyError,TypeError,OSError):return {}
def challenger(doc,model,obs,s,site):
    import context30,six29
    card=artifact()['candidate'].get(doc['group'])
    if not card or card['version']!=doc['version']:return {}
    vals=context30.candidates(model,site,doc['reference'])
    q=math.sumprod(vals,card['weights'])
    x=context30.transformed([doc['runs'][k] for k in f.BINS],card['exponent'])
    if not math.isclose(sum(x),1.) or not 0<q<1:raise ValueError('Invalid adjustment')
    return dict(context=q,runs=x,weight=0,exponent=card['exponent'],context_weights=card['weights'])
def owner(data):
    from adaptive30 import history
    import residual30
    d=artifact();p=d['proof']['All']
    with closing(ar.connect(data,True)) as db:
        rows=[list(r) for r in db.execute("select at,cohort,substr(version,1,10),decision from lifecycle order by at desc limit 25")]
        learning=history(db)
    a=d['audit']
    support=[sum(d['proof'][g]['fit'][j] for g in d['versions']) for j in range(6)]
    table=[[n,a['counts'][j],support[j],p['models'][n]['before']['brier'],p['models'][n]['after']['brier'],
        p['models'][n]['all']['logloss'],a['hashes'][j][:12]] for j,n in enumerate(f.NAMES)]
    return dict(residual=residual30.card()[0]['summary'],engines=table,expected=a['expected'],through=d['cut'],sixth=p['sixth'],change=p['change'],
        candidate=d['candidate']['All']['candidate'],past=d['candidate']['All']['context'],live=learning,cycle=rows,
        n=p['n'],matched=p['models']['Combined']['after']['n'],next_ball=p['hit'],ece=p['curves']['Top category']['ece'],
        calibrated=d['candidate']['All']['calibration']['ece'],windows=d['windows']['groups']['All'],matches=d['windows']['matches'],
        wpl=d['windows']['groups']['WPL'],terms={g:{k:r['difference'][0] for k,r in t.items()} for g,t in d['terms'].items()})
