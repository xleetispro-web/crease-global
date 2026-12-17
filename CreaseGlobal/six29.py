"""Independent historical challenger forecasts. No right to replace a production prediction."""
import math,random,time,statistics
from functools import lru_cache
from contextlib import closing
import features29 as f,engine_rules as er,core,archive29 as ar

def rate(tab,k,prior,scale):
    n,y=tab.get(k,(0,0))
    return (y+scale*prior)/(n+scale)
def counts(table,ph,mom,sit):
    a=table[ph]
    n=sum(a[:7]);result=[v/n for v in a]
    for k,scale in ((mom,160),(sit,96)):
        row=table.get(k)
        if row:
            div=sum(row[:7])+scale
            result=[(v+scale*r)/div for v,r in zip(row,result)]
    return result

def run_rates(model,ph,mom,sit):
    d=model['dist']
    stage=d[ph];n=sum(stage[:7])
    p=[v/n for v in stage];q=counts(d,ph,mom,sit)
    r=model.get('run_mix',1.)
    return p,[a+r*(b-a) for a,b in zip(p,q)]
def over_rates(model,ph,mom):
    prior=model['over'].get(ph)
    if not prior:return None
    x=model['over'].get(mom,[0]*10)
    mix=model.get('over_mix',1.)
    a=[v/prior[0] for v in prior[1:]]
    q=[b+mix*((u+100*b)/(x[0]+100)-b) for b,u in zip(a,x[1:])]
    return a,q
def raw(model,obs,s,site):
    v,ph,co,mom,sit=obs
    stat=model['six'];base=rate(stat,ph,model['rate'],200)
    t=model['trees']
    grad=er.sigmoid(t[0]+sum(left if v[j]<=k else right for j,k,left,right in t[1:]))
    a,_,c=s.pair;roles=model['roles']
    prev=rate(roles,'a'+a,base,150) if a else base
    arm=rate(roles,'b'+c,base,150) if c else base
    prior=(base+prev+arm)/3
    bayes=rate(roles,a+':'+c,prior,80) if a and c else prior
    seq=base
    for k,n in ((1,80),(2,120),(3,180)):seq=rate(model['seqs'],ph+s.seq[-k:],seq,n)
    boot=model['boot'].get(co)
    context=sum(rate(model['context'],k,base,400) for k in site)/len(site)
    # A hierarchical lookup of similar prefix states. No other engine's vote is an input.
    level=rate(stat,mom,base,160)
    sense=rate(stat,sit,level,96)
    return (grad,bayes,seq,boot[0] if boot else base,context,sense),base
def adjust(votes,coeff):
    return [er.sigmoid(a+b*er.logit(x)) for x,(a,b) in zip(votes,coeff)]
def context(venue,competition,team,inning,toss=None):
    x=('v'+venue,'c'+competition,'t'+team)
    return x+('z'+str(toss==team)+'/'+str(inning),) if toss else x
def interval(y,n):
    if not n:return None
    p=y/n;k=1.96**2
    lo=p+k/(2*n);r=1.96*math.sqrt((p*(1-p)+k/(4*n))/n)
    return [(lo-r)/(1+k/n),(lo+r)/(1+k/n)]

@lru_cache(maxsize=3)
def cached(path,version):
    with closing(ar.connect(path,True)) as db:
        db.execute('pragma busy_timeout=40')
        row=db.execute("select data,report from models where version=?",(version,)).fetchone()
    if not row or ar.digest(row[0])!=version:raise ValueError('Model integrity')
    return ar.unpack(row[0]),ar.unpack(row[1])
def current(data,group,day):
    with closing(ar.connect(data,True)) as db:
        db.execute('pragma busy_timeout=40')
        if ar.read(db,'blocked') or ar.read(db,'protocol')!=f.REV:return None
        choice=ar.read(db,'choice/'+group) or {}
        if choice:
            import condition_ledger
            if condition_ledger._policy(data,time.time()).get('token')!=choice.get('token'):return None
        if choice.get('version'):
            row=db.execute("select version,stamp from models where cohort=? and version=? and fold<?",(group,choice['version'],day)).fetchone()
        else:
            row=db.execute("select version,stamp from models where cohort=? and fold<? and version<>? order by fold desc,stamp desc limit 1",(group,day,choice.get('revoked',''))).fetchone()
    if not row:return None
    m,rep=cached(data,row[0])
    if m['group']!=group or m['through']>=day or m['revision']!=f.REV:return None
    return row[0],m,rep,row[1]
