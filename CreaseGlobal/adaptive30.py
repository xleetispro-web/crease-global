"""Only authorized independently timed, settled outcomes may inform a new prospective research arm."""
from collections import defaultdict,Counter
from contextlib import closing
from datetime import datetime,timezone
import math,time
import archive29 as ar,engine_rules as er,features29 as f,train29 as tr,six29 as sx
DAY=86400
def history(db):
    return ar.read(db,'adaptive30') or dict(enabled=False,groups=[],reason='Awaiting qualifying verified outcomes')
def ready(rows):
    return len(rows)>=1500 and len({r[1] for r in rows})>=75 and len({r[0] for r in rows})>=30
def estimate(votes,card):
    q=sx.adjust(votes,card['coeff'])
    return q,math.sumprod(q,card['weights'])
def fit(rows):
    # First two thirds by match date calibrate per engine. The disjoint remainder fits combination weights.
    if not ready(rows):return None
    days=sorted(set(r[0] for r in rows));cut=days[2*len(days)//3]
    a=[r for r in rows if r[0]<cut];b=[r for r in rows if r[0]>=cut]
    if any(len(p)<400 or sum(r[2] for r in p)<12 for p in (a,b)):return None
    coeff=[]
    for j in range(6):
        d=defaultdict(lambda:[0,0])
        for _,_,hit,votes,*rest in a:
            t=d[round(1000*er.logit(votes[j]))];t[0]+=1;t[1]+=hit
        coeff.append(tr.platt(d))
    gram=[[0.]*6 for _ in range(6)];rhs=[0.]*6
    for _,_,hit,votes,*rest in b:
        q=sx.adjust(votes,coeff)
        for j,x in enumerate(q):
            rhs[j]+=x*hit
            for k,z in enumerate(q):gram[j][k]+=x*z
    return dict(coeff=coeff,weights=tr.mixture(gram,rhs),split=cut,trained=len(a),calibration=len(b),through=days[-1])
def digest(rows):
    return ar.digest(ar.pack(sorted([day,game,y,list(votes),base] for day,game,y,votes,base,*rest in rows)))
def receipt(data,doc,cut):
    import condition_ledger
    policy=condition_ledger._policy(data,cut)
    if not policy:return {}
    with closing(ar.connect(data,True)) as db:
        db.execute('pragma busy_timeout=40')
        arm=ar.read(db,'arm30/'+doc['version'])
        if not arm or arm.get('disabled') or arm['token']!=policy['token'] or cut<arm['at']:return {}
        values,q=estimate(doc['probabilities'],arm)
        if not all(math.isfinite(x) and 0<x<1 for x in [q,*values]):return {}
        return dict(id=arm['id'],trained=arm['at'],values=values,blend=q,weight=0)
def update(db,groups,now,token):
    import loop29
    report=dict(enabled=True,groups=[],at=now,reason='No independent rows yet')
    for version,rows in groups.items():
        record=db.execute('select cohort from models where version=?',(version,)).fetchone()
        if not record:continue
        group=record[0];key='arm30/'+version
        card=ar.read(db,key)
        entry=dict(cohort=group,version=version[:10],n=len(rows),games=len({r[1] for r in rows}),status='Collecting')
        report['groups'].append(entry)
        if card and not card.get('disabled'):
            entry['previous']=card.get('previous')
            if card['token']!=token or digest([r for r in rows if r[0]<=card['through']])!=card['inputs']:
                card['disabled']='Prior outcomes or authorization changed'
            else:
                eligible=[r for r in rows if r[0]>card['through'] and r[5].get('id')==card['id'] and r[5].get('weight')==0
                        and card['at']==r[5]['trained']<=r[6]]
                if card.get('accepted'):eligible=[r for r in eligible if r[0]>card['accepted']]
                pairs=[(d,g,x['blend'],champ,base,y) for d,g,y,v,base,x,_,champ in eligible]
                gate=loop29.decision(pairs,watch=bool(card.get('accepted')))
                entry.update(status='Prospective holdout',scored=len(pairs),action=gate['action'])
                if pairs:
                    entry['delta']=[sum((r[5]['values'][j]-r[2])**2-(r[3][j]-r[2])**2 for r in eligible)/len(pairs) for j in range(6)]
                    entry['blend_delta']=sum((r[5]['blend']-r[2])**2-(r[4]-r[2])**2 for r in eligible)/len(pairs)
                if gate['action']=='Rollback':card['disabled']='Prospective deterioration'
                if gate['action']=='Promote research model':
                    card['previous']=dict(dates=gate['dates'],games=gate['games'],scored=len(pairs),
                        delta=entry['delta'],blend_delta=entry['blend_delta'],at=now)
                    ar.save(db,'arm-history/'+card['id']+'/accepted',dict(entry))
                    card['accepted']=datetime.fromtimestamp(now,timezone.utc).date().isoformat()
                    db.execute('insert into lifecycle values(?,?,?,?)',(now,group,card['id'],'Accepted research only'))
            if card.get('disabled'):
                ar.save(db,'arm-history/'+card['id']+'/retired',dict(entry,disabled=card['disabled'],at=now))
            if card.get('disabled'):db.execute('insert into lifecycle values(?,?,?,?)',(now,group,card['id'],card['disabled']))
            ar.save(db,key,card)
        if card:
            entry['id']=card['id'][:12]
            if card.get('disabled'):entry['status']=card['disabled']
            if not card.get('disabled') or now-card['at']<7*DAY:continue
        if not ready(rows) or (card and card['inputs']==digest(rows)):continue
        new=fit(rows)
        if not new:continue
        new.update(at=now,token=token,inputs=digest(rows),source=version)
        new['id']=ar.digest(ar.pack(new))
        ar.save(db,'arm-history/'+new['id']+'/fit',new)
        ar.save(db,key,new);db.execute('insert into lifecycle values(?,?,?,?)',(now,group,new['id'],'Verified-label research fit'))
        entry['status']='Frozen for future cases'
    if report['groups']:report['reason']='Separate research only'
    ar.save(db,'adaptive30',report)
