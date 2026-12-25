"""Prior-match context only. Never issue an archive identity from a name or retroactively fit a model."""
from functools import lru_cache
from collections import Counter,defaultdict
import world
# Only on a matching women's league AND the exact national team id and name seen on this account.
WOMEN={(75,'West Indies W'):'West Indies',(80,'Pakistan W'):'Pakistan',
       (73,'South Africa W'):'South Africa',(78,'India W'):'India'}
VENUE={116:'Windsor Park, Roseau',46:'Wankhede Stadium, Mumbai',64:'Eden Gardens, Kolkata',
       34:"Lord's",11:'Melbourne Cricket Ground'}

def exact_labels(f,policy=2):
    """Only reviewed IDs and matching provider text. No guesses from a team suffix or city."""
    import quality_venues
    teams=f.get('teams',[])
    ids=f.get('team_ids') or []
    labels={}
    if (len(teams)==len(ids)==2 and all(type(x) is int and x>0 for x in ids)
            and len(set(ids))==2 and f.get('gender')=='female' and f.get('league_id') in (258,261)):
        changed=[WOMEN.get((k,title),title) if policy>=2 or k in (75,80) else title for k,title in zip(ids,teams)]
        if changed!=teams and len(set(changed))==2:labels['teams']=changed
    ground=quality_venues.resolve(f)
    # The extended crosswalk is descriptive until its incremental value clears review.
    if ground['status']=='matched' and f.get('venue_id') in VENUE:
        alt=ground['venue']
        if alt!=f['venue']:labels['venue']=alt
    return labels

def model_input(m,labels):
    if not labels:return m
    z=dict(m)
    if 'teams' in labels:
        z['teams']=labels['teams']
        z['team']=z['teams'][m['teams'].index(m['team'])]
        z['name']=' vs '.join(z['teams'])
    if 'venue' in labels:z['venue']=labels['venue']
    return z
def archive_team(m,name):
    if m.get('gender')!='female' or m.get('league_id') not in (258,261):return name
    for tid,title in zip(m.get('team_ids',[]),m.get('teams',[])):
        if title==name:return WOMEN.get((tid,title),name)
    return name
@lru_cache(maxsize=64)
def _prior(team,fmt,gender,date,scope):
    # Limit raw lookups to the team's recent archive. Exact spellings only. No initial expansion.
    with world.database() as db:
        g=dict(format=fmt,gender=gender,date=date,scope=scope)
        rows=world.scoped53(db,g,"(team1=? or team2=?) and reason=''",(team,team),20)
    people=defaultdict(Counter)
    results=[]
    for game in rows:
        results.append('W' if game['result']==team else 'L' if game['result'] in (game['team1'],game['team2']) else '–')
        item=world.raw(game['id'])['info']
        for name in item.get('players',{}).get(team,[]):
            identity=item.get('registry',{}).get('people',{}).get(name)
            if identity and len(name.split())>=2:
                people[name][identity]+=1
    return results[:10],{n:next(iter(p)) for n,p in people.items() if len(p)==1 and sum(p.values())>=2}
def display(f,m,data):
    """Only offer provisional form if reviewed or scorecard-linked form is absent."""
    if f.get('gender') not in ('male','female') or not f.get('date') or not f.get('events'):return {}
    from major_research import _pair
    out={}
    scope=world.division53(m)
    if not scope:return {}
    m=dict(m,scope=scope)
    candidates={}
    roles=(('bat','Batting','scorer_batter'),('bowl','Bowling','scorer_bowler'))
    if f['status']!='Live':return {}
    for side in f['teams']:
        name=archive_team(f,side)
        results,people=_prior(name,m['format'],m['gender'],m['date'],scope)
        if results:data.setdefault('teams',{})[side]=results
        for role,key,field in roles:
            player=f.get(field)
            if not player or not people.get(player) or data.get(role):continue
            if (role=='bat')!=(f['batting_team']==side):continue
            lineup=[x for x in f.get('lineup',[]) if x['player']==player and x['team']==side and x.get('substitute') is False]
            if len(lineup)!=1:continue
            candidates[role]=people[player]
            with world.database() as db:form=world.form(db,dict(m,vid=None),people[player],role)
            if form:
                v=form[0]
                what=f"{v['r']} runs in {v['b']} balls" if role=='bat' else f"{v['wkts']} wickets in {v['legal']} balls"
                out[key]=f"Possible archive match for {player} · {what} in {v['n']} prior appearances. Unverified identity. No model input."
    if len(candidates)==2 and not data.get('pair'):
        with world.database() as db:pair=_pair(db,m,candidates['bat'],candidates['bowl'])
        if pair:out['Matchup']=f"Provisional name and team match · {pair['events']} prior deliveries, {pair['runs']} runs off the bat. Not used for prediction."
    return out
