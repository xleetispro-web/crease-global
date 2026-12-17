"""Append-only live-innings observations. Arbitration produces evidence, never predictive weights."""
from collections import defaultdict
from datetime import date,datetime,timezone
from decimal import Decimal
from hashlib import sha256
import json
import math
from pathlib import Path
import re
import time
import unicodedata
from urllib.parse import urlsplit

SCHEMA="ground-1"
RANGES={"air_c":(-100,70),"humidity":(0,100),"dew_c":(-110,70),"wind_kmh":(0,500),
        "gust_kmh":(0,500),"cloud_pct":(0,100),"rain_mm":(0,1000),
        "rain_interval_min":(1,1440),"rain_probability_pct":(0,100),"ball_age":(0,600)}
FLAGS=("ground_dew","wet_ball","wet_surface","grip","daylight")
ENUMS={"dew_risk":("low","moderate","high"),"severity":("light","moderate","heavy"),
       "pitch":("dry","flat","slow","seam","spin","balanced","damp","green"),
       "style":("pace","spin","seam","swing","leg_spin","off_spin")}
UNITS={"air_c":"°C","humidity":"%","dew_c":"°C","spread_c":"°C","wind_kmh":"km/h","gust_kmh":"km/h",
       "cloud_pct":"%","rain_mm":"mm","rain_interval_min":"min","rain_probability_pct":"%",
       "ball_age":"legal balls"}
FIELDS=tuple(RANGES)+FLAGS+tuple(ENUMS)
CURRENT_ONLY={"ball_age","style","grip","wet_ball","wet_surface","ground_dew","severity"}
FORM={"id","op","pos","panel","fixture","venue","date","innings","kind","observed","valid",
      "uncertainty","summary","speaker","rights","link","bowler"}|set(FIELDS)
MODES={"observed":3,"reported":2,"estimate":1,"forecast":1,"opinion":0}
TTL={"observed":1200,"reported":900,"estimate":1800,"forecast":7200,"opinion":1800}
MAX_ACTIVE=256
SPECULATIVE=re.compile(r"\b(may|might|could|if|would|should|will|later|expect\w*|possible|possibly|perhaps|"
    r"predict\w*|forecast\w*|anticipat\w*|likely|unlikely|chance|potential\w*|risk|tomorrow|soon|suspect\w*|"
    r"appears?|seems?|rumou?r\w*|unconfirmed|uncertain|questionable)\b|[?]|संभावना|सकती|सकता|امکان|সম্ভাব|வாய்ப்பு",re.I)
NEGATED=re.compile(r"\b(no|not|never|without|neither|denies|absent|none|dry|lack\w*|hasn['’]t|isn['’]t|"
                   r"haven['’]t|wasn['’]t|aren['’]t|cannot|can['’]t)\b|dew[- ]free|नहीं|نہیں|নেই|இல்லை",re.I)
WET_FLAGS={"ground_dew","wet_ball","wet_surface","grip"}
AUTO_SOURCES={"board","team","venue","official","local","commentary","expert"}


def require(test,reason="Invalid observation"):
    if not test:
        raise ValueError(reason)


def dump(obj):
    return json.dumps(obj,ensure_ascii=False,allow_nan=False,sort_keys=True,separators=(",",":"))


def digest(obj):
    return sha256(dump(obj).encode()).hexdigest()


def norm(text):
    return " ".join(unicodedata.normalize("NFKC",text).casefold().split())


def label(value,limit=120):
    require(type(value) is str and value==value.strip() and 0<len(value)<=limit and value.isprintable()
            and "<" not in value and ">" not in value,"Check text, spacing and length")
    return value


def stamp(value):
    try:
        dt=datetime.fromisoformat(label(value,40))
        require(dt.utcoffset() is not None)
        return dt.timestamp()
    except (ValueError,TypeError,OverflowError,OSError):
        raise ValueError("Supply a time with its UTC offset") from None


def link(value):
    if not value:
        return ""
    u=urlsplit(label(value,600))
    host=u.hostname
    require(u.scheme=="https" and host and u.netloc==host and u.username is None and not u.fragment
            and not u.query and host.isascii() and "." in host and "\\" not in value and
            re.fullmatch(r"[a-z0-9][a-z0-9.-]*\.[a-z]{2,63}",host) and not host.endswith((".local",".internal",".localhost")),
            "Use a public HTTPS article link without parameters")
    return value


