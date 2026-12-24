"""Owner-only, process-local counters. Bounded and driven by existing requests."""
from collections import deque
import os,threading,time,ctypes
samples=deque(maxlen=180)
lock=threading.Lock()
due=0.
def sample():
    global due
    now=time.monotonic()
    if os.name!='nt' or now<due or not lock.acquire(False):return
    try:
        if now<due:return
        due=now+2
        kernel=ctypes.windll.kernel32
        values=[ctypes.c_ulonglong() for i in range(3)]
        if not kernel.GetSystemTimes(*(ctypes.byref(v) for v in values)):return
        idle,k,user=(v.value for v in values)
        # PROCESS_MEMORY_COUNTERS on x64. DWORD cb, DWORD faults, two SIZE_T fields.
        mem=(ctypes.c_ulonglong*16)()
        if ctypes.sizeof(ctypes.c_void_p)!=8 or not ctypes.windll.psapi.GetProcessMemoryInfo(
                ctypes.c_void_p(-1),ctypes.byref(mem),ctypes.sizeof(mem)):return
        samples.append((now,time.time(),k+user,idle,time.process_time(),mem[2]))
    except (OSError,AttributeError,TypeError):pass
    finally:lock.release()
def report():
    sample()
    with lock:series=list(samples)
    if not series:return
    last=series[-1];recent=[r for r in series if r[0]>=last[0]-120]
    start=recent[0];dt=last[0]-start[0];total=last[2]-start[2]
    return dict(at=last[1],points=len(recent),seconds=round(dt),rss=round(last[5]/1048576,1),
        peak=round(max(r[5] for r in recent)/1048576,1),
        host=round(100*(1-(last[3]-start[3])/total),1) if total>0 else None,
        app=round(100*(last[4]-start[4])/dt/max(1,os.cpu_count() or 1),1) if dt>0 else None)
