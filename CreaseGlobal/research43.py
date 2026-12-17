"""A bounded shadow assessment using only existing Cricsheet development features.

All choices are frozen before reading assessment labels. The part-3 and future
validation lanes stay closed. Nothing in this module has publication authority.
"""
import math,time,collections as co,json
import experiment42 as lab,archive29 as ar
from study32 import Score
from engine_rules import logit,sigmoid
from memory37 import check,ident
REV='development-43a'
FAMILIES=1200
ARMS=('anchor','phase42','intercept','calibrated selector','likelihood blend','context blend','feature subset','conservative')
# A contrast compares the SAME engine with and without a measured feature block.
# Joint effects are measured against both constituent arms as well as control.
COMBOS={'1+2':('1','2',20),'2+5':('2','5',21),'6+14':('6','14',19),'11+13':('11','13',22)}
def columns(model):
    recent=lab.FEATURES.index(model['recent'])
    solo={'1':(0,),'2':(recent,26),'5':(9,10),'6':(12,),'11':(15,),'13':(16,),
          '14':(11,14),'16':(17,)}
    return solo|{k:(*solo[a],*solo[b],j,*((13,)if k=='6+14'else ()))for k,(a,b,j)in COMBOS.items()}
def stop_if(stop):
    if stop():raise InterruptedError()
def control(model,ph,q):
    ix=model['selector'].get(ph,model['selector']['all'])
    if ix<6:return q[ix]
    a,b=model['coeff'][ix-6]
    return sigmoid(a+b*logit(q[ix-6]))
def ll(p,y):return -math.log(max(1e-12,p if y else 1-p))
def shift(p,a):return sigmoid(logit(p)+a)if a else p
def intercept(pairs):
    # One Newton step for the log-odds intercept. Prior precision prevents rare
    # wickets in a small calibration group from moving every probability far.
    err=0.;curvature=20.
    for p,y in pairs:err+=y-p;curvature+=p*(1-p)
    return max(-.35,min(.35,err/curvature))
def blend(v,sel):
    i,j,a=sel
    return v[i]+a*(v[j]-v[i])
def choose(rows):
    # One or two engines only, a fixed finite grid. Never require a nonzero
    # coefficient on any engine. Loss then Brier, then the simpler model.
    base=min(range(6),key=lambda i:(sum(ll(q[i],y)for q,y in rows),i))
    def rank(a):
        loss=bs=0.
        for q,y in rows:
            p=blend(q,a);loss+=ll(p,y);bs+=(p-y)**2
        return loss,bs,a[2]
    return min([(base,base,0.)]+[(base,i,b) for b in (.25,.5,.75) for i in range(6)if i!=base],key=rank)
def freeze(cal,model):
    check(cal and len(model['coeff'])==6)
    groups=co.defaultdict(list);games=co.defaultdict(set)
    old=model['engine']
    for game,day,comp,phase,y,q,_ in cal:
        for label in ('all','phase/'+phase,'league/'+comp):
            groups[label].append((q,y));games[label].add(game)
    selectors={k:choose(v)for k,v in groups.items()if k=='all'or len(v)>=1500 and len(games[k])>=6}
    correction=intercept((q[old],y)for *_,y,q,x in cal)
    phase=intercept((control(model,ph,q),y)for _,_,_,ph,y,q,_ in cal)
    # Guard changes by leaving the anchor unchanged when support is sparse.
    mix=selectors['all']
    base=sum(ll(q[old],y)for q,y in groups['all'])
    trial=sum(ll(blend(q,mix),y)for q,y in groups['all'])
    permit=len(games['all'])>=8 and len(groups['all'])>=2000 and base-trial>2
    return dict(revision=REV,selectors=selectors,offset=correction,phase_offset=phase,
                allow_blend=permit,anchor=old,features=model['selected'],worker_columns=columns(model),
                reference=ident(model))
def outputs(plan,model,ph,comp,q,x):
    anchor=q[plan['anchor']]
    old=control(model,ph,q)
    choices=plan['selectors']
    mix=blend(q,choices['all'])
    key=choices.get('league/'+comp,choices.get('phase/'+ph,choices['all']))
    apply=lab.delta(model['slopes'],x,model['grid'][plan['features']])
    return (anchor,old,shift(anchor,plan['offset']),shift(old,plan['phase_offset']),mix,
            blend(q,key),shift(anchor,apply),mix if plan['allow_blend'] else anchor)
def report_score(metric):
    return dict(metric.report(),bins={str(k):list(v)for k,v in metric.cal.items()})
def daily():return co.defaultdict(lambda:[0,0.])
def add(day,d,delta):
    x=day[d];x[0]+=1;x[1]+=delta