def init(c):
    c.execute("""CREATE TABLE IF NOT EXISTS ground_observations(
       proof TEXT PRIMARY KEY, fixture TEXT NOT NULL, received REAL NOT NULL, expires REAL NOT NULL,
       identity_hash TEXT NOT NULL, signature TEXT UNIQUE NOT NULL, event TEXT UNIQUE, payload TEXT NOT NULL)""")
    c.execute("CREATE INDEX IF NOT EXISTS ground_cut ON ground_observations(fixture,received DESC,expires)")
    c.execute("CREATE TABLE IF NOT EXISTS ground_refresh(channel TEXT PRIMARY KEY, attempted REAL NOT NULL)")
    for action in ("UPDATE","DELETE"):
        c.execute(f"""CREATE TRIGGER IF NOT EXISTS ground_no_{action} BEFORE {action} ON ground_observations
            BEGIN SELECT RAISE(ABORT,'append only'); END""")


def due(c,channel,seconds,at):
    """Persist retrieval attempts separately. Restarting never rewrites a report's receipt time."""
    if not c.in_transaction:
        c.execute("begin immediate")
    last=c.execute("select attempted from ground_refresh where channel=?",(channel,)).fetchone()
    if last and at-last[0]<seconds:
        return False
    c.execute("insert or replace into ground_refresh values(?,?)",(channel,at))
    return True


def identity(key,m):
    number=2 if m.get("target") is not None else 1
    result=dict(id=key,fixture=m.get("name"),venue=m.get("venue"),date=m.get("date"),innings=number,
                team=m.get("team"),competition=m.get("competition"),format=m.get("format"),gender=m.get("gender"),
                target=m.get("target"))
    result.update({k:m[k] for k in ("match_id","venue_id","vid","start") if k in m})
    return result


def identified(key,m):
    item=identity(key,m)
    try:
        return bool(re.fullmatch(r"live-[a-z0-9_-]{1,48}",key) and item["gender"] in ("male","female")
                    and item["team"] in item["fixture"].split(" vs ") and
                    date.fromisoformat(item["date"]).isoformat()==item["date"] and
                    all(type(item[k]) is str and item[k].strip()
                        for k in ("fixture","venue","date","team","competition","format"))
                    and m.get("number",item["innings"])==item["innings"])
    except (ValueError,TypeError,AttributeError):
        return False


def current(c,key,m,received):
    require(identified(key,m),"Exact dated live fixture and team required")
    row=c.execute("select meta,pos,stamp,status from matches where id=?",(key,)).fetchone()
    require(row and row[3]=="Live" and -2<=received-row[2]<=90,"Refresh the live innings")
    require(identity(key,json.loads(row[0]))==identity(key,m),"Wrong fixture")
    require(not c.execute("select 1 from outcomes where id=? and pos=?",(key,row[1])).fetchone(),
            "Attempt already settled")
    require(abs((datetime.fromtimestamp(received,timezone.utc).date()-date.fromisoformat(m["date"])).days)<=1,
            "Fixture date outside the live window")
    return row[1]


def numeric(name,value):
    if type(value) is str:
        require(re.fullmatch(r"-?[0-9]{1,6}(?:\.[0-9]{1,12})?",value),"Use decimal numbers in the stated units")
        value=float(value) if "." in value else int(value)
    low,high=RANGES[name]
    require(type(value) in (int,float) and low<=value<=high,"Check the value and units for "+name)
    if name in ("ball_age","rain_interval_min"):
        require(type(value) is int,"Use whole numbers for age or period")
    return value


def measurements(q,kind):
    vals={}
    for name in FIELDS:
        value=q.get(name,"")
        if value=="" or value is None:
            continue
        if name in FLAGS:
            require(type(value) is bool or value in ("yes","no"),"Choose yes, no or unknown")
            vals[name]=value in ("yes",True)
        elif name in ENUMS:
            require(value in ENUMS[name],"Unsupported "+name)
            vals[name]=value
        else:
            vals[name]=numeric(name,value)
    require(vals or kind=="opinion","Supply at least one supported condition")
    require("severity" not in vals or vals.get("ground_dew") is True,"Severity needs positive ground dew")
    require(kind!="forecast" or not CURRENT_ONLY.intersection(vals),"Do not enter forecasts as current observations")
    require("dew_risk" not in vals or kind in ("forecast","opinion"),"Dew risk requires a forecast")
    require("rain_probability_pct" not in vals or kind=="forecast","Use precipitation chance only for a forecast")
    require("rain_interval_min" not in vals or "rain_mm" in vals,"Supply an accumulation for the time period")
    if "air_c" in vals and "dew_c" in vals:
        vals["spread_c"]=float(Decimal(str(vals["air_c"]))-Decimal(str(vals["dew_c"])))
    return vals


