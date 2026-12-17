"""Bounded multi-consumer queue inside the laptop learning process. One write lease via manager35."""
import json,time,os,sqlite3,collections as co,contextlib,datetime as dt
import memory37 as m,core,archive29 as ar
REV='workers-39a'
# These adapters are many-to-many. The original on-request checks still run at prediction time.
MAP=[
 ('Player form','Batting Bowling History'),('Player evolution','History Batting Bowling'),
 ('Batting technique','Batting News'),('Bowling technique','Bowling News'),
 ('Dynamic matchup','Matchup History'),('Ground','Ground History'),('Pitch evolution','Pitch Ground'),
 ('Weather','Weather'),('Dew evidence','Weather Pitch'),('Commentary','News Experts Source checks'),
 ('Match pressure','Match Phase Score checks'),('Team strategy','Teams Toss Phase'),
 ('Partnership','Match Batting Teams'),('League and venue','Tournament Ground Phase History'),
 ('News and evidence','News Experts Source checks'),('Live behaviour','Match Batting Bowling Phase'),
 ('Prediction errors','Accuracy Score checks Prediction checks'),('Research','Prediction checks Accuracy')]
LANES={'league':(14,), 'signals':(1,2,3,4,5,6,11,12,13,16),'facts':(3,4,7,8,9,10,15),'errors':(17,),'research':(18,)}
WAIT={7:'No permitted pitch observation',8:'No eligible weather',9:'No measured spread or wet-ball evidence',
      10:'No new permitted commentary',15:'No permitted timestamped news or expert evidence'}
def init(c):
    c.executescript("""
    create table if not exists queue39(lane,k,state,next,tries,error,started,ack,amount,primary key(lane,k)) without rowid;
    create index if not exists due39 on queue39(lane,state,next);
    create table if not exists worker39(i integer primary key,label,modules,last_ok,due,received,processed,rejected,missing,
        new,wall,cpu,api,training,error,status,ack);
    create table if not exists dead39(lane,k,at,tries,error,primary key(lane,k)) without rowid;
    create table if not exists support39(fact,i,at,usable,reason,primary key(fact,i)) without rowid;
    create table if not exists faults39(id primary key,stamp,groups,summary);
    create table if not exists batches39(id integer primary key,lane,at,wall,cpu,ok,fail,units,worker);
    """)
    with c:
        c.executemany("insert or ignore into worker39 values(?,?,?,null,?,0,0,0,0,0,0,0,0,0,null,'Waiting',null)",
                      ((i,name,mods,time.time())for i,(name,mods)in enumerate(MAP,1)))
def add(c,lane,k,n=1):
    return c.execute("insert or ignore into queue39 values(?,?,'Ready',0,0,null,null,null,?)",(lane,k,n)).rowcount
def seed(c):
    for lane in ('league','signals'):
        c.execute("""insert or ignore into queue39 select ?,a.id,'Ready',0,0,null,null,null,b.n
          from current37 a join books b using(id) where b.provider in ('Cricsheet','Owner')""",(lane,))
    c.execute("insert or ignore into queue39 select 'facts',id,'Ready',0,0,null,null,null,1 from facts")
    c.execute("""update queue39 set state='Ready' where state='Superseded' and lane in ('league','signals')
               and exists(select 1 from current37 where id=k)""")
    c.execute("""update queue39 set state='Superseded' where lane in ('league','signals') and state in ('Ready','Retry')
               and not exists(select 1 from current37 where id=k)""")
    key=m.ident([list(r)for r in c.execute("select id,hash from runs where phase='complete' order by id")]+
                [list(c.execute("select count(*),sum(n) from errors37").fetchone())])
    add(c,'errors',key)
def failure(c,lane,k,error,now):
    tries=c.execute('select tries from queue39 where lane=? and k=?',(lane,k)).fetchone()[0]+1
    state='Retry' if tries<4 else 'Dead'
    c.execute('update queue39 set state=?,tries=?,next=?,error=? where lane=? and k=?',
       (state,tries,now+180*2**(tries-1),error,lane,k))
    if state=='Dead':
        c.execute('insert or replace into dead39 values(?,?,?,?,?)',(lane,k,now,tries,error))
        m.event(c,'dead39',lane,ref=k,error=error)
