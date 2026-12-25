"""Public descriptive evidence, detached from the champion and the settlement ledger.

Only the bounded, signed-in Cricsheet tour uses local indexed archive lookups.
The live route takes approved compact summaries from matrix53. It never falls
back to replay evidence on a permissions failure.
"""
from collections import Counter
from functools import lru_cache
import matrix53 as mx

CARD='cgim-53.2'
WINDOWS=('3','5','10','20')

def combine(rows):
    totals=Counter()
    for r in rows:totals.update({k:r[k] for k in mx.KEYS if k in r})
    return {k:totals[k] for k in mx.KEYS}

def rates(v):
    # Never use attempts or legal balls as balls faced when wides/no-balls could differ.
    n=v['attempts'];legal=v['legal'];face=v.get('balls',n if n==legal else None)
    return dict(attempts=n,legal=legal,runs=v['runs'],dots=v['dots'],boundaries=v['boundaries'],
                dismissals=v['dismissals'],balls=face,strikeRate=mx.ratio(v['runs']*100,face),
                economy6=mx.ratio(v['cost']*6,legal) if 'cost' in v else None,
                dotRate=mx.ratio(v['dots'],legal),boundaryRate=mx.ratio(v['boundaries'],n),
                dismissalRate=mx.ratio(v['dismissals'],n))

def compact(profile):
    def take(row):
        fields=('games','balls','runs','wickets','legal','strikeRate','economy6','both','bowlingGames','battingGames','fieldingCredits','openerShare','bowlingUsage')
        return {k:row[k] for k in fields if k in row and (row[k] is None or
                type(row[k]) in (int,float) and 0<=row[k]<1e8)}
    return dict(career=take(profile.get('career',{})),last={k:take(profile['last'][k]) for k in WINDOWS},venue=take(profile['atVenue']),
                league=take(profile['league']),year=take(profile.get('year',{})),through=profile['through'])

def rivalry(p,team):
    r=p.get('teams',{}).get(team,{})
    out={}
    for label,row in [(k,r.get(k))for k in ('all','inLeague','atVenue','season')]+[
            (k,r.get('byInnings',{}).get(k)) for k in ('chase','defend','same20RunBand')]:
        if not row:continue
        terms=['games','won','lost','tied','noResult','other']
        if (all(type(row.get(k)) is int and 0<=row[k]<=100000 for k in terms) and
            sum(row[k] for k in terms[1:])==row['games'] and row['games']):
            out[label]={k:row[k]for k in terms}
    return out

def why(v,phase,same):
    if not v['attempts']:
        return ['No direct attempts found in the eligible 24-month sample.',
                'Recent form below is player history only.']
    return [f"{v['runs']} runs off the bat and {v['boundaries']} boundaries in {v['attempts']} attempts.",
            (f"{same['dots']} dots in {same['legal']} legal balls in the {phase} phase."
              if same['legal'] else 'No comparable legal ball in this phase.')]

def live_detail(p,a,z,b,phase,team,opponent,roster,balls):
    """Called only after packet identity, display and expiry checks. No player IDs leave here."""
    if p.get('windowVersion')!=CARD:return {}
    rows=p['contacts'][a+':'+b]
    direct=rates(combine(rows.values()))
    stock=p['players']
    # Only players already on the field, in this innings. Do not predict the next bowler.
    options={}
    for event in balls:
        pid=event.get('bowler_id')
        if pid!=b and pid in roster[opponent] and event.get('bowler'):
            options[pid]=str(event['bowler'])[:72]
    alternatives=[dict(name=name,attempts=combine(p['contacts'][a+':'+k].values())['attempts'])
                  for k,name in list(options.items())[-3:]]
    return dict(card=CARD,direct=direct,why=why(direct,phase,rows[phase]),
                strikerForm=compact(stock[a]),bowlerForm=compact(stock[b]),
                partnerAttempts=combine(p['contacts'][z+':'+b].values())['attempts'] if z in roster[team] else None,
                options=alternatives,rivalry=rivalry(p,team),teamGames=p.get('team24',{}).get(team,{}).get('games'))

