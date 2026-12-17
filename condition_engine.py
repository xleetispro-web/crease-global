"""Isolated condition challenger. Only independently supported fitted residuals may enter."""
import math
import engine_global as engine
import horizons,match_forecast
from engine_rules import canonical,rules
from condition_features import features,inputs,public,current

VERSION="conditions-1"
DELIVERY=("wicket","extras","boundary","runs")
HORIZON=("current","next","6","10","12","innings","chase")
ERRORS=(ArithmeticError,TypeError,AttributeError,ValueError,IndexError,KeyError,OSError)

def number(x):
    return type(x) in (int,float) and math.isfinite(x)

def _prepared(p,m,balls):
    if not p.get("verified") or not m or balls is None or p.get("complete"):return None
    # Rebuild the sealed law, including any already-applied news effect. Never apply it twice.
    news=p.get("news") or {}
    prepared=engine.prepare(balls,m["format"],m.get("target"),None,m.get("gender"),m.get("date"),
                            m.get("competition"),m.get("venue"),m.get("team"),
                            news.get("offset",0.),p.get("origin")=="Live" or bool(news))
    if not isinstance(prepared,tuple) or not prepared[4]:return None
    if not all(math.isclose(p["probs"][k],v,abs_tol=1e-10)
               for k,v in prepared[0]["probs"].items()):return None
    return prepared

def _active(row):return row and row.get("status") in ("Enabled","Shadow")

def _targets(p,prepared):
    out={}
    if not p:return out
    probs=p.get("probs") or {}
    for k in DELIVERY[:3]:
        if number(probs.get(k)):out[k]=probs[k]
    if number(p.get("mean_runs")):out["runs"]=p["mean_runs"]
    elif prepared:out["runs"]=sum(k[0]*q for k,q in prepared[5].items())
    # Never approximate the mean by assigning a fixed count to the heterogeneous "other" bin.
    expanded=(p.get("expanded") or {}).get("horizons") or {}
    for name in HORIZON:
        row=expanded.get(name)
        if _active(row):
            value=row.get("value")
        else:
            row=({"current":p.get("over"),"next":p.get("next_over"),
                  "innings":p.get("innings"),"chase":p.get("innings")}.get(name)
                  if not name.isdigit() else (p.get("increments") or {}).get(name))
            if not row:continue
            value=row.get("win" if name=="chase" else "mean")
        if number(value):
            out[name]=value
            if name!="chase" and number(row.get("low")) and number(row.get("high")):
                out[name+"_interval"]=[row["low"],row["high"]]
    match=p.get("match")
    if _active(match) and number(match.get("win1")):out["match"]=match["win1"]
    return out

def targets(p,m=None,balls=None):
    """Flat training endpoints. Supply m and balls for the exact official expected total runs."""
    try:prepared=_prepared(p,m,balls) if not p.get("mean_runs") else None
    except ERRORS:prepared=None
    return _targets(p,prepared)

def unavailable(reason):
    return dict(status="Unavailable",reason=reason,used=[],targets={},calibration="Unvalidated",
                probs={},over=None,next_over=None,increments={},innings=None,expanded={},match=None)

class Correction:
    def __init__(self,m,model):
        import condition_training
        self.training=condition_training
        self.fmt=canonical(m["format"])
        self.gender=m["gender"]
        self.partition=model["groups"][self.fmt+"/"+self.gender]
        self.model=model
        self.used={}
    def estimate(self,f,label,base,*,register=True):
        args=(self.model,self.fmt,self.gender,f,label)
        if not self.training.supported(*args):return None
        terms=self.training.used(*args)
        fields=set()
        for k in terms:
            if k in f:fields.update(public(k))
            elif k in {"wet_ball","wet_surface","ground_dew"} and "condition/"+k in f:fields.add(k)
        if not fields:return None
        estimate=self.training.estimate(*args,base)
        if not number(estimate) or estimate<0:return None
        if label in ("match","chase","wicket","extras","boundary") and estimate>1:return None
        if register:self.used[label]=sorted(fields)
        return estimate

