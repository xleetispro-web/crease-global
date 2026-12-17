"""Scheduled, bounded learning using immutable v20.17 splits and a separate pre-test freeze."""
import collections as co,math,time,sqlite3,json,hashlib,os,datetime as dt,shutil
from contextlib import closing
import memory37 as m,learn37 as l,timeline38 as tl,archive29 as ar,core
from memory37 import check,event
REV='chronological-38.1'
def init(c):
    c.executescript("""
    create table if not exists inputs38(sig primary key,game,g,version,available,history,sha,body);
    create table if not exists jobs38(id primary key,g,ref,at,ready,stage,hash,artifact,report,decision);
    create table if not exists scores38(job,game,sig,stamp,n,sha,body,primary key(job,game)) without rowid;
    create table if not exists reviews38(stamp primary key,rev,records,games,versions,observations,features,jobs,bytes);

    create index if not exists revtime38 on revisions(game,stamp);
    """)
def rowset(c,ref):
    return list(c.execute("""select u.game,u.part,u.sig,u.n,b.id,b.version,b.g,b.day,b.end,b.comp,b.site
      from usage37 u join matrix a on a.sig=u.sig join books b on b.version=a.version join current37 w on w.id=b.id
      where u.run=? order by b.day,b.game""",(ref,)))
def cached(c,row):
    v=c.execute('select sha,body from inputs38 where sig=?',(tl.REV+row['sig'],)).fetchone()
    check(v and ar.digest(v[1])==v[0],'Temporal receipt');return ar.unpack(v[1])
def matrix(c,row):
    v=c.execute('select sha,body from matrix where sig=?',(row['sig'],)).fetchone()
    check(v and ar.digest(v[1])==v[0],'Static receipt');return ar.unpack(v[1])
def build(c,g,rows,stop):
    existing=set(v[0]for v in c.execute('select sig from inputs38 where g=?',(g,)))
    todo=[v for v in rows if tl.REV+v['sig']not in existing]
    if not todo:return True
    duels=set()
    for v in todo:
        for i,j,ph,a,z,*_ in matrix(c,v):
            if a and z:duels.add((a,z))
    live=tl.Rolling(duels);chain=hashlib.sha256()
    history=iter(c.execute("""select b.* from books b join current37 p on p.id=+b.id
           where g=? and end<? and provider='Cricsheet' order by end,game""",(g,todo[-1]['day'])))
    prior=next(history,None)
    for n,row in enumerate(todo):
        if stop():return False
        while prior and prior['end']<row['day']:
            live.add(prior);chain.update(prior['version'].encode())
            prior=next(history,None)
        check(live.last<tl.ordinal(row['day']))
        data=matrix(c,row)
        pairs={(v[3],v[4])for v in data};players={pid for pair in pairs for pid in pair}
        tech=tl.evidence(c,row['day'],tl.before(row['day']))
        view=live.view(row,players,pairs,{v[0]for v in data},tech)
        blob=ar.pack(view)
        with c:c.execute("insert or ignore into inputs38 values(?,?,?,?,?,?,?,?)",
           (tl.REV+row['sig'],row['game'],g,row['version'],time.time(),chain.hexdigest(),ar.digest(blob),blob))
    with c:event(c,'temporal inputs',g,games=len(todo),pid=os.getpid())
    return True
def review(c):
    prev=c.execute('select max(stamp) from reviews38').fetchone()[0]
    if prev and time.time()-prev<259200:return
    games,n=c.execute('select count(*),sum(n) from books join current37 using(id)').fetchone()
    stats=[c.execute('select count(*) from '+k).fetchone()[0]for k in ('people','facts','inputs38','jobs38')]
    with c:c.execute('insert into reviews38 values(?,?,?,?,?,?,?,?,?)',(time.time(),REV,n,games,*stats,shutil.disk_usage(core.DATA).free))
def run(c,stop=lambda:False):
    init(c);review(c)
    import forward38
    forward38.screen(c)
    if stop():return
    if (core.DATA/'server35.flag').exists():return
    for ref in c.execute("""select * from runs where phase='complete' and id in
      (select id from (select id,row_number()over(partition by g order by updated desc) n from runs where phase='complete')where n=1)
      order by case g when 'T20/male' then 0 else 1 end,updated""").fetchall():
        if stop():return
        g=ref['g'];job=m.ident([REV,tl.REV,ref['id'],ref['hash']])
        prev=c.execute('select * from jobs38 where id=?',(job,)).fetchone()
        if prev and prev['stage']=='complete':continue
        rows=rowset(c,ref['id'])
        if len(rows)!=c.execute('select count(*) from usage37 where run=?',(ref['id'],)).fetchone()[0]:continue
        if not prev:
            with c:
                c.execute("insert into jobs38 values(?,?,?,?,null,'intake',null,null,null,null)",(job,g,ref['id'],time.time()))
                event(c,'scheduled38',job,group=g,pid=os.getpid())
        if not build(c,g,rows,stop):return
        if not prev or prev['stage']=='intake':
            with c:c.execute("update jobs38 set stage='prepared' where id=?",(job,))
        if stop():return
        import adjust38
        adjust38.run(c,job,ref,rows,stop)
        return
