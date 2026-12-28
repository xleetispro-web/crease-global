"""One immutable prefix for baseline and shadow calls. Never read a later delivery."""
from collections import Counter,defaultdict
import json,math,re
import engine_rules as rules,engine_global as eg,quality_players as people,quality_venues as ground
import major_history, world
from functools import lru_cache
VERSION='major-state-2'
CATALOG={(5,'Big Bash League','T20','male'):'BBL',(13,'T20 Blast','T20','male'):'NTB',
 (428,"T20 Blast Women's",'T20','female'):'WTB',(3,'Twenty20 International','T20','male'):'T20',
 (258,'Twenty20 International Women','T20','female'):'T20',(261,'One Day International Women','ODI','female'):'ODI'}
def overs(v,unit=6):
    if type(v) not in (str,int,float) or not re.fullmatch(r'\d{1,4}(?:\.\d)?',str(v)):return None
    a,_,b=str(v).partition('.')
    return int(a)*unit+int(b or 0) if int(b or 0)<unit else None
def rule(f,n):
    fmt=f.get('format');cfg=rules.LIMITS.get(fmt)
    comp=CATALOG.get((f.get('league_id'),f.get('league'),fmt,f.get('gender')))
    rev=bool(f.get('revised') or f.get('rpc_target') or f.get('rpc_overs'))
    standard=dict(scope='Format only',version='regulation-v2',competition=comp,unit=cfg[1] if cfg else 6,
        limit=cfg[0] if cfg and not rev else None,restrictions='Unknown',revised=rev,cap=None,ball_age=None,ball_type=None)
    if cfg and rev:
        short=overs(f.get('rpc_overs'),cfg[1])
        if short and short<=cfg[0]:standard['limit']=short
        standard.update(scope='Provider revision only',restrictions='Unknown after revision')
    elif cfg:
        standard['cap']=cfg[0]//5
        if f.get('date','')>='2026-01-01' and comp in ('T20','ODI'):
            standard.update(scope='ICC standard '+fmt+' · 2026',restrictions=('Powerplay' if n<cfg[2] else
                'ODI overs 11–40' if fmt=='ODI' and n<240 else 'ODI overs 41–50' if fmt=='ODI' else 'Post-powerplay'))
        elif comp=='BBL' and f.get('date','')>='2025-12-01':
            standard.update(scope='BBL regulation',restrictions='Initial four overs' if n<24 else 'Power Surge status unknown')
        elif fmt=='Hundred':
            standard.update(scope='Hundred · five-ball sets',restrictions='Powerplay' if n<25 else 'Post-powerplay')
    return standard
def capture(f):
    balls=f.get('events') or [];periods=f.get('periods') or []
    p=next((p for p in reversed(periods) if p.get('innings')==f.get('innings')),periods[-1] if periods else {})
    n=sum(int(b['legal']) for b in balls) if balls else overs(p.get('overs'),5 if f.get('format')=='Hundred' else 6)
    rulebook=rule(f,n or 0)
    score=sum(b['runs'] for b in balls) if balls else p.get('runs')
    loss=sum(int(b['wicket']) for b in balls) if balls else p.get('wickets')
    unit=rulebook['unit'];lim=rulebook['limit']
    left=lim-n if n is not None and lim is not None and n<=lim else None
    target=f.get('target')
    if rulebook['revised']:
        raw=str(f.get('rpc_target') or '')
        target=int(raw) if raw.isdigit() and 0<int(raw)<2000 and f.get('innings')==2 else None
    need=max(0,target-score) if target and score is not None else None
    free=False;stand=0;by=Counter();order=[];lead=None
    for b in balls:
        free=bool(b.get('noball') or (free and not b['legal']))
        stand=0 if b['wicket'] else stand+b['runs']
        if b.get('bowler'):by[b['bowler']]+=int(b['legal'])
        if b.get('batter') and b['batter'] not in order:order.append(b['batter'])
    if f.get('format') in ('Test','First-class','First Class','First class','FC') and periods and f.get('batting_team') in (f.get('teams') or []):
        if all(t.get('team') in f['teams'] and type(t.get('runs')) is int for t in periods):
            lead=sum(t['runs']*(1 if t['team']==f['batting_team'] else -1) for t in periods)
    terminal=f.get('status')=='Completed' or left==0 or need==0 or loss==10
    cap=rulebook['cap']
    players=f.get('lineup') or []
    def style(name,key):
        opts={x.get(key) for x in players if x.get('player')==name and x.get('substitute') is False}
        return next(iter(opts)) if len(opts)==1 else None
    coherent=bool(balls and f.get('consistent') and (not p or (
               p.get('runs')==score and p.get('wickets')==loss and n==overs(p.get('overs'),unit))))
    state=dict(version=VERSION,fixture=f.get('id'),format=f.get('format'),category=f.get('gender'),
        season=f.get('season') or f.get('season_id'),competition=f.get('league'),innings=f.get('innings'),
        ground=f.get('venue'),batting=f.get('batting_team'),teams=f.get('teams'),fielding=next((x for x in f.get('teams',[]) if x!=f.get('batting_team')),None) if f.get('batting_team') else None,
        score=score,wickets=loss,legal=n,unit=unit,remaining=left,target=target,required=need,
        current_rate=score*unit/n if n and score is not None else None,required_rate=need*unit/left if left and need is not None else None,
        free_hit=free if balls and lim else None,stand=stand if balls else None,order=order,terminal=terminal,
        xi=bool(f.get('xi_confirmed')),striker=f.get('scorer_batter') if not terminal else None,
        bowler=f.get('scorer_bowler') if not terminal else None,non_striker=None,
        rules=rulebook,lead=lead,follow_on=f.get('follow_on'),status=f.get('provider_status'),
        time_left=None,super_over=f.get('super_over'),provider_revision=f.get('revision',0),complete=coherent,
        used=dict(by),quota_remaining={k:cap-v for k,v in by.items()} if cap and all(v<=cap for v in by.values()) else {},
        prefix=people.digest([f.get('delivery_ids',[]),balls]),attempts=people.digest(balls),
        lineup_digest=people.digest(sorted(players,key=lambda x:str(x.get('player_id')))))
    if not terminal and balls and lim:
        a=balls[-1];bowlers={x['player_id']:x.get('player') for x in players if x.get('substitute') is False}
        ids=f.get('last_roles') or []
        partner=bowlers.get(ids[1]) if len(ids)==3 and bowlers.get(ids[0])==a.get('batter') and not a['wicket'] else None
        if partner and not any(x.get('team')==f.get('batting_team') and x.get('player')==partner for x in players):partner=None
        x,z,y=rules.next_pair(dict(a,batter_id=a.get('batter'),non_striker_id=partner,bowler_id=a.get('bowler')),n,rules.rules(f['format']))
        state.update(striker=x,non_striker=z,bowler=y)
    state['hand']=style(state['striker'],'battingstyle');state['style']=style(state['bowler'],'bowlingstyle')
    if state['xi'] and state['fielding']:
        present=[x.get('player') for x in players if x.get('team')==state['fielding'] and x.get('substitute') is False]
        if len(set(present))==len(present)==11 and all(present):state['fielding_xi']=sorted(present)
    state['id']=people.digest(state)
    state.update(received=f.get('received'),stamp=f.get('stamp'),occurred=f.get('event_time'))
    return state

