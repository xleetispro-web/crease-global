"""Write and inspect local owner-approved source policies. Saving never makes a network request."""
from copy import deepcopy
from datetime import datetime,timezone
import json
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
import threading

import conditions
import evidence
import worker

LOCK=threading.RLock()
LIVE=re.compile(r"live-[a-z0-9_-]{1,48}")
NAME=re.compile(r"(?!(?:con|prn|aux|nul|com[0-9]|lpt[0-9])$)[a-z0-9_-]{1,36}")
COMMON=dict(enabled=False,id="",plan="",approved=False,no_overage=False,rights_ref="",expires="")
TEMPLATES={
    "weather":dict(COMMON,venue="",lat=None,lon=None,verified=False,noncommercial=False,
                   interval_minutes=30,model_use=False),
    "news":dict(COMMON,name="",url="",publisher="",region="",assessment="",terms=[]),
    "commentary":dict(COMMON,name="",host="",family="",model_use=False,poll_seconds=60)}
INSTRUCTIONS={
    "weather":"Verify the actual ground and coordinates. Free access requires noncommercial use. "
              "For a paid plan, save your Open-Meteo customer key separately before approving.",
    "news":"Use a licensed public HTTPS RSS 2.0 feed without credentials or query parameters. "
           "Include two or more distinct terms from the fixture. All must appear in a headline.",
    "commentary":"An authorized local producer writes reports to conditions-inbox/<name>.json. "
                 "The reserved sportradar source instead uses the separately approved provider timeline."}


class FormError(ValueError):
    """Only fixed operator guidance may cross the web boundary."""


def check(ok,message):
    if not ok:
        raise FormError(message)


def folder(path,create=False):
    check(not path.is_junction() and not path.is_symlink(),"Review the private source folder.")
    if create:
        path.mkdir(exist_ok=True)
    check(not path.exists() or path.is_dir(),"Check the private source directory.")
    return path


def read(path):
    check(not path.is_symlink() and not path.is_junction(),"Check the private configuration file.")
    if path.exists():
        check(path.is_file() and path.stat().st_nlink==1,"Review the private configuration file.")
        return worker.read_config(path)
    return {}


def commit(path,content):
    raw=json.dumps(content,ensure_ascii=False,allow_nan=False,indent=2,sort_keys=True).encode("utf8")
    check(len(raw)<=256000,"Too many source mappings. Review the existing setup.")
    pending=None
    try:
        with NamedTemporaryFile(dir=path.parent,prefix=".sources-",suffix=".pending",delete=False) as f:
            pending=Path(f.name)
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        os.replace(pending,path)
    finally:
        if pending:
            pending.unlink(missing_ok=True)


def text(value,limit=120):
    try:
        s=conditions.label(value,limit)
    except ValueError:
        raise FormError("Fill in each required label without markup, blank lines or extra spaces.") from None
    check(not re.search(r"(?i)https?://|\b(?:bearer\s|(?:api[-_ ]?key|password|secret|token)\s*[:=])",s),
          "Keep credentials and links out of labels and rights references.")
    return s


def policy(q):
    check(q.get("approved") is True,"Confirm permission for the selected source and intended use.")
    check(q.get("plan") in ("free","prepaid"),"Choose free or an existing prepaid plan.")
    free=q["plan"]=="free"
    check(free or q.get("no_overage") is True,"Confirm a prepaid agreement without incremental charges.")
    try:
        until=datetime.fromisoformat(conditions.label(q.get("expires"),40))
        check(until.utcoffset() is not None and until>evidence.now(),"Expired")
        expiry=until.astimezone(timezone.utc).isoformat()
    except Exception:
        raise FormError("Enter a future rights expiry with its UTC offset.") from None
    return dict(free=free,licensed=True,prepaid=not free,owner_approved=True,no_overage=not free,
                cost_usd_micros=0,rights_ref=text(q.get("rights_ref"),160),expires=expiry)


def validate(root,kind,name,cfg):
    if kind=="weather":
        host,_,fixtures=worker.weather_policy(cfg)
        for key,mapping in fixtures.items():
            worker.weather_mapping(key,mapping)
        if host==worker.CUSTOMER_WEATHER:
            worker.weather_key(root,cfg)
    elif kind=="news":
        worker.approve_news(cfg["url"],cfg)
        evidence.news_details(cfg)
    else:
        conditions.channel_policy(name,cfg)


