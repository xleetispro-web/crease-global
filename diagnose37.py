"""Checkpoint prediction errors. Group by date and test for repeated bias on independent dates."""
import time,math,collections as co,statistics,json
import memory37 as m,archive29 as ar,core,features29 as f
from memory37 import check,event
MODEL='windows30:published-functions:v1'
def init(c):
    c.executescript("""
    create table if not exists check37(game,version,model,at,n,sha,body,primary key(game,version,model)) without rowid;
    create table if not exists errors37(model,g,kind,label,horizon,n,days,bias,mae,uncertainty,primary key(model,g,kind,label,horizon)) without rowid;
    """)
def settle(c,book,v):
    check((v['game'],v['group'],v['day'],v['source'])==(book['game'],book['g'],book['day'],book['sha']))
    frames=m.decoded(book);log=[];seen=set()
    for inn,j,phase,items in v['rows']:
        if not phase:continue
        check(0<inn<=len(frames) and (inn,j)not in seen)
        seen.add((inn,j));rows=frames[inn-1][4];check(0<=j<len(rows))
        score=sum(b[5] for b in rows[:j]);legal=sum(b[3]for b in rows[:j]);unit=f.config(book['g'].split('/')[0])[1]
        prefix=[0];total=0
        for ball in rows[j:]:
            total+=ball[5]
            if ball[3]:prefix.append(total)
        def runs(n):return prefix[n]if n<len(prefix)else total
        left=unit-legal%unit
        for k,data in items.items():
            p,y=data[:2]
            if k=='current_total':continue
            if k in ('match','ball'):
                if k=='ball':
                    true=str(rows[j][5]);check(y==(true if true in p else 'other'))
                check(y in p and abs(sum(p.values())-1)<1e-6)
                err=float(max(p,key=p.get)==y)-max(p.values())
            elif k=='chase':
                err=y-p
            else:
                actual=score+total if k=='innings'else runs(left)if k=='current'else runs(left+unit)-runs(left)if k=='next'else runs(int(k)*unit)
                check(y==actual,'Recount mismatch')
                err=y-p
            check(math.isfinite(err))
            log.append((inn,j+1,phase,rows[j][0],rows[j][2],k,p,y,err))
    raw=ar.pack(log)
    with c:c.execute('insert or ignore into check37 values(?,?,?,?,?,?,?)',(book['game'],book['version'],MODEL,time.time(),len(log),ar.digest(raw),raw))
def summarize(c):
    groups=co.defaultdict(lambda:co.defaultdict(lambda:[0,0.,0.]))
    for day,g,site,comp,sha,body in c.execute("""select b.day,b.g,b.site,b.comp,q.sha,q.body from check37 q join books b on q.version=b.version
           join current37 l on l.id=+b.id where q.model=?""",(MODEL,)):
        check(sha==ar.digest(body))
        for _,_,ph,a,z,k,p,y,err in ar.unpack(body):
            for kind,key in (('all','all'),('ground',site),('competition',comp),('phase',ph),('actual batter',a),('actual bowler',z)):
                if key:
                    cell=groups[g,kind,key,k][day]
                    cell[0]+=1;cell[1]+=err;cell[2]+=abs(err)
    rows=[]
    for key,values in groups.items():
        n,b,e=map(sum,zip(*values.values()))
        if key[1]!='all'and n<12:continue
        errs=[v[1]/v[0]for v in values.values()]
        half=5.5*statistics.stdev(errs)/math.sqrt(len(errs)) if len(errs)>=16 else None
        rows.append((MODEL,*key,n,len(errs),b/n,e/n,half))
    with c:
        c.execute('delete from errors37 where model=?',(MODEL,))
        c.executemany('insert into errors37 values(?,?,?,?,?,?,?,?,?,?)',rows)
        event(c,'checkpoint errors',MODEL,groups=len(rows))
def run(c,budget=6):
    import learn37
    init(c);started=time.monotonic();n=0
    cache=core.DATA/'windows30'
    if cache.is_symlink()or cache.is_junction():raise ValueError('Cache')
    available={p.stem:p for p in cache.glob('*.bin') if p.is_file() and not p.is_symlink() and p.stat().st_size<=8*1024**2}
    queue=[]
    for b in c.execute("""select b.game,b.g,b.version,b.day from books b join current37 l on l.id=+b.id where
     b.provider='Cricsheet' and b.day>'2025-12-31' and (b.end<='2026-10-31' or b.day>'2026-12-16') and
     not exists(select 1 from check37 q where q.game=b.game and q.version=b.version and q.model=?) order by day""",(MODEL,)):
        if b['game']in available or b['day']>'2026-12-16' and b['g']in learn37.r.GROUPS:queue.append(b)
    opened=learn37.reserve(c)
    for meta in queue:
        if time.monotonic()-started>budget:break
        if meta['day']>'2026-12-16'and not opened:continue
        key=meta['game'];b=c.execute('select * from books where version=?',(meta['version'],)).fetchone()
        if key in available:v=ar.unpack(available[key].read_bytes())
        else:
            import windows30
            v=windows30.evaluate(key,False)
            v.update(game=key,group=b['g'],day=b['day'],source=b['sha'])
        settle(c,b,v);n+=1
    total=c.execute('select count(*)from check37').fetchone()[0]
    if m.state(c,'window_count')!=total:
        summarize(c)
        with c:m.store(c,'window_count',total)
    return n
