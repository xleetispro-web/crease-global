"""Shared, read-only projections from two sparse player records. No new registry or inferred current pair."""
from collections import Counter,defaultdict
import hashlib
import math

FIELDS=('attempts','runs','balls','legal','dots','boundaries','dismissals','bowlerExtras','allExtras')
RULE=('Selected circuit, prior 24 months. At least 36 legal balls in 6 games. '
      'Compare runs per ball faced with each player against others in the same phase and innings. '
      'At least 120 comparison balls per player and 18 per matched stratum. '
      'Both approximate match-cluster intervals must clear 10 runs per 100 balls in the same direction. '
      'A conflicting dismissal pattern holds the edge.')

def events(rows,role,other,phase=None,exclude=False):
    for g,team,opp,detail in rows:
        for ix,counts,parts,pairs in detail:
            for key,values in pairs.items():
                if not key.startswith(role):continue
                oid,part=key[1:].split('|',1)
                if (oid==other)==exclude or (phase and phase!=part):continue
                yield g,ix,part,values


def stats(records):
    counter=Counter()
    dates=[];fixtures=set();grounds=set()
    for game,ix,stage,values in records:
        dates.append(game[0])
        fixtures.add(id(game))
        if game[7]:grounds.add(game[7])
        counter.update(dict(zip(FIELDS,values,strict=True)))
    d={name:counter[name] for name in FIELDS}
    d.update(first=min(dates,default=None),last=max(dates,default=None),games=len(fixtures),grounds=len(grounds))
    for dest,num,den in [('dotRate','dots','legal'),('boundaryRate','boundaries','balls'),('sr','runs','balls')]:
        d[dest]=round(100*d[num]/d[den],2) if d[den] else None
    return d


def contrast(pair,base):
    """Direct-minus-standardized-reference strike rate and a conservative, match-cluster bound.

    The direct sample's innings/phase mix defines the stratum weights. We condition
    on that mix. Use one influence per game across all strata and both samples.
    No ball-level independence assumption or estimated probability of an advantage.
    """
    strata=Counter((ix,part) for g,ix,part,v in pair)
    refs=[(g,i,p,v) for g,i,p,v in base if (i,p) in strata]
    support=stats(refs)
    if support['balls']<120 or support['games']<10:return None
    def by_stage(items):
        d=defaultdict(Counter)
        for g,i,p,v in items:
            d[i,p].update(dict(balls=v[2],runs=v[1],outs=v[6]))
        return d
    a,b=by_stage(pair),by_stage(refs)
    if any(not a[k]['balls'] or b[k]['balls']<18 for k in a):return None
    # Windows include no-balls in balls faced, and no wides in the denominator.
    n=sum(v['balls'] for v in a.values())
    def effect(key):
        return sum(a[k][key]-a[k]['balls']*b[k][key]/b[k]['balls'] for k in a)/n
    mu=effect('runs')
    influence=Counter()
    for rows,d,sign in ((pair,a,1),(refs,b,-1)):
        for g,i,p,v in rows:
            k=i,p
            r=d[k]['runs']/d[k]['balls']
            influence[id(g)]+=sign*a[k]['balls']/n*(v[1]-v[2]*r)/d[k]['balls']
    size=len({id(g) for g,_,_,_ in pair})
    # Use 2.58 rather than a large-sample 1.96. Six games give only five degrees of freedom.
    half=2.58*math.sqrt(sum(z*z for z in influence.values())*size/(size-1))
    if not math.isfinite(half) or half<=0:return None
    return dict(comparisonBalls=support['balls'],comparisonGames=support['games'],
                gap=round(100*mu,2),low=round(100*(mu-half),2),high=round(100*(mu+half),2),
                dismissalGap=round(100*effect('outs'),2))


def assess(pair,bat,bowl,a,b,phase):
    sample=stats(pair)
    out=dict(label='Limited evidence',criteria=RULE,games=sample['games'],legal=sample['legal'],
             reason='Need 36 legal balls in at least 6 games in this circuit over 24 months.',
             weight=0)
    if sample['legal']<36 or sample['games']<6:return out
    one=contrast(pair,events(bat,'B',b,phase,True))
    two=contrast(pair,events(bowl,'O',a,phase,True))
    if not one or not two:
        out['reason']='Too few comparable innings and phase samples for both players.'
        return out
    out.update(batterReference=one,bowlerReference=two)
    if all(z['low']>10 and z['dismissalGap']<=0 for z in (one,two)):
        out.update(label='Batter edge',reason='Scored faster than both matched references without more credited dismissals.')
    elif all(z['high']< -10 and z['dismissalGap']>=0 for z in (one,two)):
        out.update(label='Bowler edge',reason='Scored slower than both matched references without fewer credited dismissals.')
    elif all(z['low']>=-10 and z['high']<=10 and abs(z['dismissalGap'])<=1 for z in (one,two)):
        out.update(label='Balanced',reason='Both intervals lie within 10 runs per 100 balls and dismissal rates are similar.')
    else:
        out['reason']='Uncertainty or differing dismissal and scoring patterns prevent an edge label.'
    return out


