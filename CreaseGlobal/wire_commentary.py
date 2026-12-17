"""Opt-in, literal pitch / wetness reports from an already verified Sportradar timeline."""
import json, hashlib, threading, time
from pathlib import Path
import core, conditions, worker, providers

_lock=threading.Lock()
_pending={}
DOC="https://developer.sportradar.com/cricket/reference/cricket-match-timeline"

def policy(data,key):
    channel=worker.read_config(data/"condition_sources.json")["sportradar"]
    conditions.require(channel.get("enabled") is True and key in channel["matches"])
    conditions.channel_policy("sportradar",channel)
    return channel

def approved(data,config_hash,key):
    cfg=providers.configuration(data/"providers.json")
    conditions.require(binding(cfg)==config_hash)
    providers.validate(cfg,time.time())
    providers.approved_credentials(data,cfg)
    conditions.require(any("live-"+g["id"]==key for g in cfg["fixtures"]))

def binding(cfg):
    return hashlib.sha256(json.dumps(cfg,sort_keys=True).encode()).hexdigest()

def reports(game,raw,at):
    """Event times anchor reports, never serve as publication times or independent clocks."""
    fixture=game["sportradar"]
    conditions.require(raw["sport_event"]["id"]==fixture.get("event_id",fixture["fixture"]))
    inning=1 if game["target"] is None else 2
    for ev in raw["timeline"][-50:]:
        try:
            if ev.get("inning")!=inning or ev.get("type") not in ("ball","wicket","boundary","six"):continue
            age=at-providers.instant(ev["time"])
            if not 0<=age<conditions.TTL["reported"]:continue
            values=ev.get("commentary",ev.get("commentaries"))
            if isinstance(values,dict):values=[values]
            if type(values) is not list or len(values)>8:continue
            eid=str(ev["id"])
            if not eid.isascii() or not eid.isdecimal() or len(eid)>30:continue
            for i,item in enumerate(values):
                try:
                    text=item["text"]
                    facts=conditions.extract(text)
                    yield dict(summary=text,event_id=f'{fixture["fixture"]}/{eid}/{i}',observed=ev["time"],
                               link=DOC,kind="reported",uncertainty="high",**facts)
                except (ValueError,KeyError,TypeError,AttributeError):continue
        except (ValueError,KeyError,TypeError,OverflowError,AttributeError):continue

def capture(data,game,cfg,raw,pair):
    """Called after pair publication. Queue only parsed reports until inbox identity is committed."""
    data=Path(data)
    if worker.offline() or not (data/"condition_sources.json").is_file():return
    key="live-"+game["id"]
    if data.resolve()!=core.DATA.resolve() or not worker.enabled():return
    source=policy(data,key)
    config_hash=binding(cfg)
    approved(data,config_hash,key)
    conditions.require(game in cfg["fixtures"])
    conditions.require(len(pair)==2 and tuple(o["source"] for o in pair)==providers.order(cfg))
    by_source={o["source"]:o for o in pair}
    first,second=by_source["sportradar"],by_source["sportmonks"]
    conditions.require(first["id"]==second["id"]==game["id"] and first["balls"]==second["balls"] and
                       first==providers.sportradar(game,raw) and
                       conditions.identity(key,first)==conditions.identity(key,second))
    now=time.time()
    conditions.require(all(-2<=now-p["stamp"]<=90 for p in pair))
    items=list(reports(game,raw,now))[-12:]
    if not items:return
    with _lock:
        if len(_pending)>=16:_pending.pop(next(iter(_pending)))
        _pending[key]=(now,conditions.identity(key,first),binding(first["balls"]),config_hash,source,items,
                       min(p["stamp"] for p in pair),binding(pair))


def same_pair(data,key,pair_hash):
    # A transport failure or disagreement after scanning can already have suspended one file.
    slots=[]
    for slot in providers.SLOTS:
        path=providers.location(data/"inbox",key[5:],slot)
        slots.append(providers.configuration(path))
    return binding(slots)==pair_hash

def flush():
    """Called by the inbox monitor. No backdating or insertion against a different delivery prefix."""
    with _lock:
        jobs=_pending.copy()
        _pending.clear()
    stats=dict(saved=0,skipped=0)
    if not jobs or not worker.enabled():return stats
    for key,(at,identity,balls,config_hash,source,items,stamp,pair_hash) in jobs.items():
        try:
            if not 0<=time.time()-at<=30:continue
            with core.db() as c:
                c.execute("begin immediate")
                row=c.execute("select meta,balls,status,pos,stamp from matches where id=?",(key,)).fetchone()
                if not row or row[2]!="Live" or row[4]!=stamp:continue
                current=json.loads(row[1])
                if row[3]!=len(current) or binding(current)!=balls:continue
                meta=json.loads(row[0])
                if conditions.identity(key,meta)!=identity:continue
                if source!=policy(core.DATA,key) or worker.offline() or worker.setting(c)<=0:continue
                approved(core.DATA,config_hash,key)
                if not same_pair(core.DATA,key,pair_hash):continue
                now=time.time()
                if not (0<=now-at<=30 and -2<=now-stamp<=providers.TTL):continue
                if not conditions.due(c,"radar:"+key,source.get("poll_seconds",60),now):continue
                saved=0
                for q in items:
                    try:
                        q.update({k:identity[k] for k in ("fixture","venue","date","innings")})
                        conditions.ingest(c,key,meta,q,time.time(),source)
                        saved+=1
                    except (ValueError,TypeError,KeyError):stats["skipped"]+=1
            stats["saved"]+=saved
        except Exception:stats["skipped"]+=1
    return stats
