"""Laptop-only historical projection. Cricsheet (ODC-By), https://cricsheet.org/.
The official source blobs, effective revisions, sparse duels and atlas remain authoritative.
This index never accepts transport payloads, provider accounts or consumer identifiers.
"""
from collections import Counter,defaultdict
from contextlib import closing
from pathlib import Path
import csv,datetime as dt,hashlib,json,re,shutil,sqlite3,time,zlib
from functools import lru_cache

VERSION='archive-82.1'
MAJOR=('Indian Premier League','Big Bash League',"Women's Big Bash League","Women's Premier League",
       'Caribbean Premier League',"Women's Caribbean Premier League",'Pakistan Super League','International League T20',
       'SA20','Super Smash',"Women's Super Smash",'Bangladesh Premier League','Major League Cricket')
PID=re.compile('[0-9a-f]{8}')
CREDIT={'bowled','caught','caught and bowled','lbw','stumped','hit wicket'}
FLOOR=3*1024**3
SCHEMA="""
create table if not exists progress(k text primary key,v text);
create table if not exists fixture(id text primary key,hash text,day text,finish text,available text,fmt text,gender text,
 scope text,competition text,season text,site text,ground text,one text,two text,result text,bpo integer,
 attempts integer,hold text,detail text,reason text,revision integer,stamp real);
create index if not exists bygroup on fixture(fmt,gender,scope,competition,day);
create table if not exists period(id text,ix int,team text,score int,wickets int,legal int,attempts int,extra int,
 declared int,forfeited int,tiebreak int,revised int,goal int,segments text,primary key(id,ix)) without rowid;
create table if not exists line(id text,pid text,team text,alias text,bat int,outs int,r int,b int,four int,six int,dots int,legal int,cost int,
 w int,bzero int,bd int,catch int,stump int,runout int,extra blob,primary key(id,pid)) without rowid;
create index if not exists player82 on line(pid,id);
create table if not exists spelling(kind text,uid text,alias text,main int,primary key(kind,uid,alias)) without rowid;
create index if not exists spell82 on spelling(alias collate nocase);
create table if not exists changes(id text,prior text,current text,at real,primary key(id,current,at)) without rowid;
create table if not exists review(id text primary key,sha text,reason text,at real);
create view if not exists membership as select pid,team,competition,gender,season,min(day) first_seen,max(finish) last_seen,count(*) matches
 from fixture join line using(id) group by pid,team,competition,gender,season;
create view if not exists manifest as select id,competition,season,day,fmt,gender,detail,hold,attempts,
 'indexed' fixture_metadata,'indexed' match_summary,
 case when detail='indexed' then 'derived from attempts' else 'incomplete' end scorecard,
 'source unavailable' squads,'recorded participants only' confirmed_xi,
 case when exists(select 1 from line where line.id=f.id) then 'indexed' else 'identity review required' end appearances,
 case when exists(select 1 from period where period.id=f.id) then 'indexed' else 'missing' end innings,
 case when length(site)=8 then 'indexed' else 'identity review required' end venue_identity,
 'source unavailable' commentary,'unknown' conditions,'not in open match source' rankings
 from fixture f;
"""
def path(root):
    return Path(root).parent/'Matchup history'/'History82'/'history.sqlite'
def open_index(file,write=False):
    p=Path(file)
    if p.is_symlink() or (p.exists() and p.stat().st_nlink!=1) or any(b.is_symlink() or b.is_junction() for b in p.parents):
        raise ValueError('Check archive path')
    if write:p.parent.mkdir(parents=True,exist_ok=True)
    c=sqlite3.connect(p.as_uri()+('?mode=rwc' if write else '?mode=ro'),uri=True,timeout=6)
    c.row_factory=sqlite3.Row
    c.execute('pragma trusted_schema=off');c.execute('pragma cache_size=-12288')
    if write:
        c.executescript(SCHEMA)
        if value(c,'version',VERSION)!=VERSION:raise ValueError('Check history version')
        if not value(c,'version'):put(c,'version',VERSION);c.commit()
    return c
def value(c,k,default=None):
    v=c.execute('select v from progress where k=?',(k,)).fetchone()
    return v[0] if v else default
def put(c,k,v):
    c.execute('insert or replace into progress values(?,?)',(k,str(v)))
def ago(day,n):
    stamp=dt.date.fromisoformat(day)
    try:return stamp.replace(year=stamp.year-n).isoformat()
    except ValueError:return stamp.replace(year=stamp.year-n,day=28).isoformat()
def stable(kind,*items):
    return kind+'-'+hashlib.sha256(json.dumps(items,separators=(',',':')).encode()).hexdigest()[:24]
