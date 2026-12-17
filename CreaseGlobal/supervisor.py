"""Local Windows supervision. Never registers tasks without an explicit CLI action."""
from contextlib import contextmanager
from pathlib import Path
from logging.handlers import RotatingFileHandler
import ctypes, hashlib, json, logging, os, re, shutil, subprocess, sys, tempfile, time
import xml.etree.ElementTree as ET
import bootstrap, tls_settings as tls, release31
import threading
shutdown43=threading.Event()

ROOT=Path(__file__).resolve().parent
DATA=ROOT/'private'
ID=hashlib.sha256(str(ROOT).casefold().encode()).hexdigest()[:16]
TASK='Crease Global 0.5 '+ID
SYSTEM=Path(os.environ.get('SystemRoot','C:/Windows'))/'System32'

@contextmanager
def exclusive(root=None):
    """Prevent a second monitor or concurrent offline backup in this installation."""
    k=ctypes.WinDLL('kernel32',use_last_error=True)
    k.CreateMutexW.restype=ctypes.c_void_p
    k.CreateMutexW.argtypes=[ctypes.c_void_p,ctypes.c_int,ctypes.c_wchar_p]
    k.CloseHandle.argtypes=[ctypes.c_void_p]
    ident=ID if root is None else hashlib.sha256(str(root).casefold().encode()).hexdigest()[:16]
    h=k.CreateMutexW(None,False,'Local\\CreaseGlobal-'+ident)
    exists=ctypes.get_last_error()==183
    if not h:raise ctypes.WinError(ctypes.get_last_error())
    try:
        if exists:raise ValueError('Stop the running Crease monitor or setup process first.')
        yield
    finally:k.CloseHandle(h)

def record(status,**attrs):
    p=DATA/'monitor.json'
    tmp=p.with_suffix('.tmp')
    d=dict(state=status,utc=int(time.time()),**attrs)
    tmp.write_text(json.dumps(d),encoding='utf8')
    tmp.replace(p)

def stop_signal(background):
    return shutdown43.is_set() or (background and (DATA/'monitor.stop').exists())

def watch(p,gateway,background,interval=10):
    misses=0;good=0
    verifying=release31.state(ROOT).get('status')=='Verifying'
    while p.poll() is None:
        if stop_signal(background):return 'disabled'
        try:
            p.wait(timeout=interval)
            break
        except subprocess.TimeoutExpired:
            misses=0 if gateway.ready(timeout=4) else misses+1
            record('alive' if not misses else 'unresponsive',misses=misses,pid=p.pid,https=gateway.secure)
            if misses>=4:return 'health failure'
            if verifying:
                good=0 if misses else good+1
                if good>=3:
                    try:release31.confirm(ROOT)
                    except Exception:return 'health failure'
                    verifying=False
            elif not misses and release31.pending(ROOT):return 'approved update'
    return 'exit '+str(p.returncode)

def monitor(mode):
    # A candidate can fail during bootstrap, before its readiness probe exists.
    # Recover at most once. Failure of the restored application stays visible.
    try:return _monitor(mode)
    except Exception:
        if release31.state(ROOT).get('status') not in ('Switching','Verifying'):raise
        release31.recover(ROOT)
        logging.warning('Recovered previous release after candidate startup failure')
        return _monitor(mode)

def _monitor(mode):
    background=mode=='monitor'
    if mode!='foreground' and not (DATA/'owner.dpapi').is_file():
        raise ValueError('Run Start.cmd first.')
    if not DATA.is_dir() or DATA.is_symlink() or DATA.is_junction():raise ValueError('Invalid private folder.')
    logging.basicConfig(level=logging.INFO,format='%(asctime)s %(message)s',
       handlers=[RotatingFileHandler(DATA/'monitor.log',maxBytes=1000000,backupCount=3)])
    failures=0
    release31.recover(ROOT)
    while not stop_signal(background):
        bootstrap.prepare()
        gateway=tls.load(DATA)
        tls.free_port(tls.INTERNAL)
        if gateway.secure:
            tls.free_port(tls.EXTERNAL)
            gateway.validate()
        args=[str(ROOT/'runtime/python.exe'),'-B','server.py']
        if mode!='foreground' or failures:args.append('--silent')
        p=subprocess.Popen(args,cwd=ROOT,creationflags=subprocess.CREATE_NO_WINDOW if background else subprocess.CREATE_NEW_PROCESS_GROUP)
        start=time.monotonic()
        try:
            with tls.job(p):
                logging.info('Started child %d',p.pid)
                record('starting',pid=p.pid,https=gateway.secure)
                reason=watch(p,gateway,background)
        finally:
            if p.poll() is None:
                try:p.terminate()
                except PermissionError:pass
            p.wait(timeout=10)
            record('stopped')
        if reason=='approved update':
            release31.apply(ROOT)
            failures=1
            continue
        release31.recover(ROOT)
        if reason=='disabled' or stop_signal(background):return
        failures=1 if time.monotonic()-start>=300 else failures+1
        if failures>=6:
            logging.error('Too many rapid exits. Inspection required.')
            raise RuntimeError('Repeated startup failures. Inspect private/monitor.log and private/server.log.')
        wait=min(60,3*2**(failures-1))
        record('retry',reason=reason,seconds=wait)
        logging.warning('Restart after %s in %s seconds',reason,wait)
        if not background:print('Crease stopped unexpectedly. Retrying in',wait,'seconds.',flush=True)
        for _ in range(wait):
            if stop_signal(background):return
            time.sleep(1)

