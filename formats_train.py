"""Build long-form experiments from Cricsheet archive. Run from a separate training copy."""
from collections import defaultdict, Counter
from datetime import date
from hashlib import sha256
from itertools import groupby
from math import ceil, log
from pathlib import Path
from random import Random
from statistics import fmean
from zipfile import ZipFile
import gzip
import heapq
import json
import sqlite3
from contextlib import closing

import formats as f


TRAIN_END='2021-01-01'
CAL_START='2023-01-01'
GRID=(0., .25, .5, .75, 1.)
ROOT=Path(__file__).resolve().parent


def ordinal(d):
    return date.fromisoformat(d).toordinal()


def partition(start,end):
    for label,cut in [('fit',TRAIN_END),('validation',CAL_START),('calibration',f.TEST)]:
        if start<cut:
            return label if ordinal(end)+2<=ordinal(cut) else 'embargo'
    return 'test'


def read_innings(inn):
    if any(inn.get(k) for k in ('penalty_runs','super_over','forfeited','miscounted_overs')):
        raise ValueError('Special innings')
    score=wickets=legal=0
    marks={0:(0,0)}
    for index,over in enumerate(inn.get('overs',[])):
        if over['over']!=index or legal!=index*6:
            raise ValueError('Over discontinuity')
        for b in over['deliveries']:
            runs=b['runs']
            extras=b.get('extras',{})
            if (wickets>=10 or runs['batter']+runs['extras']!=runs['total'] or
                    runs['extras']!=sum(extras.values()) or (extras.get('wides') and extras.get('noballs'))):
                raise ValueError('Invalid score')
            score+=runs['total']
            wickets+=sum(w['kind']!='retired hurt' for w in b.get('wickets',[]))
            if not extras.get('wides') and not extras.get('noballs'):
                legal+=1
                if legal in (180,360,540,720):
                    marks[legal]=(score,wickets)
    if not legal or wickets>10:
        raise ValueError('No regular innings')
    return dict(batting=inn['team'], legal=legal, score=score, wickets=wickets,
                declared=bool(inn.get('declared')),closed=True),marks


def observations(obj):
    info=obj['info']
    fmt={'Test':'Test','MDM':'First-class'}[info['match_type']]
    dates=info['dates']
    if (not dates or dates!=sorted(dates) or info['balls_per_over']!=6 or not 1<=len(obj['innings'])<=4
            or info['outcome'].get('method') or info['gender'] not in ('male','female')):
        raise ValueError('Unsupported conditions')
    a=obj['innings'][0]['team']
    if len(set(info['teams']))!=2 or a not in info['teams']:
        raise ValueError('Team identity')
    b=next(t for t in info['teams'] if t!=a)
    winner=info['outcome'].get('winner') or info['outcome'].get('result')
    if winner not in (a,b,'draw','tie'):
        raise ValueError('Outcome unavailable')
    prior,observed=[],[]
    for inn in obj['innings']:
        end,marks=read_innings(inn)
        for legal in (0,180):
            # The checkpoint must be followed by at least one more legal delivery.
            if legal>=end['legal']:
                continue
            score,wickets=marks[legal]
            s=f.state(fmt,info['gender'],dates[0],a,b,end['batting'],prior,legal,score,wickets)
            target=s['target']
            if target and inn.get('target',{}).get('runs',target)!=target:
                raise ValueError('Revised target')
            if target and end['score']>target+5:
                raise ValueError('Exceptional winning award')
            labels=[marks.get(legal+n,(end['score'],))[0]-score for n in (180,540)]
            labels.append(end['score']-score)
            observed.append((s,labels))
        prior.append(end)
    return dict(a=a,b=b,format=fmt,gender=info['gender'],date=dates[0],end=dates[-1],
                winner=winner,observed=observed)


def source():
    path=ROOT/'all_json.zip'
    with closing(sqlite3.connect((ROOT/'world.db').as_uri()+'?immutable=1&mode=ro',uri=True)) as db:
        db.row_factory=sqlite3.Row
        games=[dict(g) for g in db.execute("SELECT id,format,gender,date,end,team1,team2 FROM games WHERE format IN ('Test','First-class') ORDER BY date,id")]
    rows, skipped, cards = [],Counter(),{}
    with ZipFile(path) as z:
        for g in games:
            key=g['id']
            obj=json.loads(z.read(key+'.json'))
            cards[key]=dict(teamA=g['team1'],teamB=g['team2'],frames={},
                            reason='Nonstandard or incomplete record excluded.')
            try:
                game=observations(obj)
                if any(game[k]!=g[k] for k in ('format','gender','date','end')):
                    raise ValueError('Index mismatch')
            except (ValueError,KeyError,TypeError,IndexError) as exc:
                skipped[str(exc)]+=1
                continue
            game['id']=key
            cards[key]=dict(teamA=game['a'],teamB=game['b'],frames={},
                reason='Before 2024 evaluation period.' if g['date']<f.TEST else
                       'Too few separate training, validation or calibration matches for this checkpoint.')
            rows.append(game)
    return rows,skipped,cards


