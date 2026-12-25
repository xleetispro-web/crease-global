"""Laptop-only cumulative checkpoint experiment. Run with a read-only 20.52 archive.
Writes aggregate audit into owner folder and shadow artifacts only to a private staging folder.
"""
from __future__ import annotations
import contextlib, hashlib, heapq, json, math, os, sqlite3, time
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from pathlib import Path

import history, horizons as hz, horizon_fit, make_data, session53 as cp

N = len(cp.STATE)+len(cp.EXTRA)
CUT = "2025-12-31"
# No model or profile data enters the report. Data and model release require separate approval.
def utc():
    return datetime.now(timezone.utc).isoformat()


def save(path, body):
    tmp = path.with_suffix(".building")
    tmp.write_text(json.dumps(body, allow_nan=False, separators=(",", ":")), encoding="utf-8")
    os.replace(tmp,path)


def partition(day):
    return ("fit" if day < "2024" else "calibrate" if day < "2025" else
            "selection" if day < "2026" else "holdout")


def history_delta(m, balls):
    """All totals use team runs per legal delivery including extras on illegal attempts."""
    records = defaultdict(lambda:[0,0])
    for b in balls:
        r, legal = b["runs"], b["legal"]
        ids = b.get("batter_id"), b.get("bowler_id")
        for key in (("all",""), ("team",m["team"]), ("venue",m["venue"]),
                    ("league",m["competition"]), ("bat",ids[0]), ("bowl",ids[1]),
                    ("pair",ids if all(ids) else None)):
            if key[1] is None:
                continue
            row = records[key]
            row[0] += r
            row[1] += int(legal)
    return dict(records)


class History:
    """Evidence becomes visible strictly after the later match day and creation date."""
    def __init__(self):
        self.profile = defaultdict(lambda:[0,0])
        self.xi = {}
        self.queue = []

    def before(self, day):
        while self.queue and self.queue[0][0] < day and self.queue[0][0] <= CUT:
            _, when, _, team, xi, records = heapq.heappop(self.queue)
            for k, (r,l) in records.items():
                v = self.profile[k]
                v[0] += r
                v[1] += l
            if len(xi) == 11 and self.xi.get(team,("",))[0] < when:
                self.xi[team] = (when, xi)

    def queue_game(self, m, balls, xi, available):
        if available <= CUT:
            heapq.heappush(self.queue, (available, m["date"], m["match_id"], m["team"],
                                        xi, history_delta(m,balls)))


