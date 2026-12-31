"""Canonical laptop scoring. Each target appears once. Never retain source payloads here."""
from collections import defaultdict,Counter
from statistics import mean
import math,re
import roanuz66 as r
import rz_events66 as ev
import reliability78 as rules

def measure(values):
    if not values:return dict(n=0)
    groups=defaultdict(list)
    for p,y in values:groups[min(int(10*p),9)].append((p,y))
    gap=sum(abs(sum(p-y for p,y in group)) for group in groups.values())/len(values)
    return dict(n=len(values),ece10=gap,brier=mean((p-y)**2 for p,y in values),
                logloss=mean(-math.log(max(1e-15,p if y else 1-p)) for p,y in values),
                events=sum(y for p,y in values),expected=sum(p for p,y in values))
def outcome86(win,periods,order,target):
    """Binary target is the second team's regulation win or its chase reaching the target."""
    a,z=periods
    if target!=a['runs']+1:return
    if order=='2':
        if win.get('chaser')!=z['team']:return
        p=win.get('reach')
    else:
        if {win.get('team1'),win.get('team2')}!={a['team'],z['team']} or z['runs']==a['runs']:return
        p=win.get('win1' if win['team1']==z['team'] else 'win2')
    if type(p) in (float,int) and 0<=p<=1:return p,int(z['runs']>=target)


def race86(bins,wicket):
    """Laptop comparator. Stationary run distribution with absorbing target and last wicket.
    Unknown 'other' bin omitted and the remaining probabilities renormalized. A wicket is
    approximated as a zero-run ball. No claim that this baseline is calibrated."""
    support=[(int(k),p) for k,p in bins.items() if k in ('0','1','2','3','4','6')]
    mass=sum(p for _,p in support)
    if not (mass>0 and 0<wicket<1 and all(0<=p<=1 for _,p in support)):raise ValueError('Invalid baseline')
    law=[(k,(1-wicket)*p/mass) for k,p in support]
    tables=[[[1.] for _ in range(11)]]
    def answer(n,need,left):
        if need<=0:return 1.
        if n<=0 or left<=0 or need>6*n:return 0.
        if n>120 or left>10:raise ValueError('T20 only')
        while len(tables)<=n:
            j=len(tables)
            prior=tables[-1];width=6*j+1
            this=[[1.]+[0.]*(width-1)]
            for stocks in range(1,11):
                a=prior[stocks]+[0.]*6
                b=prior[stocks-1]+[0.]*6
                row=[1.]+[wicket*v for v in b[1:]]
                for k,p in law:
                    tail=[1.]*k+a
                    for i in range(1,width):row[i]+=p*tail[i]
                this.append(row)
            tables.append(this)
        return min(1.,tables[n][left][need])
    return answer

def window(bb,n,count):
    runs=0
    for j in range(n,len(bb)):
        runs+=bb[j]['runs'];count-=bb[j]['legal']
        if count==0:return runs,j+1

