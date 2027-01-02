"""Low-priority Windows laptop task. Open archive intake, offline learning and encrypted relay."""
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
os.environ.update(CREASE_DATA=str(APP/'private'))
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
    study=state.get('study',{}) if state.get('study_checked') else {}
    rows=study.get('groups',[])
    primary=state.get('primary44',{})
    tech=state.get('advanced44',{})
    groups=primary.get('groups',[])
    stamp=lambda when:relay_status.stamp(when) if when else 'None recorded'
    lines=['CREASE GLOBAL    |    PC TRAINING',state['checked'],'',
           'Public HTTPS     '+state.get('website46','No recent check') if state.get('checks46') and time.time()-state['checks46'][-1]['at']<=1800 else 'Public HTTPS     No recent check',
           'Laptop worker    '+state.get('worker','Waiting'),
           'Last good check  '+state.get('last_success','No completed check since update'),
           'Laptop mode      '+state.get('performance','Waiting'),
           'Last evaluation  '+stamp(state.get('evaluation')),
           'Last archive     '+stamp(state.get('archived')),
           'Input check      '+stamp(state.get('last_training')),
           'MatchPulse       '+state.get('pulse38','Await local study'),
           'Player archive   '+str(state.get('player54',{}).get('state','Waiting')),
           'Profile exchange '+str(state.get('profiles53',{}).get('state','No receipt')),
           'Memory fits      '+str(state.get('fits','Not checked'))+' completed | last '+state.get('last_fit','Unverified'),
           'Training inputs  '+state.get('eligibility','Not checked'),
           'Next action      '+state.get('next','Check worker state'),
           'Open ZIP         '+state.get('open43','Not checked'),
           'Open arrivals    '+str(state.get('arrivals43',{}).get('counts',{}))+' | revision holds '+str(state.get('arrivals43',{}).get('changed',[])),
           'Memory holds     '+str(state.get('pending','Checking')),
           'RDP relay        '+state.get('relay','Unpaired'),
           'Server contact   '+state.get('contact','Not confirmed'),
           'Sportmonks only  '+primary.get('state','Awaiting laptop check'),
           'Primary cards    '+str(primary.get('games',0))+' settled | '+str(primary.get('rows',0))+' attempts',
           'Primary study    '+' | '.join(k+' '+str(sum(g.get(k,0) for g in groups)) for k in ('eligible','trained','blend','test')),
           'Primary tested   '+stamp(primary.get('evaluated_at'))+' | shadow only',
           'Sportradar       '+tech.get('state','Awaiting permitted observations'),
           'Advanced data    '+str(tech.get('clocks',0))+' records | '+' | '.join(k+' '+str(sum(g.get(k,0) for g in tech.get('groups',[]))) for k in ('eligible','trained','blend','test')),
           'Commentary link  '+state.get('words','Not connected'),
           'Server queue     '+state.get('backlog','Unknown'),
           'Commentary       '+study.get('state','Waiting for authorized data'),
           'Licensed window  '+str(study.get('received',0))+' tags | '+str(study.get('clocks',0))+' clocks',
           'Latest receipt   '+stamp(study.get('last_receipt'))+' in current licensed window',
           'Relay comparison '+(' | '.join(k+' '+str(sum(g.get(k,0) for g in rows)) for k in ('eligible','trained','blend','test'))),
           'Relay evaluation '+stamp(study.get('evaluated_at'))+' in current window | research only',
           'Matchup study    '+state.get('comparison','No eligible snapshot'),
           'Model archive    '+state.get('archive','Not checked'),
           'Remote staging   '+state.get('stage','Off until paired'),
           'Champion         No automatic production replacement',
           '', 'Manager controls are in Start Training. Pause safely stops future work.',
           'The Exchange folder accepts only encrypted packages from a verified pair.']
    write(HOME/'Status.txt',('\r\n'.join(lines)+'\r\n').encode())

