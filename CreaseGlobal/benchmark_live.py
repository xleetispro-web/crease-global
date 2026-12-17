"""Windows local replay benchmark. Launch only as a dedicated disposable process."""
import ctypes as ct
from ctypes import wintypes as wt
from collections import Counter,defaultdict
from datetime import datetime,timezone
import hashlib,json,os,sys,time
from pathlib import Path

ROOT=Path(__file__).resolve().parent
CEILING=512*1024**2
PROCESS_LIMIT=0x100
JOB_EXTENDED_LIMITS=9

class Basic(ct.Structure):
    _fields_=[("process_time",ct.c_int64),("job_time",ct.c_int64),("flags",wt.DWORD),
              ("ws_min",ct.c_size_t),("ws_max",ct.c_size_t),("processes",wt.DWORD),
              ("mask",ct.c_size_t),("priority",wt.DWORD),("schedule",wt.DWORD)]

class Limits(ct.Structure):
    _fields_=[("basic",Basic),("io",ct.c_uint64*6),("process_limit",ct.c_size_t),
              ("job_limit",ct.c_size_t),("peak_process",ct.c_size_t),("peak_job",ct.c_size_t)]

def restrict():
    """Set affinity and a commit limit only for this process. Keep job open until process exit."""
    if __name__!="__main__" or os.name!="nt":raise RuntimeError("Standalone Windows process required")
    kernel=ct.WinDLL("kernel32",use_last_error=True)
    def api(name,result,*args):
        f=getattr(kernel,name)
        f.argtypes=args
        f.restype=result
        def checked(*values):
            r=f(*values)
            if not r:raise ct.WinError(ct.get_last_error())
            return r
        return checked
    h,dw,b,ptr,size=wt.HANDLE,wt.DWORD,wt.BOOL,ct.c_void_p,ct.c_size_t
    proc=api("GetCurrentProcess",h)()
    def allowed():
        m,host=size(),size()
        api("GetProcessAffinityMask",b,h,ptr,ptr)(proc,ct.byref(m),ct.byref(host))
        return m.value
    mask=allowed()
    ids=[1<<k for k in range(mask.bit_length()) if mask&(1<<k)]
    if len(ids)<4:raise RuntimeError("At least four logical processors required")
    requested=sum(ids[:4])
    api("SetProcessAffinityMask",b,h,size)(proc,requested)
    job=api("CreateJobObjectW",h,ptr,wt.LPCWSTR)(None,None)
    limits=Limits()
    limits.basic.flags=PROCESS_LIMIT
    limits.process_limit=CEILING
    api("SetInformationJobObject",b,h,dw,ptr,dw)(job,JOB_EXTENDED_LIMITS,ct.byref(limits),ct.sizeof(limits))
    api("AssignProcessToJobObject",b,h,h)(job,proc)
    def confirm():
        current=Limits()
        member=b()
        api("QueryInformationJobObject",b,h,dw,ptr,dw,ptr)(job,JOB_EXTENDED_LIMITS,ct.byref(current),ct.sizeof(current),None)
        api("IsProcessInJob",b,h,h,ptr)(proc,job,ct.byref(member))
        if not (member.value and current.basic.flags&PROCESS_LIMIT and current.process_limit==CEILING
                and allowed()==requested):raise RuntimeError("Resource constraints could not be verified")
        return dict(original_logical_processors=len(ids),logical_processors=allowed().bit_count(),
                    process_commit_ceiling=current.process_limit,job_member=True,
                    job_peak_process_commit=current.peak_process)
    return confirm

def inference(m,balls,read):
    cpu=time.process_time_ns()
    start=time.perf_counter_ns()
    p=engine_global.forecast(balls,m["format"],m["target"],trials=bench.TRIALS,
        **{k:m[k] for k in ("date","gender","team","venue","competition")})
    a=time.perf_counter_ns()
    p["expanded"]=horizons.forecast(m,balls)
    b=time.perf_counter_ns()
    p["match"]=match_forecast.forecast(m,balls)
    c=time.perf_counter_ns()
    p["clock"]=oversight.clock(balls)
    checked=oversight.inspect(p,m,balls)
    inspected=time.perf_counter_ns()
    p["supplement"]=over_forecast.forecast(m,balls,p)
    if p["supplement"]["status"]=="Unavailable":raise ValueError("Missing supplement")
    end=time.perf_counter_ns()
    used=time.process_time_ns()-cpu
    mem=read()
    if not (p.get("verified") and p["trials"]==bench.TRIALS and checked["checked"]
            and p["expanded"]["status"]!="Unavailable"):raise ValueError("Incomplete inference")
    if not m["target"] and p["match"]["status"]=="Unavailable":raise ValueError("Invalid first innings")
    timings=dict(wall_ms=(end-start)/1e6,cpu_ms=used/1e6,engine_ms=(a-start)/1e6,
        horizon_ms=(b-a)/1e6,match_ms=(c-b)/1e6,oversight_ms=(inspected-c)/1e6,supplement_ms=(end-inspected)/1e6,
        working_set_bytes=mem["working_set"],private_commit_bytes=mem["private_commit"])
    return p,checked,timings