def bind(m,balls,frame):
    """Refuse mixing targets or an innings across the engine, rolling, and match routes."""
    if (frame['attempts']!=people.digest(balls) or frame['score']!=sum(b['runs'] for b in balls) or frame['legal']!=sum(b['legal'] for b in balls)
        or m['teams']!=frame['teams'] or m['gender']!=frame['category'] or m['competition']!=frame['competition'] or m['venue']!=frame['ground']
        or frame['wickets']!=sum(b['wicket'] for b in balls) or m['target']!=frame['target']
        or m['format']!=frame['format'] or m['number']!=frame['innings'] or m['team']!=frame['batting']
        or frame['terminal'] or frame['rules']['revised'] or frame['super_over']):
        raise ValueError('Match state changed')
    return dict(m,target=frame['target'],gender=frame['category'],format=frame['format'],number=frame['innings'],
                team=frame['batting'],competition=frame['competition'],venue=frame['ground'],state_id=frame['id'])

def mapped(f,frame,record):
    import major_research as sm
    m=bind(sm._frame(f),f['events'],frame);key=sm._key(f['id'],m['number'])
    roster=people.roster(f);by={name:aid for name,aid,_ in roster.values()}
    owner=world.reviewed_people(key,m)
    original=f['events']
    reviewed=bool(owner)
    reverse={value:name for name,value in owner.items()}
    conflict=any(owner.get(name,uid)!=uid or reverse.get(uid,name)!=name for name,uid in by.items())
    by=dict(owner) if conflict else {**by,**owner}
    balls=[];bat_seen=set()
    for raw in original:
        a=dict(raw)
        if by:
            candidate={k+'_id':by[a[k]] for k in ('batter','bowler') if a.get(k) in by}
            if any(a.get(k) not in (None,v) for k,v in candidate.items()):
                raise ValueError('Historical role conflict')
            a.update(candidate)
            bat_seen.add(a.get('batter'))
            if len(bat_seen)==2 and not a['wicket']:
                z=next(iter(bat_seen-{a['batter']}))
                if z in by and not a.get('non_striker_id') and a.get('non_striker') in (None,z):
                    a.update(non_striker=z,non_striker_id=by[z])
            if a['wicket']:bat_seen.clear()
        balls.append(a)
    if not conflict:
        roles=people.active(f,roster)
        if roles.get('non_striker') and 'non_striker' not in original[-1]:
            # The provider crease pair supersedes any reconstructed partner.
            balls[-1].pop('non_striker',None);balls[-1].pop('non_striker_id',None)
        balls=people.linked(m,balls,roles)
    k=ground.resolve(f)
    mapped=major_history.model_input(m,record.get('archive_labels',{}))
    m=dict(mapped,venue=k['venue'] if k['status']=='matched' else 'Unverified venue')
    if by and frame['xi']:
        m.update(xi_confirmed=True,batting_xi=[],bowling_xi=[])
        for a in f['lineup']:
            if a.get('substitute') is not False:continue
            m['batting_xi' if a['team']==frame['batting'] else 'bowling_xi'].append(by.get(a['player']))
    return m,balls,dict(linked=len(by),method=('Reviewed roster conflict' if conflict else 'Owner roster' if reviewed else people.VERSION),
        venue=k['status'],competition=frame['rules']['competition'],fallback='Insufficient paired archive evidence or conflicting identity' if len(by)<22 and not reviewed else '')
