"""As-of, same-player evidence across T20 competitions. Laptop builder.

One canonical ID follows a player across clubs. Each competition has its own
denominator. International and franchise evidence never become a pooled prior.
Only descriptive statistics are projected, never source records or personal IDs.
"""
from collections import Counter,defaultdict
import matrix53 as mx

VERSION='circuit-53.1'
def group(scope,league,fmt):
    if scope=='International':return 'T20I' if fmt=='T20' else fmt+' international'
    return league or 'Unnamed domestic competition'

def build(db,fixture,players):
    """Use indexed player/pair ranges. Never scan deliveries on the server."""
    import archive29
    ids=set(players)
    if not ids or len(ids)>32 or not all(mx.VALID.fullmatch(pid or '') for pid in ids):raise ValueError('Canonical IDs')
    scope=fixture.get('scope')
    if scope not in ('Domestic','International'):raise ValueError('Unverified competition scope')
    if fixture['gender'] not in ('male','female') or fixture['format'] not in ('T20','ODI'):raise ValueError('Cohort')
    cut=fixture['date'];recent=mx.months24(cut);venue=fixture.get('vid')
    fields=(fixture['gender'],fixture['format'],str(fixture['id']),cut,cut,scope)
    clause="""g.gender=? and g.fmt=? and g.id<>? and g.available<? and g.day<? and g.hold=''
        and g.scope=?"""
    players={};pairs={}
    for pid in sorted(ids):
        grouped=defaultdict(list)
        for r in db.execute("""select p.stats,g.day,g.scope,g.league,g.venue,g.available,g.id
            from person p cross join game g on g.id=p.id where p.pid=? and """+clause+
            ' order by g.day desc,g.id desc',(pid,*fields)):
            stats=archive29.unpack(r[0])
            grouped[group(r[2],r[3],fixture['format'])].append((r[1],r[5],r[4],r[3],r[6],None,stats))
        def brief(rows):
            d=mx.role_summary(rows)
            return {k:d[k] for k in ('games','battingGames','bowlingGames','runs','balls','legal','wickets','economy6','strikeRate','both')}
        players[pid]={k:dict(total=brief(rows),ground=brief([r for r in rows if r[2]==venue]) if venue else None,
                            last=rows[0][0]) for k,rows in grouped.items()}
        # Directional pairs. Illegal attempts are distinct. Store league-specific counts.
        buckets=defaultdict(lambda:defaultdict(lambda:defaultdict(Counter)))
        for r in db.execute("""select p.bowl,g.day,g.scope,g.league,g.venue,p.attempts,p.runs,p.dots,p.bounds,p.outs,p.legal
             from pair p cross join game g on g.id=p.id where p.bat=? and """+clause,(pid,*fields)):
            if r[0] not in ids:continue
            league=group(r[2],r[3],fixture['format'])
            dest=buckets[pid+':'+r[0]][league]
            row=dict(zip(mx.KEYS,r[5:],strict=True))
            dest['total'].update(row)
            if r[1]>=recent:dest['recent'].update(row)
            if venue and r[4]==venue:dest['ground'].update(row)
        for key,entries in buckets.items():
            pairs[key]={k:dict(v) for k,v in sorted(entries.items())}
    return dict(version=VERSION,scope=scope,cutoff=cut,fixture=str(fixture['id']),format=fixture['format'],gender=fixture['gender'],
                venue=venue,players=players,pairs=pairs)

def numeric(v,names):
    if not isinstance(v,dict):return None
    return {k:v[k] for k in names if type(v.get(k)) in (int,float) and 0<=v[k]<10000000}

def project(c,a,b,fixture):
    """Separate by scope even for the same player. Require the current verified ground."""
    if (not c or c.get('version')!=VERSION or fixture.get('scope') not in ('Domestic','International')
        or fixture['scope']!=c.get('scope')):return
    if any(c.get(k)!=v for k,v in dict(format=fixture['format'],gender=fixture['gender'],fixture=str(fixture['id']),
        venue=fixture.get('vid'),cutoff=fixture['date']).items()):return
    here=group(fixture.get('scope'),fixture['competition'],fixture['format'])
    def order(item):
        k,row=item
        return (k!=here,not bool(row.get('ground') and row['ground'].get('games',0)),k!='T20I',k)
    def player(pid):
        names=('games','battingGames','bowlingGames','runs','balls','legal','wickets','economy6','strikeRate','both')
        return [dict(league=str(k)[:100],current=k==here,total=numeric(row.get('total'),names),
                    ground=numeric(row.get('ground'),names) if c['venue'] else None)
                for k,row in sorted(c['players'].get(pid,{}).items(),key=order)]
    def pair(row):
        return {k:numeric(row.get(k),mx.KEYS) for k in ('total','recent','ground') if k!='ground' or c['venue']}
    return dict(version=VERSION,format=c['format'],division=c['scope'],scope=here,groundMatched=bool(c['venue']),
       batter=player(a),bowler=player(b),duels=[dict(league=str(k)[:100],**pair(v))
       for k,v in sorted(c['pairs'].get(a+':'+b,{}).items(),key=order)])

def export(db,path):
    """Build an optional private sidecar for the fixed, verified open replay catalogue only."""
    import json,tour47,world,open_results40 as ar
    ar.files()
    if dict(db.execute('select * from meta')).get('ready')!='1':raise ValueError('Profile index incomplete')
    books={}
    for k in tour47.GAMES:
        g=world.game(k)
        identities=set()
        for inn in (1,2):
            # The lookup key set cannot affect a prediction. Only prefix participants are projected.
            for event in world.replay(k,inn)['balls']:
                identities.update(event[t+'_id'] for t in ('batter','non_striker','bowler'))
        books[k]=build(db,g,identities)
    data=json.dumps(dict(index=ar.INDEX,balls=ar.BALLS,books=books),ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
    if len(data)>2_000_000:raise ValueError('Replay profile size')
    with path.open('xb') as f:f.write(data)
    import hashlib
    return dict(size=len(data),sha=hashlib.sha256(data).hexdigest(),fixtures=len(books))


# The aggregate object has a separate integrity pin. No downloads, executable
# payload, public licence change or access to the laptop research index here.
from functools import lru_cache
CATALOGUE='930c4c247533f7de19c9a6092767061da005faba17cf37e302bf17b108ae0948'
@lru_cache(1)
def catalogue(stamp):
    import json,hashlib,open_results40 as ar
    path,size,_,_=stamp
    if size>2_000_000 or path.stat().st_nlink!=1:return {}
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=CATALOGUE:return {}
    obj=json.loads(raw)
    if obj.get('index')!=ar.INDEX or obj.get('balls')!=ar.BALLS:return {}
    return obj['books']

def replay(k,a,b):
    import open_results40 as ar,world
    try:
        return project(catalogue(ar.stamp('open53B.cgim')).get(k),a,b,world.game(k))
    except (ValueError,OSError,KeyError,TypeError):return None