def examples(rows):
    samples=defaultdict(lambda:defaultdict(list))
    ratings=defaultdict(dict)
    settled=defaultdict(list)
    waiting=[]
    for day,data in groupby(sorted(rows,key=lambda g:(g['date'],g['id'])),key=lambda g:g['date']):
        while waiting and waiting[0][0]+2<=ordinal(day):
            _,_,division,a,b,winner=heapq.heappop(waiting)
            f.update(ratings[division],a,b,winner)
        for g in data:
            division=g['format']+'/'+g['gender']
            split=partition(day,g['end'])
            outcome=None if g['winner']=='tie' else (g['a'],'draw',g['b']).index(g['winner'])
            for state,labels in g['observed']:
                x=f.features(state,ratings[division])
                samples[f.group(state)][split].append((g['id'],state,x,outcome,labels))
            record=(ordinal(g['end']),g['id'],division,g['a'],g['b'],g['winner'])
            heapq.heappush(waiting,record)
            settled[division].append(record)
    return samples,{k:[[end,a,b,w] for end,_,_,a,b,w in sorted(v)] for k,v in settled.items()}


def solve(a):
    for i in range(len(a)):
        p=max(range(i,len(a)),key=lambda j:abs(a[j][i]))
        a[p],a[i]=a[i],a[p]
        if abs(a[i][i])<1e-10:
            raise ValueError('Singular fit')
        a[i]=[v/a[i][i] for v in a[i]]
        for j in range(len(a)):
            if i!=j:
                a[j]=[u-a[j][i]*v for u,v in zip(a[j],a[i])]
    return [r[-1] for r in a]


def regression(pairs,binary):
    """Penalized logistic Newton steps or ordinary ridge for runs in hundreds."""
    n=len(pairs[0][0])
    w=[0.]*n
    for epoch in range(12 if binary else 1):
        a=[[0.]*(n+1) for _ in range(n)]
        for i in range(n):
            a[i][i]=.1 if i==0 else 6.
            a[i][-1]=-w[i]*a[i][i]
        for x,y in pairs:
            p=f.logistic(w,x) if binary else 0.
            variance=p*(1-p) if binary else 1.
            for i,xi in enumerate(x):
                if xi==0:
                    continue
                u=xi*variance
                a[i][-1]+=xi*(y-p)
                for j,xj in enumerate(x):
                    a[i][j]+=u*xj
        step=solve(a)
        w=[u+v for u,v in zip(w,step)]
        if max(map(abs,step))<1e-7:
            break
    return w


def raw(rows):
    counts=Counter(y for _,_,_,y,_ in rows if y is not None)
    return dict(training=len(rows),
                base=[(counts[i]+1)/(sum(counts.values())+3) for i in range(3)],
                draw=regression([(x,int(y==1)) for _,_,x,y,_ in rows if y is not None],True),
                decisive=regression([(x,int(y==0)) for _,_,x,y,_ in rows if y in (0,2)],True),
                mean=[fmean(t[i] for _,_,_,_,t in rows) for i in range(3)],
                runs=[regression([(x,t[i]/100) for _,_,x,_,t in rows],False) for i in range(3)])


def binary_scores(estimates):
    if not estimates:
        return {}
    return dict(brier=fmean(sum((v-(j==y))**2 for j,v in enumerate(p)) for p,y in estimates),
                logloss=fmean(-log(p[y]) for p,y in estimates))


def errors(m,rows,w,match_weight=None):
    pred=[(f.probabilities(m,x,w),y) for _,_,x,y,_ in rows if y is not None]
    mae=fmean(abs(f.runs(m,x,s,w,w if match_weight is None else match_weight)[2]-y[2]) for _,s,x,_,y in rows)
    return dict(mae=mae,**binary_scores(pred))