def xml(sid):
    if not re.fullmatch(r'S-1-[0-9-]+',sid):raise ValueError('Current account unavailable.')
    root=ET.Element('Task',version='1.3',xmlns='http://schemas.microsoft.com/windows/2004/02/mit/task')
    def node(parent,key,text):
        ET.SubElement(parent,key).text=text
    trig=ET.SubElement(ET.SubElement(root,'Triggers'),'LogonTrigger')
    node(trig,'UserId',sid)
    principal=ET.SubElement(ET.SubElement(root,'Principals'),'Principal',id='Owner')
    for k,v in [('UserId',sid),('LogonType','InteractiveToken'),('RunLevel','LeastPrivilege')]:node(principal,k,v)
    settings=ET.SubElement(root,'Settings')
    for k,v in [('MultipleInstancesPolicy','IgnoreNew'),('DisallowStartIfOnBatteries','false'),
                ('StopIfGoingOnBatteries','false'),('ExecutionTimeLimit','PT0S')]:node(settings,k,v)
    cmd=ET.SubElement(ET.SubElement(root,'Actions',Context='Owner'),'Exec')
    node(cmd,'Command',str(ROOT/'runtime/pythonw.exe'))
    node(cmd,'Arguments','-B "'+str(ROOT/'supervisor.py')+'" monitor')
    node(cmd,'WorkingDirectory',str(ROOT))
    return ET.tostring(root,encoding='utf-16',xml_declaration=True)

def registered_task(raw):
    # Some schtasks versions retain a UTF-16 declaration in redirected text.
    try:return ET.fromstring(raw)
    except (ET.ParseError,ValueError):
        return ET.fromstring(raw.decode('oem'))

def task(action):
    if not (DATA/'owner.dpapi').exists():raise ValueError('Run Start.cmd first.')
    stop=DATA/'monitor.stop'
    exe=str(SYSTEM/'schtasks.exe')
    if action=='enable':
        bootstrap.prepare()
        tls.load(DATA)
        output=subprocess.check_output([str(SYSTEM/'whoami.exe'),'/user','/fo','csv','/nh'])
        match=re.search(rb'S-1-[0-9-]+',output)
        if not match:raise ValueError('Current Windows SID unavailable.')
        with tempfile.TemporaryDirectory() as folder:
            f=Path(folder)/'task.xml'
            f.write_bytes(xml(match[0].decode()))
            subprocess.run([exe,'/Create','/TN',TASK,'/XML',str(f)],input=b'N\r\n',check=True)
        stop.unlink(missing_ok=True)
        print('Will start at your next interactive sign-in.')
    elif action=='disable':
        raw=subprocess.check_output([exe,'/Query','/TN',TASK,'/XML'])
        tree=registered_task(raw)
        if (tree.findtext('.//{*}Command')!=str(ROOT/'runtime/pythonw.exe')
                or tree.findtext('.//{*}Arguments')!='-B "'+str(ROOT/'supervisor.py')+'" monitor'):
            raise ValueError('The registered task belongs to a different copy. Nothing removed.')
        stop.touch()
        subprocess.run([exe,'/Delete','/TN',TASK,'/F'],check=True)
    else:raise ValueError('Unknown task operation.')

def health():
    import operations
    bootstrap.verify_app()
    bootstrap.prepare_data(audit_only=True)
    os_version=sys.getwindowsversion()
    print('Windows build',os_version.build,'server OS',os_version.product_type!=1,
          'elevated',bool(ctypes.windll.shell32.IsUserAnAdmin()))
    print(json.dumps(operations.health(ROOT)))
    print('All databases unpacked',all((ROOT/x).is_file() for x in bootstrap.DATABASES))
    print('Private account initialized',(DATA/'owner.dpapi').is_file())
    gateway=tls.load(DATA)
    print('Local address',gateway.origin,'health available',gateway.ready())
    if (DATA/'monitor.json').is_file():
        d=json.loads((DATA/'monitor.json').read_text())
        print('Monitor',d['state'],'age in seconds',int(time.time()-d['utc']))
    print('A local heartbeat does not validate providers or external availability.')

if __name__=='__main__':
    os.environ.pop('CREASE_DATA',None)
    try:
        mode=sys.argv[1]
        if mode in ('monitor','recover','foreground'):
            with exclusive():monitor(mode)
        elif mode=='health':health()
        else:task(mode)
    except KeyboardInterrupt:
        print('Monitor stopped.')
    except Exception as e:
        logging.error('Monitor stopped: %s',type(e).__name__)
        print('Operation stopped.',str(e) if isinstance(e,(ValueError,RuntimeError)) else type(e).__name__)
        raise SystemExit(1)