def recover(c):
    # Caller exclusively holds manager35.guard. No other training lease can still be active.
    for lane,k in c.execute("select lane,k from queue39 where state='Running'").fetchall():
        failure(c,lane,k,'Interrupted lease',time.time())
        m.event(c,'resumed39',lane,ref=k)
def evidence(c,k):
    z=c.execute("""select f.*,r.rights,r.until from facts f join permits r on r.id=f.permit where f.id=?""",(k,)).fetchone()
    m.check(z,'Missing permission')
    kind=z['kind'];tags=json.loads(z['features']);rules=json.loads(z['rights'])
    allowed=rules.get('retain') and (rules.get('train') or rules.get('training')) and (not z['until'] or z['until']>time.time())
    if z['version'] and not c.execute("select 1 from books join current37 using(id) where version=?",(z['version'],)).fetchone():allowed=False
    words=tags.get('literal',[])if isinstance(tags,dict)else []
    ids=set()
    if kind=='commentary':
        ids.add(10)
        if any(t.startswith(('contact/','shot/'))for t in words):ids.add(3)
        if any(t.startswith(('variation/','movement/','length/'))for t in words):ids.add(4)
    elif kind=='weather':
        ids.add(8)
        if type(tags)is list and len(tags)==7 and isinstance(tags[5],(float,int)):ids.add(9)
    elif kind=='pitch':ids.add(7)
    elif kind in ('news','expert','availability','injury','fitness'):ids.add(15)
    if any(t.startswith('dew/')for t in words):ids.add(9)
    m.check(ids,'Unknown kind')
    out={}
    for i in ids:
        usable=bool(allowed and z['received']<=time.time() and (not isinstance(tags,dict)or not tags.get('conflicts')))
        if i==15:usable=bool(usable and z['published'] and z['published']<=z['received'] and z['game'])
        c.execute('insert or ignore into support39 values(?,?,?,?,?)',(k,i,time.time(),int(usable),'Prior only' if usable else 'Check rights, revision or timing'))
        out[i]=int(usable)
    return out
def errors(c,k):
    groups=[list(x)for x in c.execute("select engine,horizon,kind,evidence,count(*),sum(n) from faults group by 1,2,3,4")]
    top=[list(x)for x in c.execute("""select g,horizon,kind,label,n,days,bias,uncertainty from errors37
           where n>=200 and days>=12 and uncertainty>0 and abs(bias)>3*uncertainty
           order by abs(bias)/uncertainty desc limit 16""")]
    c.execute("insert into faults39 values(?,?,?,?)",(k,time.time(),sum(x[4]for x in groups),
        json.dumps(dict(coverage=groups,probes=top,scope='Descriptive only. Never fit to the test labels.'))))
    return {17:sum(x[4]for x in groups)+c.execute("select count(*) from errors37").fetchone()[0]}
def handle(c,lane,k,stop):
    if lane=='facts':return evidence(c,k)
    if lane=='errors':return errors(c,k)
    if lane=='research':
        import lab39
        return lab39.execute(c,k,stop)
    b=c.execute("select b.* from books b join current37 a on a.id=+b.id where b.id=?",(k,)).fetchone()
    if not b:return {}
    frames=m.decoded(b)
    if lane=='league':
        import league39
        if b['provider']!='Cricsheet':return {}
        league39.ingest(c,b,frames)
        return {14:b['n']}
    import signals39
    return signals39.ingest(c,b,frames)
@contextlib.contextmanager
def unit(c):
    if not c.in_transaction:c.execute('begin')
    c.execute('savepoint packet')
    try:yield
    except BaseException:
        c.execute('rollback to packet')
        raise
    finally:c.execute('release packet')
