"""Authorized fixture discovery. No delivery, mapping, credential or HTTP logic in the UI."""
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import time
from urllib.parse import urlencode

import providers as p
from providers import require, integer, instant

DISPLAY = {"sportradar":"Sportradar","sportmonks":"Sportmonks","opencricket":"OpenCricket (ESPN)"}
RIGHT = "schedule_storage_display"
DAY = 86400
MAX_ROWS = 2500


def configuration(data):
    path = data/"providers.json"
    if not path.exists():
        return {}
    cfg = p.configuration(path)
    return checked(cfg)


def checked(cfg):
    """Shared structural check for the settings form and the worker."""
    settings = cfg.get("discovery",{})
    if cfg.get("enabled") is not True or settings.get("enabled") is not True:
        return {}
    require(set(settings)=={"sources","enabled","days","interval_minutes","max_pages"})
    sources = settings["sources"]
    require(type(sources) is list and 1<=len(sources)<=len(p.SCHEDULE_SOURCES) and len(set(sources))==len(sources)
            and all(v in p.SCHEDULE_SOURCES for v in sources))
    integer(settings["days"],1,14)
    integer(settings["max_pages"],1,20)
    integer(settings["interval_minutes"],30,1440)
    return cfg


def identity(name,value):
    if name=="sportmonks":
        return str(integer(value,1))
    if name=="opencricket":
        require(type(value) is str and re.fullmatch(r"[a-zA-Z0-9_:-]{1,80}",value))
        return value
    require(type(value) is str and re.fullmatch(r"sr:(?:match|sport_event):[1-9][0-9]{0,14}",value))
    return value


def text(value):
    require(type(value) is str and 1<=len(value)<=160 and value.strip()==value
            and value.isprintable() and not set("<>").intersection(value))
    return value


def fixture(vendor,ident,start,teams,venue,league,category,division):
    a,b=teams
    require(text(a).casefold()!=text(b).casefold())
    return dict(start=start, name=text(a+" vs "+b), venue=text(venue or "Unconfirmed"),
                competition=text(league), format=text(category or "Unknown"),
                gender=text(division or "Unknown"), source=DISPLAY[vendor],
                provider_id=identity(vendor,ident), status="Scheduled")


def radar(event):
    if event["status"]!="not_started" or event.get("start_time_tbd",False) is not False:
        return
    league=event["tournament"]
    a,b=event["competitors"]
    require(a["id"] and b["id"] and a["id"]!=b["id"])
    if any(x.get("virtual",False) is not False for x in (a,b)):return
    division={"men":"male","women":"female","mixed":"mixed"}.get(league.get("gender"))
    if division in ("male","female"):
        require(all(x.get("gender",division)==division for x in (a,b)))
    category={"first_class":"First-class","list_a":"List A","the_hundred":"Hundred",
              "test":"Test","odi":"ODI","t20i":"T20I","t20":"T20","t10":"T10"}.get(league.get("type"))
    return fixture("sportradar",event["id"],int(instant(event["scheduled"])),(a["name"],b["name"]),
                   (event.get("venue") or {}).get("name"),league["name"],category,division)


def monks(event):
    if event["status"]!="NS":
        return
    a,b=event["localteam"],event["visitorteam"]
    for field in ("localteam","visitorteam","league","venue"):
        if field=="venue" and not event.get(field):
            continue
        require(integer(event[field]["id"],1)==integer(event[field+"_id"],1))
    require(a["id"]!=b["id"])
    division=None
    if type(a.get("women")) is bool and a.get("women") is b.get("women"):
        division="female" if a["women"] else "male"
    return fixture("sportmonks",event["id"],int(instant(event["starting_at"])),(a["name"],b["name"]),
                   (event.get("venue") or {}).get("name"),event["league"]["name"],event.get("type"),division)


def iso_date(stamp):
    return datetime.fromtimestamp(stamp,timezone.utc).date().isoformat()


