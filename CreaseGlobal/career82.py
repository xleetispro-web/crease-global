"""Bounded, as-of customer summaries. No provider calls, no login data."""
from collections import Counter,defaultdict
from contextlib import closing
from functools import lru_cache
import datetime,json,zlib,sqlite3,math,time
import history82 as h
import roanuz66 as r

def safe_rat(a,b,n=1):
    return round(a/b,n) if b>0 else None

def roll(items):
    x=Counter()
    for v in items:
        x['matches']+=1
        for k in ('r','b','outs','bat','four','six','dots','legal','cost','w','bzero','bd','catch','stump','runout'):x[k]+=v[k]
        x['bowled']+=int(v['legal']>0 or v['cost']>0)
        x['dnb']+=v['bat']==0
    return x

COL='matches bat outs r b four six dots legal cost w bzero bd catch stump runout bowled dnb'.split()
def vector(items):
    x=roll(items)
    return [x[k] for k in COL]

def series(rows,group,limit=12):
    d=defaultdict(list)
    for item in rows:
        if item[group]:d[item[group]].append(item)
    return [[str(label),vector(values)] for label,values in list(d.items())[:limit]]

def history(c,pid,cut,gender):
    return [dict(x) for x in c.execute("""select l.*,f.day,f.finish,f.scope,f.competition,f.season,
         f.site,f.ground,f.fmt,f.gender,f.bpo,f.hold,case when l.team=f.one then f.two else f.one end opponent
         from line l cross join fixture f using(id) where l.pid=? and f.gender=? and f.finish<? and f.available<?
         and f.detail='indexed' and not exists(select 1 from review t where t.id=l.id)
         order by f.finish desc,l.id desc""",(pid,gender,cut,cut))]

def windows(rows,cut):
    for row in rows:
        row['year']=row['day'][:4]
        row['seasonName']=row['competition']+' · '+str(row['season']) if row['season'] else ''
        row['formatLabel']=row['fmt']+' · '+row['scope']
    return [['Career in archive',vector(rows)]]+[
        [label,vector(part)] for label,part in (
        ('Year to date',[v for v in rows if v['day'][:4]==cut[:4]]),
        ('Last 24 months',[v for v in rows if v['day']>=h.ago(cut,2)]),
        ('Last 12 months',[v for v in rows if v['day']>=h.ago(cut,1)]),
        *((f'Last {n} matches',rows[:n]) for n in (5,10,20))) if part]

def describe(c,pid,gender,fmt,circuit,cut,venue,league):
    allrows=history(c,pid,cut,gender)
    if not allrows:return
    current=[q for q in allrows if q['fmt']==fmt and (not circuit or circuit==q['scope'])]
    for row in allrows:
        row['formatLabel']=row['fmt']+' · '+row['scope']
    blocks={'Formats':series(allrows,'formatLabel',30)}
    t20=[q for q in allrows if q['fmt']=='T20']
    if t20:blocks['Formats'].append(['All T20 · unique games',vector(t20)])
    if current:
        blocks['Recent']=windows(current,cut)
        # Group compact vectors on the laptop. The browser renders one chosen row.
        for key,field,cap in [('Years','year',100),('Seasons','seasonName',160),('Teams','team',80),
                              ('Leagues','competition',100),('Venues','ground',384),('Opponents','opponent',160)]:
            if part:=series(current,field,cap):blocks[key]=part
        for item in current:
            item['teamSeason']=item['team']+' · '+item['seasonName']
        blocks['Appearances']=series(current,'teamSeason',192)
        for k,field,v in [('Here','site',venue),('This competition','competition',league)]:
            use=[x for x in current if v and x[field]==v]
            if use:blocks['Recent'].append([k,vector(use)])
    out=Counter();pos=Counter();spells=0;best=None;fifties=hundreds=hauls=0
    best_bowl=None
    for row in current:
        for ix,no,how,score,_,legal,cost,w,n,wd,nb in json.loads(zlib.decompress(row['extra'])):
            if how:out[how]+=1
            if no:pos[no]+=1
            spells+=n
            if no:
                best=score if best is None else max(best,score)
                fifties+=50<=score<100
                hundreds+=score>=100
            hauls+=w>=5
            if legal or w or wd or nb:
                if best_bowl is None or (w,-cost)>(best_bowl[0],-best_bowl[1]):
                    best_bowl=[w,cost,row['day'],row['opponent']]
    return dict(since=allrows[-1]['day'],last=allrows[0]['finish'],before=cut,
           canonical=h.stable('player',pid),format=fmt,circuit=circuit or 'Mixed circuits',
           blocks=blocks,positions=pos.most_common(3),dismissals=out.most_common(),spells=spells,
           aliases=[a[0]for a in c.execute("select alias from spelling where kind='player' and uid=? order by main desc,alias limit 4",(pid,))],
           records=[best,fifties,hundreds,hauls],bestBowling86=best_bowl,calendar=len(set(q['year']for q in current)))