def check_summary(text,vals,kind):
    """Reject unsafe interpretations. Free text never overrides a structured answer."""
    negated=bool(NEGATED.search(text))
    speculative=bool(SPECULATIVE.search(text))
    if kind in ("observed","reported"):
        require(not speculative,"Speculative wording belongs in a forecast or opinion")
        try:
            literal=extract(text)
        except ValueError:
            literal={}
        for field,answer in literal.items():
            if field in vals:
                expected=(answer=="yes") if field in FLAGS else answer
                require(vals[field]==expected,"Structured answer contradicts the statement")
        # A dry pitch can coexist with a wet ball. Only test clauses about the chosen field.
        for field,cues in (("ground_dew",r"\bdew\b|ओस|شبنم|শিশির|பனி"),
                           ("wet_ball",r"\bball\b|गेंद|گیند|বল|பந்து"),
                           ("wet_surface",r"\b(surface|ground|turf|outfield|grass)\b"),
                           ("grip",r"\b(grip|gripping|hold)\b")):
            if field not in vals:
                continue
            clauses=[s for s in re.split(r"[.;,]|\b(?:but|and|while)\b",text,flags=re.I) if re.search(cues,s,re.I)]
            if any(NEGATED.search(s) for s in clauses):
                require(vals[field] is False,"Negated wording conflicts with a positive observation")
            elif not clauses and negated and vals[field] is True:
                require(False,"Separate negated and positive observations")
        if vals.get("pitch"):
            require(not re.search(r"\b(?:not|no|never|without)\s+(?:a\s+)?"+re.escape(vals["pitch"])+r"\b",text,re.I),
                    "Pitch claim contradicts the text")
    return negated,speculative


def write(c,item,event=None):
    # A poll cannot rejuvenate a previously received source event. Event IDs remain per upstream family.
    key=item["identity"]["id"]
    sig=digest([item["identity"],item["kind"],item["observed"],item["issued"],item["valid"],
                item["values"],norm(item["summary"]),item.get("bowler",""),item.get("coordinates")])
    upstream=digest([key,item["family"],event]) if event else None
    proof=digest(item)
    rows=c.execute("insert or ignore into ground_observations values(?,?,?,?,?,?,?,?)",
                   (proof,key,item["received"],item["expires"],digest(item["identity"]),sig,upstream,dump(item)))
    require(rows.rowcount==1,"Duplicate observation")
    return proof