@lru_cache(256)
def previous(path,day,group,pid,role):
    if not pid:return []
    fmt,gender=group.split('/')
    with __import__('world').database() as db:
        key='s.b>0 or s.outs>0' if role=='bat' else 's.attempts>0'
        no_revision='and id not in(select id from revisions)' if (path/'library.db').exists() else ''
        rows=list(db.execute(f'''select r,b,outs,conceded,legal,wkts,end from stats s join games g using(id)
            where s.pid=? and g.gender=? and g.format=? and g.end<? {no_revision} and ({key}) order by end desc,id desc limit 20''',(pid,gender,fmt,day)))
    values=[]
    for n in (5,10,20):
        if rows:
            a,b,c=(0,1,2) if role=='bat' else (3,4,5)
            values.append([min(n,len(rows)),*[sum(x[i] for x in rows[:n]) for i in (a,b,c)]])
        if len(rows)<=n:break
    return values
def forecast(m,balls,state_id,live,at=None,baseline=None):
    start=time.perf_counter();now=time.time() if at is None else at
    fmt=m['format'];group=f.key(fmt,m['gender'])
    if not state_id or not (core.DATA/'six29.db').exists():return {}
    record=current(core.DATA,group,m['date'])
    if not record:return {}
    version,model,rep,trained=record
    if live and trained>now:return {}
    s=f.State(fmt,m['number'],m.get('target'))
    for b in balls:s.update(b)
    if s.free:return dict(held='Free hit · rule-specific support insufficient')
    v,ph,co,mom,sit=obs=s.features()
    if ph not in model['dist']:return {}
    toss=m.get('toss') or {}
    site=context(m.get('venue') or '-',m.get('competition') or '-',m.get('team') or '-',s.i,toss.get('winner') if isinstance(toss,dict) else None)
    raw_votes,base=raw(model,obs,s,site)
    votes=adjust(raw_votes,model['coeff'])
    weights=model['weights']
    if not (len(weights)==len(votes)==6 and all(math.isfinite(x) and 0<=x<=1 for x in votes+weights)
        and math.isclose(sum(weights),1)):raise ValueError('Invalid challenger')
    x,y=model['six'].get(sit,(0,0));mcount=model['six'].get(mom,(0,0))[0]
    support=model['six'][ph][0];spread=max(votes)-min(votes)
    probs=run_rates(model,ph,mom,sit)[1]
    rates=over_rates(model,ph,mom) if s.cfg and s.n+s.unit-s.n%s.unit<s.cfg[0] else None
    a,_,b=s.pair
    match=model['roles'].get(a+':'+b) if a and b else None
    reasons=[f'{ph} · pichhli {len(s.last)} attempts mein {s.recent} runs, {s.dots} zero-run balls, {s.wickets} wickets.',
             f'Isi situation ke {x} records, wider group mein {mcount}. Wicket estimate {100*votes[5]:.2f}%.']
    if x<20:reasons.append('Exact cases kam hain. Estimate broader history par zyada depend karta hai.')
    if s.cfg and s.target:reasons.append(f'{s.cfg[0]-s.n} legal balls mein {s.target-s.score} runs chahiye.')
    if spread>.05:reasons.append('Models ka farq 5 percentage points se zyada hai.')
    if not live and rep.get('scores'):
        reasons.append('Historical replay · live accuracy pending.')
    result=dict(state=state_id,version=version,built=now,trained=trained,through=model['through'],group=group,phase=ph,weight=0,
        model_ids=model['versions'],reference=base,raw=raw_votes,names=f.NAMES,probabilities=votes,weights=weights,blend=math.sumprod(votes,weights),
        spread=spread,similar=x,broader=mcount,phase_n=support,observed_interval=interval(y,x) if x>=20 else None,
        runs=dict(zip(f.BINS,probs[:7])),boundary=probs[7],dot=probs[8],over=rates[1] if rates else None,
        matchup=match,sequence=s.seq,inputs=dict(features=obs,pair=s.pair,site=site,score=s.score,lost=s.lost,legal=s.n),
        reasons=reasons,independent=False,scope='Prospective shadow' if live else 'Historical replay')
    result.update(momentum=[len(s.last),s.recent,s.wickets,s.dots],
        evaluation={k:rep['scores']['Combined'][k] for k in ('n','brier','logloss','hit','skill')},
        sensitivity=rep['ablation'][5],boot=model['boot'].get(co),matchup_n=match[0] if match else 0)
    try:
        result['form']=[previous(core.DATA,m['date'],group,a,'bat'),previous(core.DATA,m['date'],group,b,'bowl')]
    except Exception:result['form']=[[],[]]
    if baseline is not None:
        try:
            import surface29
            derived=[]
            result['surface']=surface29.shadow(group,m['date'],m.get('venue'),s,ph,baseline,live,now,derived)
            if live and derived:
                import study31
                try:
                    arm=study31.shadow(group,m['date'],s,balls,derived,now,state_id,baseline)
                    if arm:result['study31']=arm
                except Exception as err:result['study31_error']=type(err).__name__
        except Exception as err:result['surface_error']=type(err).__name__
    try:
        import study30
        candidate=study30.challenger(result,model,obs,s,site)
        if candidate:result['calibration30']=candidate
    except (TypeError,KeyError,ValueError,ArithmeticError,OSError) as err:result['calibration_error']=type(err).__name__
    if live:
        try:
            import research34
            arm=research34.shadow(group,m['date'],s,obs,site,state_id,now)
            if arm:result['research34']=arm
        except Exception as exc:result['held34']=type(exc).__name__
        try:
            import evolution35
            vote=evolution35.shadow(group,m['date'],balls,s,site,obs,state_id,now)
            if vote:result['evolution35']=vote
        except Exception as exc:result['held35']=type(exc).__name__
        try:
            import deep36
            vote=deep36.shadow(group,m,balls,s,site,obs,state_id,now)
            if vote:result['deep36']=vote
        except Exception as exc:result['held36']=type(exc).__name__
        try:
            import govern37
            vote=govern37.shadow(group,m,balls,s,site,obs,state_id,now)
            if vote:result['memory37']=vote
        except Exception as exc:result['held37']=type(exc).__name__
    result['ms']=round((time.perf_counter()-start)*1000,3)
    return result