def batch(c,lane,stop,seconds=18):
    import contextlib
    start=time.monotonic();cpu=time.process_time();ids=LANES[lane]
    ok=fail=0;counts=co.Counter();seen=co.Counter();problems=[]
    if lane=='league':
        import league39
        manager=league39.sources()
    else:manager=contextlib.nullcontext()
    with manager:
        while time.monotonic()-start<seconds and not stop():
            task=c.execute("""select k,amount from queue39 where lane=? and state in ('Ready','Retry') and next<=?
                and (lane<>'signals' or exists(select 1 from queue39 l where l.lane='league' and l.k=queue39.k and l.state in ('Ack','Dead')))
                limit ?""",(lane,time.time(),1 if lane=='research'else 24)).fetchall()
            if not task:break
            with c:
                c.executemany("update queue39 set state='Running',started=? where lane=? and k=?",((time.time(),lane,k)for k,_ in task))
            for k,n in task:
                try:
                    with (unit(c) if lane!='research' else c):
                        values=handle(c,lane,k,stop)
                        if values is None:
                            c.execute("update queue39 set state='Ready',started=null where lane=? and k=?",(lane,k))
                            continue
                        m.check(set(values)<=set(ids) and all(isinstance(v,int) and v>=0 for v in values.values()))
                        c.execute("update queue39 set state='Ack',ack=?,error=null where lane=? and k=?",(time.time(),lane,k))
                    counts.update(values);ok+=1
                    for i,v in values.items():seen[i]+=max(n,v)
                except Exception as exc:
                    reason=type(exc).__name__;problems.append(reason)
                    failure(c,lane,k,reason,time.time())
                    fail+=1
            c.commit()
            if lane=='research':break
    now=time.time();wall=time.monotonic()-start;cpu=time.process_time()-cpu
    with c:
        if ok or fail:c.execute('insert into batches39 values(null,?,?,?,?,?,?,?,?)',(lane,now,wall,cpu,ok,fail,json.dumps(counts),os.getpid()))
        for i in ids:
            c.execute("""update worker39 set last_ok=case when ? then ? else last_ok end,received=received+?,
               processed=processed+?,rejected=rejected+?,new=new+?,wall=wall+?,cpu=cpu+?,ack=case when ? then ? else ack end,
               error=coalesce(?,error) where i=?""",(int(i in seen and counts[i]>0),now,seen[i],counts[i],fail,counts[i],
                   wall,cpu,ok,now,problems[0]if fail else None,i))
    return ok,fail

def setup(c):
    import league39,signals39
    init(c);league39.init(c);signals39.init(c)
def checkpoint(c,lane):
    now=time.time()
    m.store(c,'master39',dict(at=now,pid=os.getpid(),rev=REV,stage=lane,next=now+180))
def tick(c,stop=lambda:False,seconds=25):
    if (core.DATA/'server35.flag').exists() or stop():return
    import manager35
    manager35.space(1024**3)
    setup(c)
    with c:
        recover(c);seed(c);checkpoint(c,'queue')
        c.execute("update worker39 set new=0,error=null")
    for lane in ('facts','errors','league','signals','research'):
        if stop():break
        try:
            with c:checkpoint(c,lane)
            if lane=='research':
                import lab39,league39
                with c:
                    if not c.execute("select 1 from queue39 where lane='league' and state in ('Ready','Retry')").fetchone():
                        league39.refresh(c)
                    lab39.plan(c)
            batch(c,lane,stop,seconds)
            with c:c.execute("delete from pending where src=?",('task:39/'+lane,))
        except Exception as exc:
            c.rollback()
            with c:
                for i in LANES[lane]:c.execute("update worker39 set error=? where i=?",(type(exc).__name__,i))
                c.execute("insert or replace into pending values(?,?,?,?)",('task:39/'+lane,time.time(),type(exc).__name__,time.time()+180))
                m.event(c,'hold39',lane,error=type(exc).__name__)
    with c:
        if c.execute("select 1 from sqlite_master where name='experiment39'").fetchone():
            import control39
            control39.refresh(c)
        checkpoint(c,'Paused' if stop()else 'Idle')
        for i,new,last,error in c.execute('select i,new,last_ok,error from worker39').fetchall():
            miss=WAIT.get(i) if not last else None
            status='Failed' if error else 'Training completed' if new and i==18 else 'Processed' if new else 'Awaiting evidence' if miss else 'No new records'
            c.execute("update worker39 set due=?,missing=?,status=? where i=?",(time.time()+180,miss,status,i))