def ingest(c,key,m,q,received,channel=None):
    pos=current(c,key,m,received)
    match=identity(key,m)
    allowed=FORM|({"event_id","issued"} if channel else set())
    require(type(q) is dict and set(q)<=allowed,"Unexpected observation fields")
    require(all(type(v) is str or k=="pos" and type(v) is int
                or channel and ((k in FLAGS and type(v) is bool) or (k in RANGES and type(v) in (int,float))
                                or k=="innings" and type(v) is int) for k,v in q.items()),
            "Use the form fields without nested data")
    require(q.get("id",key)==key and q.get("op","condition")=="condition"
            and q.get("pos",pos)==pos and q.get("panel","Conditions")=="Conditions","Refresh this innings")
    require(q.get("fixture")==match["fixture"] and q.get("venue")==match["venue"]
            and q.get("date")==match["date"] and str(q.get("innings"))==str(match["innings"]),
            "Check the fixture, venue, date and innings")
    require(channel or q.get("rights")=="yes","Authorized observations only")
    kind=q.get("kind")
    require(kind in ("observed","reported","forecast","opinion"),"Choose the report type")
    when=stamp(q.get("observed"))
    require(when<=received,"Observation or issue time is in the future")
    issued=stamp(q["issued"]) if q.get("issued") else None
    if issued is not None:
        require(when<=issued<=received and kind in ("reported","observed"),"Check report issue time")
    valid=stamp(q["valid"]) if q.get("valid") else when
    expires=when+TTL[kind]
    if kind=="forecast":
        require(received<valid<=when+6*3600,"Supply a future forecast time within six hours of issue")
        expires=min(valid,expires)
    elif kind!="opinion":
        require(valid==when,"An observation is valid at its observation time")
    require(received<expires,"This observation has expired")
    text=label(q.get("summary"),320)
    speaker=label(q["speaker"],100) if q.get("speaker") else ""
    uncertainty=q.get("uncertainty")
    require(uncertainty in ("low","medium","high"),"Specify uncertainty")
    ref=link(q.get("link"))
    if channel:
        require(ref and urlsplit(ref).hostname==channel["host"],"Wrong source reference")
        require(kind!="observed" or channel.get("can_observe") is True,"Observation rights required")
        require(channel["source"]!="expert" or kind=="opinion","Expert opinions stay separate")
        source=channel["source"]
        family=norm(label(channel["family"],80))
        require(family not in ("owner","open-meteo"),"Reserved source")
        mode="automatic"
        event=label(q.get("event_id"),100)
        expires=min(expires,stamp(channel["expires"]))
    else:
        source="owner"
        mode="manual"
        family="owner" if not ref or kind=="observed" else urlsplit(ref).hostname
        event=None
    require(kind!="opinion" or speaker,"Name the speaker for an opinion")
    vals=measurements(q,kind)
    require("style" not in vals or q.get("bowler"),"Name the bowler for this delivery")
    bowler=label(q["bowler"]) if "style" in vals else ""
    if {"ball_age","style"}.intersection(vals):
        require(q.get("pos")==pos and received-when<120,"Refresh the delivery-specific observation")
    negated,speculative=check_summary(text,vals,kind)
    item=dict(identity=match,source=source,family=family,mode=mode,kind=kind,speaker=speaker,
              summary=text,ref=ref,observed=when if kind in ("reported","observed") else None,
              issued=when if kind in ("forecast","opinion") else issued,valid=valid,received=received,
              expires=expires,uncertainty=uncertainty,values=vals,position=pos,bowler=bowler,
              negated=negated,speculative=speculative,event_id=event)
    return write(c,item,event)


def submit(c,key,m,q,now=None):
    """Owner submission. Trusted source selection and service receipt never come from the browser."""
    return ingest(c,key,m,q,time.time() if now is None else now)


def legacy(c,key,m,cut):
    """Map only ground-specific, time-bounded reviewed entries. Original capture mode was not recorded."""
    if not c.execute("select 1 from sqlite_master where type='table' and name='news'").fetchone():
        return
    sql="""select category,claim,summary,url,published,received,source_group,proof
           from news where match=? and side='ground' and subject=? and category in ('Pitch','Weather')
           and received<=? and published>? order by received desc limit 257"""
    for cat,claim,text,ref,issued,seen,family,proof in c.execute(sql,(key,m["venue"],cut,cut-7200)):
        try:
            require(issued<=seen<=cut and link(ref))
            if cat=="Pitch" and claim in ENUMS["pitch"]:
                require(re.search(r"\bpitch\b|\bsurface\b|\btrack\b",text,re.I) and
                        re.search(r"\b"+re.escape(claim)+r"\b",text,re.I))
                fields={"pitch":claim}
            elif cat=="Weather" and claim=="dew":
                require(re.search(r"\bdew\b",text,re.I) and re.search(
                    r"\b(observed|visible|present|forming|settled|now|detected|appeared|on the grass|on the ground)\b",text,re.I))
                fields={"ground_dew":True}
            else:
                continue
            negated,speculative=check_summary(text,fields,"reported")
            require(not negated or fields=={"pitch":"dry"})
            yield dict(proof=proof,identity=identity(key,m),source="reviewed news",family=norm(label(family,80)),
                       mode="legacy",kind="reported",speaker="",summary=label(text,320),ref=ref,observed=None,
                       issued=issued,valid=issued,received=seen,expires=issued+TTL["reported"],
                       uncertainty="unknown",values=fields,position=None,bowler="",event_id=None,
                       negated=negated,speculative=speculative)
        except (ValueError,TypeError):
            continue


