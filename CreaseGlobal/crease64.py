"""Read-only live display. Never write aliases into model identity, labels or training."""
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import core, engine_rules, player54 as atlas, cross54

def live(f,rev):
    """Name the next pair only from a coherent current-innings prefix. No archive reads."""
    if (f.get('status')!='Live' or not f.get('consistent') or not f.get('events') or
        any(f.get(k) for k in ('gaps','changed','super_over','revised','rpc_target','rpc_overs'))):return
    import situation_state
    state=situation_state.capture(f)
    if not any(p.get('innings')==f.get('innings') and p.get('team')==f.get('batting_team') for p in f.get('periods',[])):return
    if not state['complete'] or state['terminal'] or state['rules']['revised'] or state['legal']!=f.get('legal'):return
    last=f['events'][-1]
    names=[state.get(k) for k in ('striker','non_striker','bowler')]
    # Unlimited formats have no period cap in the numeric state. The laws of strike still apply.
    ids=f.get('last_roles') or []
    people={p['player_id']:p for p in f.get('lineup',[]) if p.get('player_id') and p.get('substitute') is False}
    if not state['rules']['limit'] and state['format'] not in ('Test','First-class','First Class','FC','First class'):
        return
    if not state['rules']['limit']:
        peer=None
        if len(ids)==3 and people.get(ids[0],{}).get('player')==last['batter']:
            mate=people.get(ids[1],{})
            if mate.get('team')==state['batting']:peer=mate.get('player')
        names=list(engine_rules.next_pair(dict(last,batter_id=last['batter'],non_striker_id=peer,
                                               bowler_id=last['bowler']),state['legal'],(None,6)))
    if len(ids)==3:
        for idx in (0,1,2):
            if ids[idx] is not None and any(r.get('player_id')==ids[idx] and r.get('substitute') is True for r in f.get('lineup',())):
                return
    if last['wicket'] or last.get('noball',0)>1 or last.get('penalty'):
        names[:2]=[None,None]
    if len(ids)==3:
        for i,side in enumerate((state['batting'],state['batting'],state['fielding'])):
            if ids[i] in people and people[ids[i]].get('team')!=side:return
    if any(n and names.count(n)>1 for n in names):return
    roles=dict(zip(('striker','non_striker','bowler'),names))
    def style(name,field):
        found=[p for p in people.values() if name and p.get('player')==name]
        return found[0].get(field) if len(found)==1 else None
    return dict(roles,revision=rev,innings=f['innings'],legal=state['legal'],unit=state['unit'],
                stand=state['stand'],freeHit=state['free_hit'],remaining=state['remaining'],
                hand=style(names[0],'battingstyle'),style=style(names[2],'bowlingstyle'),
                score=state['score'],wickets=state['wickets'],attempt=len(f['events']),
                rate=round(state['current_rate'],2) if state['current_rate'] is not None else None,
                inferred=True)

def compact(values):
    return {k:values[k] for k in ('runs','balls','dismissals','legal','games','sr','last')}

@atlas.coalesced(1)
def roster_index(book):
    """Open directory aliases, never fuzzy initials/surname search. Require independent side history."""
    index=defaultdict(set)
    with atlas.connect(book) as db:
        for token,label,tags in db.execute('select token,label,search from book'):
            if not atlas.clean(label):continue
            for s in tags.split(' | '):
                if s.strip() and ' ' in s and s.split()[-1]==atlas.clean(label).split()[-1]:
                    index[s].add(token)
            index[atlas.clean(label)].add(token)
    return dict(index)