@lru_cache(96)
def _eligible(key,scope):
    import pulse_profiles38 as pf
    fmt,sex,cut,skip,role,identity=key
    if role not in ('person','pair','team'):return ()
    seen=set();result=[]
    for v in pf.fetch(key+(scope,)):
        if (v['scope']!=scope or v['gender']!=sex or v['fmt']!=fmt or v['id']==skip or
            max(v['day'],v['available'],v['end'])>=cut or v['sig'] in seen):continue
        if role=='pair' and v['day']<mx.months24(cut):continue
        seen.add(v['sig'])
        # Keep only the needed subject, never a second cache of all 22 players.
        if role=='pair':
            stem=':'.join(identity)+':'
            v=dict(day=v['day'],duels={k:d for k,d in v.get('duels',{}).items() if k.startswith(stem)})
        elif role=='person':
            v=dict(v,players={identity:v['players'][identity]} if identity in v['players'] else {},
                   names={identity:v['names'].get(identity)},duels={},
                   pairs={k:d for k,d in v['pairs'].items() if k.startswith(identity+':')})
        else:v=dict(v,names={},players={},pairs={},duels={})
        result.append(v)
    return tuple(result)

def reader(m):
    return lambda key: list(_eligible(key[:6],m['scope']))

def person(m,pid,venue):
    import pulse_profiles38 as pf
    rows=[]
    for v in reader(m)(pf.subject(m,pid,'person')):
        stats=v['players'].get(pid)
        if stats is None:continue
        c=Counter(stats)
        c['attempts']=c['deliveries'];c['cost']=c['conceded'];c['wickets']=c['taken']
        rows.append((v['day'],v['available'],v['venue'],v['competition'],v['id'],None,c))
    return mx.profile(rows,m['date'],venue,m['competition'])

def meetings(m,a,b):
    import pulse_profiles38 as pf
    byphase={k:Counter() for k in mx.STAGES};dates=[]
    for v in reader(m)(pf.subject(m,(a,b),'pair')):
        for ph,row in byphase.items():
            r=v.get('duels',{}).get(a+':'+b+':'+ph)
            if r:
                row.update(r);dates.append(v['day'])
    return byphase,dates

def replay(m,balls,s):
    import tour47,world
    if str(m['match_id']) not in tour47.GAMES or m.get('indexed') is not True or not balls:return
    a,z,b=s['pair'];phase=s['phase'];cut=m['date']
    if not all((a,b)) or a==b or not all(mx.VALID.fullmatch(uid) for uid in (a,b)):return
    if m['scope'] not in ('Domestic','International') or s['reference']['group']!='/'.join((m['format'],m['gender'],m['scope'])):return
    venue=world.game(str(m['match_id']))['vid']
    batter=person(m,a,venue);bowler=person(m,b,venue)
    phases,dates=meetings(m,a,b)
    row=phases[phase];direct=rates(sum(phases.values(),Counter()))
    phase_rate=mx.matchup([row[k] for k in mx.KEYS],{})
    partner=sum(t['attempts'] for t in meetings(m,z,b)[0].values()) if z and z not in (a,b) else None
    options={x['bowler_id']:x['bowler'] for x in balls if x.get('bowler_id') and x.get('bowler') and x['bowler_id']!=b}
    alternatives=[dict(name=name,attempts=sum(r['attempts'] for r in meetings(m,a,k)[0].values()))
                  for k,name in list(options.items())[-3:]]
    import circuit53
    circuit=circuit53.replay(str(m['match_id']),a,b)
    import player54
    return dict(phase_rate,people54=player54.links(a,b,cut,m['format'],m['gender'],m['scope'],venue,z),division=m['scope'],circuit=circuit,status='Descriptive',card=CARD,cutoff=cut,phase=phase,weight=0,
                striker24=batter['month24'],bowler24=bowler['month24'],
                strikerForm=compact(batter),bowlerForm=compact(bowler),windowMonths=24,
                edge='Limited sample' if direct['legal']<24 else 'Historical sample',
                direct=direct,why=why(direct,phase,row),options=alternatives,
                through=max(dates,default=None),first=min(dates,default=None),partnerAttempts=partner)
