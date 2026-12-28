"""Owner-only, process-local counters. Bounded and driven by existing requests."""
from collections import deque
import os,threading,time,ctypes
import sqlite3
from contextlib import contextmanager
_buckets=('Guest list','Guest detail','Member check','Member match','Player profile','Replay','Projection wait','Hosting')
_spans={k:deque(maxlen=2048) for k in _buckets}
@contextmanager
def timing(name):
    """Fixed labels only. Never record paths, identifiers, SQL or request bodies."""
    if name not in _spans:
        yield
        return
    t=time.monotonic()
    locked=False
    try:yield
    except sqlite3.OperationalError as err:
        locked=(getattr(err,'sqlite_errorcode',0)&255) in (sqlite3.SQLITE_BUSY,sqlite3.SQLITE_LOCKED)
        raise
    finally:
        end=time.monotonic()
        with lock:_spans[name].append((end,round((end-t)*1000,3),locked))
def breakdown():
    cutoff=time.monotonic()-2100
    with lock:latest={label:list(rows) for label,rows in _spans.items() if rows}
    out={}
    for label,rows in latest.items():
        values=sorted(v for t,v,_ in rows if t>=cutoff)
        n=len(values)
        if n:
            out[label]=dict(n=n,p95=values[(95*n-1)//100],p99=values[(99*n-1)//100],
                            busy=sum(b for t,_,b in rows if t>=cutoff))
    return out
samples=deque(maxlen=1200)
latencies=deque(maxlen=8192)
reads=deque(maxlen=8192)
# WSGI dispatch is a different queue from the public admission gate. Measure
# both without wrapping response bodies, SSE or the Waitress dispatcher.
THREADS=6
_dispatch=deque(maxlen=8192)
_in_use=0
@contextmanager
def handling():
    global _in_use
    with lock:
        _in_use+=1
        _dispatch.append((time.monotonic(),_in_use))
    try:yield
    finally:
        with lock:_in_use-=1
def dispatch():
    cutoff=time.monotonic()-2100
    with lock:
        active=_in_use
        snap=list(_dispatch)
    entries=[n for t,n in snap if t>=cutoff]
    return dict(current=active,peak=max([active,*entries]),workers=THREADS,
                full=sum(n>=THREADS for n in entries),requests=len(entries))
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
    return dict(samples=len(rows),parts=breakdown(),read95=round(timings[math.ceil(.95*len(timings))-1],2) if timings else None,peak=max(r[3] for r in rows),queue=max(r[4] for r in rows),
        admission95=pct(2,.95),server95=pct(1,.95),server99=pct(1,.99),dispatch=dispatch(),errors=sum(r[5]>=500 for r in rows),
                rejected=sum(r[5]==429 for r in rows),seconds=round(rows[-1][0]-rows[0][0]))

lock=threading.Lock()
# Short-lived owner diagnostics. Keep refusals separate so normal refresh
# traffic cannot evict the last rejected request. Never retain request input.
_match_reasons={
    'server':{'host','surface','plan','headers','origin','session','role','same_origin','payload','policy_changed','live_disabled','request'},
    'launch43':{'admission'},
    'beta23':{'approval_or_generation','account_changed'},
    'members44':{'grant','route','policy','action','fixture','fixtures_off','policy_changed'},
    'guest44':{'no_projection'},
    'accounts40':{'forecast_locked'}
}
_match_denials=deque(maxlen=64)
_match_reads=deque(maxlen=16)
def match_receipt(env,status):
    import secrets
    rid=secrets.token_hex(16)
    component,reason=env.get('crease.match54',('server','request'))
    if reason not in _match_reasons.get(component,()):component,reason='server','request'
    code=int(status[:3])
    if code==200 and reason!='forecast_locked':reason='served'
    if code>=500 or code in (400,429):reason='unavailable' if code>=500 else 'bad_request' if code==400 else 'rate_limit'
    row=dict(requestId=rid,at=time.time(),status=code,component=component,reason=reason)
    with lock:(_match_denials if code>=400 else _match_reads).append(row)
    return rid

def match_receipts():
    cutoff=time.time()-2100
    with lock:rows=[*_match_denials,*_match_reads]
    return sorted((r.copy() for r in rows if r['at']>=cutoff),key=lambda r:r['at'],reverse=True)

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
        peakWindow=round(max(r[5] for r in series)/1048576,1),traffic=traffic(),matchReceipts=match_receipts(),
        at=last[1],points=len(recent),retained=len(series),seconds=round(dt),rss=round(last[5]/1048576,1),
        peak=round(max(r[5] for r in recent)/1048576,1),
        host=round(100*(1-(last[3]-start[3])/total),1) if total>0 else None,
        app=round(100*(last[4]-start[4])/dt/max(1,os.cpu_count() or 1),1) if dt>0 else None)