def identities(g):
    # Exact competition name + circuit. Never guess that two sponsors denote the same club.
    lid=stable('competition',g['competition'],g['fmt'],g['gender'],g['scope'])
    return dict(match='cs:'+g['id'],competition=lid,season=stable('season',lid,g['season']),
        teams=[stable('side',g['gender'],g['scope'],g[k]) for k in ('one','two')],
        venue='cs:'+g['site'] if PID.fullmatch(g['site']or'') else None)
def attempts(mid,ordinal,innings):
    legal=seq=0
    for over in innings.get('overs',[]):
        for ball in over['deliveries']:
            seq+=1
            ex=ball.get('extras',{})
            ok=int(not(ex.get('wides')or ex.get('noballs')))
            yield (mid,ordinal,seq),legal,ok,ball
            legal+=ok
def lineups(doc,g,prior):
    info=doc['info'];refs=info['registry']['people'];id=g['id']
    if info['gender']!=g['gender'] or set(info['teams'])!={g['team1'],g['team2']} or info['dates'][0]!=g['date']:
        raise ValueError('Source metadata mismatch')
    people={};stats=defaultdict(Counter);detail=defaultdict(list)
    for team,names in info.get('players',{}).items():
        for name in names:
            p=refs.get(name)
            if not p or p in people:raise ValueError('Unresolved roster')
            people[p]=(team,name)
    if len(people)<2:raise ValueError('No roster')
    periods=[];count=0;issues=set();sequence=[]
    for ix,inn in enumerate(doc['innings'],1):
        team=inn['team'];order=[];seen=set();current=defaultdict(Counter);dismiss={};runs=extras=legal=wickets=att=0
        parts=defaultdict(Counter);previous={};power=inn.get('powerplays',[])
        extra=inn.get('penalty_runs',{});runs=extras=sum(extra.values())
        tie=bool(inn.get('super_over'));target=inn.get('target',{})
        reduced=bool(info.get('outcome',{}).get('method') or target.get('overs',info.get('overs'))!=info.get('overs'))
        cap=info.get('overs',0)*info['balls_per_over']
        for (_,_,att),priorLegal,ok,x in attempts(id,ix,inn):
            a,b,z=(refs.get(x[name])for name in ('batter','bowler','non_striker'))
            if any(p not in people for p in (a,b,z)) or people[a][0]!=team or people[z][0]!=team or people[b][0]==team or a==z:
                issues.add('unresolved role');continue
            for p in (a,z):
                if p not in seen:
                    seen.add(p);order.append(p);current[p]['bat']=1;current[p]['pos']=len(order)
            bat=current[a];bowl=current[b]
            ex=x.get('extras',{});wd=ex.get('wides',0);nb=ex.get('noballs',0)
            score=x['runs'];r=score['batter'];total=score['total'];cost=r+wd+nb
            if r+score['extras']!=total or min(r,total,cost)<0:issues.add('runs mismatch')
            boundary=r in (4,6) and not score.get('non_boundary')
            bat['r']+=r;bat['b']+=not wd;bat['dots']+=not wd and r==0
            if boundary:bat['four' if r==4 else 'six']+=1
            bowl['legal']+=ok;bowl['cost']+=cost;bowl['bzero']+=bool(ok and total==0);bowl['bd']+=boundary
            bowl['wd']+=wd;bowl['nb']+=nb;bowl['tries']+=1
            if b not in previous or priorLegal-previous[b]>info['balls_per_over']*2:bowl['spells']+=1
            previous[b]=priorLegal
            lost=0
            for w in x.get('wickets',[]):
                off=refs.get(w.get('player_out'));kind=w['kind']
                if off not in people:issues.add('unknown dismissal');continue
                if kind not in ('retired hurt','retired not out','absent hurt'):
                    current[off]['outs']+=1;lost+=1;dismiss[off]=kind
                if kind in CREDIT:bowl['w']+=1
                if kind=='caught and bowled':bowl['catch']+=1
                for f in w.get('fielders',[]):
                    pid=refs.get(f.get('name'))
                    if pid in people and kind in ('stumped','caught','run out'):
                        current[pid][{'caught':'catch','stumped':'stump','run out':'runout'}[kind]]+=1
            label='all'
            if cap and not reduced and not tie and g['format'] not in ('Test','First-class'):
                label='opening' if priorLegal<cap*.30 else 'closing' if priorLegal>=cap*.75 else 'middle'
            ph=parts[label];ph['runs']+=total;ph['balls']+=ok;ph['wickets']+=lost
            if power and not tie:
                bpo=info['balls_per_over']
                if any(round(v['from']%1*10)+int(v['from'])*bpo<=priorLegal+1<=round(v['to']%1*10)+int(v['to'])*bpo for v in power):
                    pp=parts['powerplay'];pp['runs']+=total;pp['balls']+=ok;pp['wickets']+=lost
            runs+=total;legal+=ok;wickets+=lost;extras+=score['extras']
        count+=att
        periods.append((id,ix,team,runs,wickets,legal,att,extras,int(bool(inn.get('declared'))),
                        int(bool(inn.get('forfeited'))),int(tie),int(reduced),target.get('runs'),json.dumps(parts,separators=(',',':'))))
        # Legacy index counted retired-not-out as a wicket. Compare on its
        # own basis while storing the correct scorecard totals separately.
        legacy=sum(w['kind'] in ('retired not out','absent hurt') for o in inn.get('overs',[])
                   for x in o['deliveries'] for w in x.get('wickets',()))
        sequence.append([team,runs,wickets+legacy,legal])
        if tie:continue
        for p,l in current.items():
            if p not in people:continue
            stats[p].update(l)
            detail[p].append((ix,l['pos'],dismiss.get(p),l['r'],l['b'],l['legal'],l['cost'],l['w'],l['spells'],l['wd'],l['nb']))
    if count!=g['attempts'] or sequence!=[x[:4]for x in json.loads(g['innings'])]:issues.add('innings reconciliation')
    missing=[k for k in info.get('missing',[]) if k not in ('umpires','player_of_match','match_referees','tv_umpires','reserve_umpires','reviews')
             and not (isinstance(k,dict) and set(k)=={'powerplays'})]
    if not count or missing or prior['hold'] in ('Incomplete','irregular dismissals or innings','duplicate'):issues.add('incomplete source')
    cols='bat outs r b four six dots legal cost w bzero bd catch stump runout'.split()
    if any(not PID.fullmatch(p) for p in people):issues.add('match-local player')
    rows=[(id,p,team,name,*(stats[p][k] for k in cols),zlib.compress(json.dumps(detail[p],separators=(',',':')).encode(),1))for p,(team,name) in people.items() if PID.fullmatch(p)]
    return rows,periods,count,', '.join(sorted(issues))

