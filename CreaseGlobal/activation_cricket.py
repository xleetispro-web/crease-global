"""Private owner configuration for the live pair and schedule sources. No HTTP or billing."""
from datetime import datetime, timezone
from pathlib import Path
import json
import re
import time

import discovery
import providers as p


LIVE="private_storage_display_and_model_use"
SCHEDULE=discovery.RIGHT
TOP={"enabled","primary","secondary","independent","independence_ref","interval_seconds","discovery","rights","fixtures"}
FAILURES=(OSError,TypeError,KeyError,IndexError,ArithmeticError,ValueError,AttributeError,RecursionError)


def _path(data):
    folder=Path(data).absolute()
    if not folder.is_dir() or folder.is_symlink() or folder.is_junction():
        raise ValueError("Check the private data directory.")
    dest=folder/"providers.json"
    if dest.is_symlink() or dest.is_junction() or (dest.exists() and
            (not dest.is_file() or dest.stat().st_nlink!=1)):
        raise ValueError("Check the cricket settings file.")
    return dest


def _verified(cfg,now,stored=False):
    """Validate the entire requested replacement before staging any local change."""
    allowed=TOP|{"_approved_keys"} if stored else TOP
    p.require(type(cfg) is dict and set(cfg)<=allowed and cfg.get("enabled") is True,"settings")
    fixtures=cfg.get("fixtures",[])
    rights=cfg.get("rights")
    p.order(cfg)
    p.require(type(fixtures) is list and type(rights) is dict and set(rights)<=set(p.SCHEDULE_SOURCES),
              "providers")
    opt=cfg.get("discovery",{"enabled":False})
    p.require(type(opt) is dict and type(opt.get("enabled")) is bool and
              set(opt)<={"enabled","days","sources","max_pages","interval_minutes"},"discovery")
    if opt["enabled"]:
        discovery.checked(cfg)
    else:
        if "sources" in opt:
            p.require(type(opt["sources"]) is list and len(opt["sources"])<=len(p.SCHEDULE_SOURCES) and
                      all(v in p.SCHEDULE_SOURCES for v in opt["sources"]),"sources")
        for key,low,high in (("days",1,14),("interval_minutes",30,1440),("max_pages",1,20)):
            if key in opt:p.integer(opt[key],low,high)
    sources=opt["sources"] if opt["enabled"] else []
    p.require(fixtures or sources,"select a purpose")
    if "independent" in cfg:p.require(type(cfg["independent"]) is bool,"independence")
    if "independence_ref" in cfg:
        p.require(type(cfg["independence_ref"]) is str,"independence")
        if cfg["independence_ref"]:p.label(cfg["independence_ref"])
    if "interval_seconds" in cfg:p.integer(cfg["interval_seconds"],15,60)
    if fixtures:p.validate(cfg,now)
    for name in sources:p.schedule_entitlement(cfg,name,now)
    for name,right in rights.items():
        for field in (LIVE,SCHEDULE):
            if field in right:p.require(type(right[field]) is bool,"purpose")
        if name=="opencricket":
            p.require(name in sources,"OpenCricket is schedule only")
        elif name not in sources and not fixtures:
            # Even unused rights must be well formed. Never execute them without selection.
            p.entitlement(right,now,SCHEDULE if right.get(SCHEDULE) is True else LIVE)
    return list(sources),len(fixtures)


def _required(sources,count):
    return tuple(name for name in p.SCHEDULE_SOURCES if name in sources or (count and name in p.SOURCES))


def _key(data,vendor):
    try:return p.credentials(data,(vendor,))[vendor]
    except FAILURES:return None


def _expiry(right):
    if right.get("no_expiry") is True and right["expires"] is None:return None
    return datetime.fromtimestamp(p.instant(right["expires"]),timezone.utc).isoformat()


