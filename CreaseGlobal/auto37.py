"""A durable, offline worker. The web process only schedules a separate, low-priority child."""
from contextlib import closing
from pathlib import Path
import os,time,sys,subprocess,threading,sqlite3,json,collections
import core,manager35,archive29 as ar,memory37 as mem
LOCK=threading.Lock()
CHILD=None
def disabled():
    p=core.DATA/'manager35'
    if (core.DATA/'server35.flag').exists() or (p/'pause').exists() or not (p/'auto').is_file():return True
    import channels44
    if not channels44.training_ready():return True
    if (core.DATA/'crease.db').is_file():
        with closing(sqlite3.connect((core.DATA/'crease.db').as_uri()+'?mode=ro',uri=True,timeout=3))as c:
            if c.execute('select paused from live_controls').fetchone()[0]:return True
    return False
def wake():
    global CHILD
    import worker
    with LOCK:
        if CHILD is not None and CHILD.poll() is None:return {'status':'Busy'}
        if worker.offline() or disabled():return {'status':'Inactive'}
        if not (core.DATA/'six29.db').is_file():
            path=core.DATA/'manager35'/'experiments.db'
            if not path.is_file():return {'status':'Inactive'}
            with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=2))as db:
                if not db.execute("select 1 from sqlite_master where name='backlog40'").fetchone()or not db.execute('select 1 from backlog40 where fail<6 and due<=?',(time.time(),)).fetchone():return {'status':'Inactive'}
        env=dict(os.environ,CREASE_DATA=str(core.DATA),CREASE_OFFLINE='1',PYTHONUTF8='1')
        flags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS
        CHILD=subprocess.Popen([str(core.ROOT/'runtime/python.exe'),'-B','auto37.py','--check'],cwd=core.ROOT,
            stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,env=env,creationflags=flags)
        return {'status':'Scheduled','pid':CHILD.pid}
def retry(c,g,err):
    kind=type(err).__name__
    with c:
        c.execute('insert or replace into pending values(?,?,?,?)',('task:'+g,time.time(),kind,time.time()+300))
        mem.event(c,'held',g,error=kind)
def step(one=False):
    import learn37 as learn,streams37
    if disabled():return 'Paused'
    if not (core.DATA/'six29.db').is_file()and (core.DATA/'manager35'/'experiments.db').is_file():
        import imports40
        return imports40.tick()
    manager35.space(1024**3)
    with closing(mem.open_db())as c:
        learn.init(c)
        with c:mem.store(c,'heartbeat',dict(pid=os.getpid(),at=time.time(),state='Checking'))
        try:
            import imports40
            imports40.tick()
            with c:c.execute("delete from pending where src='task:imports40'")
        except Exception as exc:retry(c,'imports40',exc)
        streams37.run(c)
        if disabled():return 'Paused'
        try:
            changed=mem.archive(c,18,disabled)
            if changed['pending']:return 'Memory backlog'
            if changed['games']:streams37.run(c)
        except Exception as exc:
            retry(c,'archive',exc)
            return 'Held archive'
        with closing(ar.connect(core.DATA,True))as db:versions=learn.base_versions(db)
        try:
            import diagnose37
            diagnose37.run(c)
            with c:c.execute("delete from pending where src='task:windows'")
        except Exception as exc:retry(c,'windows',exc)
        import forward38
        try:
            opened=forward38.gate(c)
            with c:c.execute("delete from pending where src='task:forward'")
        except Exception as exc:
            retry(c,'forward',exc)
            opened=False
        states={}
        for g in sorted(versions,key=lambda k:(k!='ODI/female',k)):
            if disabled():return 'Paused'
            base=versions[g]
            try:
                if c.execute('select 1 from pending where src=? and retry>?',('task:'+g,time.time())).fetchone():
                    states[g]='Retry scheduled';continue
                if g in mem.state(c,'supplement43',{}).get('blocked',[]):
                    states[g]='Frozen source correction under review'
                    continue
                items=learn.plan(c,g,base,opened)
                status=learn.perform(c,g,items,base,disabled,one)
                with c:
                    c.execute('delete from pending where src=?',('task:'+g,))
                    mem.store(c,'status/'+g,dict(status=status,at=time.time(),games=len(items)))
                states[g]=status
                if one and status in ('Queued','Features','Frozen','Evaluated'):break
                if time.time()-mem.state(c,'heartbeat')['at']>=65:break
            except Exception as exc:retry(c,g,exc);states[g]='Held '+type(exc).__name__
        with c:
            c.execute("delete from pending where src='task:archive'")
            mem.store(c,'heartbeat',dict(pid=os.getpid(),at=time.time(),state='Idle',checks=states))
        if disabled():return 'Paused'
        try:
            import horizon38
            horizon38.run(c)
            with c:c.execute("delete from pending where src='task:horizons'")
        except Exception as exc:retry(c,'horizons',exc)
        try:
            import cycle38
            cycle38.run(c,disabled)
            with c:c.execute("delete from pending where src='task:temporal'")
        except Exception as exc:retry(c,'temporal',exc)
        try:
            import live38
            live38.warm(c,disabled)
            with c:c.execute("delete from pending where src='task:warm'")
        except Exception as exc:retry(c,'warm',exc)
        try:
            import network39
            network39.tick(c,disabled)
            with c:c.execute("delete from pending where src in ('task:worker','task:network39')")
        except Exception as exc:retry(c,'network39',exc)
        try:
            import meta42
            states['meta42']=meta42.run(c,disabled)
            with c:c.execute("delete from pending where src='task:meta42'")
        except Exception as exc:retry(c,'meta42',exc)
        return states
