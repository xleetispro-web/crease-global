"""On-demand, read-only explorer. Reference results never enter the scoring tables."""
import collections,json,re,math
from functools import lru_cache
import world,make_data
from datetime import date
VIEWS={
 'Results':('summaries','competition,format,gender,day,team1,team2,score1,score2,result,venue,source','day desc,competition,team1,team2','competition,day,team1,team2,venue,format,gender'),
 'Seasons':('honours','competition,format,gender,season,winner,runner,source','season desc,competition,gender','competition,format,gender,season,winner,runner'),
 'Players':('people','pid,name,aliases,games,first,last','games desc,pid','pid,name,aliases'),
 'Grounds':('grounds','vid,name,country,games,first,last,registered','games desc,vid','vid,name,country,registered')}
@lru_cache(maxsize=1)
def counts():
    with make_data.database() as c:
        return {k:c.execute('select count(*) from '+v[0]).fetchone()[0] for k,v in VIEWS.items()}
def query(q):
    kind=q.get('directory','Results');term=q.get('term','').strip()
    if kind not in VIEWS:raise ValueError('Unknown directory')
    i=q.get('page',0)
    if not 0<=i<5000:raise ValueError('Page out of range')
    source,cols,order,fields=VIEWS[kind]
    fields="||' '||".join("coalesce("+s+",'')" for s in fields.split(','))
    cond=' where instr(lower('+fields+'),lower(?))>0 ' if term else ' '
    args=[term] if term else []
    if source in ('summaries','honours'):
        for field in ('gender','format'):
            if q.get(field):
                cond+=(' and ' if args else ' where ')+field+'=? ';args.append(q[field])
    with make_data.database() as c:
        n=c.execute('select count(*) from '+source+cond,args).fetchone()[0]
        records=[dict(r) for r in c.execute('select '+cols+' from '+source+cond+' order by '+order+' limit 25 offset ?',args+[25*i])]
    return dict(directory=kind,items=records,total=n,page=i,counts=counts())
def profile(q):
    kind=q.get('directory');key=q.get('entity')
    if kind not in ('Players','Grounds') or not key:raise ValueError('Select a player or venue')
    person=kind=='Players'
    table='people' if person else 'grounds'
    col='pid' if person else 'vid'
    with make_data.database() as c:
        r=c.execute('select * from '+table+' where '+col+'=?',(key,)).fetchone()
        if not r:raise ValueError('No profile available')
        item=dict(r)
    with world.database() as db:
        if person:
            stats=[dict(r) for r in db.execute("""select format,gender,count(*) games,sum(r) runs,sum(b) faced,sum(bounds) boundaries,sum(outs) dismissals,
                 sum(conceded) conceded,sum(legal) bowled,sum(wkts) wickets,sum(dots) dots from stats join games using(id)
                 where pid=? group by 1,2 order by games desc""",(key,))]
            matches=[dict(r) for r in db.execute("""select id,date,format,gender,competition,team1,team2,venue,r,b,legal,wkts from stats join games using(id)
                    where pid=? order by date desc,id desc limit 12""",(key,))]
        else:
            item['coords']=json.loads(item['coords'])
            stats=[dict(r) for r in db.execute("""select format,gender,count(*) games,round(avg(json_extract(innings,'$[0][1]')),1) mean,
                min(json_extract(innings,'$[0][1]')) lo,max(json_extract(innings,'$[0][1]')) hi,
                sum(result=toss and result in (team1,team2)) tossWins,sum(result in (team1,team2) and toss!='') decisive,
                sum(json_extract(innings,'$[1][1]')>json_extract(innings,'$[0][1]')) chases from games where vid=? and reason=''
                group by 1,2 order by games desc""",(key,))]
            matches=[dict(r) for r in db.execute("""select id,date,format,gender,competition,team1,team2,venue,result from games
               where vid=? order by date desc,id desc limit 12""",(key,))]
    return dict(directory=kind,profile=item,stats=stats,recent=matches)
@lru_cache(maxsize=128)
def splits(fmt,gender,day,a,b,venue):
    # Indexed lookup for the last 50 earlier regular appearances. Do not include current-day events.
    result={}
    if not a and not b:return result
    with world.database() as db,make_data.database() as c:
        for pid,role in ((a,'bat'),(b,'bowl')):
            if not pid:continue
            condition='(s.b>0 or s.outs>0)' if role=='bat' else 's.attempts>0'
            rows=db.execute("""select id,s.r,s.b,s.wkts,s.legal,vid from stats s join games using(id)
                      where s.pid=? and end<? and format=? and gender=? and reason='' and """+
                      condition+' order by end desc,id desc limit 50',(pid,day,fmt,gender)).fetchall()
            acc=collections.Counter();modes=collections.Counter()
            for r in rows:
                if r['vid']==venue:
                    acc.update(local=1,groundRuns=r['r'],groundWickets=r['wkts'])
                s=c.execute('select * from splits where pid=? and id=?',(pid,r['id'])).fetchone()
                if s:
                    acc.update({k:s[k] for k in s.keys() if type(s[k]) is int})
                    acc.update(covered=1)
                    if s['mode']:modes[s['mode']]+=1
            if rows:
                result[role]=dict(games=len(rows),metrics=dict(acc),dismissals=dict(modes.most_common()))
    return result
def detail(m,balls,key):
    if not balls or not m.get('date') or not m.get('gender'):return {}
    if not m.get('indexed') and not key.startswith('live-'):return {}
    latest=world.mapped(key,m,balls)[-1] if key.startswith('live-') else balls[-1]
    vid=world.game(m['match_id'])['vid'] if m.get('indexed') else None
    return splits(m['format'],m['gender'],m['date'],latest.get('batter_id'),latest.get('bowler_id'),vid)