def audit(c,mid,t,baseline=None):
    prefix='snap:'+r.key(mid)+':'
    m=r.get(c,prefix+'match')
    r.check(m['keep']>t)
    m=m['value']
    seq=ev.reconcile(m,[x['value'] for _,x,_,end,_ in r.listing(c,prefix+'over:') if end>t])
    final=(ev.standard(m) and rules.terminal(m,seq) and len(seq)==2
           and all(p['wickets']==10 or p['legal']==m['overs'][0]*6 or
               i==1 and p['runs']>=m['target']['runs'] for i,p in enumerate(m['periods']))
           and not re.search(r'no result|abandon|cancel|dls|d/l|forfeit|awarded|super over',m.get('result') or '',re.I)
           and not m.get('resultStatus') and not m.get('reduced'))
    issues={}
    available=defaultdict(set)
    for _,v,_,end,_ in r.listing(c,'issue71:'):
        if end<=t or v['mid']!=mid:continue
        if v['rev'] in issues:r.check(issues[v['rev']]==v,'Conflicting publications')
        issues[v['rev']]=v
    outcomes={}
    for _,x,_,end,_ in r.listing(c,'evaluation:'):
        if end<=t or x['prediction']['mid']!=mid:continue
        revision=x['prediction']['rev']
        r.check(revision not in outcomes or outcomes[revision]==x['outcome'],'Conflicting outcomes')
        if revision in issues:r.check(issues[revision]==x['prediction'],'Publication mismatch')
        outcomes[revision]=x['outcome']
    slots=set();seen=set();skip=Counter();records=[]
    roles=Counter();conflicts=Counter();version=Counter()
    for rev,x in sorted(issues.items(),key=lambda kv:kv[1]['published']):
        k=(x['inn'],x['n']);inn,n=k;bb=seq.get(inn,[])
        if n<0 or n>=len(bb):skip['no target']+=1;continue
        slots.add(k);o=outcomes.get(rev)
        for q in x['votes']:
            if isinstance(q.get('wicket'),(float,int)):available[q['name']].add(k)
        if isinstance(x['view'].get('wicket'),(float,int)):available['Ensemble'].add(k)
        if not o:skip['unlinked or superseded']+=1;continue
        if k in seen:skip['duplicate']+=1;continue
        b=bb[n];v=x['view'];pub=x['published']
        if min(o['entry'],o['received'])<=pub:skip['late or ambiguous']+=1;continue
        if not (pub==v['published']==o['published'] and o['revision']==rev==v['reference52']
                and v['attempt']==n+1==o['attempt'] and o['innings']==inn and x['cutoff']<=pub
                and x['prefix']==r.digest(bb[:n]) and o['hash']==r.digest(b)
                and o['delivery']==b['id'] and o['runs']==b['runs'] and o['wicket']==b['wicket']
                and pub<b['entry']):skip['revised or inconsistent']+=1;continue
        receipt=x.get('receipt79',{})
        version[receipt.get('pin',{}).get('build','unsigned metadata')]+=1
        for role,key in [('striker','batter'),('partner','partner'),('bowler','bowler')]:
            pid=receipt.get('roles',{}).get(role)
            if pid:
                roles[role]+=1
                if 'rz:'+b[key]!=pid:conflicts[role]+=1
        votes={q['name']:q['wicket'] for q in x['votes'] if q.get('wicket') is not None}
        votes['Ensemble']=v['wicket']
        if not all(type(p) in (int,float) and 0<=p<=1 for p in votes.values()):
            skip['invalid']+=1;continue
        seen.add(k)
        records.append((x,o,b,votes))
    diagnostic=(race86(baseline['bins'],baseline['wicket']) if m['format']=='T20' and baseline and
                baseline.get('bins') and baseline.get('wicket') else None)
    def metrics(rows):
        errors=defaultdict(list);intervals=defaultdict(list);run=[];wins=defaultdict(list);by=defaultdict(list)
        common=defaultdict(list);timing=Counter();support=Counter()
        pace=defaultdict(list);priorRuns=[];short=Counter()
        prior=(baseline or {}).get('wicket')
        engines={'Gradient boosting','Bayesian','Sequential','State bootstrap','Context','Sixth Sense','Ensemble'}
        for x,o,b,votes in rows:
            timing[rules.timing(o)]+=1
            inn=x['inn'];bb=seq[inn];n=x['n'];v=x['view'];state=x['state'];order=str(state['ordinal'])
            stage='early' if state['legal']<m['overs'][0]*6*.3 else 'middle' if state['remaining']>m['overs'][0]*6*.25 else 'late'
            for name,p in votes.items():
                by[name].append((p,int(b['wicket'])))
                if engines<=votes.keys():common[name].append((p,int(b['wicket'])))
            if prior is not None:
                by['Prior'].append((prior,int(b['wicket'])))
                if engines<=votes.keys():common['Prior'].append((prior,int(b['wicket'])))
            def error(name,w,y):
                for group in [order+'/'+name,order+'/'+name+'/'+stage,'all/'+name]:
                    errors[group].append(abs(w['runs']-y))
                    if state['legal']:
                        z=state['runs']/state['legal']*(state['remaining'] if name=='innings' else w['balls'])
                        if name=='innings':
                            z+=state['runs']
                            if order=='2':z=min(z,m['target']['runs'])
                        pace[group].append(abs(z-y))
                    if 'low' in w and 'high' in w:intervals[group].append(int(w['low']<=y<=w['high']))
            for key,w in dict(v.get('windows',{}),current=v.get('over')).items():
                if not w:continue
                start=n
                if key=='next':
                    z=window(bb,n,v['unit']-v['legal']%v['unit'])
                    if z is None:short[key]+=1;continue
                    start=z[1]
                y=window(bb,start,w['balls'])
                if y:error(key,w,y[0])
                else:short[key]+=1
            q=v.get('runs')
            if q and abs(sum(q.values())-1)<1e-5:
                cat=str(b['runs']) if str(b['runs']) in q else 'other'
                dist=(baseline or {}).get('bins',{})
                if cat in q and set(q)==set(dist):
                    priorRuns.append((sum((p-int(j==cat))**2 for j,p in dist.items()),-math.log(max(dist[cat],1e-15))))
                if cat in q:run.append((sum((p-int(j==cat))**2 for j,p in q.items()),-math.log(max(q[cat],1e-15))))
            if not final:continue
            if v.get('inningsTotal'):error('innings',v['inningsTotal'],sum(a['runs']for a in bb))
            result=outcome86(v.get('win') or {},m['periods'],order,m['target']['runs'])
            if result:
                wins[order].append(result)
                if diagnostic and order=='2':
                    value=diagnostic(state['remaining'],m['target']['runs']-state['runs'],10-state['wickets'])
                    wins['shadow86'].append((value,result[1]))
            support[order]+=1
        return dict(n=len(rows),timing=timing,short=short,
                    baselineMAE={k:dict(n=len(a),mae=mean(a))for k,a in pace.items()},
                    baselineWin={k:measure([(.5,y)for _,y in a]) for k,a in wins.items() if k!='shadow86'},
                    shadowChase86=measure(wins.pop('shadow86',[])),
                    baselineRuns=dict(n=len(priorRuns),multiclassBrier=mean(p for p,_ in priorRuns),logloss=mean(q for _,q in priorRuns)) if priorRuns else None,
                    by={k:measure(g)for k,g in by.items()},
                    common={k:measure(g)for k,g in common.items()},win={k:measure(g)for k,g in wins.items()},
                    runs=dict(n=len(run),multiclassBrier=mean(p for p,_ in run),logloss=mean(q for _,q in run)) if run else None,
                    horizons={k:dict(n=len(v),mae=mean(v),intervalN=len(intervals[k]),
                        covered=mean(intervals[k]) if intervals[k] else None) for k,v in errors.items()})
    missing=Counter()
    for inn,bb in seq.items():
        for i in range(len(bb)):
            if (inn,i) not in slots:missing['opening' if not i else 'no recorded prefix']+=1
    sub=defaultdict(list)
    for row in records:
        state=row[0]['state']
        stage='early' if state['legal']<m['overs'][0]*6*.3 else 'middle' if state['remaining']>m['overs'][0]*6*.25 else 'late'
        sub[str(state['ordinal'])+'/'+stage].append(row)
    return dict(phases={k:measure([(v[3]['Ensemble'],int(v[2]['wicket'])) for v in a]) for k,a in sub.items()},
                matches=1,final=final,versions=version,roles=roles,roleChanges=conflicts,
                available={k:len(s) for k,s in available.items()},perInnings={inn:len(b) for inn,b in seq.items()},
                verified={key:metrics([v for v in records if rules.timing(v[1])==key]) for key in ('timed-single','independent')},
                attempts=sum(map(len,seq.values())),issues=len(issues),targets=len(slots),missed=missing,
                exclusions=skip,published=metrics(records),unexpired=metrics([q for q in records if q[0]['view']['expires']>q[1]['entry']]))


