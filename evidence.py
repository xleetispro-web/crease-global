"""Opt-in source ingestion. Only the scheduled weather callback may submit live numeric values."""
import argparse
import datetime as dt
from email.utils import parsedate_to_datetime
import json
import os
from pathlib import Path
import re
import sqlite3
from contextlib import closing
from urllib.parse import urlencode, urlsplit
import xml.etree.ElementTree as ET

UTC = dt.timezone.utc
TTL = {"news": 48, "pitch": 12, "expert": 48, "weather": 1}
FIELDS = "temperature_2m,relative_humidity_2m,dew_point_2m,wind_speed_10m,precipitation_probability"
CURRENT="cloud_cover,precipitation,wind_gusts_10m,is_day,temperature_2m,relative_humidity_2m,dew_point_2m,wind_speed_10m"


def now():
    return dt.datetime.now(UTC).replace(microsecond=0)


def public_url(url):
    parts = urlsplit(url)
    if (parts.scheme != "https" or not parts.hostname or parts.username is not None
            or len(url) > 1500 or re.search(r'[\s\\<>"\x00-\x1f]', url)):
        raise ValueError("Expected public HTTPS source link")
    return url


def fetch(url,*,authorize=None):
    """Use a single approved IP with TLS hostname verification after caller reservation."""
    import worker
    u=worker.endpoint(url)
    if u.hostname in worker.CHANNELS or u.hostname==worker.CUSTOMER_WEATHER:
        raise ValueError("Invalid research destination")
    accept="application/json" if u.hostname==worker.WEATHER else "application/rss+xml, application/xml, text/xml"
    return worker.checked_get(u,{"Accept":accept},1_000_000,authorize=authorize).decode("utf-8-sig")


def store(data, key, kind, title, url, published, credibility, topic="", stance="",*,provenance=None):
    if topic or stance:
        if not (1 <= len(topic.strip()) <= 100 and 1 <= len(stance.strip()) <= 100):
            raise ValueError("Both topic and stance must be specified")
    seen = now()
    if published.utcoffset() is None:
        raise ValueError("Timezone required")
    published = published.astimezone(UTC)
    if not dt.timedelta() <= seen - published < dt.timedelta(hours=TTL[kind]):
        return False
    title = " ".join(title.split())
    if not (key.strip() and 1 <= len(title) <= 350 and 1 <= len(credibility.strip()) <= 120):
        raise ValueError("Check key, title or assessment")
    data.mkdir(exist_ok=True, parents=True)
    with closing(sqlite3.connect(data / "evidence.db")) as c, c:
        c.execute("""CREATE TABLE IF NOT EXISTS reports(
            fixture TEXT, kind TEXT, title TEXT, url TEXT, published TEXT,
            retrieved TEXT, credibility TEXT, fingerprint TEXT,
            UNIQUE(fixture,kind,url,fingerprint,published))""")
        c.execute("CREATE INDEX IF NOT EXISTS reports_fixture ON reports(fixture,published DESC)")
        if kind=="weather" and c.execute("select 1 from reports where fixture=? and kind=? and title=? and url=?",
                                         (key,kind,title,url)).fetchone():
            return False
        result = c.execute("INSERT OR IGNORE INTO reports VALUES(?,?,?,?,?,?,?,?)",
                           (key, kind, title, public_url(url), published.isoformat(),
                            seen.isoformat(), credibility, title.casefold()))
        if result.rowcount and kind=="news" and provenance is not None:
            from news_intel import capture
            capture(c,result.lastrowid,provenance)
        if result.rowcount and topic:
            c.execute("CREATE TABLE IF NOT EXISTS claims(report INTEGER PRIMARY KEY, topic TEXT, stance TEXT)")
            c.execute("INSERT INTO claims VALUES(?,?,?)",
                      (result.lastrowid, topic.strip().casefold(), stance.strip().casefold()))
        return bool(result.rowcount)


