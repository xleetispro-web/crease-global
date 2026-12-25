"""Private stadium weather. A free test and a scheduled source have separate permissions."""
from datetime import datetime,timezone
import json, time
from urllib.parse import urlencode
import conditions as g
import core, evidence, providers, worker

# Degrees from the linked ground entries, never city centre coordinates.
SITES=(
    ("Wankhede Stadium, Mumbai",18.938917,72.825722,"Q177067"),
    ("Eden Gardens, Kolkata",22.564444,88.343333,"Q2035004"),
    ("Lord's",51.529400,-0.172700,"Q331613"),
    ("Melbourne Cricket Ground",-37.819889,144.983389,"Q330136"))
CATALOG={name:dict(venue=name,lat=a,lon=b,source='https://www.wikidata.org/wiki/'+qid) for name,a,b,qid in SITES}
UNITS={k:v for k,v in g.UNITS.items() if k!="ball_age"}|dict(liquid_rain_mm="mm")
PUBLIC="https://open-meteo.com/en/docs"
# Preserve separate liquid rain and total precipitation. The model's time interval belongs to both.
CURRENT=evidence.CURRENT+",rain"
HOURLY=evidence.FIELDS+",cloud_cover,precipitation,rain"

def _args(lat,lon):
    return urlencode(dict(latitude=lat,longitude=lon,hourly=HOURLY+",wind_direction_10m,wind_gusts_10m,surface_pressure,shortwave_radiation,is_day",
                  current=CURRENT+",wind_direction_10m,surface_pressure,shortwave_radiation",daily="sunrise,sunset",timezone="UTC",
                forecast_days=4,temperature_unit="celsius",wind_speed_unit="kmh",precipitation_unit="mm"))

def _num(value,lo,hi):
    return type(value) in (float,int) and lo<=value<=hi