def compact(doc):
    if not doc or doc.get('held'):return {}
    return dict(surface=doc.get('surface',{}))|{k:doc[k] for k in ('names','probabilities','weights','blend','spread','similar','broader','reference','observed_interval',
        'runs','boundary','dot','over','matchup','phase','reasons','built','through','scope','weight','independent','form','momentum','evaluation','sensitivity')}
def paired(v,hit,labels,issued):
    d=v.get('execution',{}).get('six29') or {}
    if not (d and d.get('state') and d['state']==v.get('state_id') and d.get('weight')==0 and d.get('independent') is False
        and d.get('scope')=='Prospective shadow' and d['trained']<=d['built']<=issued and hit in (0,1)):return
    if d.get('research34'):
        import research34
        t=d['research34']
        if research34.valid(t,d['state'],issued):
            for name,q in zip((*f.NAMES,'Blend'),[*t['p'],t['blend']],strict=True):
                labels['Form '+t['version'][:10]+' '+name].append((q,hit))
    if d.get('evolution35'):
        import research34
        t=d['evolution35']
        if research34.valid(t,d['state'],issued):
            for name,q in zip((*f.NAMES,'Blend'),[*t['p'],t['blend']],strict=True):
                labels['Adaptive '+t['version'][:10]+' '+name].append((q,hit))
    if d.get('deep36'):
        import research34
        vote=d['deep36']
        for arm,t in (('Selected36 ',vote),('Residual36 ',vote.get('raw'))):
            if research34.valid(t,d['state'],issued):
                for name,q in zip((*f.NAMES,'Blend'),[*t['p'],t['blend']],strict=True):
                    labels[arm+t['version'][:10]+' '+name].append((q,hit))
    if d.get('memory37'):
        import research34
        t=d['memory37']
        if research34.valid(t,d['state'],issued):
            for name,q in zip((*f.NAMES,'Blend'),[*t['p'],t['blend']],strict=True):
                labels['Memory '+t['version'][:10]+' '+name].append((q,hit))
    if d.get('study31'):
        import study31
        t=d['study31']
        if study31.valid(t,d['state'],issued,v['forecast']['wicket']):
            labels['Behaviour shadow '+t['version'][:10]].append((t['q'],hit))
            labels['Behaviour control '+t['version'][:10]].append((t['base'],hit))
    surf=d.get('surface')
    if surf and surf['weight']==0:
        for key,q in zip(surf['labels'],surf['estimates'],strict=True):
            if 0<q<1:labels['Ground '+surf['version'][:10]+' '+key].append((q,hit))
    for name,q in zip((*f.NAMES,'Combined'),[*d['probabilities'],d['blend']],strict=True):
        if 0<=q<=1:labels['Six '+d['version'][:10]+' '+name].append((q,hit))