def assess(rows,model,plan,stop=lambda:False):
    gate=ident(plan)
    check(plan['reference']==ident(model))
    scores={k:Score()for k in ARMS}
    contexts=co.defaultdict(lambda:[Score()for _ in range(3)])
    trials=co.defaultdict(daily)
    pairs=co.defaultdict(lambda:[Score()for _ in range(6)])
    interactions=co.defaultdict(lambda:[daily()for _ in range(6)])
    supports=co.Counter();difficult=co.defaultdict(lambda:[0,0,0.,0.,0.,0.])
    for i,(game,day,comp,ph,y,q,x)in enumerate(rows):
        if not i%256:stop_if(stop)
        check(y in (0,1) and len(q)==6 and all(0<p<1 for p in q))
        values=outputs(plan,model,ph,comp,q,x)
        base,prior=values[:2]
        for k,p in zip(ARMS,values):
            check(0<p<1)
            scores[k].add(p,y)
            if k!='anchor':
                add(trials[k+'/brier'],day,(p-y)**2-(base-y)**2)
                add(trials[k+'/loss'],day,ll(p,y)-ll(base,y))
        for label in ('phase/'+ph,'league/'+comp):
            for s,p in zip(contexts[label],(base,prior,values[5])):s.add(p,y)
        if abs(prior-base)>1e-12:
            for label in ('wicket' if y else 'survival','down' if prior<base else 'up',ph):
                s=difficult[label]
                s[0]+=1;s[1]+=y;s[2]+=base;s[3]+=prior;s[4]+=(prior-y)**2-(base-y)**2;s[5]+=ll(prior,y)-ll(base,y)
        for s,p in zip(pairs['control'],q):s.add(p,y)
        errors={}
        for block,cols in plan['worker_columns'].items():
            adjust=lab.delta(model['slopes'],x,cols)
            if adjust:supports[block]+=1
            diff=[]
            for s,p in zip(pairs[block],q):
                z=shift(p,adjust)
                s.add(z,y)
                diff.append((z-y)**2-(p-y)**2)
            errors[block]=diff
        for joint,(a,b,_) in COMBOS.items():
            for j,box in enumerate(interactions[joint]):
                add(box,day,errors[joint][j]-errors[a][j]-errors[b][j])
    check(ident(plan)==gate and ident(model)==plan['reference'])
    return dict(n=len(rows),scores={k:report_score(v)for k,v in scores.items()},
          contrasts={k:lab.paired(v,FAMILIES)for k,v in trials.items()},changed=dict(difficult),
          slices={k:[s.report()for s in v]for k,v in contexts.items()if v[0].n>=100},
          effects={k:[s.report()for s in v] for k,v in pairs.items()},support=dict(supports),
          interaction={k:[lab.paired(q,FAMILIES)for q in v]for k,v in interactions.items()},
          plan=plan,seal=gate,weight=0,scope='Development only')
def sessions(c,rows):
    out=co.defaultdict(list)
    for r in rows:
        check(r['part'] in (1,2))
        item=c.execute("select sha,body from check37 where version=? and game=? and model='windows30:published-functions:v1'",
                    (r['version'],r['game'])).fetchone()
        if not item:continue
        check(ar.digest(item[1])==item[0])
        for _,_,_,_,_,k,p,y,_ in ar.unpack(item[1]):
            if k in ('ball','match'):
                check(isinstance(p,dict)and y in p and abs(sum(p.values())-1)<1e-6 and all(0<=v<=1 for v in p.values()))
            elif k=='chase':check(0<=p<=1 and y in (0,1))
            elif k not in ('current','next','2','3','5','6','10','12','15','innings'):continue
            out[k].append((r['day'],p,y))
    return out
def scale(p,power):
    normal={k:v**power for k,v in p.items()}
    mass=sum(normal.values())
    return {k:v/mass for k,v in normal.items()}
def probability(p,y):
    if isinstance(p,dict):return sum((v-int(k==y))**2 for k,v in p.items()),-math.log(max(p[y],1e-12))
    return (p-y)**2,ll(p,y)
def window_plan(cal):
    plans={}
    for k,v in cal.items():
        if len(v)<100:continue
        if k in ('ball','match'):
            plans[k]=min((1.,.95,1.05),key=lambda p:sum(probability(scale(x,p),y)[1]for _,x,y in v))
        elif k=='chase':plans[k]=intercept((x,y)for _,x,y in v)
        else:
            # MAE calibration using the residual median, regularized by 100 zero residuals.
            import statistics
            plans[k]=statistics.median([y-x for _,x,y in v]+[0.]*100)
    return plans
def window_eval(rows,plan):
    out={}
    for k,v in rows.items():
        old=new=loss=newloss=0.;blocks=daily()
        for d,p,y in v:
            if k in ('ball','match','chase'):
                q=scale(p,plan[k])if k in plan and k!='chase'else shift(p,plan[k])if k in plan else p
                a,l=probability(p,y);b,h=probability(q,y)
                loss+=l;newloss+=h
            else:
                a=abs(p-y);b=abs(max(0.,p+plan.get(k,0))-y)
            old+=a;new+=b;add(blocks,d,b-a)
        n=len(v);binary=k in ('ball','match','chase')
        out[k]=dict(n=n,metric='Brier' if binary else 'MAE',before=old/n,after=new/n,
             loss=loss/n if binary else None,new_loss=newloss/n if binary else None,
             parameter=plan.get(k),paired=lab.paired(blocks,FAMILIES))
    return out
def run(c,g,sig,stop):
    """One data materialization for both the retained v42 experiment and the new diagnostic lane."""
    start=time.monotonic()
    source=lab.sources(c,g)
    check(source and source[0]==sig)
    _,split,levels=source
    fit,cal= (lab.samples(c,rows,levels,stop)for rows in split[:2])
    validation=lab.samples(c,split[-1],levels,stop)
    r=lab.evaluate(fit,cal,validation,stop)
    plan=freeze(cal,r['model'])
    extension=assess(validation,r['model'],plan,stop)
    for name,before in (('anchor','old'),('phase42','new')):
        check(all(abs(extension['scores'][name][k]-r[before][-1][k])<1e-10 for k in ('brier','loss','ece')))
    if c.execute("select 1 from sqlite_master where type='table' and name='check37'").fetchone():
        wp=window_plan(sessions(c,split[1]))
        extension['windows']=window_eval(sessions(c,split[2]),wp)
    stop_if(stop)
    r.update(correction43=extension,times=[[min(z['day']for z in batch),max(z['end']for z in batch)]for batch in split],
       seconds=time.monotonic()-start,inputs=sig,source='Cricsheet',group=g,
       cases=[[(z['game'],z['sig'])for z in batch]for batch in split])
    return r
