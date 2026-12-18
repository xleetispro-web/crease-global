"""Opt-in next-wicket shadow. Only eligible settlements in the active study supply evidence."""
import json
import math
import time
import condition_ledger as journal
import engine_rules

QUERY = """
SELECT r.id,r.payload,s.payload,o.ball,s.created
FROM condition_journal s
JOIN condition_journal r ON r.id=s.id AND r.pos=s.pos AND r.revision=s.revision
JOIN outcomes o ON s.id=o.id AND s.pos=o.pos
WHERE r.kind='revision' AND s.kind='settlement' AND s.revision>0
AND s.created<? AND o.created<? AND r.created<s.created
ORDER BY s.seq DESC LIMIT 512
"""


def evidence(c,policy,cut):
    for key,revision,settlement,ball,stamp in c.execute(QUERY,(cut,cut)):
        if key not in policy['matches']:
            continue
        row=journal._read(revision)
        if row.get('study')!=policy['token'] or 'gating44' not in row:
            continue
        decision=journal._read(settlement)
        if decision.get('decision')!='Eligible' or len(set(decision['sources']))<2:
            continue
        yield row['gating44'],int(json.loads(ball)['wicket'])


def estimate(context,votes,prior):
    # Rank neighbors by standardized distance using historical ranges only.
    comparable=[]
    for past,y in prior:
        if past['cohort']==context['cohort'] and past['names']==context['names']:
            comparable.append((past,y))
    if not comparable:
        return dict(status='Collecting eligible outcomes')
    values=context['features']
    spans={}
    for key in values:
        column=[row['features'][key] for row,_ in comparable if key in row['features']]
        if column and max(column)>min(column):
            spans[key]=max(column)-min(column)
    def distance(item):
        old=item[0]['features']
        return sum(((old[k]-values[k])/span)**2 if k in old else 1
                   for k,span in spans.items())
    neighbors=sorted(comparable,key=distance)[:math.isqrt(len(comparable))]
    # With one outcome class the observed support cannot calibrate wicket risk.
    if len({y for _,y in neighbors})<2:
        return dict(status='Insufficient outcome diversity',support=len(neighbors))
    losses=[sum((row['votes'][i]-y)**2 for row,y in neighbors)/len(neighbors)
            for i in range(len(votes))]
    # Minimize observed Brier loss over every pair of experts.
    best=None
    for i in range(len(votes)):
        for j in range(i+1,len(votes)):
            pairs=[(row['votes'][i]-row['votes'][j],y-row['votes'][j]) for row,y in neighbors]
            denominator=sum(x*x for x,_ in pairs)
            if not denominator:
                continue
            fraction=min(1,max(0,sum(x*y for x,y in pairs)/denominator))
            loss=sum((fraction*x-y)**2 for x,y in pairs)/len(pairs)
            if best is None or loss<best[0]:
                best=loss,i,j,fraction
    if best is None:
        return dict(status='Indistinguishable engines')
    _,i,j,fraction=best
    weights=[0.0]*len(votes)
    weights[i],weights[j]=fraction,1-fraction
    parts=[w*v for w,v in zip(weights,votes)]
    # Empirical prequential errors, never fitted residuals or future settlements.
    errors=sorted(abs(p['probability']-y) for p,y in comparable if p.get('status')=='Shadow')
    rank=math.ceil(.9*(len(errors)+1))
    radius=errors[rank-1] if rank<=len(errors) else None
    outside=[k for k in spans if all(values[k]>p['features'].get(k,values[k]) for p,_ in comparable)
             or all(values[k]<p['features'].get(k,values[k]) for p,_ in comparable)]
    return dict(status='Shadow',support=len(neighbors),weights=weights,contributions=parts,
                probability=sum(parts),brierByEngine=losses,unusual=outside,
                disagreement=max(votes)-min(votes),error90=radius,calibrationN=len(errors))


def shadow(c,data,m,balls,p,features,cut):
    import channels44
    if channels44.paused('gating44'):
        return None
    policy=journal._policy(data,cut)
    if not policy:
        return None
    fmt=engine_rules.canonical(m['format'])
    phase=engine_rules.phase(p['clock']['legal'],engine_rules.rules(fmt))
    selected=channels44.selection()
    engines=[e for e in p['engines'] if e['name'] in selected]
    votes=[e['wicket'] for e in engines]
    if len(votes)<2 or any(type(v) not in (int,float) or not 0<=v<=1 for v in votes):
        return None
    recent=[b for b in balls if b['legal']][-12:]
    values={k:v for k,v in features.items() if type(v) in (float,int) and math.isfinite(v)}
    if recent:
        for label,check in [('boundary',lambda b:b['bat'] in (4,6)),('dot',lambda b:b['runs']==0),
                            ('rotation',lambda b:b['bat'] in (1,3)),('survival',lambda b:not b['wicket'])]:
            values[label]=sum(check(b) for b in recent)/len(recent)
    row=dict(cohort=[fmt,m.get('gender'),phase],names=[e['name'] for e in engines],
             votes=votes,features=values,champion=p['probs']['wicket'])
    row.update(estimate(row,votes,evidence(c,policy,cut)))
    return row


def summary(c,data):
    import engine_global,channels44
    policy=journal._policy(data,time.time())
    pairs=[] if not policy else [(row,y) for row,y in evidence(c,policy,time.time())
                                if row['status']=='Shadow']
    selected=channels44.selection()
    pairs=[(row,y) for row,y in pairs if row['names']==selected]
    result=dict(authorized=bool(policy),n=len(pairs),selected=selected,version=engine_global.VERSION,
                engines=engine_global.NAMES,models=[dict(cohort=k,available=v.get('available'),records=v.get('n'),
                calibration=v.get('calibration_n'),weights=v['weights']) for k,v in engine_global.models().items()])
    if pairs:
        for field in ('champion','probability'):
            result[field]=sum((row[field]-y)**2 for row,y in pairs)/len(pairs)
        result['latest']={k:pairs[0][0].get(k) for k in ('cohort','names','weights','support','unusual',
            'contributions','disagreement','error90','calibrationN')}
    return result