def predict(m,balls,p,snapshot,features,model):
    """Never writes the model, official forecast, score, snapshot or feature vector."""
    if not model:return unavailable("No fitted condition model. Official estimates retained.")
    try:
        cut=snapshot.get("cutoff")
        if (model.get("operational") or cut is not None and
            (model.get("trained",cut)>cut or model.get("expires",cut+1)<=cut)):
            return unavailable("No eligible experimental model at the forecast cutoff.")
        if (not p.get("verified") or p.get("complete") or
                canonical(m["format"]) not in ("ODI","T20","Hundred","List A") or
                m.get("gender") not in ("male","female") or any(m.get(k) for k in
                 ("super_over","revised","method","reason","interrupted","declared"))):
            return unavailable("Unsupported format, match state or official forecast.")
        fmt=canonical(m["format"])
        if fmt+"/"+m["gender"] not in model.get("groups",{}):
            return unavailable("No condition study for this format and division.")
        raw,_=inputs(snapshot,current(balls,sum(int(b["legal"]) for b in balls),rules(fmt))[1][2])
        if not raw:return unavailable("No eligible observations or corroborated signals.")
        if raw!={k[10:]:v for k,v in features.items() if k.startswith("condition/")}:
            return unavailable("Feature snapshot mismatch.")
        prepared=_prepared(p,m,balls)
        if prepared is None:return unavailable("Cannot reproduce this delivery law.")
        score,legal,lost=prepared[1][:3]
        if (features.get("context/legal"),features.get("context/score"),features.get("context/wickets"))!=(legal,score,lost):
            return unavailable("Position differs from the frozen features.")
        correction=Correction(m,model)
        base=_targets(p,prepared)
        adjusted={}
        for k in (*DELIVERY,*HORIZON,"match"):
            if k not in base:continue
            if (value:=correction.estimate(features,k,base[k])) is not None:adjusted[k]=value
        if not adjusted:return unavailable("No fitted support for this combination of conditions.")
        out=unavailable("")
        fitted=set()
        method={}
        prior=None
        if any(k in adjusted for k in DELIVERY):
            import condition_paths
            observed={r["proof"] for r in snapshot.get("records",[]) if r.get("kind")=="observed" and r.get("proof")}
            direct={name for name,proof in (snapshot.get("sources") or {}).items() if proof in observed}
            simulation=condition_paths.forecast(m,balls,p,prepared,features,correction,adjusted,direct)
            if simulation:
                out.update(simulation)
                fitted.update(k for k in DELIVERY if k in adjusted)
                method.update({k:"Conditional event simulation" for k in _targets(out,None) if not k.endswith("_interval")})
                row=((p.get("expanded") or {}).get("horizons") or {}).get("ball")
                if _active(row):prior=(p["probs"],row["value"])
        out["expanded"]=horizons.conditioned(m,score,legal,base,adjusted,prior,out.get("probs"))
        for k in out["expanded"]["horizons"]:
            if k!="ball":
                fitted.add(k)
                original=((p.get("expanded") or {}).get("horizons") or {}).get(k)
                method[k]="Expanded horizon correction" if _active(original) else "Simulation mean correction"
        if "match" in adjusted and m.get("target") is None:
            out["match"]=match_forecast.conditioned(p.get("match"),adjusted["match"])
            if out["match"]:
                fitted.add("match")
                method["match"]="First-innings regulation correction"
        if not fitted:return unavailable("No condition estimate met score and event support checks.")
        per_target={k:correction.used[k] for k in sorted(fitted)}
        used=sorted({k for fields in per_target.values() for k in fields})
        out.update(status="Shadow",used=used,version=VERSION,model=model.get("version"),
                   reason="Experimental condition correction using "+", ".join(used)+". Official estimates unchanged.",
                   support=dict(fields=per_target,methods=method,persistence=out.get("persistence")),
                   calibration="No validated operational adjustment or interval coverage.")
        if (out.get("persistence") or {}).get("mode")=="Duration sensitivity only":
            out["reason"]+=" Future wetness duration is a sensitivity assumption."
        out["targets"]=_targets(out,None)
        return out
    except ERRORS:
        return unavailable("Incompatible model, missing historical context or invalid inputs.")

