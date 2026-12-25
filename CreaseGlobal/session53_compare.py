"""Independent replay audit of saved shadow bundles. No training or live publication."""
from collections import Counter, defaultdict
import contextlib
import hashlib
import json
import math
from pathlib import Path
import sqlite3

import history, horizons as hz, make_data, session53 as cp, session53_fit as fit


def snapshot(path, digest):
    """Local research files only. A matching digest is not promotion authorization."""
    if path.is_symlink() or path.stat().st_size>64*1024*1024:
        raise ValueError("Unexpected artifact")
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=digest:
        raise ValueError("Changed artifact")
    obj=json.loads(raw)
    return [(obj["models"][i*2],{(kind,tuple(k) if kind=="pair" else k):(r,n)
             for kind,k,r,n in profile},obj["xi"][i]) for i,profile in enumerate(obj["profiles"])]


def run(s, prefix, m, bundle):
    # Use the existing guard sequence without issuing or persisting a new forecast.
    import engine_global as eg, oversight, over_forecast, ai_checks, review17
    art, profiles, pools=bundle
    if art["group"]!=cp.group(m):
        raise ValueError("Mismatched artifact")
    t=eg.prepare(prefix,m["format"],m["target"],None,*[m[k] for k in ("gender","date","competition","venue","team")])
    if not isinstance(t,tuple):
        return {},{}
    p=t[0]
    p["clock"]=oversight.clock(prefix)
    p["expanded"]=hz.forecast(m,prefix)
    oversight.inspect(p,m,prefix)
    extra=over_forecast.forecast(m,prefix,p)
    checks=ai_checks.verify_mixes(m,prefix,p,extra)
    review17.guard_chase(m,p,extra,dict(banked=t[1][4]),dict(mix=checks))
    live={}
    for block in (p["expanded"],extra):
        for key,row in block["horizons"].items():
            if row["status"]!="Enabled" or not checks.get(key):
                continue
            if key=="20" and m["format"] not in ("ODI","List A"):
                continue
            if block is extra and not oversight.check_row(key,row,s.score,s.target):
                continue
            live[key]=row
    previous,xi=pools.get(m["team"],(None,()))
    if previous and previous>=m["date"]:
        raise ValueError("Roster cutoff mismatch")
    info=cp.review(m,prefix,p,live,artifact=art,profiles=profiles,eligible_xi=xi)
    return live,info


class Audit:
    def __init__(self):
        self.rows=defaultdict(fit.Score)
        self.targets=Counter()
        self.breakdown=defaultdict(fit.Score)
        self.events=Counter()
        self.ball=Counter()

    def enter(self,game,innings,league,labels,actual,rows,info,truth):
        self.events["prefixes"]+=1
        self.events["withheld_by_primary"]+=int(not info)
        self.events["pending_shadow"]+=int(bool(info) and not info["shadow"])
        if "ball" in rows:
            probs=rows["ball"]["value"]
            label=str(truth) if str(truth) in probs else "other"
            self.ball["n"]+=1
            self.ball["brier"]+=sum((v-int(k==label))**2 for k,v in probs.items())
            self.ball["log_loss"]-=math.log(max(1e-12,probs[label]))
        for name,x in actual.items():
            self.targets["rolling/"+name]+=1
            row=rows.get(name)
            if row:self.rows["rolling/"+name].add(game,x,row["value"],row.get("low"),row.get("high"))
        for k,y in labels.items():
            name=str(k)
            self.targets["at/"+name]+=1
            old=info.get("rows",{}).get(name,{})
            new=info.get("shadow",{}).get(name)
            if old.get("kind")=="reviewed":
                self.rows["current/"+name].add(game,y,old["value"],old["low"],old["high"])
                if new:
                    self.rows["paired/"+name].add(game,y,old["value"],old["low"],old["high"],new["value"])
                    self.rows["direct_paired/"+name].add(game,y,new["value"],new["low"],new["high"])
            if new:
                self.rows["direct/"+name].add(game,y,new["value"],new["low"],new["high"])
                self.breakdown[(league,name)].add(game,y,new["value"],new["low"],new["high"])

    def report(self):
        performance={}
        for name,n in self.targets.items():
            if name.startswith("at/"):
                names=[k+"/"+name[3:] for k in ("current","direct","paired","direct_paired")]
            else:
                names=[name]
            for key in names:
                row=self.rows[key].summary(key.startswith("paired/"))
                performance[key]=dict(row,scheduled=n,withheld_rate=(1-row["n"]/n))
        ball={k:v/self.ball["n"] for k,v in self.ball.items() if k!="n"}
        return dict(events=self.events,attempted_runs=dict(n=self.ball["n"],**ball),scores=performance,
                    league=[dict(competition=k[0],endpoint=k[1],**s.summary()) for k,s in self.breakdown.items()])


