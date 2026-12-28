"""Explicit public open-data permission. No private library, live provider or research reads."""
from contextlib import closing
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
import hashlib,json,sqlite3,time,re
import make_data

ROOT=Path(__file__).resolve().parent
INDEX='9d02d65cba173fbbba810e400567f68606969dd7b8d36c1d42c38ece8b515116'
BALLS='7a97c955805769aba2283e71fbbd02589bf275706e5984623005aa2e4413af2e'
# Selected facts adapted from English Wikipedia contributors, CC BY-SA 4.0.
# Only these calendar records carry that licence. The UI links to both articles and their histories.
# Calendar prepared 24 Dec 2026. Never upgrade a scheduled event to a live or final result on a clock.
SOURCES=dict(bbl='https://en.wikipedia.org/wiki/2026%E2%80%9327_Big_Bash_League_season',
 tour='https://en.wikipedia.org/wiki/Sri_Lankan_cricket_team_in_India_in_2026%E2%80%9327')
DATES=(
 ('bbl',24,'19:15+11:00','Melbourne Renegades','Hobart Hurricanes','Junction Oval, Melbourne'),
 ('tour',24,'19:00+05:30','India','Sri Lanka','Barabati Stadium, Cuttack'),
 ('bbl',26,'18:05+11:00','Sydney Sixers','Brisbane Heat','Sydney Cricket Ground, Sydney'),
 ('bbl',26,'','Perth Scorchers','Melbourne Stars','Perth Stadium, Perth'),
 ('tour',27,'19:00+05:30','India','Sri Lanka','Maharashtra Cricket Association Stadium, Pune'),
 ('bbl',27,'19:15+11:00','Sydney Thunder','Melbourne Renegades','Sydney Showground Stadium, Sydney'),
 ('bbl',28,'','Brisbane Heat','Adelaide Strikers','The Gabba, Brisbane'),
 ('bbl',29,'19:15+11:00','Hobart Hurricanes','Melbourne Stars','Bellerive Oval, Hobart'),
 ('bbl',30,'','Perth Scorchers','Sydney Thunder','Perth Stadium, Perth'),
 ('bbl',31,'','Adelaide Strikers','Melbourne Stars','Adelaide Oval, Adelaide'))
def diary(now):
    cards={}
    for src,day,clock,t,u,ground in DATES:
        date='2026-12-%02d'%day
        start=datetime.fromisoformat(date+'T'+(clock or '00:00+11:00')).timestamp()
        if start<=now and (not clock or now-start>=5*3600):continue
        key='w'+hashlib.sha256((date+t+u).encode()).hexdigest()[:12]
        cards[key]=dict(id=key,teams=[t,u],title=t+' vs '+u,format='T20',gender='male',
            league='Big Bash League' if src=='bbl' else 'India vs Sri Lanka · T20I',venue=ground,
            dateOnly=None if clock else date,status='Scheduled' if start<=now else 'Upcoming',start=start,scheduleOnly=True,
            origin=src,article=SOURCES[src],reviewed='2026-12-24')
    return cards

def permit(p):
    if not (p.get('guests') and p.get('online') and p.get('primary') and not p.get('maintenance')):return False
    a=p['domains'][p['primary']].get('viewer34') or {}
    grant=a.get('open40') or {}
    return bool(a.get('digest') and grant.get('scope')==a['digest'] and grant.get('until')==p['until']
                and 0<grant.get('at',0)<=time.time()<p['until'] and grant.get('version')==1)

def stamp(name):
    path=ROOT/name
    if path.is_symlink() or path.resolve()!=path:raise ValueError('Unexpected archive location')
    s=path.stat()
    return path,s.st_size,s.st_mtime_ns,s.st_ino
@lru_cache(6)
def verified(tag,expected):
    dig=hashlib.sha256()
    with tag[0].open('rb') as f:
        for b in iter(lambda:f.read(1024*512),b''):dig.update(b)
    return dig.hexdigest()==expected
def files():
    a,b=stamp('world.db'),stamp('deliveries.sqlite')
    if not verified(a,INDEX) or not verified(b,BALLS):raise ValueError('Archive release mismatch')
    return a,b
def preflight():
    try:
        a,b=files()
        with make_data.database(a[0])as c:
            return c.execute('select count(*) from games').fetchone()[0]
    except (OSError,sqlite3.Error,ValueError):return 0