def summary(rows):
    return dict(n=len(rows),calls_per_second=1000*len(rows)/sum(r["wall_ms"] for r in rows),
                **{k:bench.profile([r[k] for r in rows]) for k in rows[0]})

def run(confirm):
    begin_limits=confirm()
    ram,read=bench.win_memory()
    first=read()
    version=sys.getwindowsversion()
    host=dict(os="Windows",version=[version.major,version.minor,version.build],python=sys.version.split()[0],
              logical_processors=os.cpu_count(),ram_bytes=ram,process_bits=8*ct.sizeof(ct.c_void_p))
    allrows=[]
    stages=defaultdict(list)
    groups={}
    counts=Counter()
    t0=time.perf_counter()
    u0=time.process_time()
    bench.GAMES=2
    selections=bench.choose()
    for group,ids in selections.items():
        rows=[]
        for key in ids:
            for number in (1,2):
                game=world.replay(key,number)
                m={k:game[k] for k in ("format","gender","date","team","target","teams","scope",
                                       "competition","venue","number")}
                m["origin"]="Replay"
                if horizons.group(m)!=group:raise ValueError("Group mismatch")
                quota=bench.rules(m["format"])[0]
                for pct in bench.FRACTIONS:
                    pos=bench.index_at(game["balls"],quota*pct//100)
                    if pos>=len(game["balls"]):
                        counts["ended"]+=1
                        continue
                    p,check,row=inference(m,game["balls"][:pos],read)
                    rows.append(row)
                    stages[("first" if number==1 else "chase")+"_"+str(pct)].append(row)
                    counts["checked"]+=1
                    counts["suppressed_rows"]+=len(check["suppressed"])
                    counts["enabled_horizons"]+=sum(v["status"]=="Enabled" for v in p["expanded"]["horizons"].values())
                    counts["enabled_winners"]+=p["match"]["status"]=="Enabled"
                    counts["enabled_totals"]+=bool(p["match"].get("score_interval"))
        groups[group]=dict(matches=ids,timing=summary(rows),first_wall_ms=rows[0]["wall_ms"])
        allrows.extend(rows)
        print(group,len(rows),round(groups[group]["timing"]["wall_ms"]["p95"],2),flush=True)
    wall=time.perf_counter()-t0
    cpu=time.process_time()-u0
    final=read()
    limits=confirm()
    files=["engine_models.json.gz","engine_intervals.json","wicket_review.json","horizon_review.json",
           "match_review.json","match_models.json.gz"]+[f.name for f in sorted(ROOT.glob("horizon_*.json.gz"))]
    models={f:(ROOT/f).stat().st_size for f in files}
    for f in sorted(ROOT.glob("over_*.json.gz")):
        models[f.name]=f.stat().st_size
        files.append(f.name)
    db={f:(ROOT/f).stat().st_size for f in ("world.db","deliveries.sqlite","formats_replay.sqlite")}
    code=[Path(mod.__file__).name for mod in (bench,engine_global,horizons,match_forecast,oversight,over_forecast,world)]+[Path(__file__).name]
    hashes={f:hashlib.sha256((ROOT/f).read_bytes()).hexdigest() for f in files+code}
    return dict(timestamp_utc=datetime.now(timezone.utc).isoformat(),host=host,counts=dict(counts),
              paths=bench.TRIALS,scheduled=sum(map(len,selections.values()))*2*len(bench.FRACTIONS),
              versions=[engine_global.VERSION,horizons.VERSION,match_forecast.VERSION],
              sha256=hashes,limits_start=begin_limits,limits_end=limits,groups=groups,
              by_stage={k:summary(v) for k,v in stages.items()},timing=summary(allrows),
              process=dict(wall_seconds=wall,cpu_seconds=cpu,cpu_pct_one_core=100*cpu/wall,
                 cpu_pct_affinity=100*cpu/wall/limits["logical_processors"],
                 calls_per_second=len(allrows)/wall,first_bytes=first,final_bytes=final,
                 inference_wall_seconds=sum(row["wall_ms"] for row in allrows)/1000,
                 inference_cpu_seconds=sum(row["cpu_ms"] for row in allrows)/1000),
              disk=dict(data=db,models=models,models_total=sum(models.values()),data_total=sum(db.values())))

if __name__=="__main__":
    verify=restrict()
    print("Verified Windows limits",verify(),flush=True)
    from unittest.mock import patch
    import benchmark as bench,engine_global,horizons,match_forecast,oversight,over_forecast,world
    with patch.object(world,"library",return_value=ROOT/"world.db"):
        result=run(verify)
    print(result["timing"],result["process"],result["limits_end"],flush=True)
    (ROOT/"benchmark_live.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n",encoding="utf-8")

