"""CGIM. Chronological summaries on laptop, approved read-only packets on server.
No source reads in a web request and no authority to promote a fitted model.
"""
from collections import Counter,defaultdict
from datetime import date
from functools import lru_cache
import hashlib,json,math,re

REV='cgim-53.1'
STAGES=('early','middle','late')
KEYS=('attempts','runs','dots','boundaries','dismissals','legal')
VALID=re.compile('[a-f0-9]{8}')
def digest(v):
    return hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
def day(v):
    d=date.fromisoformat(v)
    if d.isoformat()!=v:raise ValueError('Date')
    return d
def months24(v):
    d=day(v)
    try:return d.replace(year=d.year-2).isoformat()
    except ValueError:return d.replace(year=d.year-2,day=28).isoformat()
def identity(f,roster):
    teams=f['teams']
    if (not isinstance(teams,(tuple,list)) or len(teams)!=2 or len(set(teams))!=2 or
          any(not isinstance(t,str) or not t.strip() for t in teams) or set(teams)!=set(roster) or
          any(len(roster[t])!=11 for t in teams) or f['format'] not in ('T20','ODI') or f['gender'] not in ('female','male')
          or not f['competition'] or not str(f['id']) or not f['id']):raise ValueError('Incomplete identity')
    day(f['date'])
    members=[k for team in teams for k in roster[team]]
    if len(set(members))!=22 or not all(VALID.fullmatch(k or '') for k in members):raise ValueError('Invalid XI')
    return digest([REV,'scope-24-v3',f.get('scope'),str(f['id']),f['date'],f['format'],f['gender'],f['competition'],f.get('vid'),
                   [[t,sorted(roster[t])] for t in sorted(teams)]])
def lineups(f,participants):
    """Never promote a probable squad or name-only correspondence to confirmed XI."""
    try:
        if not f.get('xi_confirmed') or not f.get('toss') or len(f['team_ids'])!=2:return {}
        import quality_venues
        teams=dict(zip(f['team_ids'],f['teams'],strict=True));roster={t:[] for t in teams.values()}
        for x in f['lineup']:
            if x.get('substitute') is not False:continue
            who,pid,tid=participants[str(x['player_id'])]
            if (who!=x['player'] or tid!=x['team_id'] or teams[tid]!=x['team']):return {}
            roster[teams[tid]].append(pid)
        fixture={k:f[k] for k in ('id','date','format','gender','teams')}
        fixture.update(competition=f['league'],vid=quality_venues.resolve(f).get('vid'))
        if f.get('scope') in ('Domestic','International'):fixture['scope']=f['scope']
        return dict(fixture=fixture,roster=roster,identity=identity(fixture,roster))
    except (KeyError,IndexError,TypeError,ValueError,AttributeError):return {}

def ratio(a,b):
    return round(a/b,5) if b else None
def population(rows):
    counts=Counter()
    for row in rows:counts.update(row)
    return counts
def role_summary(rows):
    c=population(r[-1] for r in rows)
    n=len(rows)
    return dict(games=n,battingGames=sum(bool(r[-1].get('balls'))for r in rows),
        bowlingGames=sum(bool(r[-1].get('attempts'))for r in rows),
        both=sum(bool(r[-1].get('balls') and r[-1].get('attempts')) for r in rows),
        runs=c['runs'],balls=c['balls'],strikeRate=ratio(c['runs']*100,c['balls']),outs=c['outs'],
        dotRate=ratio(c['dots'],c['balls']),boundaryRate=ratio(c['boundaries'],c['balls']),
        wickets=c['wickets'],legal=c['legal'],economy6=ratio(c['cost']*6,c['legal']),
        extras=c['extras'],spells=c['spells'],fieldingCredits=c.get('fieldingCredits'),
        openerShare=ratio(c['opener'],c['opener']+c['middleOrder']+c['lateOrder']),
        bowlingUsage=ratio(sum(bool(r[-1].get('attempts'))for r in rows),n))
def profile(rows,cut,venue,league):
    # Guard the input at the point of use as well as in the indexed selector.
    rows=sorted((x for x in rows if x[0]<cut and x[1]<cut),key=lambda x:(x[0],x[4]),reverse=True)
    recent=[r for r in rows if r[0]>=months24(cut)]
    weights=[(r[-1],.5**((day(cut)-day(r[0])).days/180))for r in recent]
    agg={k:sum(x.get(k,0)*w for x,w in weights)for k in ('balls','runs','cost','legal')}
    return dict(through=max((r[1] for r in rows),default=None),career=role_summary(rows),
        year=role_summary([r for r in rows if r[0][:4]==cut[:4]]),
        month24=role_summary(recent),last={str(n):role_summary(rows[:n])for n in (3,5,10,20)},
        atVenue=role_summary([r for r in rows if venue and r[2]==venue]),league=role_summary([r for r in rows if r[3]==league]),
        phase24={k:v for k,v in population(r[-1] for r in recent).items()if k.startswith((*STAGES,'behind','chase','opener','middleOrder','lateOrder'))},
        halfLife180=dict(sR=ratio(100*agg['runs'],agg['balls']),economy6=ratio(6*agg['cost'],agg['legal'])))