def add_game(c,g,old,doc,stamp):
    rows,periods,n,reason=lineups(doc,g,old)
    # DRS reviews are separate from the independently reconciled delivery and roster fields.
    gap=not reason and 'reviews' in doc['info'].get('missing',[])
    stored_reason='DRS reviews unavailable' if gap else reason
    key=g['id'];prev=c.execute('select hash from fixture where id=?',(key,)).fetchone()
    if prev and prev[0]==old['sha']:
        old_reason=c.execute('select reason from fixture where id=?',(key,)).fetchone()[0]
        if old_reason==stored_reason:return 0
    if prev:
        c.execute('insert into changes values(?,?,?,?)',(key,prev[0],old['sha'],stamp))
        for table in ('period','line'):c.execute('delete from '+table+' where id=?',(key,))
    c.execute('insert or replace into fixture values('+','.join('?'*22)+')',
      (key,old['sha'],g['date'],g['end'],old['available'],g['format'],g['gender'],g['scope'],g['competition'],
       old['season'],g['vid'],g['venue'],g['team1'],g['team2'],g['result'],doc['info']['balls_per_over'],
       n,old['hold'],'incomplete' if reason else 'indexed',stored_reason,old['source_rev'],stamp))
    c.executemany('insert into period values('+','.join('?'*14)+')',periods)
    c.executemany('insert into line values('+','.join('?'*20)+')',rows)
    c.execute('delete from review where id=?',(key,))
    return n

def registry(c,folder):
    if value(c,'registry')=='ready':return
    for name,kind in [('people','player'),('names','player'),('venues','venue'),('venue_names','venue')]:
        src=folder/(name+'.csv')
        if not src.exists():return
        with src.open(encoding='utf-8-sig') as fp:
            for row in csv.DictReader(fp):
                for col in ('unique_name','name'):
                    alias=(row.get(col)or'').strip()
                    if alias and PID.fullmatch(row['identifier']):
                        c.execute('insert or ignore into spelling values(?,?,?,?)',(kind,row['identifier'],alias,int(col=='unique_name')))
    put(c,'registry','ready')
def lookup(c,query,transport=None):
    """Read-only laptop diagnostics. Return candidates, never mutate an identity."""
    q=query.strip()
    if len(q)<2 or len(q)>150:return []
    candidates=set()
    if transport is not None and re.fullmatch('[A-Za-z0-9_-]+',q):
        import roanuz66 as r
        ref=r.get(transport,'link:'+q,{})
        if ref.get('end',0)>time.time() and not ref.get('conflict') and ref.get('permanent'):
            candidates.add(ref['permanent'])
    if q.startswith('player-'):
        for p, in c.execute('select distinct pid from line'):
            if stable('player',p)==q:candidates.add(p)
    if PID.fullmatch(q):candidates.add(q)
    if not candidates:
        candidates.update(v[0] for v in c.execute("""select distinct uid from spelling
          where kind='player' and instr(lower(alias),lower(?))>0 order by uid limit 50""",(q,)))
        if not candidates:
            candidates.update(v[0] for v in c.execute("""select distinct pid from fixture f join line using(id)
              where instr(lower(team),lower(?))>0 or instr(lower(competition),lower(?))>0
              order by pid limit 50""",(q,q)))
    return [dict(id=p,canonical=stable('player',p),appearances=row[0],first=row[1],last=row[2],
                 aliases=[x[0] for x in c.execute("select alias from spelling where uid=? and kind='player' order by main desc,alias",(p,))])
        for p in sorted(candidates) if (row:=c.execute("""select count(*),min(day),max(finish)
             from line l cross join fixture f using(id) where l.pid=? and f.detail='indexed'
             and not exists(select 1 from review where id=l.id)""",(p,)).fetchone())[0]]

