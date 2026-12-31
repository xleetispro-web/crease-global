"""v5 over snapshots. Provider IDs remain namespaced until independently linked."""
from roanuz66 import check,key,epoch,digest,day
import re
FORMATS={'t20':'T20','oneday':'ODI','test':'Test','t10':'T10','firstclass':'First-class','lista':'List A'}
PHASE={'started':'Live','completed':'Completed','not_started':'Upcoming','cancelled':'Completed','abandoned':'Completed','postponed':'Completed'}
def label(x):
    if not isinstance(x,str):return ''
    return ' '.join(re.sub('[<>\\x00-\\x1f]',' ',x).split())[:130]
def number(x,high=100000):
    check(type(x)is int and 0<=x<=high)
    return x
def ident(mid):return '8'+str(int(digest(['rz',key(mid)])[:15],16)%10**14).zfill(14)
def calendar(d):
    out=list(d.get('matches') or [])
    for item in (d.get('month') or {}).get('days') or []:
        out.extend(item.get('matches') or [])
    return out
def basic(d):
    mid=key(d['key'])
    teams=[d['teams'][k] for k in 'ab']
    names=[label(x['name']) for x in teams]
    check(all(names) and names[0]!=names[1])
    check(d['status'] in PHASE and d['gender'] in ('male','female'))
    venue=d.get('venue') or {};league=d.get('tournament') or {}
    return dict(mid=mid,id=ident(mid),start=epoch(d['start_at']),teams=names,title=label(d.get('name')) or ' vs '.join(names),
        ids=[key(t['key']) for t in teams],gender=d['gender'],format=FORMATS.get(d['format'],label(d['format'])),
        venue=label(venue.get('name')),ground=label(venue.get('key')),league=label(league.get('name')),
        tour=label(league.get('key')),group=label(d.get('metric_group')),status=PHASE[d['status']])
