"""Reproducible, single-process Windows benchmark of both inference APIs on packaged replay data."""
import ctypes
from ctypes import wintypes
from collections import Counter, defaultdict
from datetime import datetime,timezone
import hashlib,json,math,os,sys,time
from pathlib import Path
from unittest.mock import patch

import engine_global
import horizons
import world
from engine_rules import rules

ROOT=Path(__file__).resolve().parent
GAMES=10
TRIALS=1000
FRACTIONS=(0,25,50,75)

class Counters(ctypes.Structure):
    _fields_=[("cb",wintypes.DWORD),("PageFaultCount",wintypes.DWORD)]+[
        (k,ctypes.c_size_t) for k in ("PeakWorkingSetSize","WorkingSetSize","QuotaPeakPagedPoolUsage",
        "QuotaPagedPoolUsage","QuotaPeakNonPagedPoolUsage","QuotaNonPagedPoolUsage",
        "PagefileUsage","PeakPagefileUsage","PrivateUsage")]

class Physical(ctypes.Structure):
    _fields_=[("dwLength",wintypes.DWORD),("dwMemoryLoad",wintypes.DWORD)]+[
        (k,ctypes.c_uint64) for k in ("total","available","page","free_page","virtual","free_virtual","extended")]

def win_memory():
    kernel=ctypes.WinDLL("kernel32",use_last_error=True)
    kernel.GetCurrentProcess.restype=wintypes.HANDLE
    handle=kernel.GetCurrentProcess()
    read=ctypes.WinDLL("psapi",use_last_error=True).GetProcessMemoryInfo
    read.argtypes=[wintypes.HANDLE,ctypes.POINTER(Counters),wintypes.DWORD]
    read.restype=wintypes.BOOL
    physical=Physical()
    physical.dwLength=ctypes.sizeof(physical)
    if not kernel.GlobalMemoryStatusEx(ctypes.byref(physical)):raise ctypes.WinError(ctypes.get_last_error())
    def snapshot():
        value=Counters()
        value.cb=ctypes.sizeof(value)
        if not read(handle,ctypes.byref(value),value.cb):raise ctypes.WinError(ctypes.get_last_error())
        return dict(working_set=value.WorkingSetSize,peak_working_set=value.PeakWorkingSetSize,
                    private_commit=value.PrivateUsage,peak_commit=value.PeakPagefileUsage)
    return physical.total,snapshot

def choose():
    grouped=defaultdict(list)
    with world.database() as db:
        for key,fmt,gender in db.execute("""SELECT id,format,gender FROM games
          WHERE date BETWEEN '2026-01-01' AND '2026-12-14' AND reason=''"""):
            grouped[fmt.replace(" ","")+"_"+gender].append(key)
    assert len(grouped)==8 and all(len(v)>=GAMES for v in grouped.values())
    def priority(key):return hashlib.sha256(("benchmark-v1/"+key).encode()).digest()
    return {k:sorted(v,key=priority)[:GAMES] for k,v in sorted(grouped.items())}

def index_at(balls,n):
    if n==0:return 0
    for i,b in enumerate(balls,1):
        n-=b["legal"]
        if n==0:return i
    return len(balls)

def profile(values):
    items=sorted(values)
    n=len(items)
    return {k:round(x,4) for k,x in dict(
        p50=items[math.ceil(.5*n)-1],p95=items[math.ceil(.95*n)-1],mean=sum(items)/n,max=items[-1]).items()}

def timing(rows):
    names=("wall_ms","cpu_ms","simulation_wall_ms","ensemble_wall_ms","working_set_bytes")
    return dict(n=len(rows),**{k:profile([v[i] for v in rows]) for i,k in enumerate(names)})

def predict(m,prefix,read):
    cpu=time.process_time_ns()
    start=time.perf_counter_ns()
    sim=engine_global.forecast(prefix,m["format"],m["target"],gender=m["gender"],date=m["date"],
                              team=m["team"],venue=m["venue"],competition=m["competition"],trials=TRIALS)
    mid=time.perf_counter_ns()
    blend=horizons.forecast(m,prefix)
    end=time.perf_counter_ns()
    cost=time.process_time_ns()-cpu
    mem=read()
    measured=((end-start)/1e6,cost/1e6,(mid-start)/1e6,(end-mid)/1e6,mem["working_set"])
    return sim,blend,measured

def ball_brier(prob,runs):
    key=str(runs)
    if key not in horizons.BINS:key="other"
    assert math.isclose(sum(prob[k] for k in horizons.BINS),1.,abs_tol=1e-8)
    return sum((prob[k]-(k==key))**2 for k in horizons.BINS)