def aliases(book,game,linked,aliases,cut,blocked=()):
    # Contextual display only. Do not make persistent ID links or change prior-role model gates.
    people=roster_index(book)
    _,games,registry=atlas.directory(book)
    result={}
    for r in game.get('lineup',()):
        if r.get('substitute') is not False or r.get('team') not in game['teams']:continue
        pid=str(r.get('player_id'))
        if pid in linked or pid in blocked:continue
        name=atlas.clean(r['player']);words=name.split()
        if len(words)<2 or len(words[0])<2:continue
        team=aliases[game['teams'].index(r['team'])]
        tags={name}
        # Complete, not truncated, initials for a multi-given-name registry entry.
        if len(words)>=3:tags.add(''.join(w[0] for w in words[:-1])+' '+words[-1])
        candidates=set()
        for token in set().union(*(people.get(s,()) for s in tags)):
            label=atlas.clean(registry[token])
            if label[0]!=name[0] or label.split()[-1]!=words[-1]:continue
            matches=set()
            for k,t,_,_ in atlas.read_person(book,token):
                g=games[k]
                if (t==team and g[2:4]==[game['format'],game['gender']] and max(g[0],g[1],g[10])<cut
                    and (g[4]=='International' or cross54.league_matches(g[5],game['league'],g[2],g[3],g[4]))):
                    matches.add(k)
            if len(matches)>=2:candidates.add(token)
        if len(candidates)==1:result[pid]=candidates.pop()
    used=Counter(list(result.values())+[atlas.handle(x[1]) for x in linked.values()])
    return {k:v for k,v in result.items() if used[v]==1}

FRANCHISE={'Big Bash League',"Women's Big Bash League",'Indian Premier League',"Women's Premier League",
            'Pakistan Super League','Caribbean Premier League','Major League Cricket','International League T20',
            'SA20','Bangladesh Premier League','Lanka Premier League',"Women's Caribbean Premier League"}

def matrix(book,brief,f):
    """Compile the current XI on the background thread only. No history scans on score reads."""
    _,games,_=atlas.directory(book)
    fmt,gender,scope=group=brief['cohort'].split(' / ')
    cut=brief['asOf']
    limit=datetime.fromisoformat(cut).replace(tzinfo=timezone.utc)
    rows={}
    for team in brief['teams']:
        for p in team['current']:
            uid=p['token']
            rows[uid]=[(games[k],t,o,d) for k,t,o,d in atlas.read_person(book,uid)
                if games[k][2:4]==group[:2] and max(games[k][0],games[k][1],games[k][10])<cut]
    if not rows:return {}
    styles={}
    try:
        data=atlas._styles(atlas.revision(core.ROOT/'style54.json',atlas.STYLE_PIN))
        if datetime.fromisoformat(data['firstSeen'])<limit:styles=data['byPlayer']
    except (ValueError,OSError,KeyError,TypeError):pass
    grounds={g[7] for series in rows.values() for g,_,_,_ in series if g[7] and g[8]==f.get('venue')}
    ground=hashlib.sha256(('ground:'+str(next(iter(grounds)))).encode()).hexdigest()[:12] if len(grounds)==1 else None
    index={}
    for i,team in enumerate(brief['teams']):
        for p in team['current']:
            a=p['token']
            for opponent in brief['teams'][1-i]['current']:
                b=opponent['token']
                if a==b:continue
                v=cross54.build(rows[a],rows[b],a,b,group,cut,atlas.years(cut,1),atlas.years(cut,2),ground,None,f['league'])
                edge=v['edge']
                parts={k:compact(v[k]) for k in ('overall','domestic','international','year24','selected24')}
                if ground:parts['venue']=compact(v['atGround'])
                if fmt=='T20':
                    pairs=list(cross54.events(rows[a],'B',b))
                    parts['franchise']=compact(cross54.stats(r for r in pairs if r[0][4]=='Domestic' and r[0][5] in FRANCHISE))
                if v['currentLeague']:parts['league']=compact(v['currentLeague'])
                item=dict(parts,label={'Balanced':'Closely matched','Limited evidence':'Limited data'}.get(edge['label'],edge['label']),
                          why=edge['reason'],scope=scope,weight=0,format=fmt,asOf=cut,through=brief['through'])
                if b in styles and edge['label']=='Limited evidence':
                    comp=cross54.other_style([r for r in rows[a] if r[0][4]==scope],b,None,styles,
                                              dict(style=styles[b][0],seen=data['firstSeen'][:10]))
                    if comp:item['style']=dict(compact(comp),style=comp['style'],bowlers=comp['bowlers'])
                index[p['listed'],opponent['listed']]=item
    return index

def project(card,brief,index):
    state=card.get('crease64')
    if state and state['revision']==card.get('revision52'):
        link=index.get((state['striker'],state['bowler']))
        if link:card=dict(card,duel64=link)
    return dict(card,brief60=brief)
