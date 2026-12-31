"""Offline paired diagnostic. Frozen T20 coefficients, same design for ODI, no live promotion."""
from chase_audit78 import ar, train29, hz, world, make_data, core, sig, dot, resource, runfit, logfit, metrics, closing
import collections as co, math, statistics as st, random, json
import match_forecast as mf
from datetime import date

def design(left,need,hands,runs,legal):
    return (1.,left/60,need/80,hands/5,math.sqrt(left*hands)/12,runs/(legal+6),min(2,need/left),min(2,need/left)*left/80)
def records(group,db,src,pin,yr,skips):
    fmt,gender=group.split('/')
    cap=120 if fmt=='T20' else 300
    for g,inf,parts in train29.stream(db,src,pin,group,str(yr-1)+'-12-31',str(yr)+('-12-14' if yr==2026 else '-12-31')):
        if len(parts)!=2 or inf.get('overs')!=cap//6 or inf.get('balls_per_over')!=6 or inf.get('outcome',{}).get('method'):
            skips['revised/short/nonstandard']+=1;continue
        if any(s[4] or s[5] or s[3]>cap or (s[3]<cap and s[2]!=10 and not (i and s[1]>parts[0][0][1])) or
               (sum(b['runs'] for b in bb),sum(b['wicket']for b in bb),sum(b['legal']for b in bb))!=tuple(s[1:4]) for i,(s,bb,_) in enumerate(parts)):
            skips['incomplete or discrepant']+=1;continue
        first=parts[0][0];target=first[1]+1
        for i,(s,bb,_) in enumerate(parts):
            if not i and yr!=2026:continue
            m=dict(format=fmt,gender=gender,origin='Live',team=s[0],target=target if i else None,number=i+1,
                   venue=g['ground'],scope=g['scope'],competition=g['competition'],date=g['day'])
            key=hz.group(m);mod=hz.load(key);ctx=hz.context_estimate(m,mod)
            state=hz.State(m)
            if not i:
                model=mf.models()[group]
                ctx1=mf.context(model['timeline'],fmt,date.fromisoformat(g['day']).toordinal(),s[0],parts[1][0][0],g['ground'],g['scope'])
            for pos,b in enumerate(bb):
                state.add((b['runs'],int(b['legal']),int(b['wicket']),int(bool(b.get('noball')))))
                n=state.n;left=cap-n;hands=10-state.lost;need=target-state.score if i else 0
                if state.complete or not b['legal'] or n%(10 if cap==120 else 24) or pos+1>=len(bb) or i and need<=3:continue
                x=resource(left,need,hands);z=design(left,need,hands,state.score,n)
                y=int(parts[1][0][1]>=target)
                if yr!=2026:
                    yield x,z,y,s[1]-state.score,g['game'];continue
                rows,base,_=hz.candidates(state,mod,ctx)
                def blend(j,name,span):
                    spec=mod['blend'][name]
                    if not (mod['gates'][name]['passed'] and hz.review(key)[name]['passed']):return
                    values=hz.values(state,rows,j,span)
                    prior=hz.values(state,[base],j,span)[0];alpha=spec['alpha']
                    active=[v for v,w in zip(values,spec['weights']) if w*(1-alpha)>0]+([prior] if alpha else [])
                    if len(active)<2 or max(active)-min(active)>(.25 if j==7 else 2*math.sqrt(span)):return
                    if j==7 and fmt=='ODI' and max(values)-min(values)>.25:return
                    return hz.mix(values,spec['weights'],alpha,prior)
                estimate=blend(6,'innings',left)
                if i and estimate is not None and estimate>need:skips['above required']+=1;estimate=None
                if i:
                    win=blend(7,'chase',1);alternative=None
                else:
                    gate=mf.review(group)['first'];method=gate['method']
                    odds=mf.logits(ctx1,model,mf.first_features(ctx1,fmt,cap,n,state.score,state.lost))
                    win=alternative=None
                    if (gate['passed'] and model['gates']['first']['passed'] and method==model['gates']['first']['method']
                        and (ctx1[1]>=3 or n*5>=cap) and parts[1][0][1]!=target-1):
                        win=mf.probabilities(odds[method],model['tie'])[1]
                        alternative=mf.probabilities(odds['score'],model['tie'])[1]
                phase='early' if n<=.3*cap else 'late' if n>=.75*cap else 'middle'
                kind='reached' if i and y else 'allOut' if s[2]==10 else 'fullLength'
                yield g['game'],i,phase,kind,x,z,y,s[1]-state.score,win,alternative,estimate,need,state.score*left/n

