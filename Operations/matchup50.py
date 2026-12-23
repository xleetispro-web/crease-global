"""Offline WPL audit, historical Cricsheet only. Never installs a forecast or reads live keys."""
from collections import defaultdict,Counter
from contextlib import closing
from pathlib import Path
import hashlib,json,math,random,sqlite3,statistics,sys
import world,features29 as features,memory37
from model_archive import canonical,sha,write
mean=statistics.mean
COMP="Women's Premier League"
GROUP='T20/female'
VERSION='prefix-50a'
def samples(book,game):
    info=game['info']
    if info.get('overs')!=20 or info.get('balls_per_over')!=6 or info['outcome'].get('method') or info.get('match_type')!='T20':
        return
    if info['dates'][0]!=book['day'] or info['gender']!='female':return
    frames=list(features.events(game))
    if len(frames)<2 or any(skip or line[4] or line[5] for line,balls,skip in frames[:2]):return
    decoded=memory37.decoded(book)
    if len(decoded)<2:return
    for inning,(line,balls,skip) in enumerate(frames[:2],1):
        team,score,out,legal,*_=line
        target=frames[0][0][1]+1 if inning==2 else None
        if game['innings'][inning-1].get('penalty_runs'):continue
        if target and game['innings'][1].get('target',{'runs':target,'overs':20})!={'runs':target,'overs':20}:continue
        if legal>120 or legal<120 and out<10 and not(target and score>=target):continue
        if len(decoded[inning-1][4])!=len(balls):continue
        # Identity and outcome verification of this revision, outside the feature function.
        if any(tuple(r[:6])!=(b['batter_id'],b['non_striker_id'],b['bowler_id'],b['legal'],b['bat'],b['runs'])
               for r,b in zip(decoded[inning-1][4],balls)):continue
        state=features.State('T20',inning,target)
        for j,b in enumerate(balls):
            if state.n>=120 or state.lost>=10 or target and state.score>=target:break
            phase=state.features()[1]
            a,partner,z=state.pair
            # None is intentional after changes of strike, wickets or bowler changes without pre-ball ID evidence.
            inp=dict(batter=a,partner=partner,bowler=z,phase=phase,venue=book['site'],legal=state.n,
                     score=state.score,down=state.lost,target=target,remaining=120-state.n,team=team,
                     fielding=frames[2-inning][0][0],free=state.free,previous=state.seq,
                     pressure=None if not target else (target-state.score)/(120-state.n))
            runs=wickets=n=0
            for nxt in balls[j:]:
                runs+=nxt['runs'];wickets+=nxt['wicket'];n+=nxt['legal']
                if n==30:break
            label=dict(runs=b['runs'],extras=b['runs']-b['bat'],legal=b['legal'],wicket=int(bool(b['wicket'])),
                       batter=b['batter_id'],partner=b['non_striker_id'],bowler=b['bowler_id'],
                       dismissal=b['dismissal'],fiveRuns=runs,fiveWickets=wickets,legalWindow=n,final=score)
            yield dict(game=book['game'],date=book['day'],competition=COMP,cohort=GROUP,inning=inning,attempt=j+1,
                       source=book['provider'],revision=book['version'],receipt=book['received'],eventUTC=None,
                       observedPitch=None,weather=None,rank=None,technique=None,prefix=inp,outcome=label)
            state.update(b)