def report():
    if not (core.DATA/'memory37.db').is_file():return {}
    with closing(mem.open_db(True))as c:
        c.execute('begin')
        response=dict(schema=mem.REV,heartbeat=mem.state(c,'heartbeat'),remaining=mem.state(c,'pending'),feeds=mem.state(c,'feed'),
         memory=mem.KINDS,facts=[list(x)for x in c.execute('select kind,count(*) from facts group by kind')],
         held=[list(x)for x in c.execute('select reason,count(*)from pending group by reason')],
         permits=[list(x)for x in c.execute('select source,max(stamp)from permits group by source')],
         cycles=[],active=[list(x)for x in c.execute('select g,substr(id,1,12) from champions')],weight=0)
        response['recent']=[list(v)for v in c.execute("select stamp,kind,substr(job,1,14) from journal order by seq desc limit 12")]
        response['windows']=mem.state(c,'window_count',0)
        current=(response.get('heartbeat') or {}).get('checks',{})
        response['trigger']={}
        for group,status in current.items():
            if status not in ('Unchanged','Accumulating new games','Evaluated'):continue
            detail=mem.state(c,'threshold39/'+group,{})
            if detail.get('previous'):response['trigger'][group]=detail
        response['archive']=list(c.execute('select count(*),sum(n),max(end) from current37 a cross join books b on b.id=a.id').fetchone())
        for v in c.execute("select id,g,updated,phase,decision,report from runs order by updated desc limit 24"):
            info=json.loads(v['report'])if v['report']else {}
            response['cycles'].append(dict(id=v['id'][:16],group=v['g'],stamp=v['updated'],phase=v['phase'],decision=v['decision'],
              n=info.get('n'),fit=info.get('fit'),scores=info.get('scores',[])))
        return response
if __name__=='__main__':
    if sys.argv[1:]!=['--check'] or os.environ.get('CREASE_OFFLINE')!='1':raise SystemExit(2)
    try:
        with manager35.guard():step()
    except Exception as exc:
        if str(exc)=='Training manager already busy':raise SystemExit(0)
        with closing(mem.open_db())as c:retry(c,'worker',exc)
        raise SystemExit(1)