def open_daily(app):
    """A paired PC owns the public, no-key download. All provider polling remains on the server."""
    import core,worker,channels44 as ch,updates,sync35,archive_intake43
    import io,ssl,socket,http.client,zipfile
    check(app==core.ROOT and core.DATA==app/'private')
    if worker.offline() or (core.DATA/'server35.flag').exists():return 'Off'
    manager=core.DATA/'manager35'
    if not (manager/'pair.dpapi').is_file():return archive_intake43.refresh()
    if not (manager/'auto').is_file() or (manager/'pause').exists():return 'Paused'
    check(sync35.config()['role']=='Laptop')
    key='api_cricsheet'
    cfg=ch.settings()
    if cfg.get('pauseCalls') or ch.paused(key):return 'Network paused'
    if any(key in cfg.get(k,{}) for k in ('limits','allowances')):return 'Explicit shared limits require central dispatch'
    with core.db() as c:
        if not worker.setting(c) and c.execute("select 1 from beta_events where event in ('configure limit','newsWeather limits') limit 1").fetchone():
            return 'Owner disabled downloads'
    with closing(ch.ledger()) as ledger:
        no_dispatch=not ledger.execute('select 1 from meter where name=?',(key,)).fetchone()
        held=ledger.execute('select retry,hold from transport34 where name=?',(key,)).fetchone()
        if held and (held[0]>time.time() or held[1]):return 'Archive connection held'
    library=core.DATA/'library.db'
    check(library.is_file() and not library.is_symlink() and library.stat().st_nlink==1)
    url=updates.RECENT
    check(url=='https://cricsheet.org/downloads/recently_added_30_json.zip')
    u=worker.endpoint(url)
    with closing(sqlite3.connect(core.DATA/'memory37.db',timeout=4)) as db:
        db.execute('pragma trusted_schema=off')
        db.execute("create table if not exists fetch43(at real primary key,status text,receipt text)")
        now=time.time()
        with db:
            db.execute('begin immediate')
            old=db.execute('select at,status,receipt from fetch43 order by at desc limit 1').fetchone()
            # A paired 20.43 legacy attempt blocked before dispatch has neither a meter nor a receipt.
            denied=old and old[1]=='Cricsheet held · ValueError' and old[2]=='{}' and no_dispatch
            if old and now-old[0]<86400 and not denied:return old[1]
            db.execute("insert into fetch43 values(?,'Open ZIP interrupted',null)",(now,))
        receipt=dict(source=url,requests=0)
        try:
            # Fixed host and path, checked public address, normal certificate validation.
            # No redirects, cookies, proxy, credentials, subscription or fallback hosts.
            ip=worker.addresses(u.hostname)[0]
            ctx=ssl.create_default_context()
            with closing(http.client.HTTPSConnection(u.hostname,timeout=12,context=ctx)) as conn:
                with socket.create_connection((ip,443),timeout=12) as raw:
                    conn.sock=ctx.wrap_socket(raw,server_hostname=u.hostname)
                    check(not worker.offline() and not ch.paused(key) and not ch.settings().get('pauseCalls'))
                    receipt['requests']=1
                    conn.request('GET',u.path,headers={'Accept':'application/zip','User-Agent':'CreaseGlobal/20.43 (https://github.com/xleetispro-web/crease-global)'})
                    with conn.getresponse() as res:
                        receipt['http']=res.status
                        size=res.getheader('Content-Length')
                        framing=res.getheader('Transfer-Encoding')
                        check(res.status==200 and res.getheader('Content-Encoding','identity')=='identity')
                        check(framing is None or (size is None and framing.lower()=='chunked'))
                        check(size is None or size.isdigit() and 0<int(size)<=24000000)
                        data=res.read(24000001)
                        check(0<len(data)<=24000000 and (size is None or int(size)==len(data)))
            with zipfile.ZipFile(io.BytesIO(data)) as src:
                check(src.getinfo('LICENSE.txt').file_size<=150000 and b'ODC Attribution License (ODC-By)' in src.read('LICENSE.txt'))
            check(not worker.offline() and not ch.paused(key) and not ch.settings().get('pauseCalls'))
            check(not (manager/'pause').exists() and (manager/'auto').is_file())
            receipt.update(updates.apply(core.DATA,data))
            status='Cricsheet ODC-By | {added} new games, {unchanged} duplicates, {revisions} revisions'.format(**receipt)
        except Exception as exc:
            status='Open ZIP held | '+type(exc).__name__+' | HTTP '+str(receipt.get('http','not received'))
        with db:db.execute('update fetch43 set status=?,receipt=? where at=?',(status,json.dumps(receipt),now))
        return status

