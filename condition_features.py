"""Point-in-time feature construction. No trained or inferred condition values."""
from datetime import date
from functools import lru_cache
from math import isfinite,log1p
from pathlib import Path
import json,re,sqlite3

from engine_global import state
from engine_rules import canonical,rules,phase,next_pair
import world

NUMERIC={"air_c","humidity","dew_c","spread_c","wind_kmh","gust_kmh",
         "cloud_pct","rain_mm","rain_probability_pct","rain_interval_min","ball_age"}
BOOL={"daylight","ground_dew","wet_ball","wet_surface","grip"}
ENUM={"severity":{"light","moderate","heavy"},
      "pitch":{"dry","flat","slow","seam","spin","balanced","damp","green"},
      "style":{"pace","spin","seam","swing","leg_spin","off_spin"},
      "dew_risk":{"low","moderate","high"}}
FIELDS=NUMERIC|BOOL|set(ENUM)
WET={"ground_dew","wet_ball","wet_surface"}
TEMPORARY=WET|{"severity","grip"}
HISTORICAL=("bat_form","bowl_form","pair_rate","pair_out","venue_rate")
FOCUS=("progress","chase","spell","recent_rate","bat_now","bowl_now",*HISTORICAL)
MAIN=WET|{"pitch","wind_kmh","style","ball_age","grip","spread_c","dew_risk","severity"}
HERE=Path(__file__).resolve().parent

def public(name):
    """Map an actual fitted term back to one or two input fields."""
    prefix,_,rest=name.partition("/")
    if prefix not in ("condition","cross","joint"):return set()
    fields=rest.split("*") if prefix=="joint" else [rest.split("*")[0]]
    return {k.split("/")[0] for k in fields}

def inputs(snapshot,expected_bowler=None):
    """Use the already time-filtered snapshot, never unselected records or opinions."""
    import sports_news
    raw={}
    missing={}
    conflicts=set(snapshot.get("conflicts") or [])
    sources=snapshot.get("sources") or {}
    selected={r["proof"]:r for r in snapshot.get("records",[]) if r.get("proof")}
    cut=snapshot.get("cutoff")
    for section,prefix in (("values",""),("forecast","forecast_")):
        values=snapshot.get(section) or {}
        for k in sorted(FIELDS):
            name=prefix+k
            x=values.get(k)
            if prefix and k=="dew_risk" and x==(snapshot.get("values") or {}).get(k):continue
            if k=="style" and expected_bowler and values.get("bowler") and values["bowler"]!=expected_bowler:
                x=None
            label=("forecast." if prefix else "")+k
            if label in conflicts:x=None
            if x is not None and (snapshot.get("schema") or label in sources):
                r=selected.get(sources.get(label))
                if (not r or cut is None or r.get("kind") in (None,"opinion")
                    or r.get("uncertainty")=="high" or r.get("identity")!=snapshot.get("identity")
                    or not r["received"]<=cut<r["expires"]
                    or any(r.get(t) is not None and r[t]>cut for t in ("issued","observed"))
                    or (r["kind"]=="forecast")!=(bool(prefix) or k=="dew_risk")
                    or not prefix and k!="dew_risk" and r["valid"]>cut):x=None
            if k in NUMERIC and type(x) in (int,float) and isfinite(x) and abs(x)<=1e5:
                raw[name]=float(x)
            elif k in BOOL and type(x) is bool:
                raw[name]=float(x)
            elif k in ENUM and isinstance(x,str) and x in ENUM[k]:
                raw[name+"/"+x]=1.
            else:missing["missing/"+name]=1.
    # News remains a separate report type. It never promotes a story to an observed wet ball.
    for item in sorted(set(snapshot.get("news") or [])):
        bits=item.split("|")
        if len(bits)!=3:continue
        cat,side,value=bits
        if (cat in ("Team","Injury","Pitch","Weather") and value in sports_news.CATEGORIES[cat]
                and side in (("batting","fielding") if cat in ("Team","Injury") else ("ground",))):
            raw["news/"+item]=1.
    return raw,missing

