"""Second pass on already constructed forecasts. Does not call a fitter."""
import math,datetime as dt
BINS={'0','1','2','3','4','6','other'}
def num(x):return type(x) in (int,float) and math.isfinite(x) and x>=0
def mass(v):return all(num(a) and a<=1 for a in v) and math.isclose(sum(v),1,abs_tol=1e-8)
def clock(balls):return dict(score=sum(b['runs'] for b in balls),legal=sum(b['legal'] for b in balls),lost=sum(b['wicket'] for b in balls))
def check_row(k,row,score,target):
    v=row['value']
    if row['status']!='Enabled':return v is None and not row['candidates']
    a=row['candidates'];w=row['weights'];p=row['prior_weight']
    if len(a)!=5 or len(w)!=5 or not mass(w) or not num(p) or p>1:return False
    if not num(row['baseline_loss']) or not num(row['loss']) or row['loss']>=row['baseline_loss'] or row['n']<1:return False
    if 'full_range78' in row:
        active=[x for x,t in zip(a,w) if t>0 and p<1]
        base=row['anchor78'];span=row['span78']
        if p>0:active.append(base)
        if len(active)<2 or type(span)!=int or span<1:return False
        def mix(values,prior):
            return (1-p)*math.fsum(x*t for x,t in zip(values,w))+p*prior
        if k=='ball':
            if not isinstance(base,dict) or set(base)!=BINS or not mass(list(base.values())):return False
            if any(not math.isclose(v[z],mix([x[z] for x in a],base[z]),abs_tol=1e-8) for z in BINS):return False
            def extent(g):return max(sum(abs(x[z]-y[z]) for z in BINS)/2 for x in g for y in g)
            threshold=.25
        else:
            if not num(base) or not math.isclose(v,mix(a,base),abs_tol=1e-8):return False
            def extent(g):return max(g)-min(g)
            threshold=2*math.sqrt(span)
        if not (math.isclose(extent(a),row['full_range78'],abs_tol=1e-8)
                and math.isclose(extent(active),row['spread'],abs_tol=1e-8)
                and bool(row['warning'])==(extent(active)>threshold)):return False
    if k=='ball':return all(isinstance(q,dict) and set(q)==BINS and mass(list(q.values())) for q in [v,*a])
    if not num(v) or any(not num(x) for x in a):return False
    if k=='chase':
        if target is None or max([v,*a])>1:return False
        if 'all_spread' in row:
            prior=row['prior']
            if not num(prior) or prior>1:return False
            live=[z for z,t in zip(a,w) if t>0 and p<1]+([prior] if p>0 else [])
            if len(live)<2:return False
            width=max(live)-min(live)
            if not (math.isclose(row['all_spread'],max(a)-min(a),abs_tol=1e-9)
                    and math.isclose(row['spread'],width,abs_tol=1e-9)
                    and bool(row['warning'])==(width>.25)
                    and math.isclose(v,(1-p)*math.fsum(t*z for t,z in zip(w,a))+p*prior,abs_tol=1e-8)):return False
        return True
    floor=score if k=='innings' else 0
    return num(row['low']) and num(row['high']) and floor<=row['low']<=v<=row['high']
def inspect(p,m,balls):
    s=clock(balls)
    if s!=p['clock']:raise ValueError('State mismatch')
    advice=[];suppressed=[]
    target=m.get('target')
    x=p.get('expanded',{})
    late=x.get('scope')=='Post-test research'
    for key,r in x.get('horizons',{}).items():
        try:valid=check_row(key,r,s['score'],target)
        except (KeyError,ValueError,TypeError,ArithmeticError):valid=False
        if not valid or (late and r.get('warning') and r.get('status')=='Enabled'):
            r.update(value=None,candidates=[],status='Withheld',low=None,high=None,reason='Independent check failed' if not valid else 'Large model disagreement')
            suppressed.append(key);continue
        if r['status']!='Enabled':continue
        if r.get('warning'):advice.append(key+' · '+r['warning'])
        if not target and (x.get('group'),key) in [('ODI_male','innings'),('T20_male','12')]:
            r.update(low=None,high=None,warning='First-innings interval withheld after weak subgroup coverage.')
            advice.append(key+' · '+r['warning'])
        if target and r.get('high') is not None:
            upper=target+6-(0 if key=='innings' else s['score'])
            if r['value']>upper:
                r.update(value=None,candidates=[],status='Withheld',low=None,high=None,reason='Exceeds chase support')
                suppressed.append(key);continue
            if r['high']>upper:
                r['high']=upper
                r['warning']='Chase interval limited to model support. Coverage may differ.'
    f=p.get('match')
    if f:
        try:
            valid=f['status']!='Enabled' or (not target and mass([f['win1'],f['win2'],f['tie']]) and f['team1']!=f['team2'] and all(num(f[k]) for k in ('brier','baseline_brier')) and f['brier']<f['baseline_brier'])
            z=f.get('score_interval')
            if z and (target is not None or not all(num(z[k]) for k in ('low','mean','high','n')) or not s['score']<=z['low']<=z['mean']<=z['high']):
                f['score_interval']=None;suppressed.append('first innings interval')
        except (TypeError,KeyError,ArithmeticError):valid=False
        if not valid:
            f.update(win1=None,win2=None,tie=None,status='Withheld',reason='Independent model check failed.')
            suppressed.append('match')
    return dict(suppressed=suppressed,notes=advice,position=s,checked=True)

def preview(m):
    """Only publicly announced identity and venue. Never take batting order from the final scorecard."""
    import match_forecast
    fields={k:m[k] for k in ('format','gender','venue','scope','competition','date','teams','name','origin') if k in m}
    return match_forecast.forecast(fields,[])
def upcoming(items):
    for item in items:
        if item.get('format') and item.get('gender'):
            item['pre']=preview(dict(item,date=dt.datetime.fromtimestamp(item['start'],dt.timezone.utc).date().isoformat(),origin='Live'))
    return items