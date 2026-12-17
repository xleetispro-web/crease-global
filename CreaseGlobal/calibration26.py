"""Offline, fixed chronological protocol. Never imported by champion inference."""
import math,json,statistics,random
from collections import defaultdict
from pathlib import Path

def adjust(p,temperature=1.,offset=0.):
    if not 0<temperature or not math.isclose(sum(p),1,abs_tol=1e-8) or min(p)<0:raise ValueError()
    a=[v**(1/temperature)*(math.exp(offset) if i==0 else 1.) for i,v in enumerate(p)]
    return [x/sum(a) for x in a]

def scores(p,y):
    return [sum((v-(j==y))**2 for j,v in enumerate(p)),-math.log(max(p[y],1e-15)),p[0]-int(y==0)]

def fit(rows):
    if not rows or max(r['day'] for r in rows)>='2026-08-01':raise ValueError('Calibration cutoff')
    def loss(t=1,d=0):
        return sum(-math.log(max(adjust(r['behaviour'],t,d)[r['y']],1e-15)) for r in rows)
    return dict(temperature=min([i/100 for i in range(75,126)],key=lambda v:loss(t=v)),
                zero_offset=min([i/100 for i in range(-40,41)],key=lambda v:loss(d=v)))

def compare(rows,params):
    if not rows or min(r['day'] for r in rows)<'2026-08-01':raise ValueError('Test cutoff')
    points=defaultdict(list)
    for r in rows:
        p=r['behaviour']
        for k,v in {**{k:r[k] for k in ('baseline','pitch','behaviour','combined','no_region','no_venue')},
                    'temperature':adjust(p,params['temperature']),'zero_offset':adjust(p,offset=params['zero_offset'])}.items():
            points[k].append((*scores(v,r['y']),v[0]))
    report={}
    for k,v in points.items():
        b,ll,bias=[statistics.mean(x) for x in list(zip(*v))[:3]]
        bins=defaultdict(float)
        groups=defaultdict(list)
        for r,x,base in zip(rows,v,points['baseline']):
            bins[min(9,int(x[3]*10))]+=x[2]
            groups[r['match']].append(x[0]-base[0])
        rng=random.Random(26)
        pairs=[(sum(g),len(g)) for g in groups.values()]
        samples=[]
        for _ in range(1000):
            a,bn=zip(*rng.choices(pairs,k=len(pairs)))
            samples.append(sum(a)/sum(bn))
        ci=sorted(samples)
        report[k]=dict(brier=b,logloss=ll,zero_bias=bias,zero_ece=sum(map(abs,bins.values()))/len(rows),delta95=[ci[24],ci[974]])
    return report

def collect():
    import world,behaviour19 as bh,horizons as hz,engine_global as eg
    art,sha=bh._model()
    with world.database() as c:
        games=list(c.execute("select id,date from games where date between '2026-05-01' and '2026-10-31' and format='T20' and coalesce(reason,'')='' order by date,id"))
    rows=[]
    for key,day in games:
        m=world.replay(key,1)
        assert day==m['date']
        balls=m.pop('balls')
        for cut in (24,54,90):
            if len(balls)<=cut:continue
            b=balls[:cut]
            v=eg.prepare(b,'T20',None,None,*[m[k] for k in ('gender','date','competition','venue','team')])
            if not isinstance(v,tuple):continue
            w=eg.probabilities(v[5])['wicket']
            result=bh.evaluate(m,b,hz.forecast(m,b)['horizons'],w)
            if len(result['forecasts'])!=4:continue
            p={k:[d[name] for name in hz.BINS] for k,d in result['forecasts'].items()}
            obs,s,x=bh.inputs(m,b,art)
            reg=art['models']['pitch']
            for k,remove in [('no_region',('region','region_wicket')),('no_venue',('venue','venue_wicket','surface_phase','surface_pressure'))]:
                p[k]=bh.apply(p['baseline'],bh.values(x|dict.fromkeys(remove,0.),'pitch',reg),reg)
            actual=balls[cut]
            rows.append(dict(match=key,day=day,cut=cut,y=hz.INDEX.get(actual['runs'],6),w=w,d=int(actual['wicket']),support=s['ground'],**p))
    return rows,games,sha

def run():
    rows,games,sha=collect()
    cal=[r for r in rows if r['day']<'2026-08-01']
    test=[r for r in rows if r['day']>='2026-08-01']
    assert not {r['match'] for r in cal}&{r['match'] for r in test}
    params=fit(cal)
    counts=lambda a:dict(matches=len({r['match'] for r in a}),prefixes=len(a))
    report=dict(version=sha,calibration=counts(cal),test=counts(test),scheduled_test=sum(d>='2026-08-01' for _,d in games),
        params=params,metrics=compare(test,params),reference_wicket_brier=statistics.mean((r['w']-r['d'])**2 for r in test),
        phases={cut:compare([r for r in test if r['cut']==cut],params) for cut in (24,54,90)})
    return report,rows
if __name__=='__main__':
    report,rows=run()
    print({k:v for k,v in report.items() if k not in ('phases','metrics')},flush=True)
    Path('../results26.json').write_text(json.dumps(dict(report=report,rows=rows),allow_nan=False))