def ground_terms(p,snapshot):
    # Use only the same proof-bound prefix and a prediction issued before this revision.
    s=p.get('six29') or {};g=s.get('surface') or {}
    if not (g and s.get('state') and s.get('state')==p.get('prefix') and
            s.get('scope')=='Prospective shadow' and s.get('weight')==g.get('weight')==0 and
            s['trained']<=s['built']<=snapshot.get('cutoff',0) and g.get('tag') in ('lower','higher','similar')):
        return {}
    n,r,w,_=g['prior']
    if not n or n<600:return {}
    terms={'prior_ground_runs':r/n,'prior_ground_loss':w/n}
    for label,x in zip(('similar_bat','similar_bowl'),g['support'][:2]):
        if x>0:terms[label]=log1p(x)
    return terms

def interactions(raw,ctx):
    out={"condition/"+k:v for k,v in raw.items()}
    for k,v in raw.items():
        name=k.split("/")[0]
        # Separate observations and forecasts. New environmental interactions need their own fitted terms.
        if name.removeprefix('forecast_') in MAIN|{'air_c','humidity','rain_mm','dew_c','rain_probability_pct'}:
            for z in ('prior_ground_runs','prior_ground_loss','similar_bat','similar_bowl'):
                if z in ctx:out["cross/"+k+"*"+z]=v*ctx[z]
        if name in MAIN:
            for z in FOCUS:
                if z in ctx:out["cross/"+k+"*"+z]=v*ctx[z]
            for z in ("phase/powerplay","phase/middle","phase/death"):
                if z in ctx:out["cross/"+k+"*"+z]=v*ctx[z]
        elif name=="news":
            out["cross/"+k+"*progress"]=v*ctx["progress"]
    # Sparse, predeclared interactions keep training bounded even with many news claims.
    keys=sorted(raw)
    for i,a in enumerate(keys):
        for b in keys[i+1:]:
            left,right=a.split("/")[0],b.split("/")[0]
            pair={left,right}
            if (pair<=MAIN and (pair&TEMPORARY or pair&{"style","pitch"}) or
                "news" in pair and pair&WET and ("Team|" in a+b or "Injury|" in a+b)):
                out["joint/"+a+"*"+b]=raw[a]*raw[b]
    return out

def current(balls,n,cfg):
    if not balls:return (None,None,None),(None,None,None)
    b=balls[-1]
    names=next_pair(dict(b,batter_id=b.get("batter"),non_striker_id=b.get("non_striker"),
                         bowler_id=b.get("bowler")),n,cfg)
    return next_pair(b,n,cfg),names

def matchup(db,a,b,where,params):
    # Restrict both roles to earlier completed games. Inspect actual pair deliveries only.
    rows=db.execute("""select g.id from games g join stats s using(id) join stats t using(id)
       where s.pid=? and t.pid=? and s.b>0 and t.attempts>0 and """+where+
       " order by g.end desc,g.id desc limit 20",(a,b,*params))
    rate=outs=events=0
    for key, in rows:
        data=world.raw(key)
        lookup=data.get("info",{}).get("registry",{}).get("people",{})
        for innings in data["innings"]:
            if innings.get("super_over"):continue
            for over in innings.get("overs",[]):
                for d in over.get("deliveries",[]):
                    if lookup.get(d["batter"])==a and lookup.get(d["bowler"])==b:
                        events+=1
                        rate+=d["runs"]["batter"]
                        outs+=int(any(w["player_out"]==d["batter"] and
                           w["kind"] in {"bowled","caught","caught and bowled","lbw","stumped","hit wicket"}
                           for w in d.get("wickets",[])))
    return dict(pair_rate=rate/events,pair_out=outs/events,pair_sample=log1p(events)) if events else {}

@lru_cache(maxsize=256)
def archive(version,fmt,gender,day,venue,vid,a,b):
    where="g.format=? and g.gender=? and g.end<? and date(g.end) is not null and g.date<=g.end and g.reason=''"
    params=(fmt,gender,day)
    values={}
    with world.database() as db:
        for actor,name,numerator,denominator in ((a,"bat","r","b"),(b,"bowl","conceded","legal")):
            if not actor:continue
            stmt=f"""select s.{numerator},s.{denominator} from stats s join games g using(id)
                    where s.pid=? and s.{denominator}>0 and {where} order by g.end desc,g.id desc limit 10"""
            previous=list(db.execute(stmt,(actor,*params)))
            if previous:
                used=sum(r[1] for r in previous)
                values[name+"_form"]=sum(r[0] for r in previous)/used
                values[name+"_sample"]=log1p(used)
        if a and b:values.update(matchup(db,a,b,where,params))
        if venue and venue!="Unknown":
            ids=[row[0] for row in db.execute("select distinct vid from games g where venue=? and "+where+
                                             " limit 2",(venue,*params))]
            if len(ids)==1 and (not vid or ids[0]==vid):
                scores=[json.loads(row[0])[0][1] for row in db.execute(
                    "select innings from games g where venue=? and vid=? and "+where+
                    " order by g.end desc,g.id desc limit 40",(venue,ids[0],*params))]
                if scores:
                    values["venue_rate"]=sum(scores)/len(scores)/rules(fmt)[0]
                    values["venue_sample"]=log1p(len(scores))
    return values