def matchup(counts,baseline):
    # Wilson interval for dots on legal balls. This describes past play, never a win probability.
    v=dict(zip(KEYS,counts,strict=True));n=v['legal'];total=baseline.get('legal',0)
    prior=ratio(baseline.get('dots',0),total)
    v.update(edge='Insufficient evidence',dotInterval=None,shrunkDot=None)
    if not n:return v
    z=1.96;p=v['dots']/n;k=z*z
    mid=(p+k/(2*n))/(1+k/n);delta=z*math.sqrt(p*(1-p)/n+k/(4*n*n))/(1+k/n)
    v['dotInterval']=[round(max(0,mid-delta),4),round(min(1,mid+delta),4)]
    if not total:return v
    v['shrunkDot']=round((v['dots']+prior*24)/(n+24),4)
    if n>=24 and total>=240:
        v['edge']='Bowler edge' if mid-delta>prior else 'Batter edge' if mid+delta<prior else 'Balanced'
    return v

def meetings(games,team,opponent,league,venue,season=None,target=None):
    def tally(rows):
        r=Counter(x['result'] for x in rows)
        return dict(games=len(rows),won=r[team],lost=r[opponent],tied=r['tie'],noResult=r['no result'],
                    other=sum(y for k,y in r.items() if k not in (team,opponent,'tie','no result')),
                    latest=max((x['day'] for x in rows),default=None))
    # These are exact IDs/labels only. A renamed franchise requires an approved alias link.
    both=[x for x in games if x.get('hold') not in ('source mismatch','duplicate','unresolved roster','roster conflict') and {x['team1'],x['team2']}=={team,opponent}]
    current=[x for x in both if x['league']==league]
    sides=defaultdict(list)
    for x in current:
        if not x.get('detail'):continue
        first=x['detail'][0]
        sides['defend' if first['team']==team else 'chase'].append(x)
        if target and first['score']//20==(target-1)//20:sides['same20RunBand'].append(x)
    return dict(all=tally(both),atVenue=tally([x for x in both if venue and x['venue']==venue]),
          inLeague=tally(current),season=tally([x for x in current if x['season']==season]) if season else None,
          byInnings={k:tally(v)for k,v in sides.items()})

class Book:
    """One scoped laptop cache. All lookups also require a strict per-fixture availability cutoff."""
    def __init__(self,db,fmt,gender,scope):
        import archive29
        self.db=db
        self.meta=dict(db.execute('select * from meta'))
        if self.meta.get('ready')!='1' or self.meta.get('version')!=REV:raise ValueError('Index not ready')
        self.group=fmt,gender,scope
        self.all={}
        for r in db.execute('select * from game where fmt=? and gender=? and scope=? order by day desc,id desc',self.group):
            x=dict(r);p=x.pop('summary')
            if p:x['detail']=archive29.unpack(p)['innings']
            self.all[x['id']]=x
        self.people=lru_cache(1500)(self._people)
        self.pairs=lru_cache(2048)(self._pairs)
    def _people(self,pid):
        import archive29
        rows=[]
        for key,t,blob in self.db.execute('select id,team,stats from person where pid=?',(pid,)):
            x=self.all.get(key)
            if x and not x.get('hold'):rows.append((x['day'],x['available'],x['venue'],x['league'],key,t,archive29.unpack(blob)))
        return sorted(rows,key=lambda r:(r[0],r[4]),reverse=True)
    def before(self,pid,cut,skip):
        return [r for r in self.people(pid) if r[1]<cut and r[4]!=skip]
    def _pairs(self,a,b):
        return [tuple(r) for r in self.db.execute('select id,stage,attempts,runs,dots,bounds,outs,legal from pair where bat=? and bowl=?',(a,b)) if r[0] in self.all]
    def contact(self,a,b,cut,skip,*,since=None):
        out={k:[0]*6 for k in STAGES}
        for k,f,*counts in self.pairs(a,b):
            if k==skip or self.all[k].get('hold') or self.all[k]['available']>=cut or f not in out:continue
            if since and self.all[k]['day']<since:continue
            out[f]=[x+y for x,y in zip(out[f],counts)]
        return out
    def context(self,cut,skip,venue,league):
        games=[x for x in self.all.values() if x['available']<cut and x['id']!=skip]
        priors=defaultdict(Counter)
        for x in games:
            if x.get('hold'):continue
            for row in x['detail']:
                for ph,c in row['phase'].items():
                    priors['scope',ph].update(c)
                    if x['league']==league:priors['league',ph].update(c)
                    if venue and x['venue']==venue:priors['venue',ph].update(c)
        return games,priors

