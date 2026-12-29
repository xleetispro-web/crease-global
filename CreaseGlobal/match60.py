"""Local-only projections. No feed credentials, upstream requests, or forecast weights."""
from array import array
from collections import OrderedDict, defaultdict
from datetime import datetime, timezone
from contextlib import closing
import json, sqlite3, threading, time, hashlib, zlib
import core, player54 as atlas, open_results40 as archive

def grams(text):
    return {text[i:i+2] for i in range(len(text)-1)}

@atlas.coalesced(1)
def index(rev):
    # A compact inverted index for arbitrary infixes, including two-letter names.
    people=[]; postings=defaultdict(lambda:array('I')); exact={}
    with atlas.connect(rev) as db:
        for token,name,latest,team,tags in db.execute(
                'select token,label,latest,team,search from book order by latest desc,label,token'):
            i=len(people); exact[token]=i
            people.append(((token,name,latest,team),tags,atlas.clean(name)))
            for g in grams(tags):postings[g].append(i)
    return people,dict(postings),exact

def find(rev,q):
    term=atlas.clean(q['search'])
    filters=[atlas.clean(q.get(k,'')) for k in ('team','league')]
    page=q.get('page',0)
    if not 2<=len(term)<=54 or type(page)!=int or not 0<=page<=1000 or any(len(v)>64 for v in filters):
        raise ValueError('search')
    people,postings,exact=index(rev)
    if term in exact:
        indices=[exact[term]]
    else:
        keys=grams(term)
        for value in filters:keys.update(grams(value))
        indices=min((postings.get(g,()) for g in keys),key=len)
    # Do not query the full delivery database. Secondary filters are checked against
    # actual appearances so the team and competition must occur together.
    hits=[]
    games=atlas.directory(rev)[1] if any(filters) else None
    for i in indices:
        row,tags,label=people[i]
        if term!=row[0] and term not in tags:continue
        if not all(v in tags for v in filters):continue
        hits.append((0 if term==row[0] or label==term else 1 if term in label else 2,i))
    hits.sort()
    result=[];start=page*18
    if any(filters):
        # Bounded cursor through the prefiltered candidate list, not through deliveries.
        chunk=hits[start:start+18]
        for _,i in chunk:
            row=people[i][0]
            tags=set(people[i][1].split(' | ')); pairs=set()
            for key,team,_,_ in atlas.read_person(rev,row[0]):
                g=games[key]
                t,a,b=map(atlas.clean,(team,g[5] or '',g[9] or ''))
                tags.difference_update((t,a,b))
                pairs.add((t,a,b))
            if term!=row[0] and term not in people[i][2] and not any(term in value for value in tags):continue
            if any(filters[0] in t and (filters[1] in a or filters[1] in b) for t,a,b in pairs):result.append(row)
    else:result=[people[i][0] for _,i in hits[start:start+18]]
    return dict(results=result,page=page,more=len(hits)>start+18)

def rankings(extra,token,gender,cut,now):
    # Each discipline is read independently. No team/league rank is inferred.
    blocks=[]
    for fmt in ('T20','ODI','Test'):
        r=atlas._rank(extra,token,[fmt,gender,'International'],cut,now)
        blocks.append(dict(r,source='ICC',gender=gender))
    return blocks

def roster(f):
    """Only called inside the existing score publication scope. Never export supplier IDs."""
    side=f.get('teams') or ()
    rows=(f.get('lineup') or [])+(f.get('reported60') or [])
    if len(side)!=2 or not rows:return {}
    valid=[r for r in rows if r.get('team') in side and r.get('player')]
    xi=bool(f.get('xi_confirmed') is True and len(rows)==len(valid) and len(set(side))==2 and
            len({(r['team'],r['player'].strip().casefold()) for r in valid})==len(valid) and
            (not any('player_id' in r for r in valid) or
             len({r['player_id'] for r in valid if type(r.get('player_id')) is int and r['player_id']>0})==len(valid)) and
            all(type(r.get('substitute')) is bool for r in rows) and
            all(sum(r['team']==t and not r['substitute'] for r in valid)==11 for t in side))
    players=[]
    for r in valid[:80]:
        players.append(dict(player=r['player'],team=r['team'],captain=r.get('captain') is True,
            keeper=r.get('keeper') is True,substitute=r.get('substitute') is True,
            role=r.get('role60') or ('Wicketkeeper' if r.get('keeper') else '')))
    return dict(players=players,confirmed=xi,at=f.get('received'),squad=bool(f.get('announced_squad') and not xi))

def identity(f):
    return (str(f.get('id')),tuple(f.get('teams') or []),f.get('gender'),f.get('format'),f.get('league'),
            f.get('start'),f.get('venue'),f.get('toss') or '',f.get('status'),bool(f.get('dateOnly')))

def stamp(f):
    # No raw IDs in the public key or output. A correction to IDs alone must also invalidate.
    raw=[identity(f),f.get('team_ids'),f.get('xi_confirmed'),f.get('lineup'),f.get('reported60'),
         f.get('league_id'),f.get('venue_id'),f.get('provider_status')]
    return hashlib.sha256(json.dumps(raw,sort_keys=True,separators=(',',':')).encode()).hexdigest()