def opencricket(event):
    """OpenCricket v1 LiveMatch schedule rows. No score or clock enters the live inbox."""
    if event["state"]!="pre":return
    if event["status"] is not None:
        if re.search(r"\b(?:postponed|cancelled|canceled|abandoned|suspended|delayed|tbd|unknown)\b",
                     text(event["status"]),re.I):return
    teams=event["teams"]
    require(type(teams) is list and len(teams)==2)
    ids=[identity("opencricket",team["espn_team_id"]) for team in teams]
    require(ids[0]!=ids[1] and all(t["winner"] is False and t["score"] in (None,"") for t in teams))
    league=event["competition"]
    identity("opencricket",league["espn_league_id"])
    identity("opencricket",event["source_id"])
    for f in ("format","venue"):
        if event[f] is not None:text(event[f])
    return fixture("opencricket",event["id"],int(instant(event["start"])),[t["name"] for t in teams],
                   event["venue"],league["name"],event["format"],None)


def pages(vendor,key,cfg,midnight,get):
    opt=cfg["discovery"]
    days=opt["days"]
    require(vendor in p.SCHEDULE_SOURCES)
    if vendor=="opencricket":
        first,last=iso_date(midnight),iso_date(midnight+(days-1)*DAY)
        obj=get(f"https://opencricketapi.com/v1/fixtures?from={first}&to={last}",
                {"Authorization":"Bearer "+key,"Accept":"application/json"})
        meta,rows=obj["meta"],obj["data"]
        require(meta["source"]=="ESPN" and meta["licence"] is None and
                meta["plan"].casefold() in ("developer","pro","enterprise") and
                meta["from"]==first and meta["to"]==last and
                type(rows) is list and integer(meta["count"],0,MAX_ROWS)==len(rows))
        yield rows,opencricket
        return
    if vendor=="sportradar":
        level=p.access(cfg["rights"][vendor])
        for n in range(days):
            date=iso_date(midnight+n*DAY)
            obj=get(f"https://api.sportradar.com/cricket-{level}2/en/schedules/{date}/schedule.json",
                    {"x-api-key":key, "Accept":"application/json"})
            yield obj["sport_events"],radar
        return
    date_range=iso_date(midnight)+","+iso_date(midnight+days*DAY)
    total=None
    for page in range(1,opt["max_pages"]+1):
        query=urlencode({"include":"localteam,visitorteam,league,venue","filter[starts_between]":date_range,
                         "page":page,"api_token":key},safe=",")
        obj=get("https://cricket.sportmonks.com/api/v2.0/fixtures?"+query,{"Accept":"application/json"})
        items=obj["data"]
        meta=obj.get("meta",{})
        info=meta.get("pagination",obj.get("pagination"))
        if info is None and any(k in meta for k in ("current_page","last_page","total_pages")):
            info=meta
        # Never follow a provider-supplied next URL. Rebuild each request from trusted fields.
        if info is None:
            require(page==1 and not meta.get("links") and not obj.get("links"))
            yield items,monks
            return
        require(integer(info["current_page"],1)==page)
        count=integer(info.get("total_pages",info.get("last_page")),0,opt["max_pages"])
        if "last_page" in info:require(integer(info["last_page"],0)==count)
        if total is None:
            total=count
        require(count==total and (count>=page or (page==1 and count==0 and items==[])))
        yield items,monks
        if page>=total:
            return


def binding(cfg,vendor):
    values=[cfg["discovery"],cfg["rights"][vendor],vendor,cfg.get("_approved_keys",{}).get(vendor)]
    return hashlib.sha256(json.dumps(values,sort_keys=True).encode()).hexdigest()


def cache(data,vendor):
    require(vendor in p.SCHEDULE_SOURCES)
    return data/("upcoming-"+vendor+".json")


def cached(data,cfg,vendor,now):
    path=cache(data,vendor)
    p.schedule_entitlement(cfg,vendor,now)
    p.approved_credentials(data,cfg,(vendor,))
    require(path.is_file() and not path.is_symlink() and path.stat().st_size<=p.MAX_BYTES)
    obj=p.loads(path.read_bytes())
    stamp=integer(obj["synced_at"])
    require(obj["binding"]==binding(cfg,vendor)
            and 0<=now-stamp<cfg["discovery"]["interval_minutes"]*60+90)
    rows=obj["rows"]
    require(type(rows) is list and len(rows)<=MAX_ROWS)
    for item in rows:
        require(set(item)=={"start","name","venue","competition","format","gender","source","provider_id","status"}
                and item["source"]==DISPLAY[vendor] and item["status"]=="Scheduled")
        for field,value in item.items():
            if field!="start":
                text(value)
        integer(item["start"],1,4102444800)
    return [dict(item,synced_at=stamp) for item in rows if item["start"]>now]