def bucket(row):
    f=row['prefix']
    return (row['inning'],f['phase'],f['legal']//12,min(3,f['down']//2))
def probability(rows):
    # Multinomial attempt runs (0, 1, 2, 3, 4, 6, other), plus a separate dismissal forecast.
    y=[0]*8
    for row in rows:
        v=row['outcome']
        y[features.RUN.get(v['runs'],6)]+=1
        y[7]+=v['wicket']
    return y
def pct(values,p):
    return sorted(values)[min(len(values)-1,math.ceil((len(values)+1)*p)-1)]
def review(train,cal,test):
    if not train or not cal or not test:raise ValueError('Missing chronological partition')
    lookup=defaultdict(list)
    for r in train:
        f,y=r['prefix'],r['outcome']
        for k in [('phase',f['phase']),('state',bucket(r)),('pair',y['batter'],y['bowler']),('ground',f['venue']),
                  ('roleA',y['batter']),('roleB',y['bowler'])]:lookup[k].append(r)
    def estimate(row):
        f=row['prefix']
        rows=lookup['state',bucket(row)]
        if len(rows)<30:rows=lookup['phase',f['phase']]
        counts=probability(rows)
        p=[(v+0.5)/(len(rows)+(1 if i==7 else 3.5)) for i,v in enumerate(counts)]
        def shrink(q,k):
            group=lookup[k] if all(k) else []
            return [(n+80*u)/(len(group)+80) for n,u in zip(probability(group),q)]
        ground=shrink(p,('ground',f['venue']))
        roles=[mean(z) for z in zip(shrink(ground,('roleA',f['batter'])),shrink(ground,('roleB',f['bowler'])))]
        pair=('pair',f['batter'],f['bowler'])
        row['support']=len(lookup[pair]) if all(pair) else 0
        probs=dict(state=p,ground=ground,roles=roles,matchup=shrink(roles,pair))
        runs={k:mean(z['outcome'][k]-(z['prefix']['score'] if k=='final' else 0) for z in rows)
              +(f['score'] if k=='final' else 0) for k in ('fiveRuns','fiveWickets','final')}
        return probs,runs
    residual=defaultdict(list)
    for r in cal:
        for k,v in estimate(r)[1].items():residual[k].append(abs(r['outcome'][k]-v))
    radius={k:pct(v,0.90) for k,v in residual.items()}
    totals=defaultdict(list);pergame=defaultdict(list);phases=defaultdict(list)
    for r in test:
        probs,runs=estimate(r)
        y=r['outcome'];cls=features.RUN.get(y['runs'],6)
        for k,p in probs.items():
            totals[k].append(((y['wicket']-p[7])**2,-math.log(p[7] if y['wicket'] else 1-p[7]),p[7],y['wicket'],
                sum((q-int(i==cls))**2 for i,q in enumerate(p[:7])),-math.log(p[cls]),int(max(range(7),key=p.__getitem__)==cls)))
        pergame[r['game']].append(totals['matchup'][-1][0]-totals['roles'][-1][0])
        for k,v in runs.items():
            err=abs(y[k]-v)
            totals[k].append((err,int(err<=radius[k])))
            phases[r['prefix']['phase'],k].append(err)
    report={}
    for k,lst in totals.items():
        avg=list(map(mean,zip(*lst)))
        if k in runs:
            report[k]=dict(mae=avg[0],coverage=avg[1],radius=radius[k])
        else:
            bins=defaultdict(list)
            for line in lst:bins[int(line[2]*50)].append(line[2]-line[3])
            report[k]=dict(brier=avg[0],loss=avg[1],ece=sum(abs(sum(v)) for v in bins.values())/len(lst),
                 runsBrier=avg[4],runsLoss=avg[5],runsHit=avg[6])
    rng=random.Random(50)
    differences=list(map(mean,pergame.values()))
    boot=[mean(rng.choices(differences,k=len(differences))) for _ in range(2000)]
    report.update(matchupN=sum(r['support']>0 for r in test),pairEffectByGame=[mean(differences),pct(boot,.025),pct(boot,.975)],
                  phaseMAE={'/'.join(k):mean(v) for k,v in phases.items()})
    return report

def run(app,folder):
    from model_archive import PIN,check
    check(sha((app/'FILES.sha256').read_bytes())==PIN and not (app/'private/server35.flag').exists())
    folder.mkdir(exist_ok=True)
    with closing(sqlite3.connect((app/'private/memory37.db').as_uri()+'?mode=ro',uri=True)) as db:
        db.row_factory=sqlite3.Row
        db.execute('begin')
        books=db.execute("""select b.* from books b join current37 using(id) where provider='Cricsheet'
            and comp=? and g=? and day>='2023' and end<'2027' order by day,b.game""",(COMP,GROUP)).fetchall()
    key=sha(canonical([VERSION,[b['version'] for b in books]]))
    path=folder/('wpl-'+key+'.json')
    if path.exists():return json.loads(path.read_bytes())
    periods=[[],[],[]]
    for b in books:
        year=b['day'][:4]
        if b['end'][:4]!=year:continue
        try:game=world.raw(b['game'])
        except (ValueError,KeyError):continue
        periods[0 if year<'2025' else 1 if year=='2025' else 2].extend(samples(b,game))
    counts=[(len(set(x['game'] for x in p)),len(p)) for p in periods]
    report=dict(id=key,books=len(books),splits=counts,experiment=VERSION,mode='Historical only. Champion retained.')
    if all(periods):
        rows=b''.join(canonical(r)+b'\n' for p in periods for r in p)
        import gzip
        packed=gzip.compress(rows,mtime=0)
        write(path.with_suffix('.jsonl.gz'),packed)
        report['observations']=sha(packed)
        report.update(review(*periods))
    write(path,canonical(report))
    return report

if __name__=='__main__':
    app=Path.cwd()
    print(json.dumps(run(app,app.parent/'Matchup history'),indent=2))