def read(data: Path, key: str, at=None):
    path = data / "evidence.db"
    if not path.is_file():
        return []
    result, seen = [], set()
    current = now() if at is None else at.astimezone(UTC)
    with closing(sqlite3.connect(path)) as c:
        c.row_factory = sqlite3.Row
        if not c.execute("SELECT 1 FROM sqlite_master WHERE name='reports'").fetchone():
            return []
        claims = {}
        if c.execute("SELECT 1 FROM sqlite_master WHERE name='claims'").fetchone():
            claims = {r[0]:(r[1],r[2]) for r in c.execute("""SELECT report,topic,stance
                FROM claims JOIN reports r ON r.rowid=report WHERE fixture=?""",(key,))}
        for row in c.execute("""SELECT rowid,kind,title,url,published,retrieved,credibility
            FROM reports WHERE fixture=? AND published>? AND retrieved<=?
            ORDER BY published DESC,rowid DESC""",
            (key, (current - dt.timedelta(hours=48)).isoformat(), current.isoformat())):
            kind = row["kind"]
            identity = kind, "" if kind == "weather" else (row["title"].casefold(),row["url"])
            if identity in seen or current - dt.datetime.fromisoformat(row["published"]) >= dt.timedelta(hours=TTL[kind]):
                continue
            seen.add(identity)
            record = dict(row)
            topic, stance = claims.get(record.pop('rowid'), ("",""))
            if topic:
                record.update(topic=topic, stance=stance)
            if kind == "weather":
                label="Model estimates · expires "
                if record["credibility"].startswith(label):
                    try:
                        if current>=dt.datetime.fromisoformat(record["credibility"][len(label):]):continue
                    except (ValueError,TypeError):
                        continue
                record["published"] = ""
            result.append(record)
    for item in result:
        if item.get("topic"):
            group = [r for r in result if r.get("topic")==item["topic"]]
            if len({r["stance"] for r in group})>1:
                item["credibility"] += " · Conflicting claims"
            elif len({urlsplit(r["url"]).hostname for r in group})>1:
                item["credibility"] += " · Matching claims, independence unknown"
    return result


def rss(data, key, url, keyword):
    public_url(url)
    if urlsplit(url).query or len(keyword.strip()) < 3:
        raise ValueError("Use a public feed path and a specific fixture keyword")
    return ingest(data, key, fetch(url), [keyword], "Unverified headline via " + urlsplit(url).hostname)


def ingest(data, key, raw, terms, assessment,*,provenance=None):
    import worker
    if "<!DOCTYPE" in raw.upper() or "<!ENTITY" in raw.upper() or "\x00" in raw:
        raise ValueError("Unsupported XML declarations")
    count = 0
    for item in ET.fromstring(raw).findall("./channel/item")[:100]:
        title = item.findtext("title") or ""
        if not all(term.casefold() in title.casefold() for term in terms):
            continue
        try:
            published = parsedate_to_datetime(item.findtext("pubDate") or "")
            url=item.findtext("link") or ""
            worker.publisher_host(worker.endpoint(url).hostname)
            if re.search(r"(?:[?&])(?:api[_-]?key|key|token|access[_-]?token|signature|password)=",url,re.I):
                continue
            count += store(data, key, "news", title, url, published, assessment,provenance=provenance)
        except (ValueError, TypeError, OverflowError):
            continue
    return count


WEATHER_FIELDS={
    "temperature_2m":("air_c","°C",-100,70),
    "relative_humidity_2m":("humidity","%",0,100),
    "dew_point_2m":("dew_c","°C",-110,70),
    "wind_speed_10m":("wind_kmh","km/h",0,500),
    "precipitation_probability":("rain_probability_pct","%",0,100),
    "cloud_cover":("cloud_pct","%",0,100),
    "precipitation":("rain_mm","mm",0,1000),
    "wind_gusts_10m":("gust_kmh","km/h",0,500),
    "is_day":("daylight","",0,1)}


def field_values(row,units,names):
    result={}
    for name in names.split(","):
        value=row.get(name)
        if value is None:
            continue
        key,unit,low,high=WEATHER_FIELDS[name]
        if type(value) not in (int,float) or not low<=value<=high or (unit and units.get(name,unit)!=unit):
            raise ValueError("Invalid weather value or unit")
        if key=="daylight":
            if value not in (0,1):
                raise ValueError("Daylight flag")
            value=bool(value)
        if key=="rain_mm":
            seconds=row.get("interval")
            if type(seconds) is not int or not 60<=seconds<=3600 or seconds%60:
                continue
            result["rain_interval_min"]=seconds//60
        result[key]=value
    return result


def current_block(obj,at):
    current=obj.get("current")
    if not current:
        return None
    if type(current) is not dict or type(current.get("time")) is not str:
        raise ValueError("Invalid current weather")
    stamp=dt.datetime.fromisoformat(current["time"])
    if stamp.tzinfo is None:
        stamp=stamp.replace(tzinfo=UTC)
    if stamp.utcoffset()!=dt.timedelta() or not dt.timedelta()<=at-stamp<dt.timedelta(minutes=30):
        return None
    vals=field_values(current,obj.get("current_units",{}),CURRENT)
    return dict(kind="estimate",valid=stamp.timestamp(),values=vals) if vals else None


