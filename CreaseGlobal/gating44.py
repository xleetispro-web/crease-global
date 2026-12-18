"""Opt-in next-wicket shadow. Only eligible settlements in the active study supply evidence."""
import math
import time
import condition_ledger as journal
import engine_rules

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


TARGETS=('current','next','6','10','12','innings')
BANK=None

def collect(bank,row,now):
    """Only integrity-checked and witnessed settlements from live_validation enter this cache."""
    gate=row.get('gate')
    if not gate or len(gate.get('cohort',[]))!=4 or not row.get('paired'):return
    identity=(row['key'],row['pos'])
    if identity in bank:return
    runs={}
    if row['final'] and row['settled']<=now-2*86400:
        for k in TARGETS:
            numbers=[v.get(k) for v in (row['base'],row['shadow'],row['actual'])]
            if all(type(v) in (float,int) and math.isfinite(v) for v in numbers):
                runs[k]=numbers
    bank[identity]=(row['received'],gate,row['actual']['wicket'],row['game'],row['variant'],runs)
    if len(bank)>512:del bank[next(iter(bank))]

def publish(data,policy,now,bank):
    global BANK
    BANK=(data,policy['token'],now,tuple(sorted(bank.values(),key=lambda x:x[0],reverse=True)))

def history(data,policy,cut):
    b=BANK
    if b and policy and b[:2]==(data,policy['token']) and 0<=cut-b[2]<600:return b[3]
    return ()

def horizons(row,base,shadow,variant,prior):
    result={}
    for k in TARGETS:
        if not all(type(v.get(k))in (float,int) and math.isfinite(v[k]) for v in (base,shadow)):continue
        # Use one prior forecast per completed match and target to avoid overlapping windows.
        games={}
        for _,past,_,game,version,runs in prior:
            if version==variant and past['cohort']==row['cohort'] and k in runs:
                games[game]=runs[k]
        pairs=[(b-a,y-a) for a,b,y in games.values()]
        den=sum(x*x for x,_ in pairs)
        if len(pairs)<2 or den<=0:continue
        w=min(1,max(0,sum(x*y for x,y in pairs)/den))
        parts=[base[k]*(1-w),shadow[k]*w]
        result[k]=dict(matches=len(pairs),weights=[1-w,w],contributions=parts,value=sum(parts),
                       residualRMSE=math.sqrt(sum((w*x-y)**2 for x,y in pairs)/len(pairs)))
    return result

def shadow(c,data,m,balls,p,features,cut,snapshot=None,base=None,shadow=None,variant=None):
    import channels44
    if channels44.paused('gating44'):
        return None
    policy=journal._policy(data,cut)
    if not policy:
        return None
    fmt=engine_rules.canonical(m['format'])
    if m.get('gender') not in ('male','female'):return None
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
                            ('single',lambda b:b['bat']==1),('double',lambda b:b['bat']==2),
                            ('rotation',lambda b:b['bat'] in (1,3)),('survival',lambda b:not b['wicket'])]:
            values[label]=sum(check(b) for b in recent)/len(recent)
        values['bat_runs_per_legal']=sum(b['bat'] for b in recent)/len(recent)
    records=[r for r in (snapshot or {}).get('records',[]) if type(r.get('received'))in (float,int)
             and r['received']<=cut and (r.get('expires') or 0)>cut]
    age=max((cut-r['received'] for r in records),default=None)
    row=dict(cohort=[fmt,m['gender'],phase,'chase' if m.get('target') else 'first'],names=[e['name'] for e in engines],
             issued=cut,oldestActiveSeconds=age,target='next delivery wicket',
             votes=votes,features=values,champion=p['probs']['wicket'])
    prior=history(data,policy,cut)
    row.update(estimate(row,votes,((g,y) for _,g,y,*_ in prior)))
    row['horizons']=horizons(row,base or {},shadow or {},variant,prior)
    return row


def summary(c,data):
    import engine_global,channels44
    policy=journal._policy(data,time.time())
    prior=history(data,policy,time.time())
    pairs=[(row,y) for _,row,y,*_ in prior if row['status']=='Shadow']
    selected=channels44.selection()
    pairs=[(row,y) for row,y in pairs if row['names']==selected and len(row['cohort'])==4]
    result=dict(authorized=bool(policy),n=len(pairs),selected=selected,version=engine_global.VERSION,
                horizons=next((r['horizons'] for _,r,*_ in prior if r.get('horizons') and r['names']==selected),{}),
                engines=engine_global.NAMES,models=[dict(cohort=k,available=v.get('available'),records=v.get('n'),
                calibration=v.get('calibration_n'),weights=v['weights']) for k,v in engine_global.models().items()])
    if pairs:
        for field in ('champion','probability'):
            result[field]=sum((row[field]-y)**2 for row,y in pairs)/len(pairs)
        result['latest']={k:pairs[0][0].get(k) for k in ('cohort','names','weights','support','unusual',
            'contributions','disagreement','error90','calibrationN','oldestActiveSeconds','issued')}
    return result