def duels(matrix,c,pid,opponents,fmt,gender,circuit,cut,league):
    if not opponents:return []
    rows=[]
    for side,first,second in [('Batting','bat','bowl'),('Bowling','bowl','bat')]:
        # Matrix is sparse, with a primary key directed from batter to bowler.
        buckets=defaultdict(Counter)
        wh=','.join('?'*len(opponents))
        sql=f"""select p.{second},p.id,p.attempts,p.legal,p.runs,p.outs,g.league,g.day,g.scope
         from pair p cross join game g using(id) where p.{first}=? and p.{second} in ({wh})
         and g.fmt=? and g.gender=? and g.available<? and g.day<? and g.hold=''"""
        # Use the batter-first index in both directions.
        games=defaultdict(set);approved={}
        for other,key,tries,balls,runs,w,event,date,scope in matrix.execute(sql,(pid,*opponents,fmt,gender,cut,cut)):
            if circuit and scope!=circuit:continue
            if key not in approved:
                approved[key]=c.execute("""select 1 from fixture where id=? and detail='indexed' and finish<? and available<?
                    and not exists(select 1 from review where id=?)""",(key,cut,cut,key)).fetchone()
            if not approved[key]:continue
            for label,ok in [('Career',True),('Last 24 months',date>=h.ago(cut,2)),('This league',bool(league and league==event))]:
                if not ok:continue
                k=(other,label);buckets[k].update(dict(tries=tries,balls=balls,runs=runs,w=w));games[k].add(key)
        for (other,label),s in buckets.items():
            person=opponents[other]
            name,token=person if isinstance(person,tuple) else (person,None)
            rows.append([side,name,label,len(games[other,label]),s['tries'],s['balls'],s['runs'],s['w'],token])
    return rows

def eligible(c,m,t):
    cut=r.day(min(t,m['start']));result=defaultdict(list)
    for i,side in enumerate(m.get('squad') or m.get('xi') or []):
        extra=(m.get('xi')or [[],[]])[i]
        for provider in dict.fromkeys([*side,*extra]):
            v=r.get(c,'link:'+provider,{})
            p=v.get('permanent')
            if (p and h.PID.fullmatch(p) and not v.get('conflict') and v.get('end',0)>t
                    and v.get('asof') and v['asof']<cut and provider in m.get('people',{})):
                result[p].append((provider,i,v['end']))
    return {p:values[0] for p,values in result.items() if len(values)==1}