def summary(rows):
    t=atlas.total(rows)
    return dict(n=t['games'],runs=t['runs'],balls=t['balls'],wickets=t['wickets'],legal=t['legal'])

def form(rev,token,cut,cohort,venue):
    meta,games,names=atlas.directory(rev)
    rows=[r for r in atlas.player_rows(games,atlas.read_person(rev,token),cut)[0] if atlas.cohort(r[0])==cohort]
    if not rows or token not in names:return
    return dict(token=token,name=names[token],through=rows[0][0][0],last=summary(rows[:5]),career=summary(rows),
        windows={str(n):summary(rows[:n]) for n in (3,10,20)},
        year=summary([r for r in rows if r[0][0][:4]==cut[:4]]),
        month24=summary([r for r in rows if r[0][0]>=atlas.years(cut,2)]),
        venue=summary([r for r in rows if venue and r[0][8]==venue]))

def prepare(f,now):
    """Build from signed local open-data snapshots on the existing background worker."""
    import world,major_history,quality_players
    teams=f['teams']
    if not f.get('start') or len(teams)!=2 or not all(teams) or teams[0]==teams[1]:return
    day=lambda t:datetime.fromtimestamp(t,timezone.utc).date().isoformat()
    cut=min(day(now),day(f['start']))
    game=dict(f,date=cut)
    scope=world.division53(game)
    if scope not in ('Domestic','International') or f['gender'] not in ('male','female'):return
    cohort=' / '.join([f['format'],f['gender'],scope])
    book=atlas.revision(core.ROOT/'open54.sqlite',atlas.PIN)
    path,_=archive.files()
    result=dict(teams=[],cohort=cohort,asOf=cut,preparedAt=int(now),weight=0,source='Cricsheet',
                through=atlas.directory(book)[0]['through'])
    aliases=[major_history.archive_team(game,t) for t in teams]
    import crease64
    linked={};display={}
    if f.get('xi_confirmed'):
        try:
            diagnostics=[]
            linked=quality_players.lookup(game,diagnostics=diagnostics)
            blocked={str(r['provider']) for r in diagnostics if 'Conflicting' in r['reason']}
            display=crease64.aliases(book,game,linked,aliases,cut,blocked)
        except (ValueError,OSError,IndexError,TypeError,KeyError,AttributeError):
            # Bad or absent identity evidence cannot block the live scoreboard.
            display={}
    result['coverage64']=dict(verified=len(linked),contextual=len(display))
    with closing(sqlite3.connect(path[0].as_uri()+'?mode=ro&immutable=1',uri=True)) as db:
        db.row_factory=sqlite3.Row
        def prior(sql,params):
            return world.scoped53(db,game,"reason='' and ("+sql+")",params,5)
        h=prior('(team1=? and team2=?) or (team1=? and team2=?)',(*aliases,*reversed(aliases)))
        result['meetings']=dict(n=len(h),wins=[sum(v['result']==name for v in h) for name in aliases],
                                through=h[0]['end'] if h else None)
        for i,label in enumerate(aliases):
            past=prior('team1=? or team2=?',(label,label))
            part=dict(team=teams[i],recent=['W' if g['result']==label else 'L' if g['result'] in aliases or
                g['result'] in (g['team1'],g['team2']) else '–' for g in past],
                through=past[0]['end'] if past else None,previous=[],current=[])
            result['teams'].append(part)
            # Prior contributors are never exported as this match's team sheet.
            if past and not any(r.get('team')==teams[i] for r in f.get('lineup') or []):
                k=past[0]['id']
                for pid, in db.execute('select pid from stats where id=? limit 60',(k,)):
                    token=atlas.handle(pid)
                    if not any(g==k and t==label for g,t,_,_ in atlas.read_person(book,token)):continue
                    item=form(book,token,cut,cohort,f.get('venue'))
                    if item:part['previous'].append(item)
            for r in f.get('lineup') or []:
                link=linked.get(str(r.get('player_id')))
                if r.get('team')!=teams[i] or r.get('substitute') is not False:continue
                if link and (link[2]!=r.get('team_id') or link[0]!=r.get('player')):continue
                token=atlas.handle(link[1]) if link else display.get(str(r.get('player_id')))
                if not token:continue
                item=form(book,token,cut,cohort,f.get('venue'))
                if item:part['current'].append(dict(item,listed=r['player'],identity64='verified' if link else 'team archive'))
            for collection in (part['previous'],part['current']):
                collection.sort(key=lambda v:(-v['last']['runs'],v['name']))
    result['duels']=duels(book,result)
    return result

