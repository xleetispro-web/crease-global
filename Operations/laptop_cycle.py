"""Low-priority Windows laptop task. Offline. No public listener or provider calls."""
from pathlib import Path
import os,sys,ctypes,json,time,hashlib,sqlite3,shutil,datetime
from contextlib import closing
OPS=Path(__file__).resolve().parent
HOME=OPS.parent
APP=HOME/'Training'
STATE=OPS/'state.json'
sys.path.insert(0,str(OPS))
from model_archive import PIN,check,sha,write,canonical,export,SOURCES
import relay_status
os.environ.update(CREASE_OFFLINE='1',CREASE_DATA=str(APP/'private'))
os.chdir(APP)
sys.path.insert(0,str(APP))

def version():
    h=hashlib.sha256()
    h.update(PIN.encode())
    for db,t,col,fields in SOURCES:
        p=APP/'private'/(db+'.db')
        with closing(sqlite3.connect(p.as_uri()+'?mode=ro',uri=True,timeout=4)) as c:
            c.execute('pragma trusted_schema=off')
            for row in c.execute(f'select {fields},{col} from {t} where {col} is not null order by 1,2'):
                h.update(canonical(row[:-1]))
                h.update(row[-1] if isinstance(row[-1],bytes)else row[-1].encode())
            if db in ('research34','evolution35'):
                h.update(canonical(c.execute('select * from selected order by g').fetchall()))
    for n in ('news.json','opening.json'):
        f=APP/'private/models'/n
        if f.is_file():h.update(f.read_bytes())
    return h.hexdigest()

def status(state):
    state['checked']=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
    write(STATE,canonical(state))
    lines=['CREASE GLOBAL    |    PC TRAINING',state['checked'],'',
           'Laptop worker    '+state.get('worker','Waiting'),
           'Last good check  '+state.get('last_success','No completed check since update'),
           'Memory fits      '+str(state.get('fits','Not checked'))+' completed | last '+state.get('last_fit','Unverified'),
           'Training inputs  '+state.get('eligibility','Not checked'),
           'Next action      '+state.get('next','Check worker state'),
           'Memory holds     '+str(state.get('pending','Checking')),
           'RDP relay        '+state.get('relay','Unpaired'),
           'Server contact   '+state.get('contact','Not confirmed'),
           'Commentary link  '+state.get('words','Not connected'),
           'Server queue     '+state.get('backlog','Unknown'),
           'Commentary       '+state.get('study',{}).get('state','Waiting for authorized data'),
           'Model archive    '+state.get('archive','Not checked'),
           'Remote staging   '+state.get('stage','Off until paired'),
           'Champion         No automatic production replacement',
           '', 'Manager controls are in Start Training. Pause safely stops future work.',
           'The Exchange folder accepts only encrypted packages from a verified pair.']
    write(HOME/'Status.txt',('\r\n'.join(lines)+'\r\n').encode())

def cycle(state):
    import bootstrap
    check(not APP.is_symlink() and not APP.is_junction() and not (APP/'private/server35.flag').exists())
    check(sha((APP/'FILES.sha256').read_bytes())==PIN)
    bootstrap.verify_app()
    import manager35 as m,core,auto37,relay38,sync35
    check(core.ROOT==APP and core.DATA==APP/'private')
    cfg=sync35.config()
    check(not cfg or cfg['role']=='Laptop')
    state.update(worker='Checking',stage='No upload',relay='Unpaired',contact='Not confirmed',
                 words='Not connected',backlog='Unknown')
    receive=False
    if time.time()>=state.get('study',{}).get('until',0):state.pop('study',None)
    p=core.DATA/'manager35'
    if (p/'eligible-window.db').exists():
        import relay_learning
        relay_learning.run(core.DATA,{},receive=False)
    if not (p/'auto').exists() or (p/'pause').exists():
        state['worker']='Paused by owner';return
    if cfg and cfg.get('transfer') is True:
        try:
            result=relay38.tick()
            state['relay']=str(result.get('status','Pending'))
            receive=relay_status.summarize(state,result,relay38.report(),time.time())
        except Exception as e:state['relay']='Held '+type(e).__name__
        try:state['sync']=m.sync_tick().get('status','Pending')
        except Exception as e:state['sync']='Held '+type(e).__name__
    else:
        if cfg:state['relay']='Transfer disabled'
        state.pop('study',None)
    if auto37.disabled() or shutil.disk_usage(HOME).free<4*1024**3:
        state['worker']='Paused by resource or training policy';return
    with m.guard():
        if receive:
            try:
                import relay_learning
                state['study']=relay_learning.run(core.DATA,state.get('study',{}),state.get('model_hash',''))
            except Exception as e:state['study']={'state':'Held '+type(e).__name__}
        if time.time()-state.get('last_training',0)>=3600:
            state['worker']='Checking eligible training inputs';status(state)
            info=auto37.step(one=True)
            state['last_training']=time.time()
            state['last_result']=str(info)[:90] if isinstance(info,str) else 'Checked'
            state['held']=sum('Held' in str(v) for v in info.values()) if isinstance(info,dict) else 0
        state['worker']=state.get('last_result','Waiting')
        if state.get('held'):state['worker']+=' with held work'
        if (core.DATA/'memory37.db').exists():
            with closing(sqlite3.connect((core.DATA/'memory37.db').as_uri()+'?mode=ro',uri=True))as db:
                state['pending']=db.execute('select count(*) from pending').fetchone()[0]
                n,t=db.execute("select count(*),max(updated) from runs where phase='complete' and model is not null").fetchone()
                state['fits']=n
                state['last_fit']=relay_status.stamp(t) if t else 'None'
                collision=db.execute("select count(*) from pending where reason='Role collision'").fetchone()[0]
                state['eligibility']=str(collision)+' identity conflicts held. '+('Review source grants in Training Manager.' if cfg else 'No paired live source.')
                state['next']='Resolve player roles and check eligible changes' if state['pending'] else 'Await eligible new evidence'
        stamp=version()
        if stamp!=state.get('model_hash') or not (HOME/'Model history/CURRENT.txt').is_file():
            target,counts=export(APP,HOME/'Model history')
            state.update(model_hash=stamp,archive=target.name[:16]+'  |  '+str(sum(counts.values()))+' records')
        if cfg and cfg.get('transfer') and state['relay']=='Checked':
            # Only selected research packages, with matching manifests and a 24-hour expiry.
            try:
                import research34
                with closing(research34.connect(True))as c:
                    versions=sha(canonical(c.execute('select g,ver from selected order by g').fetchall()))
                if (state.get('staged')!=versions or time.time()-state.get('stage_time',0)>20*3600
                    or not sync35.exchange_path(cfg,'research').exists()):
                    n=sync35.export_models(cfg)
                    state.update(staged=versions,stage_time=time.time(),stage=str(n)+' groups staged locally, receipt unconfirmed')
                else:state['stage']='Unchanged'
            except Exception as e:state['stage']='Held '+type(e).__name__

def main():
    ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1),0x4000)
    state=json.loads(STATE.read_bytes()) if STATE.is_file() else {}
    try:
        cycle(state)
        if not state.get('worker','').startswith(('Paused','Held')):
            state['last_success']=relay_status.stamp(time.time())
    except Exception as exc:
        state['worker']='Held '+type(exc).__name__;status(state)
        if sys.stdout:print('Held',type(exc).__name__)
        return 1
    status(state)
    if sys.stdout:print(state['worker'],state['relay'],state.get('archive',''))
    return 0
if __name__=='__main__':raise SystemExit(main())