def choose(items,field,future):
    """One latest assertion per source family. An entire sector of copies never outvotes a dispute."""
    groups=defaultdict(list)
    for r in items:
        groups[r["family"]].append(r)
    candidates=[]
    for reports in groups.values():
        if future:
            minimum=min(r["valid"] for r in reports)
            reports=[r for r in reports if r["valid"]==minimum]
        def order(r):
            # Source observation or publication time governs. Open-Meteo omits model issue time.
            return (r["observed"] or r["issued"] or r["valid"],r["issued"] or 0,
                    r["received"] if r["family"]=="open-meteo" else 0)
        last=max(map(order,reports))
        candidates.extend(r for r in reports if order(r)==last)
    if future:
        nearest=min(r["valid"] for r in candidates)
        candidates=[r for r in candidates if r["valid"]==nearest]
    priority=max(MODES[r["kind"]] for r in candidates)
    ranked=[r for r in candidates if MODES[r["kind"]]==priority]
    def assertion(r):
        return r["values"][field],r.get("bowler") if field=="style" else (
            r["values"].get("rain_interval_min") if field=="rain_mm" else None)
    if len({assertion(r) for r in ranked})>1:
        return None,ranked
    best=max(ranked,key=lambda r:(r["valid"],r["uncertainty"]=="low",r["received"],r["proof"]))
    return best,[r for r in candidates if assertion(r)!=assertion(best)]


def snapshot(c,key,m,cut):
    require(type(cut) in (int,float) and math.isfinite(cut))
    match=identity(key,m)
    fresh,stale,conflicts,disputed,sources=[],[],[],[],{}
    domains=defaultdict(list)
    empty=dict.fromkeys(FIELDS+("spread_c",))
    values=dict(empty)
    forecast=dict(empty)
    overflow=False
    if identified(key,m):
        rows=c.execute("""select proof,payload,received,expires from ground_observations
                     where fixture=? and identity_hash=? and received<=? and received>?
                     order by received desc,rowid desc limit 513""",(key,digest(match),cut,cut-21600))
        observations=[]
        for proof,payload,received,expiry in rows:
            r=json.loads(payload)
            require(r["identity"]==match and digest(r)==proof and r["received"]==received and r["expires"]==expiry,
                    "Damaged ground observation")
            observations.append(dict(r,proof=proof))
        if len(observations)>512 and observations[-1]["received"]>=cut-max(TTL.values()):
            overflow=True
        observations.extend(legacy(c,key,m,cut))
        family_seen={}
        for r in sorted(observations,key=lambda x:(x["received"],x["proof"])):
            if any(t is not None and t>r["received"] for t in (r["observed"],r["issued"])):
                continue
            future=r["kind"]=="forecast"
            if r["valid"]>cut and not future and r["kind"]!="opinion":
                continue
            fields=set(r["values"])
            if r["expires"]<=cut:
                stale.append(dict(r,status="expired"))
                continue
            if fields.intersection({"style","ball_age"}):
                settled=c.execute("select 1 from outcomes where id=? and pos=? and created<=?",
                                  (key,r["position"],cut)).fetchone()
                if settled or cut-r["valid"]>=120:
                    fields.difference_update({"style","ball_age"})
                    if not fields:
                        stale.append(dict(r,status="delivery passed"))
                        continue
            r["status"]="superseded"
            r["selected"]=[]
            fresh.append(r)
            if r["kind"]=="opinion" or r["uncertainty"]=="high":
                r["status"]="opinion" if r["kind"]=="opinion" else "uncertain"
                continue
            # Matching syndicated text and claims cannot gain freshness from a mirror's receipt time.
            if r["kind"]=="reported":
                sig=digest([norm(r["summary"]),r["values"]])
                if sig in family_seen and family_seen[sig]["family"]!=r["family"]:
                    r.update(status="syndicated",duplicate_of=family_seen[sig]["proof"])
                    continue
                family_seen[sig]=r
            for field in fields-{"spread_c","rain_interval_min"}:
                domains[(future,field)].append(r)
        overflow=overflow or len(fresh)>MAX_ACTIVE
    if overflow:
        conflicts.append("observation_limit")
        fresh=fresh[-MAX_ACTIVE:]
        domains.clear()
    for (future,field),items in sorted(domains.items()):
        winner,issues=choose(items,field,future)
        path=("forecast." if future else "")+field
        if not winner:
            conflicts.append(path)
            for r in issues:
                r["status"]="disputed"
            continue
        if issues:
            disputed.append(path)
            for r in issues:
                r["status"]="lower priority"
        dest=forecast if future else values
        dest[field]=winner["values"][field]
        sources[path]=winner["proof"]
        if field=="rain_mm" and "rain_interval_min" in winner["values"]:
            dest["rain_interval_min"]=winner["values"]["rain_interval_min"]
            sources[path.replace("rain_mm","rain_interval_min")]=winner["proof"]
    if values["ground_dew"] is not True:
        values["severity"]=None
        sources.pop("severity",None)
    by_id={r["proof"]:r for r in fresh}
    for prefix,dest in (("",values),("forecast.",forecast)):
        origin=sources.get(prefix+"air_c")
        if origin and origin==sources.get(prefix+"dew_c"):
            dest["spread_c"]=by_id[origin]["values"]["spread_c"]
            sources[prefix+"spread_c"]=origin
    if forecast["dew_risk"] is not None:
        values["dew_risk"]=forecast["dew_risk"]
        sources["dew_risk"]=sources["forecast.dew_risk"]
    bowler=by_id[sources["style"]]["bowler"] if "style" in sources else None
    values["bowler"]=bowler
    for field,proof in sources.items():
        by_id[proof]["selected"].append(field)
        by_id[proof]["status"]="selected"
    feature_version=digest([SCHEMA,match,values,forecast,conflicts])
    version=digest([feature_version,sources])
    return dict(schema=SCHEMA,version=version,feature_version=feature_version,cutoff=cut,identity=match,
                values=values,forecast=forecast,records=fresh[::-1],stale=stale[::-1][:12],
                conflicts=conflicts,disputed=disputed,sources=sources,units=dict(UNITS),overflow=overflow,
                dew_probability=None,last_received=max((r["received"] for r in fresh),default=None))