def _parse(obj,station,at,strict=False):
    """Keep model-valid time and receive time separate. Never impute zeros."""
    lat,lon=station["lat"],station["lon"]
    grid=None
    # Actual provider envelopes contain the chosen model grid, which differs from the pitch.
    if strict or "latitude" in obj or "longitude" in obj:
        a,b=obj.get("latitude"),obj.get("longitude")
        g.require(_num(a,-90,90) and _num(b,-180,180))
        g.require(abs(a-lat)<=.5 and abs((b-lon+180)%360-180)<=.5)
        grid=[a,b]
        g.require(type(obj.get("utc_offset_seconds")) is int and obj["utc_offset_seconds"]==0)
        for section,fields in (("current",CURRENT),("hourly",HOURLY)):
            row=obj.get(section)
            if row is None:continue
            units=obj.get(section+"_units")
            g.require(type(units) is dict and units.get("time")=="iso8601")
            for field in fields.split(","):
                if row.get(field) is None:continue
                expected="mm" if field=="rain" else evidence.WEATHER_FIELDS[field][1]
                if expected:g.require(units.get(field)==expected)
            if section=="current" and "interval" in row:g.require(units.get("interval")=="seconds")
    blocks=evidence.weather_blocks(obj,at)
    for block in blocks:
        forecast=block["kind"]=="forecast"
        section="hourly" if forecast else "current"
        row=obj[section]
        vals=block["values"]
        if forecast:
            i=row["time"].index(datetime.fromtimestamp(block["valid"],timezone.utc).strftime("%Y-%m-%dT%H:%M"))
            def entry(field):
                seq=row.get(field)
                if seq is None:return None
                g.require(type(seq) is list and len(seq)==len(row["time"]))
                return seq[i]
            vals.update(evidence.field_values(dict(interval=3600,cloud_cover=entry("cloud_cover"),
                        precipitation=entry("precipitation")),obj.get("hourly_units",{}),"cloud_cover,precipitation"))
            rain,sec=entry("rain"),3600
        else:
            rain,sec=row.get("rain"),row.get("interval")
        if rain is not None:
            g.require(_num(rain,0,1000) and obj.get(section+"_units",{}).get("rain","mm")=="mm")
            if type(sec) is int and 60<=sec<=3600 and sec%60==0:
                vals.update(liquid_rain_mm=rain,rain_interval_min=sec//60)
    import atmos25
    result=dict(grid=grid,received=at.timestamp(),blocks=blocks)
    if grid:
        try:
            extended=atmos25.parse(obj,at.timestamp(),60)
            result['matchHours']=extended['rows']
            result['atmos25']=dict(extended,rows=[r for r in extended['rows'] if r['valid']<=at.timestamp()+43200])
        except (TypeError,ValueError,AttributeError,OverflowError):pass
    return result

def _get(station,check,token=None,strict=False):
    query=_args(station["lat"],station["lon"])
    if token is None:
        url="https://"+worker.WEATHER+"/v1/forecast?"+query
        raw=evidence.fetch(url,authorize=check).encode("utf8")
    else:
        u=worker.endpoint("https://"+worker.CUSTOMER_WEATHER+"/v1/forecast?"+query+"&apikey="+token)
        raw=worker.checked_get(u,{"Accept":"application/json"},1_000_000,authorize=check)
    received=evidence.now()
    instant=time.time()
    check()
    obj=providers.loads(raw)
    sample=_parse(obj,station,received,strict)
    if 0<=instant-received.timestamp()<1:sample["received"]=instant
    return sample


def _batch(stations,check):
    """One free, private HTTP envelope. The caller reserves every location before dispatch."""
    g.require(2<=len(stations)<=4)
    lat,lon=(','.join(str(s[name]) for s in stations) for name in ('lat','lon'))
    check()
    payload=evidence.fetch('https://'+worker.WEATHER+'/v1/forecast?'+_args(lat,lon),authorize=check)
    received=evidence.now();instant=time.time()
    check()
    # Reuse the application's strict duplicate-key and non-finite-value rejection on an array.
    envelope=providers.loads(b'{"locations":'+payload.encode('utf8')+b'}')
    packets=envelope['locations']
    g.require(len(envelope)==1 and type(packets)is list and len(packets)==len(stations))
    results=[]
    for i,(obj,station) in enumerate(zip(packets,stations,strict=True)):
        try:
            # The first grid may omit its zero index. Reject ambiguous/reordered neighbours.
            g.require(type(obj)is dict)
            slot=obj.get('location_id',None if i else 0)
            g.require(type(slot)is int and slot==i)
            sample=_parse(obj,station,received,strict=True)
            if 0<=instant-received.timestamp()<1:sample['received']=instant
        except (KeyError,ValueError,TypeError,AttributeError,IndexError,OverflowError):
            sample=None
        results.append(sample)
    return results

def _cache(c):
    c.execute("""create table if not exists weather_location(
         location text primary key, scope text, attempted real, sample text, proof text, error text)""")

def _loc(site,host):
    return g.digest([host,float(site["lat"]),float(site["lon"])])

def _stored(c,key,scope):
    _cache(c)
    r=c.execute('select attempted,sample,proof,error from weather_location where location=? and scope=?',
                (key,scope)).fetchone()
    if r:
        at,raw,proof,err=r
        if proof!=g.digest([key,scope,at,raw,err]):return at,{},"Cached weather could not be verified."
        return at,json.loads(raw),err
    return None,{},None

def _remember(key,scope,at,payload,error):
    at=float(at)
    raw=g.dump(payload)
    proof=g.digest([key,scope,at,raw,error])
    with core.db() as c:
        c.execute("begin immediate")
        _cache(c)
        c.execute("insert or replace into weather_location values(?,?,?,?,?,?)",
                  (key,scope,at,raw,proof,error))

def _reading(site,attempt,sample,error,now):
    active=dict(estimate=None,forecast=None)
    received=sample.get("received")
    if received and received<=now:
        for block in sample["blocks"]:
            valid=block["valid"]
            if (block["kind"]=="estimate" and 0<=now-valid<g.TTL["estimate"]) or (
                  block["kind"]=="forecast" and 0<valid-now<=3600):
                active[block["kind"]]=block
    latest=("Blocked" if error else "Fresh" if any(active.values()) else "Stale" if attempt else "Untested")
    return dict(site,attempted=attempt,received=received,grid=sample.get("grid"),
                latest=latest,error=error or "",**active)

def _testkey(site):
    return "test-"+_loc(site,worker.WEATHER)

def _test(c,site):
    return _reading(site,*_stored(c,_testkey(site),"probe"),time.time())

def status():
    """Safe for an authenticated owner. No credentials, access references or request URLs."""
    now=time.time()
    sites=list(CATALOG.values())
    output=dict(stadiums=sites,units=UNITS,configured=[],stations=[])
    with core.db() as c:
        output["tests"]=[_test(c,s) for s in sites]
        output["test"]=max(output["tests"],key=lambda x:x["attempted"] or 0)
        p=core.DATA/"weather.json"
        if not p.exists():return output
        try:
            cfg=worker.read_config(p)
            if cfg.get("enabled") is not True:return output
            host,interval,fixtures=worker.weather_policy(cfg)
            if host==worker.CUSTOMER_WEATHER:worker.weather_key(core.DATA,cfg)
            scope=g.digest(cfg)
            visited=set()
            for ident,s in fixtures.items():
                a,b=verified_mapping(ident,s)
                site=dict(venue=s["venue"],lat=a,lon=b)
                output["configured"].append(dict(site,id=ident,minutes=interval,model_use=cfg.get("model_use",True)))
                loc=_loc(site,host)
                if loc in visited:continue
                visited.add(loc)
                output["stations"].append(_reading(site,*_stored(c,loc,scope),now))
        except Exception:
            output.update(configured=[],stations=[],error="Check stadium mapping and permissions.")
    return output

def probe(venue,noncommercial):
    """One public, unkeyed request from the fixed catalog. No fixture or shadow update."""
    g.require(type(venue) is str and venue in CATALOG and noncommercial is True)
    site=CATALOG[venue]
    key=_testkey(site)
    def check():
        g.require(not worker.offline() and noncommercial is True)
    check()
    now=time.time()
    with core.db() as c:
        due=g.due(c,"weather:"+key,900,now)
    if due:
        error="Request limit or budget reached."
        try:
            worker.reserve(worker.WEATHER)
            error="Weather request failed or returned an invalid or stale response."
            sample=_get(site,check,strict=True)
            _remember(key,"probe",now,sample,"")
        except Exception:
            _remember(key,"probe",now,{},error)
    out=status()
    with core.db() as c:
        out["test"]=_test(c,site)
        out["test"]["cached"]=not due
    return out



def verified_mapping(key,mapping):
    a,b=worker.weather_mapping(key,mapping)
    site=CATALOG.get(mapping["venue"])
    if site:
        # Match the ground, allowing pitch-level differences between coordinates.
        g.require(abs(a-site["lat"])<=.002 and abs(b-site["lon"])<=.002)
    return a,b

def _check_fixture(key,mapping):
    with core.db() as c:
        row=c.execute("select meta,stamp from matches where id=? and status='Live'",(key,)).fetchone()
    if not row or not -2<=time.time()-row["stamp"]<=90:return
    meta=json.loads(row["meta"])
    ident=g.identity(key,meta)
    g.require(ident["venue"]==mapping["venue"])
    for field in ("fixture","date","innings","team","gender","competition","format","target","venue_id","match_id"):
        if field in mapping:
            g.require(mapping[field]==ident.get(field) and type(mapping[field])==type(ident.get(field)))
    return meta

def _summary(sample,expiry):
    # A display-only card expires at the earliest included expiry. Structured records
    # keep their separate validity and receipt checks independently of this card.
    phrases=["Open-Meteo"]
    for block in sample["blocks"]:
        forecast=block["kind"]=="forecast"
        valid=block["valid"]
        expiry=min(expiry,valid if forecast else valid+g.TTL["estimate"])
        dt=datetime.fromtimestamp(valid,timezone.utc)
        phrases.append(("forecast" if forecast else "model")+f" {dt:%Y-%m-%dT%H:%M} UTC")
        v=block["values"]
        for k,name,unit in (("air_c",""," °C"),("humidity","humidity ","%"),("dew_c","dew point "," °C"),
                            ("wind_kmh","wind "," km/h"),("rain_probability_pct","precipitation ","%"),
                            ("cloud_pct","cloud ","%")):
            if k in v:phrases.append(f"{name}{v[k]:g}{unit}")
        if "rain_mm" in v:phrases.append(f"{v['rain_mm']:g} mm / {v['rain_interval_min']} min")
    details=" · ".join(phrases)
    if len(details)>350:
        details="Open-Meteo · model details in News & Weather Setup"
    return details,"Model estimates · expires "+datetime.fromtimestamp(expiry,timezone.utc).isoformat()

def _scheduled(cfg,site,host,interval,token,check):
    """A grant can share a response only across its own independently rechecked mappings."""
    loc=_loc(site,host)
    scope=g.digest(cfg)
    at=time.time()
    with core.db() as c:
        due=g.due(c,"weather:"+loc,interval*60,at)
        if not due:
            stamp,sample,err=_stored(c,loc,scope)
            if err:raise ValueError("Weather cooldown")
            if not stamp or at<stamp or at-stamp>=interval*60:return
            return sample
    try:
        check()
        worker.reserve(host)
        result=_get(site,check,token)
        _remember(loc,scope,at,result,"")
        return result
    except Exception:
        _remember(loc,scope,at,{},"Weather unavailable. Check access, quota and response freshness.")
        raise

def _attach(key,meta,site,cfg,sample,check,stats):
    """Commit once per fixture and valid reading. Never use a cached timestamp to backdate attachment."""
    cutoff=g.stamp(cfg["expires"])
    with core.db() as c:
        prev=c.execute("select attempted from ground_refresh where channel=?",("meteo-attached:"+key,)).fetchone()
        # Receipt equality is only a cheap duplicate screen. The immutable event signature
        # also binds the fixture, values, coordinates and exact valid time in conditions.write.
        if prev and prev[0]==sample["received"]:return
    current=evidence.now()
    fresh=[v for v in sample["blocks"] if (
        (v["kind"]=="forecast" and 0<v["valid"]-current.timestamp()<=3600)
        or (v["kind"]=="estimate" and 0<=current.timestamp()-v["valid"]<g.TTL["estimate"]))]
    if not fresh:return
    check()
    if g.identified(key,meta) and cfg.get("model_use",True) is True:
        compatible=[]
        for block in fresh:
            values={k:v for k,v in block["values"].items() if k!="liquid_rain_mm"}
            if "rain_mm" not in values:values.pop("rain_interval_min",None)
            if values:compatible.append(dict(block,values=values))
        if compatible:
            with core.db() as c:
                c.execute("begin immediate")
                stats["structured"]+=g.weather(c,key,meta,compatible,time.time(),site["lat"],site["lon"],cutoff)
    summary,credibility=_summary(dict(sample,blocks=fresh),cutoff)
    stats["inserted"]+=int(evidence.store(core.DATA,key,"weather",summary,PUBLIC,current,credibility))
    with core.db() as c:
        c.execute("insert or replace into ground_refresh values(?,?)",("meteo-attached:"+key,sample["received"]))

def collect():
    path=core.DATA/"weather.json"
    if not worker.enabled() or not path.exists():return {"status":"Off"}
    stats=dict(status="Checked",eligible=0,inserted=0,structured=0,errors=[])
    try:
        cfg=worker.read_config(path)
        if cfg.get("enabled") is not True:return {"status":"Off"}
        host,interval,fixtures=worker.weather_policy(cfg)
        token=worker.weather_key(core.DATA,cfg) if host==worker.CUSTOMER_WEATHER else None
    except Exception:
        return dict(status="Blocked",errors=["Check weather entitlement or configuration"])
    for key,mapping in fixtures.items():
        try:
            a,b=verified_mapping(key,mapping)
            site=dict(venue=mapping["venue"],lat=a,lon=b)
            meta=_check_fixture(key,mapping)
            if not meta:continue
            stats["eligible"]+=1
            def check():
                g.require(worker.enabled() and worker.weather_host(cfg)==host and worker.read_config(path)==cfg)
                if token:g.require(worker.weather_key(core.DATA,cfg)==token)
                g.require(meta==_check_fixture(key,mapping))
            check()
            sample=_scheduled(cfg,site,host,interval,token,check)
            if sample:_attach(key,meta,site,cfg,sample,check,stats)
        except Exception:
            stats["errors"].append("Weather request denied or failed")
    if stats["errors"]:stats["status"]="Partial" if stats["inserted"] else "Blocked"
    return stats