def context(m,balls,status,cfg):
    score,n,lost,stand,_,free,_=status
    _,unit,*_=cfg
    target=m.get("target")
    ctx=dict(progress=n/cfg[0],chase=int(target is not None),wickets=lost,free=int(free),
             partnership=stand,within=n%unit,legal=n,score=score)
    ctx["phase/"+phase(n,cfg)]=1.
    if target:ctx["required"]=(target-score)/(cfg[0]-n)
    if balls:
        recent=balls[-12:]
        ctx["recent_rate"]=sum(b["runs"] for b in recent)/len(recent)
        ctx["recent_extras"]=sum(bool(b["extras"]) for b in recent)/len(recent)
        ctx["recent_wickets"]=sum(b["wicket"] for b in recent)
    actors,names=current(balls,n,cfg)
    a,_,b=actors
    batter,_,bowler=names
    if batter:
        faced=[r for r in balls if r.get("batter")==batter and not r.get("wide")]
        if faced:
            ctx.update(bat_now=sum(r["bat"] for r in faced)/len(faced),bat_seen=len(faced))
    if bowler:
        sent=[r for r in balls if r.get("bowler")==bowler]
        ctx.update(bowl_now=sum(r["runs"] for r in sent)/len(sent),bowl_seen=len(sent),
                   bowl_wickets=sum(r["wicket"] for r in sent))
        # A spell is contiguous appearances with at most one intervening unit.
        count=0
        gap=0
        for r in reversed(balls):
            if r.get("bowler")==bowler:
                if gap>unit:break
                count+=int(r["legal"])
                gap=0
            else:gap+=int(r["legal"])
        ctx["spell"]=count
    try:
        fmt=canonical(m["format"])
        day=date.fromisoformat(m["date"]).isoformat()
        gender=m["gender"]
        if gender in ("male","female"):
            db=world.library()
            if not db.exists():db=HERE/"world.db"
            key=(str(db),db.stat().st_mtime_ns)
            known=lambda value:value if isinstance(value,str) and re.fullmatch(r"[0-9a-f]{8}",value) else None
            ctx.update(archive(key,fmt,gender,day,m.get("venue"),m.get("vid"),known(a),known(b)))
    except (KeyError,ValueError,TypeError,OSError,sqlite3.Error,IndexError):
        pass # Missing archives or unmapped identities remain absent, never average players.
    return ctx

def features(m,balls,p,snapshot):
    try:
        if snapshot.get("identity") is not None:
            from conditions import identity
            if snapshot["identity"]!=identity(snapshot["identity"]["id"],m):return {}
        cfg=rules(m["format"])
        if cfg[0]==60:return {}
        status=state(balls,cfg,m.get("target"))
        if status is None:return {}
        if p.get("clock") is not None and tuple(p["clock"][k] for k in ("score","legal","lost"))!=status[:3]:
            return {}
        raw,missing=inputs(snapshot,current(balls,status[1],cfg)[1][2])
        ctx=context(m,balls,status,cfg)
        if raw and snapshot.get('cutoff') is not None:ctx.update(ground_terms(p,snapshot))
        # Forecast lead is a feature of the upstream product, never an observation.
        records={r["proof"]:r for r in snapshot.get("records",[]) if r.get("kind")=="forecast"}
        for name,proof in (snapshot.get("sources") or {}).items():
            if name.startswith("forecast.") and proof in records:
                r=records[proof]
                if r.get("issued") is not None:
                    ctx["lead_min/"+name[9:]]=(r["valid"]-r["issued"])/60
        values={"context/"+k:v for k,v in ctx.items()}
        for k in (*HISTORICAL,"bat_now","bowl_now","spell"):
            if k not in ctx:missing["missing/"+k]=1.
        return dict(sorted((missing|values|interactions(raw,ctx)).items()))
    except (ValueError,TypeError,KeyError,AttributeError,ArithmeticError,IndexError):return {}

