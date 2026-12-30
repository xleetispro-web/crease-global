"""Frozen diagnostic screens. Never write application models, grades or forecasts."""
from contextlib import closing
from collections import defaultdict
from datetime import date
from statistics import mean
from pathlib import Path
import json,sys,math
import archive29 as ar,train29,world,core,make_data,horizons as hz,match_forecast as mf
import chase_audit78 as before

def _stage(n):return 'early' if n<=36 else 'middle' if n<=84 else 'late'
def study(group,db,src,anchor,model):
    sex=group.split('/')[1]
    teams=mf.models()[group];tier=teams['gates']['first']['method']
    blocks=defaultdict(list);chase=defaultdict(list);ending=defaultdict(list);split=defaultdict(list)
    for g,i,parts in train29.stream(db,src,anchor,group,'2025-12-31','2026-12-14'):
        out=i.get('outcome',{})
        if len(parts)!=2 or i.get('overs')!=20 or i.get('balls_per_over')!=6 or out.get('method') or not out.get('winner'):continue
        if any(s[4] or s[5] or s[3]>120 or (s[3]<120 and s[2]!=10 and not (j==1 and s[1]>parts[0][0][1])) for j,(s,bb,_) in enumerate(parts)):continue
        if any([sum(b[k] for b in bb) for k in ('runs','wicket','legal')]!=s[1:4] for s,bb,_ in parts):continue
        first,second=(p[0][0] for p in parts)
        y=int(first==out['winner']);game=g['game']
        if first==second or out['winner'] not in (first,second) or bool(y)!=(parts[0][0][1]>parts[1][0][1]):continue
        day=date.fromisoformat(g['day']).toordinal()
        ctx=mf.context(teams['timeline'],'T20',day,first,second,g['ground'] or '',g['scope'])
        for idx,(s,bb,_) in enumerate(parts):
            target=parts[0][0][1]+1 if idx else None
            meta=dict(format='T20',gender=sex,date=g['day'],scope=g['scope'],venue=g['ground'],competition=g['competition'],team=s[0],target=target,number=idx+1)
            bb=[dict(b,wicket=bool(b['wicket']),extras=b['runs']-b['bat']) for b in bb]
            n=lost=score=0
            for seq,b in enumerate(bb,1):
                n+=b['legal'];score+=b['runs'];lost+=b['wicket']
                if not b['legal'] or n%12 or n>=120 or lost>=10 or seq==len(bb):continue
                phase=_stage(n)
                if not idx:
                    if ctx[1]<3 and n<24:continue
                    x=mf.first_features(ctx,'T20',120,n,score,lost)
                    odds=mf.logits(ctx,teams,x)
                    # Remove strength only. Preserve rate, wickets, venue and scope.
                    neutral=list(x)
                    for j in (4,5,6,7,9,10,12):neutral[j]=0.
                    removed=mf.logits(ctx,teams,neutral)
                    a,z,q=[mf.probabilities(v,teams['tie'])[0] for v in (odds[tier],odds['score'],removed[tier])]
                    for name in ('all',phase,g['scope']):
                        blocks[name].append((game,y,a,q,.5,z))
                        split[name].append((abs(a-q),abs(a-z),int((a-.5)*(z-.5)<0)))
                    continue
                h=hz.forecast(meta,bb[:seq])['horizons'];remain=120-n;w=10-lost;need=target-score
                if need<=0:continue
                ch=h.get('chase',{});end=h.get('innings',{})
                if ch.get('status')=='Enabled':
                    smooth=before.sig(before.dot(before.resource(remain,need,w),model['beta']))
                    for tag in ('all',phase,g['scope']):
                        chase[tag].append((game,1-y,ch['value'],smooth,.5,before.sig(before.dot(before.resource(remain,need,w),model['ablation']))))
                if end.get('status')=='Enabled':
                    xx=(1.,remain/60,need/80,w/5,math.sqrt(remain*w)/12,score/(n+6),min(2,need/remain),min(2,need/remain)*remain/80)
                    replacement=score+min(need+5,max(0,before.dot(xx,model['runs'])))
                    for tag in ('all',phase,'won' if not y else 'all out' if s[2]==10 else 'overs exhausted'):
                        ending[tag].append((game,end['value']-s[1],replacement-s[1]))
    return dict(method=tier,first={name:before.metrics(x) for name,x in blocks.items()},
        effects={k:list(map(mean,zip(*v))) for k,v in split.items()},
        chase={name:before.metrics(x) for name,x in chase.items()},
        ending={k:dict(n=len(v),matches=len({x[0] for x in v}),bias=mean(x[1]for x in v),
                      mae=mean(abs(x[1])for x in v),shadow=mean(abs(x[2])for x in v)) for k,v in ending.items()})
def run(base,dest):
    old=json.loads(base.read_bytes());out={'protocol':'2026 through 14 Dec. Every 12th legal delivery. Historical diagnostic, overlapping earlier study. No promotion. First innings surface=remove team features and withoutWickets=score-only comparator. Chase uses previously frozen surface.'}
    with closing(ar.connect(core.DATA,True))as db,world.database()as src,make_data.database()as pin:
        for group in ('T20/female','T20/male'):
            candidate=old[group]['model']
            result=out[group]=study(group,db,src,pin,candidate)
            print(group,len(result['first']),len(result['chase']),result['ending'].get('all'),flush=True)
            result['neighbours']=[dict(left=left,need=need,p=before.sig(before.dot(before.resource(left,need,1),candidate['beta']))) for need in (86,90,91) for left in range(30,23,-1)]
            assert all(a['p']>=b['p'] for a,b in zip(result['neighbours'],result['neighbours'][1:]) if a['need']==b['need'])
            dest.write_text(json.dumps(out,indent=2))
if __name__=='__main__':run(*map(Path,sys.argv[1:]))
