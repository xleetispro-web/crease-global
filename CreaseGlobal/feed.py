"""Local trusted adapter boundary. Compare independently published full snapshots."""
import json
import math
import os
import re
import time

import core
import engine_global as engine


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def unique(pairs):
    obj = dict(pairs)
    check(len(obj) == len(pairs), "Duplicate key")
    return obj


def read(path, ident, now, clocks=None):
    check(not path.is_symlink(), "Invalid path")
    with path.open("rb") as handle:
        data = handle.read(256001)
    check(len(data) <= 256000, "Oversize")
    obj = json.loads(data, object_pairs_hook=unique)
    check(isinstance(obj, dict) and obj.pop("id", None) == ident, "Wrong innings")
    stamp = obj.pop("stamp")
    check(type(stamp) in (int,float) and math.isfinite(stamp)
          and now-90 <= stamp <= now+2, "Stale or future")
    source = obj.pop("source")
    check(re.fullmatch("[A-Za-z0-9_-]{1,48}", source), "Invalid source")
    if 'gender' in obj or 'date' in obj:
        from datetime import date
        check(obj.get('gender') in ('male','female') and date.fromisoformat(obj['date'])<=date.fromtimestamp(now),'Date or division')
    check(set(obj)-{'date','gender','team','event_times'} == {"name","format","competition","target","venue","balls"}, "Fields")
    check(obj["format"] in ("T20","Hundred","ODI","T10","List A"), "Format")

    def label(value):
        check(isinstance(value,str) and value.strip() and len(value)<=120
              and value.isprintable() and not set("<>&").intersection(value), "Label")

    for k in ('name','competition','venue','team'):
        label(obj[k])
    teams=obj['name'].split(' vs ')
    check(len(teams)==2 and teams[0]!=teams[1] and obj['team'] in teams,'Team identity')
    balls = obj['balls']
    check(isinstance(balls,list) and len(balls)<=420, "Length")
    for i,b in enumerate(balls,1):
        check(type(b.get("non_boundary",False)) is bool and (not b.get("non_boundary") or b.get("bat") in (4,6)), "Boundary flag")
        check(set(b)-{"wide","noball","non_boundary"} == {"seq","runs","bat","legal","wicket","extras","batter","bowler"},
              "Delivery fields")
        check(type(b["seq"]) is int and b["seq"]==i, "Gap or duplicate sequence")
        label(b["batter"])
        label(b["bowler"])
        check(engine.event(b)[0] <= 25, "Unusual score")
        check(b['legal'] or b.get('wide') or b.get('noball'), 'Illegal delivery type missing')
    check(obj["target"] is None or type(obj["target"]) is int and 0<obj["target"]<=2000,
          "Target")
    if 'event_times' in obj:
        times=obj.pop('event_times')
        check(isinstance(times,list) and len(times)==len(balls)
              and all(type(t) in (int,float) and math.isfinite(t) and 0<t<=min(now,stamp+2) for t in times)
              and all(y>x for x,y in zip(times,times[1:])), 'Invalid delivery clocks')
        if clocks is not None:clocks[source]=times
    if obj['format']=='T10':
        from formats import t10_state
        t10_state(balls,obj['target'])
    else:engine.next_ball(balls,obj["format"],obj["target"])
    return source,stamp,obj


def compare(ident, now, verified=None):
    clocks={}
    slots = ["primary","secondary"]
    if os.getenv("CREASE_ALLOW_FALLBACK") == "1":
        slots.append("fallback")
    reports = []
    for slot in slots:
        try:
            report = read(core.DATA/"inbox"/f"{ident}.{slot}.json", ident, now,clocks)
            reports.append((slot,*report))
        except (ValueError,KeyError,TypeError,OSError,OverflowError,RecursionError):
            continue
        if len(reports)==2:
            break
    check(len(reports)==2, "Missing, malformed or stale sources")
    (a,sa,ta,x),(b,sb,tb,y) = reports
    check(sa.casefold()!=sb.casefold(), "Duplicate source")
    check(x==y, "Provider disagreement")
    if verified is not None and sa in clocks and sb in clocks:
        import condition_ledger
        verified.update(condition_ledger.pair_clock(core.DATA,'live-'+ident,(sa,sb),(clocks[sa],clocks[sb]),now))
    return min(ta,tb),x,f"{a}/{b} {sa}/{sb}"


def sync(ident):
    result=_apply(ident)
    if result in ("Live","Unchanged"):
        import live_validation
        live_validation.publish("live-"+ident)
    return result

def _apply(ident):
    key = "live-"+ident
    with core.db() as c:
        c.execute("BEGIN IMMEDIATE")
        row = c.execute("select * from matches where id=?",(key,)).fetchone()
        try:
            import condition_ledger
            timing={}
            stamp,m,sources = compare(ident,time.time(),timing)
            received=time.time()
            balls = m["balls"]
            old = []
            if row:
                old = json.loads(row["balls"])
                check({k:v for k,v in m.items() if k!="balls"}==json.loads(row["meta"]),
                      "Identity changed")
                check(balls[:len(old)]==old, "Rollback or correction")
                check(stamp>=row["stamp"], "Clock regression")
                # Scores may still agree after a retroactive timestamp edit.
                # Quarantine the study, leaving the authenticated scores usable.
                if old and timing.get('chain'):
                    import prospective54
                    prospective54.check_prefix(c,key,timing,len(old))
                if row["status"]=="Live" and stamp==row["stamp"] and balls==old:
                    if c.execute('select 1 from predictions where id=? and pos=?',(key,len(balls))).fetchone():
                        condition_ledger.refresh(c,key,m,balls,core.prediction(c,key),core.DATA)
                    return "Unchanged" 
        except ValueError as exc:
            if row and row["status"]!="Conflict":
                c.execute("update matches set status='Conflict' where id=?",(key,))
                c.execute("insert into audit values(?,?,?,?)",
                          (time.time(),"feed","suspended",key+" "+str(exc)))
            return str(exc)
        c.execute("insert or ignore into live_receipts values(?,?,?,?,?)",
                  (key,len(balls),received,max(0.,received-stamp),max(0,len(balls)-len(old)-(1 if row else 0))))
        if not row:
            core.register(c,key,m,"Live",len(balls))
        else:
            for i in range(len(old),len(balls)):
                core.settle(c,key,i,balls[i])
                condition_ledger.close_delivery(c,key,m,i,received,timing)
        c.execute("update matches set balls=?,pos=?,stamp=?,status='Live' where id=?",
                  (core.dump(balls),len(balls),stamp,key))
        if not row or row["status"]!="Live" or len(old)!=len(balls):
            detail = f"{key} {sources} {len(old)}->{len(balls)} lag={time.time()-stamp:.1f}s"
            c.execute("insert into audit values(?,?,?,?)",(time.time(),"feed","snapshot",detail))
            core.prediction(c,key)
        else:
            condition_ledger.refresh(c,key,m,balls,core.prediction(c,key),core.DATA)
        return "Live" 


def scan():
    """Poll all inbox files. Never create retrospective predictions on catch-up."""
    with core.db() as c:
        ids = {r[0][5:] for r in c.execute("select id from matches where status='Live'")}
    for path in (core.DATA/"inbox").glob("*.json"):
        match = re.fullmatch(r"([a-z0-9_-]{1,48})\.(primary|secondary|fallback)\.json",path.name)
        if match:
            ids.add(match[1])
    results = {}
    for ident in sorted(ids):
        try:
            results[ident] = sync(ident)
        except (OSError,ValueError,core.sqlite3.Error) as exc:
            results[ident] = type(exc).__name__
    return results