def conditions(obj,at):
    block=current_block(obj,at)
    if not block:
        return ""
    vals=block["values"]
    stamp=dt.datetime.fromtimestamp(block["valid"],UTC)
    fields=[]
    if "cloud_pct" in vals:
        fields.append(f"cloud {vals['cloud_pct']:g}%")
    if "rain_mm" in vals:
        fields.append(f"precipitation {vals['rain_mm']:g} mm in {vals['rain_interval_min']} min")
    if "gust_kmh" in vals:
        fields.append(f"gusts {vals['gust_kmh']:g}km/h")
    if "daylight" in vals:
        fields.append("daylight" if vals["daylight"] else "night")
    if "air_c" in vals:
        fields.append(f"{vals['air_c']:g} °C")
    return f" · Model {stamp:%Y-%m-%d %H:%M} UTC · "+" · ".join(fields) if fields else ""


def weather_blocks(obj,at):
    """Typed current grid estimates and separately timed hourly forecasts. No prose parsing."""
    if obj.get("utc_offset_seconds",0)!=0:
        raise ValueError("Unexpected timezone")
    current=current_block(obj,at)
    blocks=[current] if current else []
    hourly=obj.get("hourly",{})
    if hourly:
        target=at.replace(minute=0,second=0,microsecond=0)+dt.timedelta(hours=1)
        valid=target.strftime("%Y-%m-%dT%H:%M")
        times=hourly.get("time")
        if type(times) is not list or times.count(valid)!=1:
            raise ValueError("Missing or duplicate forecast")
        i=times.index(valid)
        row={}
        for name in FIELDS.split(","):
            column=hourly.get(name)
            if column is None:
                continue
            if type(column) is not list or len(column)!=len(times):
                raise ValueError("Incomplete hourly series")
            row[name]=column[i]
        values=field_values(row,obj.get("hourly_units",{}),FIELDS)
        if values:
            blocks.append(dict(kind="forecast",valid=target.timestamp(),values=values))
    if not blocks:
        raise ValueError("Missing usable weather values")
    return blocks


def weather(data,key,lat,lon,sink=None,*,customer_request=None,authorize=None):
    if not (type(lat) in (float,int) and type(lon) in (float,int) and -90<=lat<=90 and -180<=lon<=180):
        raise ValueError("Invalid venue coordinates")
    query=urlencode(
        dict(latitude=lat,longitude=lon,hourly=FIELDS,current=CURRENT,timezone="UTC",forecast_days=2,
             temperature_unit="celsius",wind_speed_unit="kmh",precipitation_unit="mm"))
    from providers import loads
    if customer_request is None:
        url="https://api.open-meteo.com/v1/forecast?"+query
        obj=loads(fetch(url,authorize=authorize).encode("utf-8"))
    else:
        url="https://open-meteo.com/en/docs"
        obj=loads(customer_request(query))
    at=now()
    blocks=weather_blocks(obj,at)
    summary="Open-Meteo"
    for block in blocks:
        if block["kind"]!="forecast":
            continue
        valid=dt.datetime.fromtimestamp(block["valid"],UTC)
        v=block["values"]
        summary+=f" forecast {valid:%Y-%m-%dT%H:%M} UTC"
        for field,title,unit in (("air_c",""," °C"),("humidity","humidity ","%"),("dew_c","dew point "," °C"),
                                 ("wind_kmh","wind "," km/h"),("rain_probability_pct","precipitation ","%")):
            if field in v:
                summary+=f" · {title}{v[field]:g}{unit}"
        if "air_c" in v and "dew_c" in v:
            summary+=f" · dew spread {v['air_c']-v['dew_c']:.1f} °C"
    summary+=conditions(obj,at)
    if sink is not None:
        sink(blocks)
    return store(data,key,"weather",summary,url,at,"Model estimate, issue time unavailable")


def news_details(cfg):
    """Validate every mapping before allocating a request or sharing a cached response."""
    labels=[cfg[k] for k in ("region","publisher","assessment")]
    if not all(type(v) is str and v.strip() and v.isprintable() for v in labels):
        raise ValueError("Check source labels")
    label=" · ".join(labels+["Unverified headline"])
    routes=cfg["fixtures"]
    if not isinstance(routes,dict) or not 1<=len(routes)<=100 or len(label)>120:
        raise ValueError("Check mappings")
    for key,terms in routes.items():
        if (not re.fullmatch(r"live-[a-z0-9_-]{1,48}",key) or type(terms) is not list or not 2<=len(terms)<=32
                or not all(type(v) is str and v.isprintable() and 2<=len(v.strip())<=120 for v in terms)
                or len({v.strip().casefold() for v in terms})!=len(terms)):
            raise ValueError("Supply distinct fixture-specific terms")
    return label,routes


