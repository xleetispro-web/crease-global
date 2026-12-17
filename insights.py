"""Historical descriptive statistics only. Input ordered oldest to newest."""
from collections import defaultdict,Counter
from functools import lru_cache
import gzip,json
from pathlib import Path

@lru_cache
def dataset():
    with gzip.open(Path(__file__).with_name('ipl.json.gz')) as f:
        rows,_=json.load(f)
    return rows

def summarize(rows,batting):
    n=len(rows)
    legal=sum(b['legal'] for b in rows)
    runs=sum(b['bat' if batting else 'runs'] for b in rows)
    dots=sum(b['runs']==0 for b in rows)
    boundaries=sum(b['bat'] in (4,6) and not b['non_boundary'] for b in rows)
    rate=(100 if batting else 6)*runs/legal if legal else None
    metric='bat runs / 100 legal' if batting else 'team runs / 6 legal'
    speed=f'{rate:.1f} {metric}' if legal else 'No legal deliveries'
    return f'{n} attempts · {speed} · {dots/n:.0%} dots · {boundaries/n:.0%} boundaries'

@lru_cache(maxsize=256)
def profile(batter,bowler,venue):
    out={}
    for who,name in [('batter',batter),('bowler',bowler)]:
        grouped=defaultdict(list)
        for b in dataset():
            if b[who]==name:grouped[b['match_id']].append(b)
        if not grouped:continue
        games=list(grouped.values())
        for n in sorted({min(len(games),k) for k in [5,10,20,50]}):
            out[f'{name} · last {n} matches']=summarize([b for g in games[-n:] for b in g],who=='batter')
        for phase in ['powerplay','middle','death']:
            group=[b for g in games for b in g if b['phase']==phase]
            if group:out[f'{name} · {phase}']=summarize(group,who=='batter')
    ground=[b for b in dataset() if b['venue']==venue]
    if ground:out['Venue · 2022–23 IPL']=summarize(ground,False)
    duels=[b for b in dataset() if b['batter']==batter and b['bowler']==bowler]
    dismissals=Counter(b['dismissal'] for b in duels if b['wicket'])
    out['Pair · dismissal events']=', '.join(f'{k} × {n}' for k,n in dismissals.items()) or 'None observed'
    return out