def build(root,kind,name,q):
    key=q["id"]
    cfg=policy(q)
    if kind=="weather":
        check(q.get("verified") is True,"Verify the stadium label and coordinates first.")
        check(type(q.get("model_use")) is bool,"Choose whether structured conditions may use these data.")
        check(not cfg["free"] or q.get("noncommercial") is True,"Confirm eligible noncommercial use.")
        if not cfg["free"]:
            try:
                cfg["key_pin"]=worker.weather_credential(root)[1]
            except Exception:
                raise FormError("Save a valid protected Open-Meteo customer key first.") from None
        mapping=dict(verified=True,venue=text(q.get("venue")),lat=q.get("lat"),lon=q.get("lon"))
        cfg.update(enabled=True,customer_api=not cfg["free"],noncommercial=cfg["free"],
                   model_use=q["model_use"],interval_minutes=q.get("interval_minutes",30),
                   fixtures={key:mapping})
    elif kind=="news":
        try:
            u=worker.endpoint(q.get("url"))
            check(not u.query and not u.fragment and "?" not in q["url"] and "#" not in q["url"]
                  and not re.search(r"(?:^|/)(?:\.{1,2}|api[-_]?key|secret|token|password)(?:/|=|$)|%[02][ef]",
                                    u.path,re.I),"Private link")
            host=worker.publisher_host(u.hostname)
        except Exception:
            raise FormError("Use a public HTTPS RSS path without credentials, queries or fragments.") from None
        terms=q.get("terms")
        check(type(terms) is list and 2<=len(terms)<=32,"Add two to 32 distinct fixture terms.")
        labels=[text(q.get(k)) for k in ("publisher","region","assessment")]
        check(sum(map(len,labels))<=92,"Keep the region, publisher and assessment within 92 characters total.")
        cfg.update(url=q["url"],allowed_hosts=[host],publisher=labels[0],region=labels[1],
                   assessment=labels[2],fixtures={key:[text(term) for term in terms]})
    else:
        check(q.get("model_use") is True,"Confirm permission to use these reports for structured conditions.")
        cfg.update(enabled=True,source="commentary",can_observe=False,model_use=True,
                   family=text(q.get("family"),80),host=text(q.get("host"),253),
                   matches=[key],poll_seconds=q.get("poll_seconds",60))
        if name=="sportradar":
            check(cfg["family"]=="sportradar" and cfg["host"]=="developer.sportradar.com",
                  "For sportradar use family sportradar and host developer.sportradar.com.")
    return cfg


def active(kind,cfg):
    return cfg.get("licensed" if kind=="news" else "enabled") is True


def merge(kind,key,old,new):
    """A new approval covers one mapping. Never silently renew permissions for another match."""
    field="matches" if kind=="commentary" else "fixtures"
    if not active(kind,old) or not (set(old[field])-{key}):
        return new
    check({k:v for k,v in new.items() if k!=field}=={k:v for k,v in old.items() if k!=field},
          "Other fixtures share this source. Keep its terms unchanged, or disable it and approve each mapping again.")
    if field=="matches":
        new[field]=sorted(set(old[field])|{key})
    else:
        new[field]=dict(old[field])|new[field]
    return new


def disable(kind,old,key):
    check(old,"No matching source was found.")
    old.pop('held44',None)
    field="matches" if kind=="commentary" else "fixtures"
    if key:
        check(key in old[field],"This fixture has no mapping on the selected source.")
        if field=="matches":
            old[field]=[v for v in old[field] if v!=key]
        else:
            del old[field][key]
        if old[field]:
            return old
    if kind!="news":
        old["enabled"]=False
    old["licensed"]=False
    return old


def _save(data,kind,q):
    check(type(kind) is str and kind in TEMPLATES and type(q) is dict and not set(q)-set(TEMPLATES[kind])
          and type(q.get("enabled")) is bool,"Check source type and fields. Use the separate secret form for keys.")
    root=folder(Path(data))
    check(root.is_dir(),"Initialize private storage first.")
    name="openmeteo" if kind=="weather" else q.get("name")
    check(type(name) is str and NAME.fullmatch(name),
          "Use a short source name with 1–36 lowercase letters, digits, dashes or underscores.")
    key=q.get("id","")
    check(type(key) is str and ((not key and not q["enabled"]) or LIVE.fullmatch(key)),
          "Use a live innings ID beginning with live-.")
    if kind=="weather":
        path=root/"weather.json"
    elif kind=="news":
        base=folder(root/"sources",create=True)
        path=base/(name+".json")
        check(path.exists() or len(list(base.glob("*.json")))<100,"The 100 publisher limit has been reached.")
    else:
        path=root/"condition_sources.json"
    saved=read(path)
    old=saved.get(name,{}) if kind=="commentary" else saved
    if kind=="commentary":
        check((not old or old.get("source")=="commentary") and (name in saved or len(saved)<40),
              "This name belongs to another source or the 40 channel limit has been reached.")
    if q["enabled"]:
        cfg=merge(kind,key,old,build(root,kind,name,q))
        try:
            validate(root,kind,name,cfg)
        except Exception:
            raise FormError({"weather":"Check coordinates, 15–180 minute interval and up to 32 verified mappings.",
                             "news":"Use distinct terms of at least two characters and up to 100 fixtures.",
                             "commentary":"Check the publisher domain, source family and 15–3600 second interval."}[kind]) from None
        if kind=="commentary" and name!="sportradar":
            folder(root/"conditions-inbox",create=True)
        message="Approval saved locally. No connection was tested."
    else:
        cfg=disable(kind,old,key)
        message="Fixture mapping removed." if key else "Source disabled."
    commit(path,(saved|{name:cfg}) if kind=="commentary" else cfg)
    return dict(ok=True,kind=kind,message=message)


