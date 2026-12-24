"""Short local Windows observations during a hosting review. No cloud or customer counters."""
import os,time,shutil,threading
from collections import deque
from pathlib import Path

_seen=deque(maxlen=90)
_lock=threading.Lock()
_until=0
_worker=None

def sample():
    import ctypes as c
    k=c.windll.kernel32
    q=c.c_ulonglong
    idle,sys,user=q(),q(),q()
    # MEMORYSTATUSEX starts with two DWORDs and seven DWORDLONG fields.
    memory=(q*8)()
    memory[0]=c.sizeof(memory)
    if not k.GetSystemTimes(c.byref(idle),c.byref(sys),c.byref(user)) or not k.GlobalMemoryStatusEx(memory):
        raise OSError('Performance counters unavailable')
    disk=shutil.disk_usage(Path(__file__).parent)
    io=(q*6)()
    if not k.GetProcessIoCounters(c.c_void_p(-1),io):raise OSError('I/O counters unavailable')
    return (time.time(),idle.value,sys.value+user.value,memory[2],disk.free,time.process_time(),io[5],threading.active_count())

def collect():
    while time.monotonic()<_until:
        try:
            row=sample()
            with _lock:_seen.append(row)
        except Exception:return
        time.sleep(2)

def report(rows):
    pairs=[(x,y) for x,y in zip(rows,rows[1:]) if 0<y[0]-x[0]<5 and y[2]>x[2]]
    if not pairs:return {}
    load=[max(0,min(100,100*(1-(b[1]-a[1])/(b[2]-a[2])))) for a,b in pairs]
    return dict(start=rows[0][0],end=rows[-1][0],samples=len(pairs),cpu=round(sum(load)/len(load),1),
        peak=round(max(load),1),free=min(r[3] for r in rows)//1048576,disk=round(min(r[4] for r in rows)/2**30,1),
        seconds=round(rows[-1][5]-rows[0][5],2),write=round((rows[-1][6]-rows[0][6])/2**20,2),
        threads=max(r[7] for r in rows))

def status():
    global _worker,_until
    if os.name!='nt':return {}
    with _lock:
        _until=time.monotonic()+190
        if not _worker or not _worker.is_alive():
            _seen.clear()
            _worker=threading.Thread(target=collect,daemon=True,name='Hosting review')
            _worker.start()
        rows=list(_seen)
    return {str(n):report([r for r in rows if time.time()-r[0]<=n]) for n in (16,90,180)}