def refresh(root,cut=None,limit=None,seconds=9,only=None):
    """Idempotent laptop work. One transaction per group. Changed versions supersede only their own rows."""
    from contextlib import ExitStack
    import archive29,identity46
    root=Path(root);file=path(root)
    if (root/'private/server35.flag').exists():raise ValueError('laptop only')
    start=time.monotonic()
    cut=cut or dt.datetime.now(dt.timezone.utc).isoformat()
    stamp=cut[:10];n=0;new=bad=skipped=0
    if shutil.disk_usage(root).free<FLOOR:return {'state':'disk'}
    with ExitStack()as stack:
        def conn(p,write=False):return stack.enter_context(closing(open_index(p,write)))
        mat=conn(root.parent/'MatchPulse/ProfileIndex53/evidence.sqlite')
        lib=conn(root/'private/library.db');raw=conn(root/'deliveries.sqlite')
        dest=conn(file,True)
        if value(dest,'paused')=='1':return {'state':'paused'}
        for db in (mat,lib,raw):db.execute('begin')
        corrections=identity46.overlays(lib,raw)
        if dict(mat.execute('select * from meta')).get('ready')!='1':return {'state':'matrix refreshing'}
        with dest:
            if not value(dest,'cutoff'):put(dest,'cutoff',cut)
            registry(dest,root.parent/'Matchup history/Player54')
        known=dict(dest.execute('select id,hash from fixture union all select id,sha from review'))
        previous_rules=value(dest,'rules')
        if previous_rules not in ('2','3'):
            for k, in dest.execute("select id from fixture where reason like '%incomplete source%' or reason like '%reconciliation%'"):known.pop(k,None)
        elif previous_rules=='2':
            for k, in dest.execute("select id from fixture where reason='incomplete source' and hold not in ('Incomplete','irregular dismissals or innings','duplicate')"):known.pop(k,None)
        todo=[]
        for g in mat.execute('select id,sha,league,day,scope,fmt from game'):
            if only and g['id'] not in only or g['day']>=stamp:continue
            if known.get(g['id'])==g['sha']:skipped+=1;continue
            top=g['league']in MAJOR;intl=g['scope']=='International'
            priority=(0 if (top or intl) and g['day']>=ago(stamp,2) else 1 if top else 2 if intl and g['day']>=ago(stamp,15) else 3)
            todo.append((priority,-int(g['day'].replace('-','')),g['id']))
        todo.sort()
        state='indexed'
        for _,__,key in todo:
            if limit is not None and new+bad>=limit or time.monotonic()-start>seconds:state='checkpoint';break
            if (new+bad)%32==0:
                dest.commit()
                if value(dest,'paused')=='1':state='paused';break
                if shutil.disk_usage(root).free<FLOOR:state='disk';break
            old=mat.execute('select * from game where id=?',(key,)).fetchone()
            g=lib.execute('select * from games where id=?',(key,)).fetchone()
            if not g or g['end']>=stamp:continue
            try:
                sha,doc=corrections[key][1:] if key in corrections else archive29.source(lib,raw,key)
                if sha!=old['sha']:raise ValueError('Archive changed')
                dest.execute('savepoint single_game')
                try:n+=add_game(dest,g,old,doc,time.time());new+=1
                except Exception:
                    dest.execute('rollback to single_game')
                    raise
                finally:dest.execute('release single_game')
                put(dest,'projection',time.time_ns())
            except (KeyError,ValueError,TypeError,IndexError) as exc:
                dest.execute('insert or replace into review values(?,?,?,?)',(key,old['sha'],type(exc).__name__,time.time()));bad+=1
                put(dest,'projection',time.time_ns())
            if (new+bad)%2000==0:print('Indexed',new,bad,round(time.monotonic()-start,1),flush=True)
        result=dict(state=state,added=new,review=bad,reused=skipped,attempts=n,pending=len(todo)-new-bad,
                    elapsed=round(time.monotonic()-start,2),refreshed=time.time())
        if not only and state=='indexed':put(dest,'rules','3')
        put(dest,'last',json.dumps(result));dest.commit()
        return result
