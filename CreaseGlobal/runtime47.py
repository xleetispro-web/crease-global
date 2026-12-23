"""Probe the installed application without disclosing host information to visitors."""
import hashlib,os,sys,time,subprocess,re
from pathlib import Path
import bootstrap,release31 as rel
from version44 import VERSION
ROOT=Path(__file__).resolve().parent
START=time.time()
MANIFEST=rel.current(ROOT)
VERIFIED=False

def verify():
    global VERIFIED
    files=bootstrap.verify_app()
    rel.require(rel.current(ROOT)==MANIFEST and files.get('version44.py')==rel.digest(ROOT/'version44.py'))
    rel.require((ROOT/'version44.py').read_text('ascii').strip()==f"VERSION = '{VERSION}'")
    VERIFIED=True

def health():
    return dict(up=VERIFIED and rel.current(ROOT)==MANIFEST,version=VERSION,manifest=MANIFEST)

def report():
    import core
    name='CreaseGlobal43-'+hashlib.sha256(str(ROOT).lower().encode()).hexdigest()[:16]
    out=dict(health(),pid=os.getpid(),parent=os.getppid(),since=START,root=str(ROOT),cwd=os.getcwd(),
             executable=sys.executable,database=str(core.DATA/'crease.db'),settings=str(core.DATA),
             model=str(ROOT/'engine_models.json.gz'),service=name,startup='Not registered for this folder')
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,'SYSTEM\\CurrentControlSet\\Services\\'+name) as k:
            path=winreg.QueryValueEx(k,'ImagePath')[0]
            mode=winreg.QueryValueEx(k,'Start')[0]
        expected='"'+str(ROOT/'runtime/python.exe')+'" -B "'+str(ROOT/'service43.py')+'" --service'
        out['startup']=('Automatic' if mode==2 else 'Check startup mode') if path.casefold()==expected.casefold() else 'Service command mismatch'
        # Service supervisor launches this server directly. A preview on another port
        # or a second manual process must never inherit the Windows service claim.
        result=subprocess.run([str(Path(os.environ['SystemRoot'])/'System32/sc.exe'),'queryex',name],
                  capture_output=True,timeout=3,creationflags=subprocess.CREATE_NO_WINDOW)
        pid=re.search(rb'(?m)^\s*PID\s*:\s*(\d+)',result.stdout)
        out['servicePID']=int(pid[1]) if pid else None
        out['serviceHost']='Confirmed' if pid and int(pid[1])==out['parent'] else 'Service parent not confirmed'
        if out['serviceHost']=='Confirmed' and out['startup']=='Automatic' and out['up'] and Path.cwd()==ROOT:
            out['bootVersion']=VERSION+' at last check'
    except FileNotFoundError:pass
    except (ImportError,OSError,ValueError,KeyError,TimeoutError,subprocess.SubprocessError):out['startup']='Service configuration unavailable'
    return out