def read(data):
    """Read-only. Expired, disabled and changed permissions hide the corresponding cache."""
    data=Path(data)
    try:
        cfg=configuration(data)
        if not cfg:
            return []
    except Exception:
        return []
    rows=[]
    for vendor in cfg["discovery"]["sources"]:
        try:
            rows.extend(cached(data,cfg,vendor,time.time()))
        except Exception:
            continue
    return rows


def acquire(db,vendor,now,seconds):
    with db:
        db.execute("begin immediate")
        db.execute("create table if not exists sync(source text primary key,stamp real)")
        row=db.execute("select stamp from sync where source=?",(vendor,)).fetchone()
        if row:
            require(row[0]<=now)
            if now-row[0]<seconds:
                return False
        db.execute("insert or replace into sync values(?,?)",(vendor,now))
    return True


def refresh(data,cfg,db,vendor,request,result):
    now=time.time()
    opt=cfg["discovery"]
    p.schedule_entitlement(cfg,vendor,now)
    if not acquire(db,vendor,now,opt["interval_minutes"]*60):
        result["scheduled"]+=len(cached(data,cfg,vendor,now))
        return
    path=cache(data,vendor)
    require(not path.is_symlink())
    try:
        capture(data,cfg,db,vendor,request,result,now,path)
    except Exception:
        path.unlink(missing_ok=True)
        raise


def capture(data,cfg,db,vendor,request,result,now,path):
    opt=cfg["discovery"]
    key=p.approved_credentials(data,cfg,(vendor,))[vendor]
    def get(url,headers):
        require(configuration(data)==cfg)
        p.reserve_search(db,cfg,vendor,time.time())
        result["attempted"]+=1
        return p.loads(p.authorized_get(data,cfg,vendor,RIGHT,request,url,headers))

    midnight=int(now//DAY)*DAY
    entries={}
    for items,parse in pages(vendor,key,cfg,midnight,get):
        require(type(items) is list and len(items)<=MAX_ROWS)
        for item in items:
            try:
                row=parse(item)
            except (KeyError,ValueError,TypeError,OverflowError):
                result["skipped"]+=1
                continue
            if not row or not now<row["start"]<midnight+DAY*opt["days"]:
                continue
            ident=row["provider_id"]
            require(all(key not in value for value in row.values() if isinstance(value,str)))
            require(entries.get(ident,row)==row)
            entries[ident]=row
            require(len(entries)<=MAX_ROWS)
    require(configuration(data)==cfg)
    require(key==p.approved_credentials(data,cfg,(vendor,))[vendor])
    p.schedule_entitlement(cfg,vendor,time.time())
    tmp=p.stage(data,dict(binding=binding(cfg,vendor),synced_at=int(now),rows=list(entries.values())))
    try:
        require(tmp.stat().st_size<=p.MAX_BYTES)
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)
    result["scheduled"]+=len(entries)


def poll(data,request):
    """No score publication, purchases, registration, key handling outside DPAPI or external links."""
    data=Path(data)
    result=dict(status="Off",scheduled=0,attempted=0,skipped=0,errors=[])
    try:
        cfg=configuration(data)
        if not cfg:
            return result
        counter=data/"provider-quota.db"
        require(not counter.is_symlink())
        with closing(sqlite3.connect(counter,timeout=4)) as db:
            p.prepare(db)
            for vendor in cfg["discovery"]["sources"]:
                try:
                    refresh(data,cfg,db,vendor,request,result)
                except Exception:
                    result["errors"].append(DISPLAY[vendor]+" unavailable")
        result["status"]="Checked"
        if result["errors"] or result["skipped"]:
            result["status"]="Partial" if result["scheduled"] else "Blocked"
    except Exception:
        result.update(status="Blocked",errors=["Check schedule authorization"])
    return result