from functools import lru_cache
@lru_cache(maxsize=4)
def _prior80(cohort):
    import gzip,json
    with gzip.open(r.core.ROOT/'engine_models.json.gz','rt',encoding='utf8') as handle:
        return json.load(handle)[cohort]['rate']

def refresh(c,t):
    # Laptop only. Memoize completed, already protected matches by the actual
    # archived input stamps. Never guess a clock or refit to an evaluation match.
    import horizons as hz
    index=c.execute("select count(*),max(v_at),min(v_end) from cg_ext_roanuz66 where (id glob 'issue71:*' or id glob 'evaluation:*') and v_end>?",(t,)).fetchone()
    if not index[0]:return []
    candidates=[]
    for k,_,_,until,_ in r.listing(c,'prospective71:'):
        if until<=t:continue
        mid=k.split(':',1)[1];pre='snap:'+mid+':'
        closed=r.get(c,pre+'closed');card=r.get(c,pre+'match')
        if not closed or not card:continue
        match=card['value']
        if match.get('status')!='Completed' or closed['value']['revision']!=r.digest(match):continue
        candidates.append((match['start'],mid,card,closed))
    summary=[]
    for start,mid,card,closed in sorted(candidates,reverse=True)[:4]:
        row=c.execute("select count(*),max(v_at),min(v_end) from cg_ext_roanuz66 where id glob ? and v_end>?",('snap:'+mid+':*',t)).fetchone()
        if not row[0]:continue
        expiry=min(row[2],index[2],card['keep'],closed['keep'])
        if expiry<=t:continue
        stamp=r.digest(['targets86',list(row),r.get(c,'gradeChange80:'+mid),closed['value']])
        key='scored80:'+mid;cached=r.get(c,key,{})
        if cached.get('stamp')==stamp and t<cached.get('until',0)<=expiry:
            summary.append(cached);continue
        m=card['value']
        try:
            pages=[x['value']for _,x,_,end,_ in r.listing(c,'snap:'+mid+':over:') if end>t]
            if r.digest(ev.reconcile(m,pages))!=closed['value']['sha']:continue
            if m['format'] not in ('T20','ODI'):continue
            # Freeze the unconditional comparator from the same pinned cohort.
            prior=_prior80(m['format']+'/'+m['gender'])
            grade=audit(c,mid,t,dict(wicket=prior,bins=dict(zip(hz.BINS,hz.normalize(hz.load(hz.group(m))['table'][''][:7])))))
            if not grade['final'] or not grade['targets']:continue
            g=grade['published']
            data=dict(stamp=stamp,until=expiry,revision=closed['value']['revision'],at=t,id=m['id'],
                      attempts=grade['attempts'],slots=grade['targets'],issued=grade['issues'],n=g['n'],
                      common=g['common'],by=g['by'],timing=g['timing'],exclusions=grade['exclusions'],
                      win=g['win'],runs=g['runs'],short=g['short'],
                      errors={k:v for k,v in g['horizons'].items() if k.count('/')==1 and not k.startswith('all/')})
            with c:r.put(c,key,data,expiry)
            summary.append(data)
        except (KeyError,ValueError,TypeError,IndexError,ArithmeticError,OSError,AttributeError):
            continue
    return summary