def summary(d):
    m=basic(d); play=d.get('play') or {};live=play.get('live') or {};toss=d.get('toss') or {}
    people={}
    for ref,row in (d.get('players') or {}).items():
        p=row.get('player') or {}
        if not p.get('name') or ref!=p.get('key'):continue
        people[key(ref)]=dict(name=label(p['name']),role=p.get('roles'),bat=p.get('batting_style'),style=p.get('bowling_style'),gender=p.get('gender'))
    teams=d.get('squad') or {}
    squads=[(teams.get(i) or {}).get('player_keys') or [] for i in 'ab']
    xi=[(teams.get(i) or {}).get('playing_xi') or [] for i in 'ab']
    confirmed=(toss.get('squad_announced') is True and all(len(v)==len(set(v))==11 for v in xi)
               and len(set(xi[0]+xi[1]))==22 and all(i in people for side in xi for i in side))
    periods=[]
    for i in play.get('innings_order') or []:
        r=play['innings'][i]
        check(re.fullmatch('[ab]_[1-9][0-9]?',i) and r.get('index',i)==i)
        points=r.get('score') or {}
        if not points:continue
        n=number(points['balls'])
        periods.append(dict(innings=i,team=m['teams'][int(i[0]=='b')],runs=number(points['runs']),
            wickets=number(r['wickets'],10),legal=n,overs=str(n//6)+'.'+str(n%6),done=r.get('is_completed') is True))
    phase=label(d.get('play_status'))
    if type(play.get('day_number'))is int and 1<=play['day_number']<=10:m['dayNumber']=play['day_number']
    if d['status'] in ('cancelled','abandoned','postponed'):m['resultStatus']=d['status']
    if m['status']=='Live':check(periods or not live)
    m.update(people=people,squad=squads,xi=xi if confirmed else [],phase=phase,toss='',
        result=label((play.get('result') or {}).get('msg')),periods=periods,overs=play.get('overs_per_innings'),
        target=play.get('target') or {},reduced=bool(play.get('reduced_overs')),current=live.get('innings'),
        striker=live.get('striker_key'),partner=live.get('non_striker_key'),bowler=live.get('bowler_key'),
        last=live.get('last_ball_key'))
    if toss.get('winner') in ('a','b') and toss.get('elected') in ('bat','bowl'):
        m['toss']=m['teams'][int(toss['winner']=='b')]+' chose to '+toss['elected']
    return m
def event(b,inn):
    check(b['innings']==inn and b['batting_team']==inn[0])
    check(b.get('ball_play_status')=='played','Decision pending')
    typ=b['ball_type'];score=b['team_score'];a=b['batsman']
    runs=number(score['runs'],100);bat=number(a['runs'],100);extras=number(score['extras'],100)
    check(runs==extras+bat and type(score['is_wicket'])is bool)
    legal=bool(number(score['ball_count'],1))
    check(typ in ('normal','wide','no_ball','bye','leg_bye') and legal==(typ not in ('wide','no_ball')))
    batter=key(a['player_key']);bowler=key(b['bowler']['player_key']);partner=key(b['non_striker_key'])
    check(len({batter,bowler,partner})==3)
    wicket=b.get('wicket') or {}
    return dict(id=key(b['key']),entry=epoch(b['entry_time']),updated=epoch(b.get('updated_time') or b['entry_time']),
        batter=batter,bowler=bowler,partner=partner,bat=bat,extras=extras,runs=runs,wicket=score['is_wicket'],
        boundary=bool(a.get('is_four') or a.get('is_six')),
        dismissed=wicket.get('player_key'),kind=label(wicket.get('wicket_type')),legal=legal,
        wide=int(typ=='wide'),noball=int(typ=='no_ball'))
def support(d,m):
    """Private scorecard evidence, as seen. Kept separate from prediction revisions and training."""
    def obj(x):return x if isinstance(x,dict) else {}
    def array(x):return x if isinstance(x,list) else []
    def stats(x,fields):
        import math
        return {k:v for k,v in obj(x).items() if k in fields.split() and type(v) in (float,int) and 0<=v<1e8 and math.isfinite(v)}
    def person(x):return x if isinstance(x,str) and x in m['people'] else None
    play=obj(d.get('play'));v=obj(d.get('venue'));review=obj(d.get('data_review'))
    card=dict(mid=m['mid'],players={},innings={},roles={},related=[],venue=dict(city=label(v.get('city')),
        country=label(obj(v.get('country')).get('name'))),weather=label(d.get('weather')),
        review={k:b for k,b in review.items() if k in ('score','players','playing_xi','venue','result','good_to_close') and type(b)is bool})
    geo=v.get('geolocation')
    if isinstance(geo,str) and len(geo)<90:
        try:
            lat,lon=map(float,geo.split(','))
            if -90<=lat<=90 and -180<=lon<=180:card['venue']['position']=[lat,lon]
        except ValueError:pass
    for side in 'ab':
        sq=obj(obj(d.get('squad')).get(side))
        roles=card['roles'][side]={k:person(sq.get(k)) for k in ('captain','keeper') if person(sq.get(k))}
        # Use explicit player keys from this match, never infer unavailability from omission.
        for label74,fields in [('reserves74',('substitutes','substitute_keys')),('ruled74',('ruled_out_player_keys',))]:
            known=[v for name in fields for v in array(sq.get(name))[:48] if person(v)]
            if known:roles[label74]=list(dict.fromkeys(known))
    for pid,row in obj(d.get('players')).items():
        if not person(pid):continue
        from player84 import biography
        person_row=obj(obj(row).get('player'))
        if person_row.get('key')==pid:
            short=biography(person_row)
            if short:card.setdefault('bio84',{})[pid]=short
        for n,parts in obj(obj(row).get('score')).items():
            if not re.fullmatch('[1-9][0-9]?',str(n)):continue
            a={}
            for role in ('batting','bowling','fielding'):
                part=obj(obj(parts).get(role));score=part if role=='fielding' else obj(part.get('score'))
                line=stats(score,'runs balls fours sixes dot_balls strike_rate ones twos threes fives wickets economy extras maiden_overs catches stumpings runouts runout_direct_hits runout_assists')
                if not line:continue
                if score.get('innings_index') in {x['innings'] for x in m['periods']}:line['innings']=score['innings_index']
                for k,fields in [('balls_breakup','wides no_balls dot_balls fours sixes'),('wickets_breakup','bowled caught lbw stumping')]:
                    if split:=stats(score.get(k),fields):line[k]=split
                dismissal=obj(part.get('dismissal'))
                if dismissal.get('wicket_type'):
                    line['dismissal']=dict(kind=label(dismissal['wicket_type']),bowler=person(dismissal.get('bowler_key')),
                        **stats(dismissal,'team_runs wicket_number'))
                a[role]=line
            if a:card['players'].setdefault(pid,{})[str(n)]=a
    for per in m['periods']:
        inn=per['innings'];z=obj(obj(play.get('innings')).get(inn))
        info={k:[p for p in array(z.get(k))[:32] if person(p)] for k in ('batting_order','bowling_order','wicket_order')}
        info.update(extras=stats(z.get('extra_runs'),'extra bye leg_bye wide no_ball penalty'),balls=stats(z.get('balls_breakup'),'balls dot_balls wides no_balls'),
            scoring=stats(z.get('score_breakup_detail'),'ones twos threes fours fives sixes four_boundaries six_boundaries'),partnerships=[])
        for pair in array(z.get('partnerships'))[:32]:
            z1=obj(pair);ids=[person(z1.get('player_'+side+'_key')) for side in 'ab']
            score=stats(z1.get('score'),'runs balls fours sixes run_rate')
            if all(ids) and ids[0]!=ids[1] and score:info['partnerships'].append(dict(players=ids,score=score,closed=z1.get('is_completed') is True))
        card['innings'][inn]=info
    # Highlights are sparse. They are NOT an alternative delivery ledger.
    for ref,b in obj(play.get('related_balls')).items():
        if not isinstance(b,dict) or b.get('key')!=ref or b.get('innings') not in {p['innings'] for p in m['periods']}:continue
        try:
            e=event(b,b['innings'])
            card['related'].append(dict(innings=b['innings'],**e))
        except (KeyError,TypeError,ValueError,OverflowError):continue
    card['related'].sort(key=lambda e:(e['entry'],e['id']))
    return card

def page(d):
    r=d['over'];i=r['index'];inn=key(i['innings']);n=number(i['over_number'],10000)
    check(re.fullmatch('[ab]_[1-9][0-9]?',inn) and n and isinstance(r['balls'],list))
    rows={}
    for raw in r['balls']:
        if raw.get('ball_play_status')=='non_play_event':continue
        e=event(raw,inn);old=rows.get(e['id'])
        if old and old['updated']==e['updated']:check(old==e)
        if not old or old['updated']<e['updated']:rows[e['id']]=e
    seq=sorted(rows.values(),key=lambda x:x['entry'])
    check(sum(x['legal'] for x in seq)<=6 and len({x['entry'] for x in seq})==len(seq))
    after=d.get('next_over_key')
    return dict(innings=inn,over=n,balls=seq,next=key(after) if after else None)
def reconcile(m,pages):
    sequences={};seen=set()
    for r in m['periods']:
        inn=r['innings'];balls=[]
        pack=sorted((p for p in pages if p['innings']==inn),key=lambda x:x['over'])
        for idx,p in enumerate(pack,1):
            check(p['over']==idx,'Missing over')
            if idx<len(pack):check(sum(b['legal'] for b in p['balls'])==6,'Incomplete over')
            for b in p['balls']:
                check(b['id'] not in seen and (not balls or b['entry']>balls[-1]['entry']),'Event order conflict')
                seen.add(b['id']);balls.append(b)
        check([sum(b[k] for b in balls) for k in ('legal','runs','wicket')]==[r['legal'],r['runs'],r['wickets']],'Score reconciliation pending')
        sequences[inn]=balls
    check(all(p['innings'] in sequences for p in pages) and sequences,'Innings missing')
    return sequences
def rows(m,seq):
    result=[]
    for idx,(inn,bb) in enumerate(seq.items(),1):
        balls=[]
        for b in bb:
            names=[m['people'][b[k]]['name'] for k in ('batter','bowler','partner')]
            check(all(names))
            balls.append(dict(b,player_out=m['people'].get(b['dismissed'],{}).get('name'),batter=names[0],bowler=names[1],non_striker=names[2],seq=len(balls)+1,
                batter_id='rz:'+b['batter'],bowler_id='rz:'+b['bowler'],non_striker_id='rz:'+b['partner']))
        result.append(dict(format=m['format'],gender=m['gender'],date=day(m['start']),competition=m['league'],
            venue=m['venue'],team=m['teams'][int(inn[0]=='b')],teams=m['teams'],number=idx,origin='Live',
            target=m['target'].get('runs') if idx==2 else None,balls=balls,id='rz:'+m['mid']))
    return result
def standard(m):
    cap={'T20':20,'ODI':50}.get(m['format'])
    return bool(cap and m['overs']==[cap,0] and not m['reduced'] and not m['target'].get('dl_applied')
        and 0<len(m['periods'])<=2 and all(x['innings'].endswith('_1') for x in m['periods'])
        and (len(m['periods'])==1 or (m['target'].get('runs')==m['periods'][0]['runs']+1 and m['target'].get('balls')==6*cap)))
def live_ready(m,seq):
    if not standard(m) or m['status']!='Live' or m['phase']!='in_play':return False
    current=m['periods'][-1];bb=seq[current['innings']]
    trio=[m.get(k) for k in ('striker','bowler','partner')]
    return bool(m['current']==current['innings'] and bb and not current['done'] and current['wickets']<10
        and bb[-1]['id']==m['last'] and len(set(trio))==3 and all(i in m['people'] for i in trio)
        and current['legal']<m['overs'][0]*6 and (len(seq)==1 or current['runs']<m['target']['runs']))