def prepare(db,fixture,roster,book=None,*,display=False):
    """Build one portable, derived packet. Signing, rights, expiry and transfer are separate."""
    identity_key=identity(fixture,roster)
    cut=fixture['date'];fmt=fixture['format'];sex=fixture['gender'];skip=str(fixture['id'])
    league=fixture['competition'];venue=fixture.get('vid')
    scope=fixture.get('scope')
    if scope not in ('International','Domestic'):
        scopes=db.execute('select distinct scope from game where league=? and fmt=? and gender=? and available<?',(league,fmt,sex,cut)).fetchall()
        if len(scopes)!=1:raise ValueError('Unresolved competition')
        scope=scopes[0][0]
    if book is None:book=Book(db,fmt,sex,scope)
    if book.group!=(fmt,sex,scope):raise ValueError('Wrong cohort')
    rows,prior=book.context(cut,skip,venue,league)
    if not rows:raise ValueError('No evidence')
    from duel53 import CARD
    recent=months24(cut)
    members={};contacts={}
    left,right=fixture['teams']
    for t,o in ((left,right),(right,left)):
        for a in roster[t]:
            members[a]=profile(book.before(a,cut,skip),cut,venue,league)
            for b in roster[o]:
                pair=book.contact(a,b,cut,skip,since=recent) if isinstance(book,Book) else book.contact(a,b,cut,skip)
                contacts[a+':'+b]={ph:matchup(vals,prior['league',ph] if prior['league',ph]['legal']>=240
                                    else prior['scope',ph])for ph,vals in pair.items()}
    import circuit53
    circuit=circuit53.build(db,dict(fixture,scope=scope),members) if db is not None else None
    return dict(circuit=circuit,version=REV,identity=identity_key,sourceSet=book.meta['sourceSet'],match=skip,cutoff=cut,
        through=max(x['available'] for x in rows),scope=scope,weight=0,display=(display is True),players=members,contacts=contacts,
        windowVersion=CARD,team24={t:meetings([x for x in rows if x['day']>=recent],t,o,league,venue)['all']
                 for t,o in ((left,right),(right,left))},
        teams={t:meetings(rows,t,o,league,venue,fixture.get('season'),fixture.get('target'))
                 for t,o in ((left,right),(right,left))},
        venue={ph:dict(prior['venue',ph]) for ph in STAGES},method='Legal-ball dot pressure by phase, Wilson 95%, prior strength 24. Descriptive only.')
def validate(v,key):
    try:
        if not (v['version']==REV and v['identity']==key and v['weight']==0 and
            re.fullmatch('[a-f0-9]{64}',key) and re.fullmatch('[a-f0-9]{64}',v['sourceSet']) and
            day(v['through'])<day(v['cutoff']) and v['scope'] in ('International','Domestic')
            and len(v['contacts'])==242 and len(v['players'])==22):return False
        ids=set(v['players'])
        if any(not VALID.fullmatch(x)for x in ids):return False
        for profile in v['players'].values():
            if profile.get('through') and day(profile['through'])>=day(v['cutoff']):return False
            if set(profile['month24'])!=set(role_summary([])):return False
            if any(x is not None and (type(x) not in (float,int) or not math.isfinite(x) or x<0)for x in profile['month24'].values()):return False
        for k,phases in v['contacts'].items():
            a,b=k.split(':')
            if a not in ids or b not in ids or a==b or set(phases)!=set(STAGES):return False
            for q in phases.values():
                if any(type(q[name])!=int or q[name]<0 for name in KEYS):return False
                if q['legal']>q['attempts'] or q['dots']>q['legal'] or q['dismissals']>q['attempts'] or q['boundaries']>q['attempts']:return False
                if q['dotInterval'] is not None and not (len(q['dotInterval'])==2 and 0<=q['dotInterval'][0]<=q['dotInterval'][1]<=1):return False
                if q['edge'] not in ('Insufficient evidence','Bowler edge','Batter edge','Balanced'):return False
        return True
    except (ValueError,KeyError,TypeError,AttributeError):return False