def weather(c,key,m,blocks,received,lat,lon,expiry=None):
    """Numeric model output only. Retrieval does not imply a model run or an observed event."""
    pos=current(c,key,m,received)
    count=0
    for block in blocks:
        kind=block["kind"]
        valid=block["valid"]
        require(kind in ("forecast","estimate") and type(valid) in (float,int))
        require((kind=="forecast" and 0<valid-received<=3600) or
                (kind=="estimate" and 0<=received-valid<TTL["estimate"]),"Unexpected model time")
        until=valid if kind=="forecast" else valid+TTL["estimate"]
        if expiry is not None:
            until=min(until,expiry)
        require(received<until,"Expired weather data")
        fields=block["values"]
        require(set(fields)<=set(RANGES)|{"daylight"} and "ball_age" not in fields)
        vals=measurements(fields,kind)
        item=dict(identity=identity(key,m),source="Open-Meteo",family="open-meteo",mode="automatic",
                  kind=kind,speaker="",summary="Hourly forecast" if kind=="forecast" else "Current grid estimate",
                  ref="https://open-meteo.com/en/docs",observed=None,issued=None,valid=valid,received=received,
                  expires=until,uncertainty="unknown",values=vals,position=pos,bowler="",
                  negated=False,speculative=False,event_id=None,coordinates=[lat,lon])
        try:
            write(c,item)
            count+=1
        except ValueError as exc:
            if str(exc)!="Duplicate observation":
                raise
    return count


