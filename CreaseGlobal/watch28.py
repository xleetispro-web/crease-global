"""Read-only incremental shadow. A failed read is never a reason to alter a reviewed forecast."""
import json,math,time
from functools import lru_cache
from contextlib import closing
import engine_rules as er,core,ledger28 as l,selection28 as s

@lru_cache(2)
def fetch(path,version):
    with closing(l.connect(path,True)) as db:
        db.execute('pragma busy_timeout=40')
        model=l.unpack(db.execute('select data from fits where version=?',(version,)).fetchone()[0])
    if l.digest(model)!=version or model['engine']!=l.phase27.fingerprint():raise ValueError('Snapshot invalid')
    return model

def shadow(packet,status,balls):
    st=packet['state']
    if (packet.get('review_status') not in ('WARNING','CHECKS PASSED') or not packet['proof']['selected']['verified']
        or not status or status[5] or st['format'] not in ('T20','ODI') or not l.path(core.DATA).is_file()):return {}
    if (st['score'],st['legal'],st['wickets'])!=tuple(status[:3]):return {}
    day=st['date'];cfg=er.rules(st['format'])
    a,_,b=er.next_pair(balls[-1],status[1],cfg) if balls else (None,None,None)
    with closing(l.connect(core.DATA,True)) as db:
        db.execute('pragma busy_timeout=40')
        db.execute('begin')
        row=db.execute('select version,stamp from fits order by stamp desc limit 1').fetchone()
        if not row or row[1]>time.time() or db.execute("select 1 from games where blocked<>'' limit 1").fetchone():return {}
        model=fetch(core.DATA,row[0])
        if model['cutoff']>=day:return {}
        p=packet['proof']['selected']['wicket']
        x=er.features(cfg,status[1],status[0],status[2],st['target'],status[6],False)[0]
        r=dict(cohort=st['format']+'/'+st['category'],phase=er.phase(status[1],cfg),vec=x,seq=status[6],striker=a,arm=b,venue=st['venue'],base=p)
        output={}
        for i,name in enumerate(s.FAMILIES):
            if name not in model['eligible']:continue
            tab=model[name];key=s.keys(r)[i]
            if key not in tab['table'] or tab['mix']<=0:continue
            pred=s.posterior(tab['table'],key,p,tab['strength'])
            output[name]=dict(value=s.blend(r,pred,tab['mix']),examples=tab['table'][key][0],signal=key)
        # Crossing and replacement after a dismissal can invalidate a projected striker.
        # No retrospective substitution of the actual next striker or next bowler.
        if 'Local ranks' in model.get('form_screen',[]) and a and b and balls and not balls[-1].get('wicket'):
            ranks=[]
            for pid,j in ((a,0),(b,1)):
                item=db.execute('select bat_rank,bowl_rank from ranks28 where day=? and gender=? and format=? and pid=?',
                    (day,st['category'],st['format'],pid)).fetchone()
                if item and item[j]:ranks.append(item[j])
            if len(ranks)==2 and 0<p<1:
                coef=model['form']['Local ranks']
                delta=sum(max(-4.,min(4.,(math.log(rank)-coef['means'][i])/coef['sd'][i]))*coef['coeff'][i] for i,rank in enumerate(ranks,9))
                pred=1/(1+math.exp(max(-32.,min(32.,math.log((1-p)/p)-delta))))
                output['Local ranks']=dict(value=s.blend(r,pred,coef['mix']),signal=ranks,roles='Prefix projection, bowler change possible')
        if not output:return {}
        return dict(version=row[0],asof=row[1],state=st['id'],reference=p,weight=0,independent=False,
                    votes=output,scope='Prospective shadow only')
def evaluate(v,p,y,labels,issued):
    doc=v.get('execution',{}).get('learning28') or {}
    if not (doc.get('state') and doc['state']==v.get('state_id') and doc.get('weight')==0
        and doc.get('asof',math.inf)<=issued and doc.get('reference')==p['wicket'] and y in (0,1)):return
    for k,x in doc.get('votes',{}).items():
        if k in (*s.FAMILIES,'Local ranks') and 0<=x['value']<=1:
            suffix=k+' '+doc['version'][:10]
            labels['Shadow '+suffix].append((x['value'],y))
            labels['Reference '+suffix].append((p['wicket'],y))