def status(data):
    """Safe projection only. Credentials, mappings and document references are never returned."""
    vendors={name:dict(key=False,schedule=False,live=False,expires=None) for name in p.SCHEDULE_SOURCES}
    reply=dict(enabled=False,configured=False,state="Off",reason="Cricket sources are off.",
               discovery=False,sources=[],days=0,interval_minutes=0,max_pages=0,
               fixtures=0,interval_seconds=0,independent=False,providers=vendors,
               primary=p.SOURCES[0],secondary=p.SOURCES[1],live_sources=list(p.SOURCES),
               schedule_sources=list(p.SCHEDULE_SOURCES))
    try:
        path=_path(data)
        for name in vendors:vendors[name]["key"]=bool(_key(path.parent,name))
        if not path.exists():return reply
        cfg=p.configuration(path)
        if cfg.get("enabled") is False:
            try:reply["primary"],reply["secondary"]=p.order(cfg)
            except p.Reject:pass
            return reply
        reply["enabled"]=cfg.get("enabled") is True
        reply["primary"],reply["secondary"]=p.order(cfg)
        sources,count=_verified(cfg,time.time(),True)
        opt=cfg.get("discovery") or {}
        for name,right in cfg["rights"].items():
            vendors[name].update(schedule=name in sources,live=bool(count and name in p.SOURCES),expires=_expiry(right))
        reply.update(discovery=bool(sources),sources=sources,fixtures=count,
                     independent=bool(count and cfg.get("independent")),
                     interval_seconds=cfg["interval_seconds"] if count else 0)
        if sources:
            reply.update(days=opt["days"],interval_minutes=opt["interval_minutes"],max_pages=opt["max_pages"])
        required=_required(sources,count)
        try:p.approved_credentials(path.parent,cfg,required)
        except FAILURES:
            reply.update(state="Blocked",reason="Pause cricket, check protected keys, then approve the complete settings again.")
        else:
            reply.update(configured=True,state="Configured",reason="Settings checked locally. Network budget and live coverage still apply.")
    except FAILURES:
        reply.update(state="Blocked",reason="Check cricket permissions, expiry, source selection and fixture mappings.")
    return reply


def _read_input(config):
    if type(config) is dict:
        encoded=json.dumps(config,ensure_ascii=False,allow_nan=False,separators=(",",":")).encode("utf-8")
    elif type(config) is str:encoded=config.encode("utf-8")
    else:raise ValueError("Use one cricket settings object.")
    p.require(0<len(encoded)<=256000,"settings size")
    return p.loads(encoded)


def save(data,config):
    """Commit a complete owner-approved configuration or explicitly disable a previous one."""
    destination=_path(data)
    temp=None
    try:
        cfg=_read_input(config)
        if cfg=={"enabled":False} and cfg["enabled"] is False:
            if not destination.exists():return status(data)
            # A paused installation retains its owner mappings. No partial re-enable operation exists.
            try:
                old=p.configuration(destination)
                if set(old)<=TOP|{"_approved_keys"}:cfg=dict(old,enabled=False)
            except FAILURES:
                pass
        else:
            sources,count=_verified(cfg,time.time())
            required=_required(sources,count)
            tokens=p.credentials(destination.parent,required)
            raw=json.dumps(cfg,ensure_ascii=False)
            p.require(not re.search(r"(?:api[_-]?token|api[_-]?key|access_token)\s*=|bearer\s+\S+",raw,re.I),
                      "credential")
            for vendor in p.SCHEDULE_SOURCES:
                key=_key(destination.parent,vendor)
                if key and key in raw:raise ValueError("Credential found in settings.")
            cfg["_approved_keys"]=p.bindings(tokens)
        temp=p.stage(destination.parent,cfg)
        p.require(temp.stat().st_size<=256000,"settings size")
        if cfg["enabled"]:
            _verified(p.configuration(temp),time.time(),True)
            p.approved_credentials(destination.parent,cfg,required)
        if destination!=_path(data):raise ValueError("Invalid settings path.")
        temp.replace(destination)
    except FAILURES:
        raise ValueError("Check cricket settings, permission references, UTC expiry, quotas and mappings. Save keys separately.") from None
    finally:
        if temp is not None:temp.unlink(missing_ok=True)
    return status(data)

