"""Independent fixed-model wicket screen. Selection closes before the 2026 veto is evaluated."""
import hashlib
import json
import math
import sqlite3
import zipfile
from contextlib import closing
from pathlib import Path

import engine_global
import engine_rules
import engine_train
import history

ROOT=Path(__file__).resolve().parent
NAMES=("boost","bayes","sequence","bootstrap","context","ensemble","pooled","phase")
SIMPLE=("pooled","phase","bootstrap","bayes")
METRICS=("brier","logloss")
MIN_MATCHES=30
MIN_EVENTS=1500
CUTOFF="2026-12-14"

def digest(path):
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()

def enough(part):
    return part["matches"]>=MIN_MATCHES and part["n"]>=MIN_EVENTS

def dominates(part,name,others):
    scores=part["scores"]
    return all(scores[name][metric]<scores[k][metric] for k in others for metric in METRICS)

def choose(selection):
    if not enough(selection):return "withheld","withheld"
    s=selection["scores"]
    simple=min(SIMPLE,key=lambda k:(s[k]["brier"],s[k]["logloss"]))
    if simple!="pooled" and not dominates(selection,simple,["pooled"]):simple="pooled"
    if dominates(selection,"ensemble",("boost",*SIMPLE)):return "ensemble",simple
    if dominates(selection,"boost",SIMPLE):return "boost",simple
    return simple,simple

def confirm(candidate,fallback,veto):
    if candidate=="withheld" or not enough(veto):
        return "withheld","Insufficient regular-match sample."
    refs=("boost",*SIMPLE) if candidate=="ensemble" else SIMPLE
    if candidate in ("ensemble","boost") and dominates(veto,candidate,refs):
        return candidate,"Selected learned method cleared both score comparisons again."
    active=fallback
    if active!="pooled" and not dominates(veto,active,("pooled",)):active="pooled"
    if candidate in ("ensemble","boost"):
        return active,"2026 veto. Precommitted statistical fallback applied."
    if active!=candidate:return active,"Statistical fallback failed the pooled-rate comparison."
    return active,"Statistical method retained. No learned method cleared selection."

def match_scores(model,rows):
    # Each row holds exactly one completed innings. The features see the prefix only.
    losses=[[0.,0.] for _ in NAMES]
    count=wickets=0
    for row in rows:
        for b,obs,pair,ctx in engine_train.samples(row):
            votes=engine_rules.predict(model,obs,ctx,pair)
            q=engine_rules.aggregate(model,votes)
            phase=engine_rules.smooth(model["stats"],obs[1],model["rate"],200)
            probs=(*votes,q,model["rate"],phase)
            y=int(b["wicket"])
            wickets+=y
            count+=1
            for v,sums in zip(probs,losses,strict=True):
                if not 0<v<1:raise ValueError("Invalid probability")
                sums[0]+=(v-y)**2
                sums[1]-=math.log(v if y else 1-v)
    return count,wickets,losses

def summarize(records):
    n=sum(r[0] for r in records)
    m=len(records)
    if not n:raise ValueError("Missing evaluation data")
    scores={label:{metric:sum(r[2][j][i] for r in records)/n for i,metric in enumerate(METRICS)}
            for j,label in enumerate(NAMES)}
    strongest={metric:min(SIMPLE,key=lambda k:scores[k][metric]) for metric in METRICS}
    # Match-level sandwich errors for paired differences, including all attempts in each match.
    gaps={}
    for j,label in enumerate(NAMES):
        gaps[label]={}
        for baseline in dict.fromkeys(("boost",*strongest.values())):
            k=NAMES.index(baseline)
            gap={}
            for i,metric in enumerate(METRICS):
                diff=scores[label][metric]-scores[baseline][metric]
                residual=sum((r[2][j][i]-r[2][k][i]-r[0]*diff)**2 for r in records)
                se=math.sqrt(residual*m/max(m-1,1))/n
                gap[metric]=dict(delta=diff,cluster_se=se)
            gaps[label][baseline]=gap
    return dict(n=n,matches=m,wickets=sum(r[1] for r in records),scores=scores,
                strongest_simple=strongest,paired=gaps)

def evaluate(start,end,models):
    data={k:[] for k in models}
    with closing(sqlite3.connect((ROOT/"world.db").as_uri()+"?immutable=1&mode=ro",uri=True)) as db, \
            zipfile.ZipFile(ROOT/"all_json.zip") as archive:
        records=db.execute("""SELECT id,date,format,gender FROM games
            WHERE reason='' AND date BETWEEN ? AND ? ORDER BY date,id""",(start,end))
        for i,(key,day,fmt,gender) in enumerate(records):
            if i%1000==0:print(start,i,flush=True)
            raw=json.loads(archive.read(key+".json"))
            rows=history.parse(raw,key)
            group=fmt+"/"+gender
            if (not engine_train.eligible(rows) or len(raw["innings"])!=2 or
                    any(r["date"]!=day or r["format"]!=fmt or r["gender"]!=gender for r in rows)):
                raise ValueError("Catalogue mismatch")
            data[group].append(match_scores(models[group],rows))
    return {k:summarize(matches) for k,matches in sorted(data.items())}

def main():
    models=engine_global.models()
    if len(models)!=8:raise ValueError("Expected eight frozen models")
    model_hash=digest(ROOT/"engine_models.json.gz")
    selection=evaluate("2024-01-01","2025-12-31",models)
    locked={k:choose(v) for k,v in selection.items()}
    lock=hashlib.sha256(json.dumps(locked,sort_keys=True).encode()).hexdigest()
    print("Locked before veto",locked,lock,flush=True)
    veto=evaluate("2026-01-01",CUTOFF,models)
    groups={}
    for key,(chosen,backup) in locked.items():
        method,reason=confirm(chosen,backup,veto[key])
        groups[key]=dict(method=method,candidate=chosen,fallback=backup,reason=reason,
                         selection=selection[key],veto=veto[key])
    if digest(ROOT/"engine_models.json.gz")!=model_hash:raise ValueError("Model changed during evaluation")
    report=dict(through=CUTOFF,version="wicket-review-1",models_sha256=model_hash,
                archive_sha256=digest(ROOT/"all_json.zip"),catalogue_sha256=digest(ROOT/"world.db"),
                minimum_matches=MIN_MATCHES,minimum_attempts=MIN_EVENTS,lock_sha256=lock,groups=groups)
    print("After veto",{k:v["method"] for k,v in groups.items()},flush=True)
    (ROOT/"wicket_review.json").write_text(json.dumps(report,indent=2,allow_nan=False))

if __name__=="__main__":main()
