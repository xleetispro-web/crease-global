import sqlite3,time,json,re,core,world,collections,math
from contextlib import closing
def connect(read=True):
 p=core.DATA/'players33.db'
 if p.is_symlink() or p.is_junction() or (p.exists() and p.stat().st_nlink!=1):raise ValueError()
 return sqlite3.connect(p.as_uri()+('?mode=ro' if read else '?mode=rwc'),uri=True,timeout=6)
def update(limit=40000):
 with closing(connect(False)) as c,world.database() as src:
  c.executescript("""create table if not exists known(id primary key,t);
  create table if not exists roster(pid,name,team,id,primary key(pid,id,team));
  create index if not exists rostername on roster(name collate nocase);""")
  done=set(x[0] for x in c.execute('select id from known'))
  n=0
  for k, in src.execute('select id from games order by date desc'):
   if k in done:continue
   info=world.raw(k)['info'];ids=info['registry']['people']
   c.executemany('insert or ignore into roster values(?,?,?,?)',((ids[a],a,t,k) for t,players in info.get('players',{}).items() for a in players if a in ids))
   c.execute('insert into known values(?,?)',(k,time.time()));n+=1
   if n%250==0:c.commit()
   if n>=limit:break
  c.commit()
  if n or not c.execute("select 1 from sqlite_master where name='names33'").fetchone():
   with c:
    c.execute("drop table if exists names33")
    c.execute("create table names33 as select pid,name,count(*) games from roster group by pid,name")
  return n,c.execute('select count(distinct pid),sum(games) from names33').fetchone()
if __name__=='__main__':
 from pathlib import Path
 core.DATA=Path('../study29').resolve()
 print(update())


def report(q):
 term=q.get('term','').strip();cut=q.get('cut','2099-01-01');fmt=q.get('fmt','')
 import datetime
 if len(term)>70 or len(fmt)>24 or datetime.date.fromisoformat(cut).isoformat()!=cut:raise ValueError()
 with closing(connect()) as db:
  count=db.execute('select count(distinct pid),sum(games),(select max(t) from known) from names33').fetchone()
  found=db.execute("select pid,min(name),sum(games) from names33 where pid=? or instr(lower(name),lower(?))>0 group by pid order by 3 desc limit 60",(term,term)).fetchall()
  out=dict(count=count,found=found)
  if not re.fullmatch('[a-f0-9]{8}',term):return out
  roster={k:(name,t)for k,name,t in db.execute('select id,name,team from roster where pid=?',(term,))}
 with world.database()as src:
  rows=list(src.execute("select * from stats s join games g using(id) where s.pid=? and g.end<? and g.reason='' order by g.end desc,g.id desc",(term,cut)))
 out['formats']=sorted(set(r['format']for r in rows))
 if not fmt and rows:fmt=rows[0]['format']
 rows=[r for r in rows if r['format']==fmt]
 def summary(label,rr):
  r,b,h,o,c,l,w,d=[sum(x[k]for x in rr)for k in 'r b bounds outs conceded legal wkts dots'.split()]
  ratio=lambda a,b:round(a/b,2)if b else None
  return [label,len(rr),r,b,ratio(r,o),ratio(100*r,b),ratio(100*h,b),l,w,ratio((5 if fmt=='Hundred' else 6)*c,l),ratio(100*d,l)]
 import research34
 import evolution35
 out['breaks35']=[]
 out['shift']=[]
 for role in ('bat','bowl'):
  sample=[(r['r'],r['b'],r['outs'],r['conceded'],r['legal'],r['wkts']) for r in rows if r['b' if role=='bat' else 'legal']>0][:20]
  z,k,d=evolution35.change(sample,role)
  if k:out['breaks35'].append([role,k,round(z,2),round(d,3),k if abs(z)>3.5 else 12])
  shift=research34.change(sample,role)
  if shift:out['shift'].append([role,shift['signal'],*[round(shift[k],3)for k in ('delta','lo','hi')]])
 def groups(key):
  g=collections.defaultdict(list)
  for r in rows:g[r[key][:4] if key=='date' else r[key]].append(r)
  return [summary(k,v)for k,v in g.items()]
 import training35
 out['ability35']=training35.person(term,fmt,cut)
 out.update(fmt=fmt,windows=[summary('Career',rows)]+[summary('Last '+str(n),rows[:n])for n in (3,5,10,20)]+[summary('Previous ten',rows[10:20])],years=groups('date'),venues=groups('venue'),competitions=groups('competition'),
 history=[[r['end'],r['id'],*roster.get(r['id'],['','']),r['team1']+' / '+r['team2'],r['r'],r['b'],r['legal'],r['wkts']]for r in rows])
 contacts=collections.defaultdict(lambda:[0,0,0,0]);dismiss=collections.Counter()
 for r in rows[:20]:
  for n in range(1,len(json.loads(r['innings']))+1):
   try:m=world.replay(r['id'],n)
   except (ValueError,KeyError,IndexError):continue
   for b in m['balls']:
    if term not in (b['batter_id'],b['bowler_id']):continue
    bat=b['batter_id']==term
    peer='bowler' if bat else 'batter'
    k=('Bat' if bat else 'Bowl',b[peer],b[peer+'_id'])
    v=contacts[k];v[0]+=1;v[1]+=b['bat'];v[2]+=b['runs']==0;v[3]+=int(b['wicket'])
    if b['dismissal']:dismiss[k[0],b['dismissal']]+=1
 out.update(pairs=[[*k,*v]for k,v in sorted(contacts.items(),key=lambda x:-x[1][0])],events=[[*k,v]for k,v in dismiss.items()])
 return out