def fit(split):
    train,valid,cal=split['fit'],split['validation'],split['calibration']
    support=Counter(y for _,_,_,y,_ in train)
    if len(train)<100 or len(valid)<25 or len(cal)<15 or min(support[i] for i in range(3))<10:
        return None
    model=raw(train)
    scores={w:errors(model,valid,w) for w in GRID}
    allowed=[w for w in GRID if scores[w]['logloss']<=scores[0]['logloss']]
    model['weight']=min(allowed,key=lambda w:scores[w]['brier'])
    scores={w:errors(model,valid,w,model['weight']) for w in GRID}
    model['runsWeight']=min(GRID,key=lambda w:scores[w]['mae'])
    model['validation']={str(w):v for w,v in scores.items()}
    residuals=sorted(abs(f.runs(model,x,s,model['runsWeight'],model['weight'])[2]-labels[2])
                     for _,s,x,_,labels in cal)
    model['calibration']=len(cal)
    model['radius']=residuals[ceil(.8*(len(cal)+1))-1]
    return model


def save(file,obj):
    data=json.dumps(dict(version=f.VERSION,**obj),sort_keys=True,separators=(',',':'),allow_nan=False).encode()
    (ROOT/file).write_bytes(gzip.compress(data,mtime=0))
    return sha256(data).hexdigest()


def score(rows,model,cards):
    actual=[]
    for key,s,x,y,labels in rows:
        p=next(v for v in cards[key]['frames'][str(s['innings'])] if v['legal']==s['legal'])
        actual.append((s,p,y,labels))
    d=dict(probabilityWeight=model['weight'],runWeight=model['runsWeight'],validation=model['validation'],
           baseline=errors(model,rows,0),n=len(rows))
    p_y=[([p['winA'],p['draw'],p['winB']],y) for _,p,y,_ in actual if y is not None]
    d.update(**binary_scores(p_y),outcomeTests=len(p_y))
    # One row per match in each group. Resample match start dates together.
    by_day=defaultdict(list)
    for s,p,y,_ in actual:
        if y is None:
            continue
        delta=sum((v-(j==y))**2-(model['base'][j]-(j==y))**2
                  for j,v in enumerate((p['winA'],p['draw'],p['winB'])))
        by_day[s['date']].append(delta)
    rng=Random(107)
    clusters=[(sum(v),len(v)) for v in by_day.values()]
    deltas=[]
    for i in range(1000):
        values,counts=zip(*rng.choices(clusters,k=len(clusters)))
        deltas.append(sum(values)/sum(counts))
    deltas.sort()
    d['brierDelta95']=[deltas[24],deltas[974]]
    d['mae']=fmean(abs(p['final']-s['score']-y[2]) for s,p,_,y in actual)
    d['mae30']=fmean(abs(p['next30']-y[0]) for _,p,_,y in actual)
    d['mae90']=fmean(abs(p['next90']-y[1]) for _,p,_,y in actual)
    d['width']=fmean(p['high']-p['low'] for _,p,_,_ in actual)
    d['coverage']=fmean(p['low']<=s['score']+y[2]<=p['high'] for s,p,_,y in actual)
    d['bins']={}
    for i,name in enumerate(('winA','draw','winB')):
        bins=defaultdict(list)
        for p,y in p_y:
            bins[int(p[i]*5)].append((p[i],i==y))
        d['bins'][name]={j:[len(b),fmean(p for p,y in b),fmean(y for p,y in b)] for j,b in sorted(bins.items())}
    return d


def main():
    rows,skipped,cards=source()
    print(len(rows),'matches',skipped,flush=True)
    samples,settled=examples(rows)
    models={}
    audit=dict(archive=sha256((ROOT/'all_json.zip').read_bytes()).hexdigest(),sourceMatches=len(cards),
               eligible=len(rows),exclusions=skipped,version=f.VERSION,holdout=f.TEST,
               ties=Counter(g['format'] for g in rows if g['winner']=='tie'),splits={},scores={})
    for key,split in sorted(samples.items()):
        audit['splits'][key]={s:len(v) for s,v in split.items()}
        model=fit(split)
        if not model:
            continue
        models[key]=model
        for ident,s,x,_,_ in split['test']:
            p=f.frame(s,x,model)
            cards[ident]['frames'].setdefault(str(s['innings']),[]).append(p)
    for card in cards.values():
        for points in card['frames'].values():
            points.sort(key=lambda p:p['legal'])
    audit['modelDigest']=save('formats_models.json.gz',dict(models=models,settled=settled))
    audit['forecastDigest']=save('formats_replay.json.gz',dict(games=cards))
    # Evaluate only after storing every forecast, with current-match outcomes held separately.
    for key,model in sorted(models.items()):
        rows=samples[key]['test']
        if rows:
            d=score(rows,model,cards)
            audit['scores'][key]=d
            print(key,len(rows),round(d['brier'],4),round(d['baseline']['brier'],4),
                  round(d['mae'],2),round(d['coverage'],3))
    (ROOT/'formats_report.json').write_text(json.dumps(audit,indent=2,allow_nan=False),encoding='utf8')
    import formats_index
    formats_index.build()


if __name__=='__main__':
    main()