def cycle(state):
    state['study_checked']=False
    import bootstrap
    check(not APP.is_symlink() and not APP.is_junction() and not (APP/'private/server35.flag').exists())
    check(sha((APP/'FILES.sha256').read_bytes())==PIN)
    bootstrap.verify_app()
    import manager35 as m,core,auto37,relay38,sync35
    try:
        if not auto37.disabled() and shutil.disk_usage(HOME).free>4*1024**3:
            try:
                import watch46
                watch46.tick(state,HOME)
            except Exception as exc:state['website46']='Held '+type(exc).__name__
            with m.guard(wait_seconds=18):state['open43']=open_daily(APP)
    except Exception as exc:state['open43']='Open intake held · '+type(exc).__name__
    finally:os.environ['CREASE_OFFLINE']='1'
    check(core.ROOT==APP and core.DATA==APP/'private')
    steps,threads=m.resources50()
    state['performance']=m.performance50()+' | up to '+str(steps)+' checkpoints and '+str(threads)+' CPU threads where available'
    cfg=sync35.config()
    check(not cfg or cfg['role']=='Laptop')
    state.update(worker='Checking',stage='No upload',relay='Unpaired',contact='Not confirmed',
                 words='Not connected',backlog='Unknown')
    receive=False
    primary_ok=False;radar_ok=False
    if time.time()>=state.get('advanced44',{}).get('until',0):state.pop('advanced44',None)
    if time.time()>=state.get('primary44',{}).get('until',0):state.pop('primary44',None)
    if time.time()>=state.get('study',{}).get('until',0):state.pop('study',None)
    p=core.DATA/'manager35'
    if (APP/'LicensedArchive50').is_dir():
        with relay38.exclusive():relay38.expire50(relay38.rights(time.time())[0],time.time())
    if (p/'eligible-window.db').exists() or (APP/'LicensedArchive50').is_dir():
        import relay_learning
        relay_learning.run(core.DATA,{},receive=False)
    paused=not (p/'auto').exists() or (p/'pause').exists()
    if (paused or not cfg or cfg.get('transfer') is not True) and (p/'relay38.db').is_file():
        # Retire transport copies without initiating a transfer, even when learning is paused.
        now=time.time()
        with relay38.exclusive(),closing(relay38.connect())as spool:
            rules,_=relay38.rights(now)
            relay38.prune(spool,rules,now)
            if cfg and cfg.get('role')=='Laptop':relay38.sweep_exchange(spool,cfg,rules,now)
    if paused:
        state['worker']='Paused by owner';return
    if cfg and cfg.get('transfer') is True:
        try:
            result=relay38.tick()
            try:
                import pc_follow
                state['additionalReceipts']=pc_follow.catch_up(cfg,result)
            except (OSError,ValueError,KeyError,TypeError):state['additionalReceipts']='Waiting for a compatible batch'
            state['relay']=str(result.get('status','Pending'))
            state['archived']=(relay38.report().get('last_archive') or {}).get('at')
            report=relay38.report()
            receive=relay_status.summarize(state,result,report,time.time())
            radar_ok=('sr' in result.get('channels',{}) and 'sr' not in report.get('damaged',()) and
                      not any(k.startswith('sr')for k in result.get('held',{})))
            primary_ok=bool(result.get('status') in ('Checked','Partial') and 'sm' in result.get('channels',{})
                     and 'sm' not in report.get('damaged',()) and not any(k.startswith('sm') for k in result.get('held',{})))
        except Exception as e:state['relay']='Held '+type(e).__name__
        try:state['sync']=m.sync_tick(wait_seconds=18).get('status','Pending')
        except Exception as e:state['sync']='Held '+type(e).__name__
    else:
        if cfg:state['relay']='Transfer disabled'
        state.pop('study',None)
    import channels44
    if auto37.disabled() or not channels44.training_ready() or shutil.disk_usage(HOME).free<4*1024**3:
        state['worker']='Paused by resource or training policy';return
    with m.guard(wait_seconds=18):
        try:
            import transfer53
            state['profiles53']=transfer53.prepare_step(cfg)
        except Exception as exc:state['profiles53']={'state':'Held '+type(exc).__name__}
        try:
            import atlas54
            state['player54']=atlas54.refresh_laptop(core.ROOT,cfg.get('role'))
        except Exception as exc:state['player54']={'state':'Held '+type(exc).__name__}
        try:
            import relay_learning
            state['primary44']=relay_learning.primary(core.DATA,state.get('primary44',{}),state.get('model_hash',''),primary_ok)
        except Exception as e:state['primary44']={'state':'Held '+type(e).__name__}
        try:
            state['advanced44']=relay_learning.run(core.DATA,state.get('advanced44',{}),state.get('model_hash',''),
                                                   primary_ok and radar_ok,technical=True)
        except Exception as e:state['advanced44']={'state':'Held '+type(e).__name__}
        if receive:
            try:
                import relay_learning
                state['study']=relay_learning.run(core.DATA,state.get('study',{}),state.get('model_hash',''))
                state['study_checked']=True
            except Exception as e:
                state['study']={'state':'Held '+type(e).__name__}
                state['study_checked']=True
        # A changed library or an unfinished job wakes the next regular task, not a new process.
        sources=[core.DATA/name for name in ('library.db','library.db-wal')]+[APP/'identity46.py']
        stamp=[[p.name,p.stat().st_size,p.stat().st_mtime_ns] for p in sources if p.is_file()]
        if (stamp!=state.get('inputs43') or state.get('resume43') or time.time()-state.get('last_training',0)>=3600):
            state['worker']='Checking eligible training inputs';status(state)
            try:
                import pulse_jobs38
                state['pulse38']=pulse_jobs38.tick(HOME/'MatchPulse'/'cache')
            except Exception as exc:state['pulse38']='Held '+type(exc).__name__
            info='Waiting for eligible changes'
            for _ in range(steps):
                if auto37.disabled() or not channels44.training_ready() or (p/'pause').exists() or not (p/'auto').exists():break
                info=auto37.step(one=True)
                if not isinstance(info,dict) or not any(v in ('Queued','Features','Frozen','Evaluated') for v in info.values()):break
            state['resume43']=isinstance(info,dict) and any(v in ('Queued','Features','Frozen','Evaluated','Resuming features') for v in info.values()) or info=='Memory backlog'
            if isinstance(info,dict):state['inputs43']=stamp
            state['last_training']=time.time()
            state['last_result']=str(info)[:90] if isinstance(info,str) else 'Checked'
            state['held']=sum('Held' in str(v) for v in info.values()) if isinstance(info,dict) else 0
        state['worker']=state.get('last_result','Waiting')
        if state.get('held'):state['worker']+=' with held work'
        if (core.DATA/'memory37.db').exists():
            with closing(sqlite3.connect((core.DATA/'memory37.db').as_uri()+'?mode=ro',uri=True))as db:
                snap=db.execute("select v from states where k='supplement43'").fetchone()
                if snap:state['arrivals43']=json.loads(snap[0])
                state['pending']=db.execute('select count(*) from pending').fetchone()[0]
                n,t=db.execute("select count(*),max(updated) from runs where phase='complete' and model is not null").fetchone()
                state['fits']=n
                state['evaluation']=db.execute("select max(updated) from runs where phase='complete' and decision is not null").fetchone()[0]
                sync35.save(p/'worker50.json',canonical(dict(check=int(time.time()),fits=n,fit=int(t or 0),evaluation=int(state['evaluation'] or 0))))
                state['last_fit']=relay_status.stamp(t) if t else 'None'
                collision=db.execute("select count(*) from pending where reason='Role collision'").fetchone()[0]
                state['eligibility']=str(collision)+' identity conflicts held. '+('Review source grants in Training Manager.' if cfg else 'No paired live source.')
                state['next']='Resume checkpoint at next task' if state.get('resume43') else 'Check held identities separately' if state['pending'] else 'Await eligible new evidence'
        if steps>1 and not auto37.disabled() and channels44.training_ready() and not (p/'pause').exists():
            try:
                import matchup50
                trace=matchup50.run(APP,HOME/'Matchup history')
                state['comparison']=trace['id'][:12]+' | WPL historical audit, '+str(trace['splits'][-1][1])+' held-out attempts'
            except Exception as exc:state['comparison']='Held '+type(exc).__name__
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
        if sha((APP/'FILES.sha256').read_bytes())==PIN and not (APP/'private/server35.flag').exists():
            import bootstrap
            bootstrap.verify_app()
            import pc_follow
            if pc_follow.follow(OPS):return 0
        cycle(state)
        if not state.get('worker','').startswith(('Paused','Held')):
            state['last_success']=relay_status.stamp(time.time())
    except Exception as exc:
        import manager35
        state['worker']='Held · manager busy, automatic retry next cycle' if isinstance(exc,manager35.Busy) else 'Held '+type(exc).__name__
        status(state)
        if sys.stdout:print('Held',type(exc).__name__)
        return 1
    status(state)
    if sys.stdout:print(state['worker'],state['relay'],state.get('archive',''))
    return 0
def run_exclusive():
    # This lock is outside Training/private. The backup must be able to read
    # every byte under private, including the Training Manager lock file.
    import msvcrt
    p=OPS/'worker-update.lock'
    if p.is_symlink() or p.is_junction():return 1
    with p.open('a+b') as f:
        f.seek(0)
        try:msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:return 0
        try:return main()
        finally:f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
if __name__=='__main__':raise SystemExit(run_exclusive())