def realized(s, events, prefix):
    """Independent forward traversal including illegal runs until the relevant legal mark."""
    first=s.unit-s.n%s.unit
    ends={"current":first,"innings":s.limit-s.n}
    for k in (2,3,5,6,10,12,15,20):
        if s.n+k*s.unit<=s.limit:
            ends[str(k)]=k*s.unit
    out={}
    after=events[len(prefix):]
    cumulative=[0]
    score=0
    for b in after:
        score+=b["runs"]
        if b["legal"]:cumulative.append(score)
    for key,k in ends.items():
        out[key]=cumulative[k] if k<len(cumulative) else score
    out["innings"]+=s.score
    if s.n+first+s.unit<=s.limit:
        out["next"]=(cumulative[first+s.unit] if first+s.unit<len(cumulative) else score)-out["current"]
    bank=0
    n=0
    for b in prefix:
        n+=b["legal"]
        bank=0 if b["legal"] and n%s.unit==0 else bank+b["runs"]
    out["current_total"]=out["current"]+bank
    return out


def evaluate(cat,rec,base,scope,stats):
    fmt,gender,division=scope.split("/")
    tag=scope.replace("/","_").replace(" ","")
    if not stats["matches"].get("holdout"):
        return dict(games=0,reason="No eligible historical holdout matches.")
    data=snapshot(base/(tag+".private.json"),stats["sha256"])
    result=[Audit(),Audit()]
    games=cat.execute("""select id from games where format=? and gender=? and scope=? and reason=''
                   and date between ? and ? order by date,id""",(fmt,gender,division,hz.START,hz.THROUGH))
    n=0
    for game, in games:
        raw=json.loads(make_data.decode(*rec.execute("select sha,body from records where id=?",(game,)).fetchone()))
        if raw["meta"]["created"]>hz.THROUGH:continue
        n+=1
        for ix,m in enumerate(history.parse(raw,game)):
            m.update(number=ix+1,scope=division)
            events=m.pop("balls")
            for s,prefix,labels,marks in fit.origins(m,events):
                live,info=run(s,prefix,m,data[ix])
                actual=realized(s,events,prefix)
                result[ix].enter(game,ix,m["competition"],labels,actual,live,info,events[len(prefix)]["runs"])
    if n!=stats["matches"].get("holdout",0):
        raise ValueError("Holdout mismatched")
    return dict(games=n,first=result[0].report(),chase=result[1].report())


def main():
    import argparse,engine_global as eg
    p=argparse.ArgumentParser()
    p.add_argument("archive",type=Path)
    p.add_argument("private_staging",type=Path)
    p.add_argument("report",type=Path)
    args=p.parse_args()
    base=args.archive.resolve()
    if Path(eg.__file__).resolve().parent!=base:
        raise ValueError("Bind the installed historical engine first")
    out=args.report.resolve()
    if out==base or base in out.parents:
        raise ValueError("Keep outputs separate from installation")
    hz.ROOT=base
    source=json.loads((out/"Checkpoint53.json").read_bytes())
    body=dict(version=cp.VERSION,started=fit.utc(),trial="Frozen retrospective estimates, unchanged incumbent, no promotion",
              groups={})
    with contextlib.closing(sqlite3.connect((base/"world.db").as_uri()+"?mode=ro&immutable=1",uri=True)) as cat, \
        contextlib.closing(sqlite3.connect((base/"deliveries.sqlite").as_uri()+"?mode=ro&immutable=1",uri=True)) as rec:
        for scope,stats in source["groups"].items():
            result=evaluate(cat,rec,args.private_staging,scope,stats)
            body["groups"][scope]=result
            print(scope,result["games"],fit.utc(),flush=True)
            fit.save(out/"Audit53.json",body)
    body.update(finished=fit.utc(),complete=source["complete"])
    fit.save(out/"Audit53.json",body)


if __name__=="__main__":
    main()
