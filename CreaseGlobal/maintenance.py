"""Low priority background process. No optimizer runs in the web or inference threads."""
import json,os,subprocess,sys,time
import core,worker

DAY=86400
def read():
    try:
        state=json.loads((core.DATA/'maintenance.json').read_bytes())
        if isinstance(state,dict):return state
    except (OSError,ValueError):pass
    return {}
def write(state):
    dest=core.DATA/'maintenance.json'
    stage=dest.with_suffix('.tmp')
    stage.write_text(json.dumps(state,sort_keys=True,allow_nan=False),encoding='utf8')
    os.replace(stage,dest)
def due(state,now,online):
    names=[]
    for name,period in [('archive',DAY),('training',7*DAY)]:
        if name=='archive' and not online:continue
        prev=state.get(name,{})
        if prev.get('status')!='OK':period=3600
        if not prev or now-prev.get('stamp',0)>=period:names.append(name)
    return names
def archive(fetch=None):
    import updates
    if fetch is None:
        def fetch():return worker.free_get(worker.endpoint(updates.RECENT),{'Accept':'application/zip'},24_000_000)
    return updates.apply(core.DATA,fetch())
def train():
    import integrity,retrain,sports_news
    with core.db() as c:
        # A short SQL snapshot prevents waiting on the live ledger while fitting.
        import sqlite3
        from contextlib import closing
        with closing(sqlite3.connect('')) as snapshot:
            c.backup(snapshot,pages=128,sleep=.05)
            seal=integrity.verify(snapshot)
            signals=sports_news.train(core.DATA,snapshot,time.time())
            import condition_samples
            study=condition_samples.refresh(core.DATA,snapshot,time.time())
            import live_validation
            try:prospective=live_validation.weekly(snapshot,core.DATA,time.time())
            except Exception as exc:prospective={'state':'Blocked','reason':type(exc).__name__}
    return dict(ledger_rows=seal['n'],prospective=prospective,news=signals,conditions=study,opening=retrain.refresh(core.DATA))
def run():
    state=read()
    if (core.DATA/'server35.flag').exists():return state
    for job in due(state,time.time(),worker.enabled()):
        try:
            report=(archive if job=='archive' else train)()
            state[job]=dict(status='OK',stamp=time.time(),report=report)
        except Exception as error:
            state[job]=dict(status='Retry in one hour',error=type(error).__name__,stamp=time.time())
        write(state)
    import feedback28
    if feedback28.due(core.DATA,state,time.time()):
        try:
            summary=feedback28.cycle(core.DATA,state)
            state['feedback']=dict(status='OK',stamp=time.time(),report=summary)
        except Exception as err:
            state['feedback']=dict(status='Retry in one hour',error=type(err).__name__,stamp=time.time())
        write(state)
    import loop29
    if loop29.run(core.DATA,state):write(state)
    return state
def monitor(health):
    import world,sports_news
    while True:
        try:
            state=read()
            enabled=worker.enabled()
            import feedback28
            import loop29
            if (core.DATA/'server35.flag').exists():
                health['maintenance']={'mode':'Server · training delegated to laptop'}
                health['bulletins']=sports_news.collect(core.DATA)
                time.sleep(60)
                continue
            if due(state,time.time(),enabled) or feedback28.due(core.DATA,state,time.time()) or loop29.due(core.DATA,state,time.time()):
                flags=getattr(subprocess,'CREATE_NO_WINDOW',0)|getattr(subprocess,'BELOW_NORMAL_PRIORITY_CLASS',0)
                subprocess.run([sys.executable,'-B',str(core.ROOT/'maintenance.py'),'--due'],
                  cwd=core.ROOT,env=dict(os.environ,CREASE_DATA=str(core.DATA)),creationflags=flags,
                  stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=1800,check=True)
                state=read()
                import directory
                directory.splits.cache_clear()
                import six29
                six29.previous.cache_clear()
                for fn in (world.raw,world.facets,world.coverage,world.research,world.profiles,world.context):
                    fn.cache_clear()
            health['maintenance']={**state,**({} if enabled else {'archive':{'status':'Off · daily request limit or offline mode'}})}
            health['bulletins']=sports_news.collect(core.DATA)
        except Exception as e:
            health['maintenance_error']=type(e).__name__
        time.sleep(60)
if __name__=='__main__':
    if sys.argv[1:]!=['--due']:raise SystemExit('Use --due in an initialized installation')
    print(json.dumps(run()))