def origins(m, events):
    """Only emitted prefixes are visible at inference. Outcomes stop at crossing or terminal."""
    s = hz.State(m)
    u = s.unit
    grid = cp.simulation_grid(u)
    marks = {}
    score = n = 0
    for b in events:
        score += b["runs"]
        if b["legal"]:
            n += 1
            if n%u == 0:
                marks[n//u] = score
    if n != s.limit and sum(b["wicket"] for b in events)<10 and not (s.target and score>=s.target):
        raise ValueError("Unsettled regulation innings")
    for pos,b in enumerate(events,1):
        s.add((b["runs"], b["legal"], b["wicket"], b.get("noball",0)))
        if s.n > grid[-1] or s.complete:
            break
        if b["legal"] and s.n in grid:
            labels = {k:marks.get(k,score) for k in cp.steps(m) if k*u > s.n}
            yield s, events[:pos], labels, marks


class Gram:
    def __init__(self):
        self.xx = [[0.]*N for _ in range(N)]
        self.yy = [0.]*N
        self.n = 0
        self.phase = defaultdict(lambda:[0.,0])
        self.matches = set()

    def fit(self, key, x, state, span, additional):
        self.matches.add(key)
        self.n += 1
        stat = self.phase[state.n]
        stat[0] += additional
        stat[1] += 1
        for i,v in enumerate(x):
            if v == 0:
                continue
            self.yy[i] += additional*v
            row = self.xx[i]
            w = span*v
            for j in range(i+1):
                row[j] += w*x[j]

    def freeze(self, dim):
        xx = [[self.xx[max(i,j)][min(i,j)] for j in range(dim)] for i in range(dim)]
        return dict(coefficients=horizon_fit.solve(xx, self.yy[:dim]) + [0.]*(N-dim),
                    train=self.n, games=len(self.matches), q=None,
                    phase={i:r/n for i,(r,n) in self.phase.items() if n})


def radius(errors):
    if len(errors)<30:
        return None
    return sorted(errors)[min(len(errors), math.ceil(.8*(len(errors)+1)))-1]


def model_count(artifact):
    return sum(1 for row in artifact["rows"].values() if row["q"] is not None)


def compare(m, prefix):
    """Original serving implementation, including all arithmetic and stopping guards."""
    import review17
    measured, _ = review17.run(m, prefix, False, {})
    if not measured:
        return {}, {}
    p, extra = measured
    assert p["verified"] and p["trials"] == 1000 and p["expanded"]["scope"] == "2026 retrospective"
    cfg = cp.rules(m["format"])
    rows = review17._windows(p, extra, prefix, cfg[1], cfg[0])
    return rows,p["checkpoints"]


class Score:
    def __init__(self):
        self.by_game = defaultdict(lambda:[0.,0.,0])
        self.n = self.sum = self.width = self.covered = self.bands = 0

    def add(self, game, actual, value, lo=None, hi=None, candidate=None):
        assert math.isfinite(value)
        x = abs(value-actual)
        self.n += 1
        self.sum += x
        g = self.by_game[game]
        g[0] += x
        g[1] += abs(actual-candidate) if candidate is not None else 0
        g[2] += 1
        if lo is not None and hi is not None:
            self.covered += int(lo <= actual <= hi)
            self.width += hi-lo
            self.bands += 1

    def summary(self, paired=False):
        if not self.n:
            return dict(n=0)
        result = dict(n=self.n, games=len(self.by_game), mae=self.sum/self.n, bands=self.bands,
                      coverage=self.covered/self.bands if self.bands else None,
                      mean_width=self.width/self.bands if self.bands else None)
        if paired:
            new = sum(row[1] for row in self.by_game.values())/self.n
            d = new - result["mae"]
            result.update(paired_direct_mae=new, delta=d)
            n = len(self.by_game)
            if n >= 30:
                variance = sum((b-a-count*d)**2 for a,b,count in self.by_game.values())
                se = math.sqrt(variance*n/(n-1))/self.n
                result["cluster95"] = [d-1.96*se, d+1.96*se]
        return result


class Scoreboard:
    def __init__(self):
        self.total = self.sim_attempts = self.approved = self.sim_ready = self.held = self.early = 0
        self.scores = defaultdict(Score)
        self.context_counts = Counter()

    def score(self, game,k,x,s,y,reached,model,small,paired):
        self.total += 1
        self.early += not reached
        # A neutral or negative matchup rate can still have prior observations.
        # Count evidence support, never the sign of its shrunk effect.
        for key,feature in (("pair","pair_seen"),("bowler","bowler_known"),
                            ("striker","striker_known"),("prior_lineup_pool","tail_known")):
            self.context_counts[key] += int(x[len(cp.STATE)+cp.EXTRA.index(feature)]>0)
        if paired is not None:
            self.sim_attempts += 1
            current, simulation = paired
            entry = current.get(str(k),{})
            sim = simulation.get(str(k))
            self.approved += entry.get("kind")=="reviewed"
            self.sim_ready += bool(sim)
        pred = cp.predict(s,k,x,model) if model and model["q"] is not None else None
        if pred is None:
            self.held += 1
            return
        value,lo,hi = pred
        self.scores["direct"].add(game,y,value,lo,hi)
        if paired is not None and sim:
            self.scores["simulation"].add(game,y,sim["mean"],sim["low"],sim["high"],value)
            if entry.get("kind")=="reviewed":
                self.scores["incumbent"].add(game,y,entry["value"],entry.get("low"),entry.get("high"),value)
                self.scores["simulation_on_incumbent"].add(game,y,sim["mean"],sim["low"],sim["high"],value)
        simple = cp.predict(s,k,x,small) if small and small["q"] is not None else None
        if simple:
            self.scores["state_only"].add(game,y,*simple,candidate=value)
        span = k*s.unit-s.n
        last = sum(ev[1] for ev in s.last)
        for label,additional in (("rate",span*s.score/s.n),
                                 ("recent",span*s.recent/last if last else None),
                                 ("phase",model["phase"].get(s.n))):
            if additional is not None:
                baseline = s.score + additional
                if s.target:
                    baseline = min(baseline,s.target)
                self.scores[label].add(game,y,baseline,candidate=value)

    def export(self):
        return dict(origins=self.total, withheld=self.held, withheld_fraction=self.held/self.total if self.total else None,
                    early_finish_labels=self.early, paired_attempts=self.sim_attempts,
                    incumbent_available=self.approved, simulation_available=self.sim_ready,
                    feature_counts=self.context_counts,
                    metrics={k:v.summary(k!="direct") for k,v in self.scores.items()})


def run_group(cat, records, scope, sample=32):
    histories = [History(),History()]
    fmt, gender, division = scope
    matches = list(cat.execute("""select id,date from games where reason='' and format=? and gender=? and scope=?
                  and date<=? order by date,id""", (*scope,hz.THROUGH)))
    paired_games = sorted((k for k, day in matches if partition(day)=="holdout"),
                          key=lambda k: hashlib.sha256(("session53/"+k).encode()).digest())[:sample]
    cfg = cp.rules(fmt)
    choices = (cfg[1],4*cfg[1],5*cfg[1]-1)
    selected = {k:choices[i%len(choices)] for i,k in enumerate(paired_games)}
    grams = [[Gram() for _ in cp.MARKS] for _ in range(2)]
    models = []
    quantiles = defaultdict(list)
    board = defaultdict(Scoreboard)
    counts = Counter()
    previous = ""
    def finish_fit():
        for i in range(2):
            key = "/".join((*scope,("first","chase")[i]))
            for dim in [N,len(cp.STATE)]:
                rows = {str(k):g.freeze(dim) for k,g in zip(cp.MARKS,grams[i])
                        if g.n>=100 and len(g.matches)>=30}
                models.append(dict(version=cp.VERSION,group=key,through=CUT,role="shadow",
                                   arm="direct" if dim==N else "state_only",rows=rows))
    def finish_calibration():
        for j,art in enumerate(models):
            for label,row in art["rows"].items():
                errors=quantiles[j,label]
                row.update(q=radius(errors),calibration=len(errors))
    for game,day in matches:
        bucket = partition(day)
        if bucket!=previous:
            if previous=="fit" or not models and bucket!="fit":
                finish_fit()
            if previous=="calibrate":
                finish_calibration()
            previous=bucket
        row=records.execute("select sha,body from records where id=?",(game,)).fetchone()
        if not row:
            raise ValueError("Missing canonical record")
        raw=json.loads(make_data.decode(*row))
        created=date.fromisoformat(raw["meta"]["created"]).isoformat()
        available=max(created,day)
        if available>hz.THROUGH or partition(available)!=bucket:
            counts["archive_lag_omitted"]+=1
            continue
        innings=history.parse(raw,game)
        if len(innings)!=2:
            raise ValueError("Unexpected innings count")
        counts[bucket]+=1
        counts["revision_gt_1"]+=raw["meta"].get("revision",1)>1
        for i,m in enumerate(innings):
            if m["date"]!=day or (m["format"],m["gender"])!=scope[:2]:
                raise ValueError("Catalogue mismatch")
            m.update(scope=division,number=i+1)
            balls=m.pop("balls")
            h=histories[i]
            h.before(day)
            seen=h.xi.get(m["team"],(None,()))[1]
            for s,prefix,labels,marks in origins(m,balls):
                x=cp.vector(m,prefix,s,h.profile,seen)
                run_sim=bucket=="holdout" and selected.get(game)==s.n
                paired=compare(m,prefix) if run_sim else None
                if run_sim:counts["paired_origins"]+=1
                for j,k in enumerate(cp.MARKS):
                    if k not in labels:continue
                    y=labels[k]
                    span=k*s.unit-s.n
                    key=str(k)
                    if bucket=="fit":
                        if not s.target or s.target-s.score>3:
                            grams[i][j].fit(game,x,s,span,y-s.score)
                    elif bucket=="calibrate":
                        for ix in (2*i,2*i+1):
                            model=models[ix]["rows"].get(key)
                            pred=cp.predict(s,k,x,model) if model else None
                            if pred:quantiles[ix,key].append(abs(y-pred[0])/math.sqrt(span))
                    else:
                        board[bucket,i,key].score(game,k,x,s,y,k in marks,models[i*2]["rows"].get(key),
                                                 models[i*2+1]["rows"].get(key),paired)
            ids=raw["info"].get("registry",{}).get("people",{})
            names=raw["info"].get("players",{}).get(m["team"],[])
            xi=tuple(ids.get(p) for p in names)
            if len(xi)!=11 or not all(xi) or len(set(xi))!=11:
                xi=()
            h.queue_game(m,balls,xi,available)
    for h in histories:h.before("2026-01-01")
    metrics={"/".join((part,("first","chase")[ix],k)):b.export() for (part,ix,k),b in board.items()}
    profile_rows=[[[kind,key,r,n] for (kind,key),(r,n) in h.profile.items()] for h in histories]
    artifact=dict(models=models,profiles=profile_rows,xi=[h.xi for h in histories])
    stats=dict(matches=counts,available=len(matches),metrics=metrics,
               fit_rows=[dict(group=a["group"],arm=a["arm"],
                    endpoints={k:dict(train=v["train"],games=v["games"],calibration=v.get("calibration",0),
                                     interval_ready=v.get("q") is not None) for k,v in a["rows"].items()}) for a in models],
               fitted=sum(len(a["rows"]) for a in models),calibrated=sum(model_count(a) for a in models))
    return artifact,stats


def main():
    import argparse, engine_global as eg, match_forecast
    parser=argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    parser.add_argument("private_staging", type=Path)
    parser.add_argument("report", type=Path)
    parser.add_argument("--sample",type=int,default=32)
    args=parser.parse_args()
    base=args.archive.resolve()
    output=args.private_staging.resolve()
    evidence=args.report.resolve()
    if (output == base or evidence==base or base in output.parents or base in evidence.parents
            or output==evidence or args.sample<1):
        raise ValueError("Specify separate private staging and aggregate evidence folders")
    output.mkdir(parents=True,exist_ok=True)
    evidence.mkdir(parents=True,exist_ok=True)
    hz.ROOT=base
    match_forecast.ROOT=base
    # Load the exact installed historical model via its own read-only loader.
    if Path(eg.__file__).resolve().parent != base:
        raise ValueError("Bind the installed incumbent as documented in SESSION53.md")
    start=time.monotonic()
    def sha(path):
        with path.open("rb") as fd:
            return hashlib.file_digest(fd,"sha256").hexdigest()
    inputs={f.name:sha(f) for f in [base/"world.db",base/"deliveries.sqlite",base/"engine_models.json.gz",
            *sorted(base.glob("over_*.json.gz")),*sorted(base.glob("horizon_*.json.gz")),
            Path(__file__),Path(cp.__file__)]}
    manifest=output/"inputs.json"
    if manifest.exists() and json.loads(manifest.read_bytes())!=inputs:
        raise ValueError("Stale checkpoints. Use new staging folders for changed inputs.")
    if not manifest.exists() and any(output.glob("*.private.json")):
        raise ValueError("Private artifacts without an input manifest cannot be resumed.")
    save(manifest,inputs)
    report=dict(version=cp.VERSION,source=inputs,started=utc(),through=hz.THROUGH,live=False,
                promoted=False,split=["through 2023 fit","2024 calibration","2025 diagnostic","2026 historical holdout"],
                simulation_trials=1000,simulation_match_limit_per_group=args.sample,groups={})
    def open_db(name):
        return sqlite3.connect((base/name).as_uri()+"?mode=ro&immutable=1",uri=True)
    with contextlib.closing(open_db("world.db")) as cat, contextlib.closing(open_db("deliveries.sqlite")) as records:
        groups=cat.execute("""select format,gender,scope,count(*) from games where reason=''
                    group by 1,2,3 order by count(*) desc""").fetchall()
        report["excluded_by_catalogue"]=dict(cat.execute("select format,count(*) from games where reason!='' group by 1"))
        for fmt,gender,division,_ in groups:
            scope=fmt,gender,division
            tag="_".join(scope).replace(" ","")
            if (output/"pause").exists():
                break
            saved=output/(tag+".private.json")
            done=evidence/(tag+".json")
            if saved.is_symlink() or done.is_symlink():
                raise ValueError("Invalid checkpoint location")
            if saved.exists() and done.exists():
                stats=json.loads(done.read_bytes())
                if (stats.get("version")!=cp.VERSION or stats.get("sample")!=args.sample or
                        stats.get("sha256")!=hashlib.sha256(saved.read_bytes()).hexdigest()):
                    raise ValueError("Changed staging checkpoint")
            else:
                artifact,stats=run_group(cat,records,scope,args.sample)
                save(saved,artifact)
                stats.update(sha256=hashlib.sha256(saved.read_bytes()).hexdigest(),
                             completed=utc(),version=cp.VERSION,sample=args.sample)
                save(done,stats)
            report["groups"]["/".join(scope)]=stats
            print(tag,stats["matches"],stats["fitted"],stats["calibrated"],round(time.monotonic()-start,2),flush=True)
            report.update(seconds=round(time.monotonic()-start,2),complete=len(report["groups"])==len(groups))
            if report["complete"]:report["finished"]=utc()
            save(evidence/"Checkpoint53.json",report)


if __name__=="__main__":
    main()
