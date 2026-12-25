"""Owner-only, process-local counters. Bounded and driven by existing requests."""
from collections import deque
import os,threading,time,ctypes
samples=deque(maxlen=1200)
latencies=deque(maxlen=8192)
reads=deque(maxlen=8192)
def cold(start):
    with lock:reads.append((time.monotonic(),(time.monotonic()-start)*1000))
def observed(start,admitted,load,queued,code):
    with lock:
        latencies.append((time.monotonic(),(time.monotonic()-start)*1000,
                          (admitted-start)*1000,load,queued,code))
def traffic():
    with lock:rows=list(latencies)
    cutoff=time.monotonic()-2100
    with lock:timings=sorted(v for t,v in reads if t>=cutoff)
    rows=[row for row in rows if row[0]>=cutoff]
    if not rows:return {}
    def pct(i,q):
        import math
        vals=sorted(r[i] for r in rows)
        return round(vals[math.ceil(len(rows)*q)-1],2)
    import math
    return dict(samples=len(rows),read95=round(timings[math.ceil(.95*len(timings))-1],2) if timings else None,peak=max(r[3] for r in rows),queue=max(r[4] for r in rows),
                admission95=pct(2,.95),server95=pct(1,.95),errors=sum(r[5]>=500 for r in rows),
                rejected=sum(r[5]==429 for r in rows),seconds=round(rows[-1][0]-rows[0][0]))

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
        machine=(ctypes.c_ulonglong*8)()
        machine[0]=ctypes.sizeof(machine)
        available=int(machine[2]/1048576) if kernel.GlobalMemoryStatusEx(machine) else None
        samples.append((now,time.time(),k+user,idle,time.process_time(),mem[2],available))
    except (OSError,AttributeError,TypeError):pass
    finally:lock.release()
def report():
    sample()
    with lock:series=list(samples)
    if not series:return
    last=series[-1];recent=[r for r in series if r[0]>=last[0]-120]
    start=recent[0];dt=last[0]-start[0];total=last[2]-start[2]
    return dict(free=last[6],low=min((r[6] for r in series if r[6] is not None),default=None),
        peakWindow=round(max(r[5] for r in series)/1048576,1),traffic=traffic(),
        at=last[1],points=len(recent),retained=len(series),seconds=round(dt),rss=round(last[5]/1048576,1),
        peak=round(max(r[5] for r in recent)/1048576,1),
        host=round(100*(1-(last[3]-start[3])/total),1) if total>0 else None,
        app=round(100*(last[4]-start[4])/dt/max(1,os.cpu_count() or 1),1) if dt>0 else None)