def books(c,m,t):
    import league76,match71
    root=r.core.ROOT;db=h.path(root)
    if not db.is_file() or (root/'private/server35.flag').exists():return
    people=eligible(c,m,t)
    if not people or len(people)>80:return
    cut=r.day(min(t,m['start']))
    circuit=match71.circuit74(m)
    comp=league76.league(m) or league76.clean(m.get('league'))
    stadium=league76.site(m)[0]
    by={}
    with closing(h.open_index(db)) as idx,closing(h.open_index(root.parent/'MatchPulse/ProfileIndex53/evidence.sqlite')) as matrix:
        idx.execute('begin');matrix.execute('begin')
        if dict(matrix.execute('select * from meta')).get('ready')!='1':return
        for pid,(pp,side,end) in people.items():
            data=describe(idx,pid,m['gender'],m['format'],circuit,cut,stadium,comp)
            if not data:continue
            opponents={other:(m['people'][key]['name'],r.digest(['rz',key])[:18]) for other,(key,otherSide,_)in people.items() if otherSide!=side}
            data['duels']=duels(matrix,idx,pid,opponents,m['format'],m['gender'],circuit,cut,comp)
            data['until']=min(t+86400,*[v[2]for v in people.values()])
            # Preserve the core report for unusually large careers. Mark any clipped groups.
            while len(r.enc(data))>129000:
                pool={k:v for k,v in data['blocks'].items() if k not in ('Recent','Formats','Years') and len(v)>1}
                if not pool:
                    if len(data.get('duels',[]))<2:break
                    data.setdefault('limited86',{}).setdefault('Matchups',len(data['duels']))
                    del data['duels'][max(1,len(data['duels'])*3//4):]
                    continue
                key=max(pool,key=lambda k:len(r.enc(pool[k])))
                data.setdefault('limited86',{}).setdefault(key,len(pool[key]))
                del pool[key][max(1,len(pool[key])*3//4):]
            by[r.digest(['rz',pp])[:18]]=data
    if by:return by

def profile(c,s,mid,token,t):
    """Local only, current display policy and fixture association must both match."""
    import rz_match69 as mx,match71
    if not s.get('forecast') or not s.get('transfer') or not r.allowed(s,t):return
    m=r.get(c,'fixture:'+mid)
    if not m or r.bound(s,m['received'])<=t or m['status']=='Completed' and t-m['start']>7*86400:return
    roster=match71.roster(c,m,t)
    if not any(r.digest(['rz',p])[:18]==token for side in (roster.get('squad')or[])+(roster.get('xi')or[])for p in side):return
    import profiles83
    mark=r.get(c,'generation83:'+m['mid'],{})
    if mark and (mark['policy']!=profiles83.policy(s) or not profiles83.matches(m,mark) or mark['until']<=t):return
    row=r.get(c,'bio82:'+m['mid']+':'+token,{})
    book=row.get('payload') or {}
    if not book or row.get('scope')!=mx.cohort(m) or row.get('until',0)<=t:return
    deadline=min(row['until'],mark.get('until',row['until']),r.bound(s,m['received']),s.get('end') or float('inf'))
    if book.get('before','9999')>r.day(min(m['start'],t)):return
    return dict(player82=book,until82=deadline,person82=token,edition83=mark.get('id','')[:20])

def receive(c,mid,facts,lease,t):
    # Keep full biographies off the hot match timeline.
    if 'library82' not in facts:return
    entries=facts.pop('library82',{}) or {}
    aliases={};deadline=lease
    for token,book in entries.items():
        if not isinstance(book,dict) or len(token)!=18 or not all(i in '0123456789abcdef'for i in token):continue
        end=min(lease,book.get('until',0))
        if end>t and len(r.enc(book))<=130000:
            r.put(c,'bio82:'+mid+':'+token,dict(scope=facts['scope'],payload=book,until=end),end)
            aliases[token]=[a for a in book.get('aliases',[]) if isinstance(a,str) and len(a)<=96][:4]
            deadline=min(deadline,end)
    if aliases:r.put(c,'aliases82:'+mid,dict(scope=facts['scope'],by=aliases,until=deadline),deadline)
    else:r.remove(c,'aliases82:'+mid)
    # A single record for each player, superseding the previous version.
    for key, in c.execute("select id from cg_ext_roanuz66 where id glob ?",('bio82:'+r.key(mid)+':*',)).fetchall():
        if key.rsplit(':',1)[-1] not in aliases:r.remove(c,key)

def cached(c,m,t):
    import rz_match69 as mx
    file=h.path(r.core.ROOT)
    if not file.is_file():return {}
    slot='cached82:'+m['mid']
    links=eligible(c,m,t)
    with closing(h.open_index(file)) as idx:
        generation=h.value(idx,'projection',h.value(idx,'cutoff'))
    stamp=r.digest(['identity86',mx.cohort(m),r.day(min(t,m['start'])),links,[sorted(x) for x in m.get('squad') or []],[sorted(x) for x in m.get('xi') or []],generation])
    entry=r.get(c,slot,{})
    if entry.get('stamp')==stamp and entry.get('end',0)>t+300:return entry['data']
    block=books(c,m,t) or {}
    if block:
        end=min(x['until']for x in block.values())
        r.put(c,slot,dict(stamp=stamp,end=end,data=block),end)
    return block

def report(root):
    file=h.path(root)
    if not file.is_file():return {}
    with closing(h.open_index(file)) as c:
        if not h.value(c,'cutoff'):return {}
        total,ok,earliest,latest,seasons=c.execute("""select count(*),sum(detail='indexed'),min(day),max(finish),
            count(distinct competition||'/'||season||'/'||gender) from fixture""").fetchone()
        missing=c.execute('select count(*)from review').fetchone()[0]
        unknown=c.execute("select count(*) from fixture where reason like '%player%' or reason like '%role%'").fetchone()[0]
        people=c.execute('select count(distinct pid) from line').fetchone()[0]
        groups=[list(z) for z in c.execute("""select fmt,gender,scope,count(*),sum(detail='indexed') from fixture
            group by fmt,gender,scope order by fmt,gender,scope""")]
        return dict(matches=total,verified=ok or 0,start=earliest,end=latest,seasons=seasons,players=people,groups=groups,
          manual=missing,identityHolds=unknown,size=file.stat().st_size,last=json.loads(h.value(c,'last','{}')))
