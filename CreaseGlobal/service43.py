"""Windows SCM host for the existing supervised process. Runs as the application's DPAPI identity.
No service install, firewall edits or child launch occur on module import.
"""
import ctypes,hashlib,os,sys,threading,time
from pathlib import Path
from ctypes import wintypes as w

ROOT=Path(__file__).resolve().parent
NAME='CreaseGlobal43-'+hashlib.sha256(str(ROOT).lower().encode('utf8')).hexdigest()[:16]
OWN,START,RUNNING,STOPPING,STOPPED=16,2,4,3,1
class Status(ctypes.Structure):
    _fields_=[(n,w.DWORD)for n in ('service','state','accept','exit','reason','checkpoint','wait')]
def status(code,checkpoint=0,error=0):
    active=code in (START,STOPPING)
    return Status(OWN,code,5 if code==RUNNING else 0,1066 if error else 0,error,
                  checkpoint if active else 0,30000 if active else 0)
def prepare():
    import bootstrap,supervisor,tls_settings,owner_password,sqlite3
    from contextlib import closing
    data=ROOT/'private'
    bootstrap.verify_app()
    import instance49
    if instance49.separate():
        if ctypes.windll.shell32.IsUserAnAdmin():raise ValueError('Non-administrator service required')
        instance49.service_identity(NAME)
        instance49.initialize()
    owner_password.regular(data,True)
    owner_password.regular(data/'server35.flag')
    owner_password.regular(data/'crease.db')
    if (data/'monitor.stop').exists():raise ValueError('Monitoring disabled')
    if ctypes.windll.shell32.IsUserAnAdmin():raise ValueError('Use a dedicated standard Windows account')
    with closing(sqlite3.connect((data/'crease.db').as_uri()+'?mode=ro',uri=True))as c:
        c.execute('pragma trusted_schema=off')
        owner_password.owner(c,data)
    gateway=tls_settings.load(data)
    if not gateway.secure:raise ValueError('Private HTTPS required')
    return supervisor,gateway
def serve(report,stop):
    report(START,1)
    supervisor,gateway=prepare()
    state={'error':False}
    def child():
        try:
            with supervisor.exclusive():supervisor.monitor('monitor')
        except Exception:state['error']=True
    thread=threading.Thread(target=child,name='CreaseGlobalSupervisor')
    thread.start();count=2;running=False
    try:
        deadline=time.monotonic()+180
        while thread.is_alive() and not stop.is_set():
            if not running:
                if gateway.ready(timeout=2):
                    report(RUNNING);running=True
                elif time.monotonic()>deadline:
                    state['error']=True;break
                else:report(START,count);count+=1
            stop.wait(2)
    finally:
        supervisor.shutdown43.set()
        while thread.is_alive():
            report(STOPPING,count);count+=1
            thread.join(timeout=3)
    return int(state['error']or not stop.is_set())
def dispatcher():
    os.environ.pop('CREASE_DATA',None)
    os.chdir(ROOT)
    api=ctypes.WinDLL('advapi32',use_last_error=True)
    main_type=ctypes.WINFUNCTYPE(None,w.DWORD,ctypes.POINTER(w.LPWSTR))
    ctrl_type=ctypes.WINFUNCTYPE(None,w.DWORD)
    class Entry(ctypes.Structure):
        _fields_=[('name',w.LPWSTR),('callback',main_type)]
    api.RegisterServiceCtrlHandlerW.argtypes=[w.LPCWSTR,ctrl_type]
    api.RegisterServiceCtrlHandlerW.restype=w.HANDLE
    api.SetServiceStatus.argtypes=[w.HANDLE,ctypes.POINTER(Status)]
    api.SetServiceStatus.restype=w.BOOL
    api.StartServiceCtrlDispatcherW.argtypes=[ctypes.POINTER(Entry)]
    api.StartServiceCtrlDispatcherW.restype=w.BOOL
    stop=threading.Event()
    @ctrl_type
    def control(code):
        if code in (1,5):stop.set()
    @main_type
    def main(argc,argv):
        handle=api.RegisterServiceCtrlHandlerW(NAME,control)
        if not handle:return
        def report(code,count=0,error=0):
            if not api.SetServiceStatus(handle,ctypes.byref(status(code,count,error))):stop.set()
        result=1
        try:result=serve(report,stop)
        except Exception as exc:
            if ROOT.name=='CreasePrivate30':
                import traceback
                try:
                    line=traceback.extract_tb(exc.__traceback__)[-1]
                    (ROOT/'startup49.txt').write_text(type(exc).__name__+' / '+Path(line.filename).name+' / '+str(line.lineno))
                except OSError:pass
        finally:report(STOPPED,error=result)
    table=(Entry*2)(Entry(NAME,main),Entry(None,main_type()))
    if not api.StartServiceCtrlDispatcherW(table):raise ctypes.WinError(ctypes.get_last_error())
if __name__=='__main__':
    if sys.argv[1:]!=['--service']:raise SystemExit('This entry point is for the Windows Service Control Manager.')
    dispatcher()