def manage44(root,kind,name,action,key=''):
    """Keep the original expiry and key binding across a reversible owner pause."""
    with LOCK:
        folder(root)
        check(kind in ('weather','news','commentary') and type(name)is str and NAME.fullmatch(name),'Invalid source')
        if kind=='weather':
            check(name=='openmeteo','Invalid mapping')
            path=root/'weather.json'
        elif kind=='news':
            path=folder(root/'sources')/(name+'.json')
        else:
            path=root/'condition_sources.json'
        saved=read(path)
        cfg=saved.get(name) if kind=='commentary' else saved
        check(cfg and (kind!='commentary' or cfg.get('source')=='commentary'),'Unknown source')
        flag='licensed' if kind=='news' else 'enabled'
        if action=='pause':
            check(active(kind,cfg),'Already inactive')
            cfg[flag]=False
            cfg['held44']=True
        elif action=='resume':
            check(cfg.pop('held44',False)is True,'Approval required')
            cfg[flag]=True
            validate(root,kind,name,cfg)
        elif action=='disable':
            disable(kind,cfg,'')
        elif action=='unmap':
            check(type(key)is str and LIVE.fullmatch(key) and active(kind,cfg),'Invalid mapping')
            disable(kind,cfg,key)
        elif action=='remove':
            check(not active(kind,cfg),'Disable first')
            if kind=='commentary':del saved[name]
            else:
                import uuid
                path.rename(path.with_suffix('.'+uuid.uuid4().hex+'.inactive'))
                return 'Removed'
        elif action=='check':
            check(active(kind,cfg),'Approval required')
            validate(root,kind,name,cfg)
            if kind!='news':return 'Policy valid'
            target=cfg['url']
        else:raise ValueError('Unknown action')
        if action!='check':
            commit(path,saved)
            return 'Saved'
    # Never hold the configuration lock while waiting for a network response.
    check(bool(worker.news_request(target,cfg,path)),'No response')
    return 'Publisher responded'


def save(data,kind,config):
    """Called only after the web application authenticates its owner and verifies the request."""
    with LOCK:
        try:
            return _save(data,kind,config)
        except FormError:
            raise
        except Exception:
            raise FormError("Check the source settings and private storage. No connection was attempted.") from None


def summary(root,kind,name,cfg):
    item=dict(name=name,enabled=False,valid=False,ids=[],plan="",expires="")
    try:
        item["enabled"]=active(kind,cfg)
        item["held"]=cfg.get('held44') is True
        keys=cfg["matches" if kind=="commentary" else "fixtures"]
        item["ids"]=sorted(k for k in keys if type(k) is str and LIVE.fullmatch(k))[:100]
        item["plan"]="free" if cfg["free"] is True else "prepaid" if cfg.get("prepaid") is True else ""
        item["expires"]=datetime.fromisoformat(cfg["expires"]).isoformat()
        if item["enabled"]:
            validate(root,kind,name,cfg)
            item["valid"]=True
    except Exception:
        pass
    return item


def profiles(root,kind):
    folder(root)
    if kind=="weather":
        path=root/"weather.json"
        if os.path.lexists(path):
            yield summary(root,kind,"openmeteo",read(path))
    elif kind=="news":
        for path in sorted(folder(root/"sources").glob("*.json"))[:100]:
            if not NAME.fullmatch(path.stem):
                yield dict(name="",enabled=False,valid=False,ids=[],plan="",expires="")
                continue
            try:
                cfg=read(path)
            except Exception:
                cfg={}
            yield summary(root,kind,path.stem,cfg)
    else:
        for name,cfg in read(root/"condition_sources.json").items():
            if NAME.fullmatch(name) and cfg.get("source")=="commentary":
                yield summary(root,kind,name,cfg)


def status(data):
    """Report local validation only. Do not expose rights text, source URLs, paths or credentials."""
    out={}
    with LOCK:
        for kind,template in TEMPLATES.items():
            items=[]
            blocked=False
            try:
                items=list(profiles(Path(data),kind))
            except Exception:
                blocked=True
            enabled=any(item["enabled"] and item["valid"] for item in items)
            blocked=blocked or any(item["enabled"] and not item["valid"] for item in items)
            out[kind]=dict(enabled=enabled,count=len(items),items=items,template=deepcopy(template),
                           instructions=INSTRUCTIONS[kind],blocked=blocked,
                           state="Review" if blocked else "Configured" if enabled else "Off")
    return out