def paired(rows):
    grouped=co.defaultdict(list)
    for k,a,b in rows:grouped[k].append(a-b)
    blocks=[(sum(x),len(x)) for x in grouped.values()]
    rng=random.Random(80);sim=[]
    for _ in range(500):
        s=rng.choices(blocks,k=len(blocks));sim.append(sum(a for a,n in s)/sum(n for a,n in s))
    return dict(n=len(rows),matches=len(grouped),championMAE=st.mean(x[1]for x in rows),
                altMAE=st.mean(x[2]for x in rows),improvementCI=[sorted(sim)[i] for i in (12,487)])
def study(previous,dest):
    report={'protocol':'Offline diagnostics on pre-existing archive. T20 uses frozen 78, ODI same specification fit 2024 and logistic calibration 2025. Historical 2026 through Dec 14, overlapping research. First alternative score-only logits and pace. Chase continuous resource outcome surface and final-score regression. All matched supported estimates. Resample matches, not balls. No promotion.'}
    cached=json.loads(dest.read_bytes()) if dest.exists() else {}
    with closing(ar.connect(core.DATA,True))as db,world.database() as src,make_data.database() as pin:
        for group in ('T20/female','T20/male','ODI/female','ODI/male'):
            if cached:
                saved=cached.get(group,{})
                if 'scores' in saved: report[group]=saved;continue
            skips=co.Counter();result=report[group]=dict(exclusions=skips)
            if group.startswith('T20'):
                model=previous[group]['model']
                result['reused']=True
            else:
                a,b=[list(records(group,db,src,pin,yr,co.Counter()))for yr in (2024,2025)]
                if len(a)<500:
                    # Pre-2024 expansion only to meet the fit minimum. Never borrow from calibration/test.
                    result['initialFit']=len(a)
                    a=list(records(group,db,src,pin,2023,co.Counter()))+a
                    result['alsoUsed2023']=True
                result.update(fit=len(a),calibration=len(b))
                if min(len(a),len(b))<500:result['hold']='insufficient independent calibration';continue
                coefs=logfit([(x,y) for x,z,y,r,k in a])
                center,slope=logfit([((1.,dot(x,coefs)),y) for x,z,y,r,k in b])
                model=dict(beta=[v*slope+(center if i==0 else 0.) for i,v in enumerate(coefs)],runs=runfit([(z,r)for x,z,y,r,k in a]))
            result['shadow']=model
            scores=co.defaultdict(list);wins=co.defaultdict(list)
            for k,i,phase,kind,x,z,y,r,p,q,total,need,pace in records(group,db,src,pin,2026,skips):
                pred=sig(dot(x,model['beta'])) if i else q
                extra=min(need+5,max(0,dot(z,model['runs']))) if i else pace
                for tag in ('all',phase,kind):
                    key=('chase/'if i else 'first/')+tag
                    if p is not None:wins[key].append((k,y,p,pred,.5,.5))
                    if total is not None:scores[key].append((k,abs(total-r),abs(extra-r)))
            result.update(scores={k:paired(v)for k,v in scores.items()},probability={k:{a:b for a,b in metrics(v).items()if a!='withoutWickets'}for k,v in wins.items()})
            dest.write_text(json.dumps(report,indent=2))
            print(group,list(wins)[:2],list(scores)[:2],flush=True)
        dest.write_text(json.dumps(report,indent=2))