# Only verified display-name equivalents. Never infer a league from country, venue or lineup.
SHORT_LEAGUE={
    'male':{'bbl':'Big Bash League','ipl':'Indian Premier League','psl':'Pakistan Super League',
            'cpl':'Caribbean Premier League','ilt20':'International League T20','smat':'Syed Mushtaq Ali Trophy',
            'mlc':'Major League Cricket'},
    'female':{'wbbl':"Women's Big Bash League",'wpl':"Women's Premier League",'wcpl':"Women's Caribbean Premier League"}}

def league_matches(label,current,fmt,gender,scope):
    if not label or not current:return False
    supplied=current.strip().replace('’',"'").casefold()
    archive=label.strip().replace('’',"'").casefold()
    if archive==supplied:return True
    if fmt!='T20' or scope!='Domestic':return False
    return SHORT_LEAGUE.get(gender,{}).get(supplied,'').casefold()==archive

def build(bat,bowl,a,b,group,cut,lo12,lo24,ground=None,phase=None,current=None):
    fmt,gender,scope=group
    # Historical display only. Only like-for-like format and gender are comparable.
    bat=[r for r in bat if r[0][2:4]==[fmt,gender] and r[0][4] in ('Domestic','International')]
    bowl=[r for r in bowl if r[0][2:5]==group]
    pairs=list(events(bat,'B',b,phase))
    selected=[r for r in pairs if r[0][4]==scope]
    restricted=lambda rows:[r for r in rows if r[0][4]==scope and r[0][0]>=lo24]
    recent=restricted(selected)
    edge=assess(recent,restricted(bat),restricted(bowl),a,b,phase)
    at=[];away=[];leagues=defaultdict(list);phases=defaultdict(list);innings=defaultdict(list)
    for record in pairs:
        g,ix,stage,_=record
        leagues[g[4],g[5],g[6]].append(record)
        phases[stage].append(record)
        innings[ix].append(record)
        if ground and g[7]:
            same=hashlib.sha256(('ground:'+str(g[7])).encode()).hexdigest()[:12]==ground
            (at if same else away).append(record)
    active=[r for r in selected if league_matches(r[0][5],current,fmt,gender,scope)]
    return dict(format=fmt,gender=gender,before=cut,scope=scope,weight=0,edge=edge,
        overall=stats(pairs),selected=stats(selected),selected24=stats(recent),
        domestic=stats(r for r in pairs if r[0][4]=='Domestic'),
        international=stats(r for r in pairs if r[0][4]=='International'),
        year12=stats(r for r in pairs if r[0][0]>=lo12),
        year24=stats(r for r in pairs if r[0][0]>=lo24),
        older=stats(r for r in pairs if r[0][0]<lo24),
        atGround=stats(at) if ground else None,otherGrounds=stats(away) if ground else None,
        currentLeague=dict(stats(active),league=active[0][0][5]) if active else None,
        leagues=[dict(stats(v),scope=s,league=l,season=y) for (s,l,y),v in leagues.items()],
        phases=[dict(stats(v),phase=k) for k,v in phases.items()],
        innings=[dict(stats(v),innings=k) for k,v in sorted(innings.items())])

def other_at_ground(rows,role,peer,ground,phase):
    if not ground:return
    def at(row):
        return row[0][7] and hashlib.sha256(('ground:'+str(row[0][7])).encode()).hexdigest()[:12]==ground
    s=stats(events((row for row in rows if at(row)),role,peer,phase,True))
    if s['attempts']:return s


def other_style(rows,bowler,phase,styles,evidence):
    if not evidence:return
    peers={k for k,v in styles.items() if k!=bowler and v[0]==evidence['style']}
    matches=[];seen=set()
    for g,team,opp,details in rows:
        for ix,s,stages,pairs in details:
            for key,vals in pairs.items():
                person,part=key[1:].split('|',1)
                if key[0]=='B' and person in peers and (not phase or phase==part):
                    seen.add(person)
                    matches.append((g,ix,part,vals))
    if seen:
        return dict(stats(matches),style=evidence['style'],bowlers=len(seen),seen=evidence['seen'])
