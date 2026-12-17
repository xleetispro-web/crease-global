"""Non-destructive acceptance tests on the actual Windows setup utility."""
import sys,subprocess,shutil,tempfile,os
from pathlib import Path
src=Path(sys.argv[1]).resolve()
exe='CreaseGlobal-ServerSetup.exe'
history='CreaseGlobal-Data.zip'
pitch='pitch-profiles.sqlite'
def trial(where,expected):
    r=subprocess.run([str(where/exe),'--rehearse'],capture_output=True,timeout=300)
    if expected and (not r.returncode or expected not in r.stdout):
        raise RuntimeError('Incorrect refusal')
    if not expected and (r.returncode or b'PASS  Rehearsal completed.'not in r.stdout):
        raise RuntimeError('Valid rehearsal failed')
with tempfile.TemporaryDirectory()as tmp:
    tmp=Path(tmp)
    shutil.copyfile(src/exe,tmp/exe)
    trial(tmp,b'Place CreaseGlobal-Data.zip')
    (tmp/history).write_bytes(b'not the history archive')
    trial(tmp,b'Damaged or different release of CreaseGlobal-Data.zip')
    shutil.copyfile(src/history,tmp/history)
    (tmp/pitch).write_bytes(b'not the library')
    trial(tmp,b'Damaged or different release of pitch-profiles.sqlite')
    shutil.copyfile(src/pitch,tmp/pitch)
    trial(tmp,None)
    print('PASS  Absent and mismatched data rejected. Verified two independent release inputs and staged signed application.')
