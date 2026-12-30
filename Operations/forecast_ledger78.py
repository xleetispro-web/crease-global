"""Read-only laptop scoring. Each target appears once. Never retain source payloads here."""
from collections import defaultdict,Counter
from statistics import mean
import math
import roanuz66 as r
import rz_events66 as ev
import reliability78 as rules

def measure(values):
    if not values:return dict(n=0)
    return dict(n=len(values),brier=mean((p-y)**2 for p,y in values),
                logloss=mean(-math.log(max(1e-15,p if y else 1-p)) for p,y in values),
                events=sum(y for p,y in values),expected=sum(p for p,y in values))

def window(bb,n,count):
    runs=0
    for j in range(n,len(bb)):
        runs+=bb[j]['runs'];count-=bb[j]['legal']
        if count==0:return runs,j+1

def audit(c,mid,t):
    prefix='snap:'+r.key(mid)+':'
    m=r.get(c,prefix+'match')
    r.check(m['keep']>t)
    m=m['value']
    seq=ev.reconcile(m,[x['value'] for _,x,_,end,_ in r.listing(c,prefix+'over:') if end>t])
    final=ev.standard(m) and rules.terminal(m,seq) and len(seq)==2
    issues={v['rev']:v for _,v,_,end,_ in r.listing(c,'issue71:') if end>t and v['mid']==mid}
    outcomes={x['prediction']['rev']:x['outcome'] for _,x,_,end,_ in r.listing(c,'evaluation:')
              if end>t and x['prediction']['mid']==mid}
    slots=set();seen=set();skip=Counter();records=[]
    for rev,x in sorted(issues.items(),key=lambda kv:kv[1]['published']):
        k=(x['inn'],x['n']);inn,n=k;bb=seq.get(inn,[])
        if n<0 or n>=len(bb):skip['no target']+=1;continue
        slots.add(k);o=outcomes.get(rev)
        if not o:skip['unlinked or superseded']+=1;continue
        if k in seen:skip['duplicate']+=1;continue
        seen.add(k);b=bb[n];v=x['view'];pub=x['published']
        if min(o['entry'],o['received'])<=pub:skip['late or ambiguous']+=1;continue
        if not (pub==v['published']==o['published'] and o['revision']==rev==v['reference52']
                and v['attempt']==n+1==o['attempt'] and o['innings']==inn and x['cutoff']<=pub
                and x['prefix']==r.digest(bb[:n]) and o['hash']==r.digest(b)
                and o['delivery']==b['id'] and o['runs']==b['runs'] and o['wicket']==b['wicket']
                and pub<b['entry']):skip['revised or inconsistent']+=1;continue
        votes={q['name']:q['wicket'] for q in x['votes']}
        votes['Ensemble']=v['wicket']
        if not all(type(p) in (int,float) and 0<=p<=1 for p in votes.values()):
            skip['invalid']+=1;continue
        records.append((x,o,b,votes))
    def metrics(rows):
        errors=defaultdict(list);intervals=defaultdict(list);run=[];wins=defaultdict(list);by=defaultdict(list)
        common=defaultdict(list);timing=Counter();support=Counter()
        engines={'Gradient boosting','Bayesian','Sequential','State bootstrap','Context','Sixth Sense','Ensemble'}
        for x,o,b,votes in rows:
            timing[rules.timing(o)]+=1
            inn=x['inn'];bb=seq[inn];n=x['n'];v=x['view'];state=x['state'];order=str(state['ordinal'])
            stage='early' if state['legal']<m['overs'][0]*6*.3 else 'middle' if state['remaining']>m['overs'][0]*6*.25 else 'late'
            for name,p in votes.items():
                by[name].append((p,int(b['wicket'])))
                if engines<=votes.keys():common[name].append((p,int(b['wicket'])))
            def error(name,w,y):
                for group in [order+'/'+name,order+'/'+name+'/'+stage,'all/'+name]:
                    errors[group].append(abs(w['runs']-y))
                    if 'low' in w and 'high' in w:intervals[group].append(int(w['low']<=y<=w['high']))
            for key,w in dict(v.get('windows',{}),current=v.get('over')).items():
                if not w:continue
                start=n
                if key=='next':
                    z=window(bb,n,v['unit']-v['legal']%v['unit'])
                    if z is None:continue
                    start=z[1]
                y=window(bb,start,w['balls'])
                if y:error(key,w,y[0])
            q=v.get('runs')
            if q and abs(sum(q.values())-1)<1e-5:
                cat=str(b['runs']) if str(b['runs']) in q else 'other'
                if cat in q:run.append((sum((p-int(j==cat))**2 for j,p in q.items()),-math.log(max(q[cat],1e-15))))
            if not final:continue
            if v.get('inningsTotal'):error('innings',v['inningsTotal'],sum(a['runs']for a in bb))
            a,z=m['periods'];win=v.get('win') or {}
            p=win.get('reach') if win.get('chaser')==z['team'] else next((win['win'+j]for j in '12' if win.get('team'+j)==z['team']),None)
            if p is not None and a['runs']!=z['runs']:wins[order].append((p,int(z['runs']>a['runs'])))
            support[order]+=1
        return dict(n=len(rows),timing=timing,by={k:measure(g)for k,g in by.items()},
                    common={k:measure(g)for k,g in common.items()},win={k:measure(g)for k,g in wins.items()},
                    runs=dict(n=len(run),multiclassBrier=mean(p for p,_ in run),logloss=mean(q for _,q in run)) if run else None,
                    horizons={k:dict(n=len(v),mae=mean(v),intervalN=len(intervals[k]),
                        covered=mean(intervals[k]) if intervals[k] else None) for k,v in errors.items()})
    missing=Counter()
    for inn,bb in seq.items():
        for i in range(len(bb)):
            if (inn,i) not in slots:missing['opening' if not i else 'no recorded prefix']+=1
    return dict(matches=1,attempts=sum(map(len,seq.values())),issues=len(issues),targets=len(slots),missed=missing,
                exclusions=skip,published=metrics(records),unexpired=metrics([q for q in records if q[0]['view']['expires']>q[1]['entry']]))