def score(m,balls,pos,n,unit,sim,blend):
    """Read the outcome suffix only after the two forecasts have returned."""
    b=balls[pos]
    runs=lambda sample:sum(x["runs"] for x in sample)
    start=runs(balls[:pos])
    total=runs(balls)
    stop=n+unit-n%unit
    end=index_at(balls,stop)
    labels=dict(current=runs(balls[pos:end]),next=runs(balls[end:index_at(balls,stop+unit)]),innings=total)
    for count in (6,10,12):labels[str(count)]=runs(balls[pos:index_at(balls,n+count*unit)])
    baseline={"current":sim["over"],"next":sim["next_over"],"innings":sim["innings"],**sim["increments"]}
    out={"wicket_brier":(sim["probs"]["wicket"]-b["wicket"])**2,
         "sim_ball_brier":ball_brier(sim["probs"],b["runs"]),
         "sim_innings_mae":abs(total-sim["innings"]["mean"]),
         "sim_innings_coverage":int(sim["innings"]["low"]<=total<=sim["innings"]["high"])}
    if m["target"]:
        out["sim_chase_brier"]=(sim["innings"]["win"]-int(total>=m["target"]))**2
    assert total>=start
    for name,row in blend["horizons"].items():
        if row["status"]!="Enabled":continue
        value=row["value"]
        if name=="ball":
            out["paired_ball_sim_brier"]=out["sim_ball_brier"]
            out["paired_ball_ensemble_brier"]=ball_brier(value,b["runs"])
        elif name=="chase":
            out["paired_chase_sim_brier"]=out["sim_chase_brier"]
            out["paired_chase_ensemble_brier"]=(value-int(total>=m["target"]))**2
        else:
            y=labels[name]
            key="paired_"+name
            comp=baseline[name]
            out[key+"_sim_mae"]=abs(comp["mean"]-y)
            out[key+"_ensemble_mae"]=abs(value-y)
            out[key+"_sim_coverage"]=int(comp["low"]<=y<=comp["high"])
            out[key+"_ensemble_coverage"]=int(row["low"]<=y<=row["high"])
    return out

def aggregate(scores):
    sums=Counter()
    counts=Counter()
    for row in scores:
        sums.update(row)
        counts.update(row.keys())
    return {k:dict(n=n,mean=sums[k]/n) for k,n in sorted(counts.items())}

def run():
    wall_start=time.perf_counter()
    cpu_start=time.process_time()
    ram,read=win_memory()
    first=read()
    version=sys.getwindowsversion()
    host=dict(os="Windows",version=[version.major,version.minor,version.build],python=sys.version.split()[0],
              logical_processors=os.cpu_count(),available_processors=os.process_cpu_count(),ram_bytes=ram,
              process_bits=8*ctypes.sizeof(ctypes.c_void_p))
    selected=choose()
    allrows=[]
    allscores=[]
    report={}
    by_phase=defaultdict(list)
    cnt=Counter()
    for group,keys in selected.items():
        measured=[]
        scores=[]
        for key in keys:
            for number in (1,2):
                replay=world.replay(key,number)
                m={k:replay[k] for k in ("format","gender","date","target","team","venue","competition")}
                assert horizons.group(m)==group
                quota,unit,*_=rules(m["format"])
                balls=replay["balls"]
                for pct in FRACTIONS:
                    n=quota*pct//100
                    pos=index_at(balls,n)
                    if pos>=len(balls):
                        cnt["already_ended"]+=1
                        continue
                    sim,blend,row=predict(m,balls[:pos],read)
                    measured.append(row)
                    by_phase[pct].append(row)
                    if not sim.get("verified"):
                        cnt["simulation_abstained"]+=1
                        continue
                    if sim["trials"]!=TRIALS or blend["status"]=="Unavailable":raise ValueError("Incomplete inference")
                    if blend["status"]=="Withheld":cnt["all_horizons_withheld"]+=1
                    scores.append(score(m,balls,pos,n,unit,sim,blend))
        report[group]=dict(matches=keys,timing=timing(measured),accuracy=aggregate(scores),first_wall_ms=measured[0][0])
        allrows.extend(measured)
        allscores.extend(scores)
        print(group,len(measured),round(report[group]["timing"]["wall_ms"]["p95"],1),flush=True)
    final=read()
    wall=time.perf_counter()-wall_start
    cpu=time.process_time()-cpu_start
    files=[ROOT/"engine_models.json.gz",ROOT/"engine_intervals.json",ROOT/"horizon_review.json",*sorted(ROOT.glob("horizon_*.json.gz"))]
    sizes={f.name:f.stat().st_size for f in files}
    return dict(timestamp_utc=datetime.now(timezone.utc).isoformat(),host=host,groups=report,counts=dict(cnt),
                versions=[engine_global.VERSION,horizons.VERSION],paths=TRIALS,scheduled=len(selected)*GAMES*2*len(FRACTIONS),
                timing=timing(allrows),accuracy=aggregate(allscores),scored=len(allscores),
                by_checkpoint={pct:timing(rows) for pct,rows in by_phase.items()},
                process=dict(wall_seconds=wall,cpu_seconds=cpu,cpu_pct_one_core=100*cpu/wall,
                             initial_bytes=first,final_bytes=final,inference_cpu_seconds=sum(r[1] for r in allrows)/1000,
                             inference_wall_seconds=sum(r[0] for r in allrows)/1000),
                disk=dict(world_db_bytes=(ROOT/"world.db").stat().st_size,weights_bytes=sum(sizes.values()),files=sizes))

if __name__=="__main__":
    # Force selection and lookups to the bundled, read-only DB even on an initialized installation.
    with patch.object(world,"library",return_value=ROOT/"world.db"):
        result=run()
    (ROOT/"benchmark.json").write_text(json.dumps(result,indent=2,allow_nan=False))