def batch(data,request=None):
    """Discover local authorizations, fetch each endpoint once, fan out to mapped fixtures."""
    stats = dict(sources=0, fetched=0, inserted=0, errors=[])
    cache = {}
    for f in sorted((data/"sources").glob("*.json"))[:100]:
        try:
            import worker
            cfg = worker.read_config(f)
            if cfg.get("licensed") is not True:
                continue
            if dt.datetime.fromisoformat(cfg["expires"]) <= now():
                raise ValueError("Expired")
            url = public_url(cfg["url"])
            if request is not None:
                worker.approve_news(url,cfg)
            if urlsplit(url).query or not cfg["rights_ref"].strip():
                raise ValueError("Review permissions")
            label,routes=news_details(cfg)
            stats["sources"] += 1
            if url not in cache:
                if request is not None and cfg!=worker.read_config(f):
                    raise ValueError("Approval changed")
                cache[url] = request(url,cfg) if request else fetch(url)
                stats["fetched"] += 1
            if request is not None:
                if cfg!=worker.read_config(f):
                    raise ValueError("Approval changed")
                worker.approve_news(url,cfg)
            for key, terms in routes.items():
                stats["inserted"] += ingest(data,key,cache[url],terms,label,
                                           provenance=("RSS",cfg) if request is not None else None)
        except (ValueError, TypeError, KeyError, AttributeError, OSError, ET.ParseError) as exc:
            stats["errors"].append((f.name,type(exc).__name__))
    return stats


def ablate(data, rows):
    """Paired first-innings MAE of frozen pre-match models with and without one signal."""
    seen, result = set(), {}
    for row in rows:
        key, kind = row["fixture"], row["kind"]
        cutoff, start, end = [dt.datetime.fromisoformat(row[k]) for k in ("forecast","start","settled")]
        if (cutoff.utcoffset() is None or not cutoff < start < end <= now()
                or (key,kind) in seen or kind not in TTL):
            raise ValueError("Invalid evaluation window or duplicate")
        seen.add((key,kind))
        if not any(r["kind"]==kind and dt.datetime.fromisoformat(r["retrieved"])<cutoff
                   for r in read(data,key,cutoff)):
            continue
        base, enhanced, actual = (float(row[k]) for k in ("baseline","enhanced","actual"))
        if not all(0<=x<=1000 for x in (base, enhanced, actual)):
            raise ValueError("Invalid score")
        scores = result.setdefault(kind,[])
        scores.append(abs(base-actual)-abs(enhanced-actual))
    return {k:{"pairs":len(v),"mae_reduction":sum(v)/len(v)} for k,v in result.items()}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("key")
    modes = p.add_subparsers(dest="kind", required=True)
    modes.add_parser("batch")
    modes.add_parser("ablate").add_argument("file",type=Path)
    feed = modes.add_parser("news")
    feed.add_argument("url")
    feed.add_argument("keyword")
    feed.add_argument("--licensed", action="store_true", required=True)
    forecast = modes.add_parser("weather")
    forecast.add_argument("latitude", type=float)
    forecast.add_argument("longitude", type=float)
    forecast.add_argument("--noncommercial",action="store_true",required=True)
    forecast.add_argument("--licensed",action="store_true",required=True)
    for kind in ("pitch", "expert"):
        mode = modes.add_parser(kind)
        mode.add_argument("--topic",default="")
        mode.add_argument("--stance",default="")
        for name in ("url", "published", "attribution", "summary"):
            mode.add_argument(name)
    args = p.parse_args()
    data = Path(os.getenv("CREASE_DATA", Path(__file__).resolve().parent / "private"))
    if args.kind == "batch":
        import worker
        result = worker.run()
        print(json.dumps(result))
        raise SystemExit(int(bool(result.get("errors")) or result["status"]=="Off"))
    elif args.kind == "ablate":
        print(json.dumps(ablate(data,json.loads(args.file.read_bytes()))))
        return
    elif args.kind == "news":
        import worker
        if not worker.enabled():
            raise SystemExit("Manual retrieval disabled")
        worker.reserve(worker.endpoint(args.url).hostname)
        n = rss(data, args.key, args.url, args.keyword)
    elif args.kind == "weather":
        import worker
        if not worker.enabled():
            raise SystemExit("Manual retrieval disabled")
        worker.reserve(worker.WEATHER)
        n = weather(data, args.key, args.latitude, args.longitude)
    else:
        label = "Opinion" if args.kind == "expert" else "Reported pitch observation"
        n = store(data, args.key, args.kind, args.summary, args.url,
                  dt.datetime.fromisoformat(args.published), label + " · " + args.attribution,
                  args.topic, args.stance)
    print(f"{int(n)} new records")


if __name__ == "__main__":
    main()