def extract(summary):
    """Narrow, literal licensed commentary templates. No speculative or unstructured fallback."""
    text=norm(label(summary,320)).rstrip(".!")
    require(not SPECULATIVE.search(text),"Ambiguous timing")
    text=re.sub(r"\s+(?:now|currently|at present)$","",text)
    patterns=(
        (r"(?:there is )?no dew(?: on the (?:ground|grass|outfield))?",{"ground_dew":"no"}),
        (r"(?:the )?dew is (?:present|visible)",{"ground_dew":"yes"}),
        (r"(?:the )?ball is (?:dry|not wet)",{"wet_ball":"no"}),
        (r"(?:the )?ball is (?:wet|damp)",{"wet_ball":"yes"}),
        (r"(?:the )?(?:outfield|playing surface) is (?:wet|damp)",{"wet_surface":"yes"}),
        (r"(?:the )?(?:outfield|playing surface) is (?:dry|not wet)",{"wet_surface":"no"}),
        (r"(?:the )?bowler is struggling to grip the ball",{"grip":"yes"}))
    for pattern,fields in patterns:
        if re.fullmatch(pattern,text):
            return fields
    result=re.fullmatch(r"(?:there is )?(light|moderate|heavy) dew(?: on the (?:ground|grass|outfield))?",text)
    if result:
        return {"ground_dew":"yes","severity":result[1]}
    result=re.fullmatch(r"(?:the )?pitch is ("+"|".join(ENUMS["pitch"])+")",text)
    if result:
        return {"pitch":result[1]}
    raise ValueError("A reviewed structured claim is required")


def channel_policy(name,cfg):
    """Validate one approved bulletin source for both the owner form and the local reader."""
    import worker
    require(re.fullmatch(r"[a-z0-9_-]{1,36}",name))
    require(cfg.get("licensed") is True and cfg.get("model_use") is True)
    worker.permission(cfg,news=True)
    require(cfg["source"] in AUTO_SOURCES)
    require(norm(label(cfg["family"],80)) not in ("owner","open-meteo"))
    if name=="sportradar":
        require(cfg["source"]=="commentary" and cfg["family"]=="sportradar"
                and cfg["host"]=="developer.sportradar.com" and cfg.get("can_observe",False) is False,
                "Use the fixed Sportradar timeline source")
    require(type(cfg["matches"]) is list and 0<len(cfg["matches"])<=100 and
            all(re.fullmatch(r"live-[a-z0-9_-]{1,48}",key) for key in cfg["matches"]))
    worker.publisher_host(cfg["host"])
    seconds=cfg.get("poll_seconds",60)
    require(type(seconds) is int and 15<=seconds<=3600)
    return seconds


def collect(data):
    """Asynchronous trusted file adapter. Publisher, host, family and access policy never come from the item."""
    import core,worker,providers
    data=Path(data)
    stats={"status":"Off","saved":0,"duplicates":0,"blocked":0}
    path=data/"condition_sources.json"
    folder=data/"conditions-inbox"
    if not path.exists():
        return stats
    try:
        require(data.resolve()==core.DATA.resolve())
        require(not folder.is_symlink() and not folder.is_junction())
        policy=worker.read_config(path)
        require(len(policy)<=40)
    except Exception:
        return dict(stats,status="Blocked",blocked=1)
    for name,cfg in policy.items():
        try:
            # Reserved for the separately authorized, paired provider timeline callback.
            if name=="sportradar" or cfg.get("enabled") is not True:
                continue
            stats["status"]="Checked"
            seconds=channel_policy(name,cfg)
            source=cfg["source"]
            itemfile=folder/(name+".json")
            if not itemfile.exists():
                continue
            require(not itemfile.is_symlink() and itemfile.stat().st_size<=128000)
            with core.db() as c:
                if not due(c,"bulletin:"+name,seconds,time.time()):
                    continue
                items=json.loads(itemfile.read_bytes().decode("utf-8-sig"),object_pairs_hook=providers.feed.unique)
                require(type(items) is list and len(items)<=50 and worker.read_config(path)==policy)
                for raw in items:
                    try:
                        worker.permission(cfg,news=True)
                        require(not worker.offline() and worker.read_config(path)==policy)
                        key=raw["id"]
                        require(key in cfg["matches"])
                        row=c.execute("select meta from matches where id=?",(key,)).fetchone()
                        require(row)
                        q=dict(raw)
                        if (source=="commentary" and q.get("kind") in ("observed","reported")
                                and not any(f in q and q[f]!="" for f in FIELDS)):
                            q.update(extract(q["summary"]))
                        ingest(c,key,json.loads(row[0]),q,time.time(),cfg)
                        stats["saved"]+=1
                    except (ValueError,TypeError,KeyError,AttributeError,OverflowError) as exc:
                        stats["duplicates" if str(exc)=="Duplicate observation" else "blocked"]+=1
        except Exception:
            stats["blocked"]+=1
    if stats["blocked"]:
        stats["status"]="Partial" if stats["saved"] else "Blocked"
    return stats