def duels(book,result):
    # Two confirmed opponents only. Restrict before aggregation, not after a top-N sort.
    teams=result['teams'];out=[]
    if not all(t['current'] for t in teams):return out
    _,games,names=atlas.directory(book)
    cut=result['asOf'];floor=atlas.years(cut,2)
    for side in (0,1):
        opponents={p['token'] for p in teams[1-side]['current']}
        for player in teams[side]['current']:
            rows=atlas.player_rows(games,atlas.read_person(book,player['token']),cut)[0]
            group=[r for r in rows if r[0][0]>=floor and atlas.cohort(r[0])==result['cohort']]
            for _,_,_,detail in group:
                for _,_,_,pairs in detail:
                    for key,v in pairs.items():
                        other=key[1:].partition('|')[0]
                        if not key.startswith('B') or other not in opponents:continue
                        out.append((player['token'],other,v[1],v[2],v[6]))
    totals=defaultdict(lambda:[0,0,0])
    for a,b,*v in out:
        totals[a,b]=[j+k for j,k in zip(totals[a,b],v)]
    ranked=sorted(totals.items(),key=lambda x:(-x[1][1],x[0]))
    return [dict(batter=names[a],bowler=names[b],runs=r,balls=n,outs=d)
            for (a,b),(r,n,d) in ranked if n>0][:4]

LOCK=threading.RLock()
CACHE=OrderedDict()
def revision():
    return tuple((p.stat().st_mtime_ns,p.stat().st_size) if p.is_file() else None for p in
                 (core.ROOT/'open54.sqlite',core.ROOT/'world.db',core.DATA/'player-links.json',core.ROOT/'style54.json',core.ROOT/'context54.json.gz'))
def update(f,now):
    sig=stamp(f); rev=revision()
    with LOCK:
        prior=CACHE.get(str(f['id']))
        if prior and prior[0:2]==(sig,rev) and prior[2]<=now<prior[3]:return False
    value=prepare(f,now)
    matrix={}
    if value and f.get('xi_confirmed') and any(t.get('current') for t in value['teams']):
        import crease64
        try:matrix=crease64.matrix(atlas.revision(core.ROOT/'open54.sqlite',atlas.PIN),value,f)
        except (ValueError,KeyError,IndexError,TypeError,OSError,sqlite3.Error,zlib.error):
            value['coverage64']['comparison']='unavailable'
    with LOCK:
        key=str(f['id'])
        CACHE[key]=(sig,rev,now,min(now+(3600 if value else 300),(now//86400+1)*86400),value,matrix)
        CACHE.move_to_end(key)
        while len(CACHE)>256:CACHE.popitem(last=False)
    return True

def attach(card,sig,now):
    # No profile, archive or network work on the request path.
    with LOCK:item=CACHE.get(str(card.get('id')))
    if not item or sig!=item[0] or not item[2]<=now<item[3] or not item[4]:return card
    try:current=revision()
    except OSError:return card
    if item[1]==current:
        brief=item[4]
        # Never cache a licensed ranking across grant expiry. Only inspect a pinned
        # snapshot for positively identified, current team members.
        if any(t['current'] for t in brief['teams']):
            try:
                extra=atlas.supplement(atlas.revision(core.ROOT/'context54.json.gz',atlas.EXTRA_PIN))
                fmt,gender,scope=brief['cohort'].split(' / ')
                instant=datetime.fromtimestamp(now,timezone.utc)
                def badge(v):
                    rank=atlas._rank(extra,v['token'],[fmt,gender,scope],instant,instant)
                    listed=[c['category']+' #'+str(c['rank'])+' · '+c['day'] for c in rank['categories'] if c['status']=='Ranked']
                    listed.extend(c['category']+' · Not in the published ranking list · '+c['day']
                                  for c in rank['categories'] if c['status']=='Unranked')
                    return dict(v,icc=rank['label']+' · '+', '.join(listed)) if listed else v
                brief=dict(brief,teams=[dict(t,current=[badge(v) for v in t['current']]) for t in brief['teams']])
            except (OSError,ValueError,EOFError,KeyError,TypeError,zlib.error):pass
        import crease64
        return crease64.project(card,brief,item[5])
    return card

def tick():
    import hosting44,guest44,open_match43
    if not (core.DATA/'server35.flag').is_file():return
    import connections62
    p=connections62.effective(hosting44.read()['policy']);now=time.time()
    if not archive.permit(p):return
    entries=list(open_match43.snapshot(now)[0].values())
    if p.get('fixtures') and p.get('scores') and 'sportmonks' in p.get('sources34',()):
        with guest44._reader() as c:
            if guest44._source(c,now):
                entries.extend(json.loads(s) for (s,) in c.execute(
                    """select coalesce(detail,summary) from major_fixtures where status in ('Upcoming','Live')
                    and start between ? and ? order by start limit 256""",(now-6*86400,now+172800)))
    due=[v for v in entries if (v.get('status') in ('Upcoming','Scheduled','Live') or
         v.get('status')=='Completed' and v.get('origin') in ('tour','bbl') and (v.get('start') or 0)>now-43200) and
         v.get('start') and now-6*86400<=v['start']<=now+172800]
    count=errors=0;start=time.monotonic()
    for f in sorted(due,key=lambda a:(a['status']!='Live',abs(a['start']-now))):
        try:
            if update(f,now):count+=1
        except (OSError,sqlite3.Error,KeyError,TypeError,ValueError,IndexError,zlib.error,AttributeError):errors+=1
        if count>=8 or time.monotonic()-start>2:break
    return dict(status="Partial" if errors else "OK",prepared=count,errors=errors,eligible=len(due))