PARTIAL_XI='Confirmed toss and 22 mapped players required'
def missing(reason):
    return dict(status='Withheld',why=[reason],weight=0)
def _live(m,s,frame=None,xi=(),balls=()):
    if not frame:return missing('Historical replay without confirmed match packet')
    try:
        x=frame.get('matrixXi53') or {}
        if not x:return missing(PARTIAL_XI)
        f=x['fixture'];r=x['roster'];key=identity(f,r)
        if (key!=x['identity'] or any(f[k]!=m[k] for k in ('date','format','gender','competition')) or
             (frame.get('fixture_id') is not None and str(frame['fixture_id'])!=str(f['id'])) or
             s['team'] not in r or s['opponent'] not in r or set(xi)!=set(r[s['team']])):return missing('Teams changed')
        import transfer53
        packet=transfer53.read_matrix(key)
        if not packet or not validate(packet,key):return dict(missing('Approved profile pending'),awaiting=key)
        if set(packet['players'])!={uid for ids in r.values() for uid in ids}:return missing('Player list changed')
        if packet.get('display') is not True:return missing('Historical summaries restricted')
        if packet['cutoff']!=m['date'] or packet['match']!=str(f['id']) or packet['scope']!=s['reference']['group'].split('/')[-1]:
            return missing('Profile mismatch')
        a,z,b=s['pair']
        if s['team']==s['opponent'] or a not in r[s['team']] or b not in r[s['opponent']] or (z and (z==a or z not in r[s['team']])):return missing('Awaiting next confirmed pair')
        v=packet['contacts'][a+':'+b][s['phase']]
        import duel53
        detail=duel53.live_detail(packet,a,z,b,s['phase'],s['team'],s['opponent'],r,balls)
        if not detail:return missing('Profile window needs refresh')
        import circuit53
        import player54
        detail['people54']=player54.links(a,b,m['date'],m['format'],m['gender'],packet['scope'],f.get('vid'),z)
        player54.stage_pairs(f,r,packet['scope'],f.get('vid'),'current',(a,b))
        detail['circuit']=circuit53.project(packet.get('circuit'),a,b,dict(f,scope=packet['scope']))
        return dict(v,**detail,status='Descriptive',packetKey=key,weight=0,cutoff=m['date'],through=packet['through'],
            phase=s['phase'],xiPairs=len(packet['contacts']),source=packet['sourceSet'],windowMonths=24,
            striker24=packet['players'][a]['month24'],bowler24=packet['players'][b]['month24'],remaining=s.get('quota'))
    except (ImportError,OSError,TypeError,AttributeError,KeyError,IndexError,ValueError):return missing('Profile unavailable')

def public(v,state=None):
    if v and state and v.get('status')=='Withheld' and v.get('awaiting'):
        try:
            import transfer53
            x=transfer53.pending_roster(v['awaiting'])
            if not x:return
            # Display-only projection on the immutable issued roles. Never republish or rescore.
            result=_live(x['fixture'],state,{'matrixXi53':x},x['roster'][state['team']])
            if result.get('status')!='Descriptive':return
            v=dict(result,lateContext=True)
        except Exception:return
    if not v or v.get('status')!='Descriptive':return None
    if v.get('packetKey'):
        try:
            import transfer53
            p=transfer53.read_matrix(v['packetKey'])
            if not p or not p['display'] or p['sourceSet']!=v['source']:return None
        except Exception:return None
    return {k:v.get(k) for k in ('status','edge','why','attempts','runs','dots','boundaries','dismissals',
        'legal','cutoff','through','phase','xiPairs','weight','dotInterval','remaining','windowMonths','striker24','bowler24',
        'direct','strikerForm','bowlerForm','partnerAttempts','options','card','teamGames','rivalry','lateContext','circuit','people54')}

# Local operator diagnostics, never the source of downstream access or results.
import threading,time
_lock=threading.Lock()
_counts=Counter()
_last={}
def live(m,s,frame=None,xi=(),balls=()):
    try:v=_live(m,s,frame,xi,balls)
    except Exception:v=missing('Profile check failed')
    if frame:
        with _lock:
            _counts[v['status']]+=1
            _last.clear()
            _last.update({k:v.get(k) for k in ('status','cutoff','through','phase','xiPairs','edge','attempts','why')})
            _last['checked']=time.time()
    return v
def status():
    with _lock:
        return dict(version=REV,sinceRestart=dict(_counts),last=dict(_last) or None,weight=0,
            mode='Historical matchup, descriptive only',requires='Both XIs, verified toss, approved and in-date signed packet')
