"""Venue-level archival summaries. Never load these aggregates into replay models."""
from collections import defaultdict, Counter
import argparse
import json
from pathlib import Path
from statistics import mean
import zipfile
import history


def countries(folder):
    names = {}
    for line in (folder/'countryInfo.txt').read_text(encoding='utf8').splitlines():
        if line and not line.startswith('#'):
            fields = line.split('\t')
            names[fields[0]] = fields[4]
    cities = defaultdict(set)
    with zipfile.ZipFile(folder/'cities.zip') as z:
        for row in z.read('cities15000.txt').decode().splitlines():
            fields = row.split('\t')
            for city in fields[1:3]:
                cities[city.casefold()].add(names.get(fields[8], 'Unknown'))
    return {k:next(iter(v)) for k,v in cities.items() if len(v)==1}


def summarize(game, key, venue):
    info = game['info']
    innings = history.parse(game,key)
    if len(innings)!=2 or innings[0]['format']!='T20':
        raise ValueError('missing regular innings')
    if info.get('outcome',{}).get('result')=='no result':
        raise ValueError('no result')
    scores=[]
    people=info.get('registry',{}).get('people',{})
    players=Counter()
    phases=Counter()
    for part in innings:
        rows=part['balls']
        runs=sum(b['runs'] for b in rows)
        if (sum(b['legal'] for b in rows)<120 and sum(b['wicket'] for b in rows)<10
                and runs<(part['target'] or float('inf'))):
            raise ValueError('incomplete innings')
        scores.append(runs)
        for b in rows:
            stage=b['phase']
            phases[stage,'legal']+=b['legal']
            phases[stage,'runs']+=b['runs']
            phases[stage,'wkts']+=b['wicket']
            if b['bat']:
                players['bat',people.get(b['batter'],b['batter']),b['batter']]+=b['bat']
            if b['dismissal'] in {'bowled','caught','caught and bowled','lbw','stumped','hit wicket'}:
                players['bowl',people.get(b['bowler'],b['bowler']),b['bowler']]+=1
    winner=info['outcome'].get('winner')
    toss=info.get('toss',{})
    if winner and scores[0]!=scores[1] and toss.get('winner') and not toss.get('uncontested'):
        venue['tosses']+=1
        venue['wins']+=winner==toss['winner']
    venue['games'].append((innings[0]['date'],key,*scores))
    venue['players'].update(players)
    venue['phases'].update(phases)


def stats():
    return dict(games=[],tosses=0,wins=0,players=Counter(),phases=Counter())


def report(v):
    games=sorted(v['games'])
    if not games:return {'Coverage':'No eligible completed matches'}
    n=len(games)
    first=[g[2] for g in games]
    second=[g[3] for g in games]
    defended=sum(x>y for x,y in zip(first,second))
    chased=sum(x<y for x,y in zip(first,second))
    out={'Coverage':f'{n} matches · {games[0][0]} to {games[-1][0]}'+(' · sparse' if n<10 else ''),
         'Results':f'{defended} defended · {chased} chased · {n-defended-chased} tied',
         'Toss winner won':f"{v['wins']} of {v['tosses']} decisive games" if v['tosses'] else 'Unknown',
         'Last five or fewer · first / second':' · '.join(f'{x}/{y}' for _,_,x,y in games[-5:])}
    for role,arr in [('First',first),('Second',second)]:
        out[role+' innings']=f'{mean(arr):.1f} avg · {min(arr)} low · {max(arr)} high'
    for stage in ('powerplay','middle','death'):
        p=v['phases']
        legal=p[stage,'legal']
        if legal:
            out[stage.title()]=f"{6*p[stage,'runs']/legal:.2f} runs per six · {p[stage,'wkts']} wickets · {legal} legal balls"
    for role,label in [('bat','Bat runs'),('bowl','Bowler wickets')]:
        totals=Counter()
        display={}
        for (r,ident,name),num in v['players'].items():
            if r==role:
                totals[ident]+=num
                display[ident]=name
        if totals:
            out[label]=' · '.join(f'{display[k]} {a}' for k,a in totals.most_common(3))
    return out


def build(path):
    geo=countries(path.parent)
    ids=defaultdict(set)
    cities=defaultdict(set)
    grouped=defaultdict(lambda:defaultdict(stats))
    counts=Counter()
    rejected=Counter()
    with zipfile.ZipFile(path) as z:
        for entry in z.infolist():
            if not entry.filename.endswith('.json') or entry.file_size>5000000:continue
            game=json.loads(z.read(entry))
            info=game['info']
            if info['match_type']!='T20':continue
            name=info.get('venue')
            if not name:
                rejected['no venue']+=1
                continue
            vid=info.get('registry',{}).get('venues',{}).get(name)
            if vid:ids[name].add(vid)
            if info.get('city'):cities[name].add(info['city'])
            counts[name]+=1
            try:
                summarize(game,entry.filename,grouped[name][info['gender']])
            except (KeyError,ValueError,TypeError,IndexError) as e:
                rejected[str(e)]+=1
    data={}
    for name,n in sorted(counts.items()):
        loc=cities[name]
        matches={geo.get(c.casefold(),'Unknown') for c in loc}
        country=next(iter(matches)) if len(matches)==1 else 'Unknown'
        data[name]=row={'Country':country, 'City':' / '.join(sorted(loc)) or 'Unknown',
                        'Venue ID':' / '.join(sorted(ids[name])) or 'Unregistered',
                        'Archive':f'{n} records · exact venue name',
                        'Missing':'Dimensions, surface, pace/spin, day/night, weather and pitch reports unavailable from delivery files'}
        if len(ids[name])>1:
            row['Country']='Unknown'
            row['Coverage']='Multiple venue IDs · withheld'
            continue
        for gender,stats_ in grouped[name].items():
            label={'male':'Men','female':'Women'}.get(gender,gender)
            row.update({f'{label} · {k}':v for k,v in report(stats_).items()})
    print(len(data),sum(counts.values()),sum(1 for v in data.values() if v['Country']!='Unknown'),rejected)
    return data


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('archive',type=Path)
    parser.add_argument('--out',type=Path,default=Path('grounds.json'))
    args=parser.parse_args()
    args.out.write_text(json.dumps(build(args.archive),ensure_ascii=False,indent=1),encoding='utf8')
