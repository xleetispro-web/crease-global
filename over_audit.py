"""Independent 2026 replay against the shipped 1,000-path simulation. No training writes."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import hashlib
import json
import math
from pathlib import Path
import sqlite3
import subprocess
import sys
import zipfile

import engine_global as engine
import history
import horizons as h
import over_forecast as fore
import oversight
from horizon_data import digest

KEYS=("current_total",*map(str,fore.LENGTHS))


def checkpoint(game,limit):
    marker=hashlib.sha256(("rolling-overs-1/"+game).encode("utf8")).digest()
    # Opening positions get 20% probability so full-innings-length windows are represented.
    return marker[0]%2,0 if marker[1]<51 else 1+int.from_bytes(marker[2:10],"big")%(limit-1)


def realized(events,pos,used,unit,key):
    if key=="current_total":
        # Reconstruct from the last completed over boundary, including subsequent illegal attempts.
        start=used-used%unit
        cursor=0
        for pos,b in enumerate(events):
            if cursor==start:break
            cursor+=b["legal"]
        count=unit
    else:count=unit*int(key)
    runs=0
    for b in events[pos:]:
        runs+=b["runs"]
        count-=b["legal"]
        if not count:break
    return runs


def sample(archive,game):
    innings=history.parse(json.loads(archive.read(game+".json")),game)
    limit,unit,*_=engine.rules(innings[0]["format"])
    index,used=checkpoint(game,limit)
    match=innings[index]
    events=match.pop("balls")
    pos=legal=0
    while pos<len(events) and legal<used:
        legal+=events[pos]["legal"]
        pos+=1
    if pos>=len(events):return "unreached",{}
    prefix=events[:pos]
    p=engine.forecast(prefix,match["format"],match["target"],trials=1000,
                      **{k:match[k] for k in ("date","gender","team","competition","venue")})
    if not p["verified"]:return "unverified",{}
    p["clock"]=oversight.clock(prefix)
    p["expanded"]=h.forecast(match,prefix)
    oversight.inspect(p,match,prefix)
    result=fore.forecast(match,prefix,p)
    if result["scope"]!="2026 retrospective":raise ValueError("No compatible baseline")
    records={}
    for key,row in result["horizons"].items():
        if row["status"]!="Enabled":continue
        simulation=p["over"]["total"] if key=="current_total" else p["increments"][key]
        actual=realized(events,pos,used,unit,key)
        records[key]=[abs(actual-row["value"]),abs(actual-simulation["mean"]),
                      int(row["low"]<=actual<=row["high"]),int(simulation["low"]<=actual<=simulation["high"])]
    return "verified",records


def evaluate(shard,shards):
    output=[]
    with closing(sqlite3.connect((h.ROOT/"world.db").as_uri()+"?mode=ro&immutable=1",uri=True)) as c:
        games=list(c.execute("select id,format,gender from games where reason='' and date between ? and ? "
                             "order by format,gender,date,id",(h.START,h.THROUGH)))
    with zipfile.ZipFile(h.ROOT/"all_json.zip") as archive:
        for game,fmt,gender in games[shard::shards]:
            state,rows=sample(archive,game)
            output.append([game,fmt.replace(" ","")+"_"+gender,state,rows])
    return output


def summarize(rows):
    n=len(rows)
    if not n:return {"n":0}
    mae,baseline,coverage,reference=(sum(col)/n for col in zip(*rows))
    delta=mae-baseline
    se=math.sqrt(sum((a-b-delta)**2 for a,b,_,_ in rows)/(n*(n-1))) if n>=2 else None
    return dict(n=n,mae=mae,simulation_mae=baseline,coverage=coverage,simulation_coverage=reference,
                delta=delta,se=se,upper=delta+1.645*se if se is not None else None)


def audit(shards=5):
    source=json.loads((h.ROOT/"over_report.json").read_bytes())["source"]
    if digest(h.ROOT/"all_json.zip")!=source["source"] or digest(h.ROOT/"world.db")!=source["catalogue"]:
        raise ValueError("Snapshot mismatch")
    def launch(shard):
        return json.loads(subprocess.check_output([sys.executable,"-B",str(Path(__file__).resolve()),
                                                  str(shard),str(shards)]))
    with ThreadPoolExecutor(shards) as pool:
        result=sorted(row for page in pool.map(launch,range(shards)) for row in page)
    if len(result)!=len({r[0] for r in result}):raise ValueError("Nonunique games")
    groups={}
    for group in sorted({r[1] for r in result}|{"All"}):
        items=[r for r in result if group=="All" or r[1]==group]
        groups[group]=dict(matches=len(items),verified=sum(r[2]=="verified" for r in items),
                           unreached=sum(r[2]=="unreached" for r in items),
                           unverified=sum(r[2]=="unverified" for r in items),
                           rows={key:summarize([r[3][key] for r in items if key in r[3]]) for key in KEYS})
    return dict(version=fore.VERSION,start=h.START,through=h.THROUGH,trials=1000,groups=groups,
                article="Single scheduled position per game, outcomes hidden at inference. Descriptive only.",
                paired_digest=hashlib.sha256(json.dumps(result,sort_keys=True).encode()).hexdigest())


if __name__=="__main__":
    if len(sys.argv)>1:print(json.dumps(evaluate(int(sys.argv[1]),int(sys.argv[2]))))
    else:
        report=audit()
        (h.ROOT/"over_audit.json").write_text(json.dumps(report,indent=2,allow_nan=False))
        print(json.dumps(report["groups"]["All"],indent=2))