def card(g):
    teams=[g['team1'],g['team2']];result=g['result']
    if result in teams:result+=' won'
    else:result=result.capitalize()
    rows=[]
    for i,(team,r,w,n,superover,declared) in enumerate(json.loads(g['innings']),1):
        if superover:continue
        rows.append(dict(innings=i,team=team,runs=r,wickets=w,balls=n,declared=declared,
                         overs='%s.%s'%divmod(n,6)))
    return dict(id='c'+g['id'],dateOnly=g['date'],end=g['end'],format=g['format'],
        gender=g['gender'],league=g['competition'],venue=g['venue'],teams=teams,
        title=' vs '.join(teams),status='Completed',periods=rows,result=result,origin='cricsheet')
@lru_cache(128)
def listing(tag,team,fmt,page,before,league='',division=''):
    where='end < ?';args=[before]
    if league:where+=' and competition=?';args.append(league)
    if division:where+=' and gender=?';args.append(division)
    if fmt:where+=' and format=?';args.append(fmt)
    if team:where+=" and (instr(lower(team1),lower(?))>0 or instr(lower(team2),lower(?))>0)";args.extend([team,team])
    with make_data.database(tag[0])as c:
        count=c.execute('select count(*) from games where '+where,args).fetchone()[0]
        pages=max(1,(count+11)//12);page=min(pages,page)
        rows=c.execute('select * from games where '+where+' order by end desc,id desc limit 12 offset ?',args+[12*(page-1)])
        return dict(count=count,page=page,pages=pages,items=[card(g) for g in rows])

@lru_cache(64)
def detail(a,b,key,before):
    with make_data.database(a[0])as c:
        g=c.execute('select * from games where id=? and end<?',(key,before)).fetchone()
        if g is None:return
        out=card(g)
    with make_data.database(b[0])as db:
        r=db.execute('select sha,body from records where id=?',(key,)).fetchone()
        if not r:return
        obj=json.loads(make_data.decode(*r))
    info=obj['info'];toss=info.get('toss',{})
    if sorted(info['teams'])!=sorted(out['teams']) or info['dates'][0]!=g['date']:return
    if toss.get('winner'):out['toss']=toss['winner']+' chose to '+toss.get('decision','')
    by=info.get('outcome',{}).get('by',{})
    if by:out['result']+=' by '+' and '.join(str(v)+' '+k for k,v in by.items())
    if info.get('outcome',{}).get('method'):out['result']+=' ('+info['outcome']['method']+')'
    if info.get('outcome',{}).get('eliminator'):out['result']+=' · tie-break won by '+info['outcome']['eliminator']
    batting=[];bowling=[];recent=[]
    for num,inn in enumerate(obj['innings'],1):
        if inn.get('super_over'):continue
        bat={};bowl={};recent=[]
        for over in inn.get('overs',[]):
            legal=0
            for d in over['deliveries']:
                p=d['batter'];q=d['bowler'];e=d.get('extras',{});r=d['runs']
                x=bat.setdefault(p,dict(innings=num,player=p,runs=0,balls=0,fours=0,sixes=0))
                y=bowl.setdefault(q,dict(innings=num,player=q,runs=0,balls=0,wickets=0))
                x['runs']+=r['batter'];x['balls']+=int(not e.get('wides'))
                if not r.get('non_boundary') and r['batter'] in (4,6):x['fours' if r['batter']==4 else 'sixes']+=1
                y['runs']+=r['batter']+e.get('wides',0)+e.get('noballs',0)
                slot=str(over['over'])+'.'+str(legal+1)
                if not (e.get('wides') or e.get('noballs')):legal+=1;y['balls']+=1
                wickets=[w['kind']for w in d.get('wickets',[]) if w['kind']!='retired hurt']
                y['wickets']+=sum(k in ('bowled','caught','caught and bowled','lbw','stumped','hit wicket') for k in wickets)
                recent.append(dict(slot=slot,batter=p,bowler=q,runs=r['total'],wide=bool(e.get('wides')),
                    noball=bool(e.get('noballs')),wicket=bool(wickets),boundary=r['batter'] in (4,6) and not r.get('non_boundary'),
                    result=str(r['total'])+' runs'+(' · '+', '.join(wickets)if wickets else '')))
        for y in bowl.values():
            y['overs']=str(y['balls'])+' balls' if g['format']=='Hundred' else '%s.%s'%divmod(y['balls'],6)
        batting.extend(bat.values());bowling.extend(bowl.values())
    out.update(batting=batting,bowling=bowling,deliveries=recent[-12:])
    return out

@lru_cache(100)
def ground43(tag,venue,cut,division='male'):
    if not venue or division not in ('male','female'):return
    import statistics
    # Use only the public immutable snapshot and exact venue aliases.
    aliases={'MA Chidambaram Stadium':('MA Chidambaram Stadium','MA Chidambaram Stadium, Chepauk, Chennai'),
             'Junction Oval, Melbourne':('Junction Oval, Melbourne','Junction Oval'),
             'Barabati Stadium, Cuttack':('Barabati Stadium, Cuttack','Barabati Stadium')}
    first,other=aliases.get(venue,(venue,venue))
    with make_data.database(tag[0]) as c:
        rows=c.execute("select end,innings from games where end<? and format='T20' and gender=? and venue in (?,?) and reason='' order by end desc,id limit 100",(cut,division,first,other)).fetchall()
    valid=[(day,inn[1]) for day,body in rows if (inn:=json.loads(body)[0]) and not inn[4] and (inn[3]==120 or inn[2]==10)]
    if len(valid)<5:return
    return dict(division=division,n=len(valid),median=statistics.median(n for _,n in valid),latest=valid[0][0])

@lru_cache(3)
def archive_leagues(tag,before):
    with make_data.database(tag[0]) as c:
        return [x[0] for x in c.execute("select distinct competition from games where end<? and length(competition) between 1 and 100 order by competition",(before,))]

def read(key,query,now):
    from guest44 import _select,parse_qs
    day=datetime.fromtimestamp(now,timezone.utc).date().isoformat()
    if key and not re.fullmatch(r'(?:c(?:[1-9][0-9]{0,14}|wi_[0-9]{6})|w[a-f0-9]{12})',key):return
    import open_match43
    cards,sources=open_match43.snapshot(now) if not key or key.startswith('w') else ({},{})
    if key and key.startswith('w'):
        f=cards.get(key)
        if f:
            f=dict(f)
            if f['status'] in ('Upcoming','Scheduled'):
                try:
                    a,_=files()
                    if f.get('format')=='T20':
                        f['ground']=ground43(a,f['venue'],datetime.fromtimestamp(f['start'],timezone.utc).date().isoformat(),f.get('gender'))
                except (ValueError,OSError,sqlite3.Error):pass
                import match_weather49
                from guest44 import _reader as guest_reader
                try:
                    with guest_reader() as c:
                        f=match_weather49.attach(c,f,now)
                except (OSError,sqlite3.Error):pass
        return dict(match=f,openData=True) if f else None
    if not key:
        data=_select(cards,query,True,now)
        data['openSources']=sources
        data['reported']=data['sections']['Completed']['items'][:8]
        data['sections']['Completed']=dict(count=0,page=1,pages=1,items=[])
        q=parse_qs(query,max_num_fields=9,strict_parsing=True)
        team=q.get('team',[''])[0].strip().casefold()
        fmt=q.get('format',[''])[0]
        league=q.get('league',[''])[0];division=q.get('division',[''])[0]
        data['scheduled']=[r for r in cards.values() if r.get('status')=='Scheduled' and (not fmt or r['format']==fmt)
                           and (not league or league==r.get('league')) and (not division or division==r.get('gender'))
                           and (not team or any(team in name.casefold() for name in r['teams']))][:8]
        data.update(openData=True,formats=['First-class','Hundred','List A','ODI','T20','Test'])
    try:
        a,b=files()
        if key:
            item=detail(a,b,key[1:],day)
            if item and item.get('format')=='T20' and item.get('dateOnly'):
                item['ground']=ground43(a,item.get('venue'),item['dateOnly'],item.get('gender'))
            return dict(match=item,openData=True) if item else None
        data['sections']['Completed']=listing(a,q.get('team',[''])[0].strip(),q.get('format',[''])[0],
            int(q.get('Completed',[1])[0]),day,league,division)
        data['archiveLeagues']=archive_leagues(a,day)
    except (OSError,sqlite3.Error,KeyError,ValueError,IndexError,TypeError):
        if key:return
        data['archiveHeld']=True
    return data
