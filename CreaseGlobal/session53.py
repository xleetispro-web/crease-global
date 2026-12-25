"""Cumulative, regulation checkpoints. No network, archive lookup or promotion on inference."""
from __future__ import annotations
from collections import Counter
from datetime import date
import math

from engine_rules import rules, next_pair
from engine_global import event

VERSION = "direct-checkpoints-53.1"
MARKS = (6, 10, 12, 15, 20)
FLAGS = ("reason", "method", "revised", "super_over", "declared", "interrupted",
         "abandoned", "gaps", "stale", "diagnostics", "dls", "revised_target",
         "rpc_target", "rpc_overs")
STATE = ("intercept", "progress", "pace", "recent", "lost", "lost2", "need", "need2",
         "required", "free", "partnership", "outs12", "pressure", "step")
EXTRA = ("team", "venue", "league", "striker", "partner", "bowler", "pair", "pair_seen",
         "quota", "attack", "tail", "tail_known", "venue_pressure", "league_phase",
         "bowler_known", "striker_known")


def group(m):
    scope = m.get("scope")
    if scope not in ("Domestic", "International") or m.get("gender") not in ("male", "female"):
        return None
    return "/".join((m["format"], m["gender"], scope, "chase" if m["target"] else "first"))


def steps(m):
    limit, unit, *_ = rules(m["format"])
    return tuple(k for k in MARKS if k*unit <= limit)


def _check(m, balls):
    if any(m.get(k) for k in FLAGS) or m.get("consistent") is False:
        raise ValueError("Non-regulation or stale state")
    target = m.get("target")
    if target is not None and (type(target) is not int or not 0 < target <= 2000):
        raise ValueError("Unknown target")
    if m.get("number", 2 if target else 1) != (2 if target else 1):
        raise ValueError("Innings and target disagree")
    limit, unit, *_ = rules(m["format"])
    if m.get("limit", limit) != limit:
        raise ValueError("Non-regulation innings limit")
    if len(balls) > limit*2:
        raise ValueError("Unusual event count")
    score = n = lost = 0
    actual = {}
    for i, b in enumerate(balls, 1):
        if b.get("seq", i) != i or n >= limit or lost >= 10 or target and score >= target:
            raise ValueError("Invalid sequence")
        runs, _, legal, w, _ = event(b)
        if not legal and not (b.get("wide") or b.get("noball")):
            raise ValueError("Unknown illegal delivery")
        score += runs
        n += legal
        lost += w
        if legal and not n % unit and n//unit in MARKS:
            actual[str(n//unit)] = dict(kind="actual", value=score)
    return dict(score=score, legal=n, lost=lost), actual


def observed(m, balls):
    """Only reached legal endpoints. Never invent overs after an early finish."""
    try:
        return _check(m, balls)[1]
    except (ValueError, KeyError, TypeError, AttributeError):
        return {}


def anchor(n, end, cfg):
    limit, unit = cfg[:2]
    if end <= n or end > limit:
        return None
    if end == limit:
        return "innings"
    if end-n == unit-n % unit:
        return "current"
    if (end-n) % unit == 0:
        return str((end-n)//unit)
    return None


def reviewed(clock, m, horizons, actual):
    """Translate only already approved rows whose endpoint is identical."""
    cfg = rules(m["format"])
    score, n = clock["score"], clock["legal"]
    result = actual.copy()
    for k in steps(m):
        key = str(k)
        if key in actual:
            continue
        name = anchor(n, k*cfg[1], cfg)
        row = horizons.get(name, {}) if name else {}
        held = dict(kind="held", reason="No approved model for this legal endpoint.")
        result[key] = held
        if row.get("status", "Enabled") != "Enabled" or row.get("unit", "runs") != "runs":
            continue
        offset = 0 if name == "innings" else score
        val = row.get("value")
        if type(val) not in (int, float) or not math.isfinite(val) or val < 0 or val+offset < score:
            continue
        val += offset
        if m.get("target") and val > m["target"]+1e-9:
            continue
        lo, hi = row.get("low"), row.get("high")
        if lo is not None or hi is not None:
            if not all(type(v) in (int, float) and math.isfinite(v) for v in (lo, hi)):
                continue
            lo, hi = lo+offset, hi+offset
            if not score <= lo <= val <= hi or (m.get("target") and hi > m["target"]+6):
                continue
        result[key] = dict(kind="reviewed", anchor=name, value=val, low=lo, high=hi)
    return result


def vector(m, balls, s, profiles, eligible_xi=()):
    """Rate covariates at a prefix. A deployment hands in precomputed counts only."""
    cfg = rules(m["format"])
    limit, unit, pp, death = cfg
    n, score, lost = s.n, s.score, s.lost
    left = limit-n
    striker, partner, bowler = next_pair(balls[-1], n, cfg) if balls else (None,)*3
    pace = min(4., (score+8)/(n+8))
    local = min(4., (s.recent+4)/(sum(b[1] for b in s.last)+4))
    required = min(5., (s.target-score)/left) if s.target else 0.
    stand = 0
    for b in reversed(balls):
        if b["wicket"]:
            break
        stand += b["runs"]
    exposure = Counter()
    for b in balls:
        if b.get("bowler_id"):
            exposure[b["bowler_id"]] += b["legal"]
    quota = limit//5
    spent = exposure[bowler]/quota if bowler else 0.
    # Unknown bowler rotation remains unknown. Only bowlers used so far enter this pool.
    attack = sum(max(0, quota-v) for v in exposure.values()) / left
    def delta(kind, key, prior=80):
        if not key:
            return 0., 0
        r, count = profiles.get((kind, key), (0, 0))
        total, length = profiles.get(("all", ""), (0, 0))
        if not count or not length:
            return 0., 0
        return (r-count*total/length)/(count+prior), 1
    team, _ = delta("team", m.get("team"), 240)
    venue, _ = delta("venue", m.get("venue"), 360)
    league, _ = delta("league", m.get("competition"), 480)
    bat, bat_seen = delta("bat", striker)
    part, _ = delta("bat", partner)
    bowl, bowl_seen = delta("bowl", bowler)
    pair, pair_seen = delta("pair", (striker, bowler) if striker and bowler else None, 40)
    # No future batting order. Training uses only the last known prior XI as a pool.
    # No current scorecard lineup is inferred. Discard anyone already seen in this innings.
    tail = []
    if len(eligible_xi) == 11 and len(set(eligible_xi)) == 11 and all(eligible_xi):
        seen = {b.get("batter_id") for b in balls} | {b.get("non_striker_id") for b in balls}
        tail = [x for pid in eligible_xi if pid not in seen for x, known in [delta("bat", pid)] if known]
    phase = 0 if n < pp else 2 if left <= death else 1
    return (1., n/limit, pace, local, lost/10, (lost/10)**2, required, required**2,
            required*lost/10, int(s.free), min(2., stand/50), s.outs/3,
            required*n/limit, (n % unit)/unit,
            team, venue, league, bat, part, bowl, pair, pair_seen, spent, min(1., attack),
            sum(tail)/len(tail) if tail else 0., len(tail)/11, venue*required,
            league*phase, bowl_seen, bat_seen)


def attach(horizons, info):
    """Include only exact approved terminal/current translations in the internal ledger.

    The backend calls this before state sealing. The optional shadow dictionary
    is never consulted and a previously published endpoint is never replaced.
    """
    if info.get("status") != "Reviewed" or info.get("version") != VERSION:
        return
    for key, row in info["rows"].items():
        if (key not in tuple(map(str,MARKS)) or row.get("kind") != "reviewed"
                or row.get("anchor") not in ("current","innings")):
            continue
        source = row["anchor"]
        origin = horizons.get(source)
        if not origin or origin.get("unit") != "runs" or origin.get("status","Enabled") != "Enabled":
            continue
        stop = int(key)*info["unit"]
        expected = anchor(info["clock"]["legal"], stop, (info["limit"], info["unit"]))
        offset = info["clock"]["score"] if source=="current" else 0
        if (source!=expected or any((origin.get(k) + offset if origin.get(k) is not None else None)
                                  != row.get(k) for k in ("value","low","high"))):
            continue
        horizons.setdefault("checkpoint_"+key, dict(value=row["value"], low=row.get("low"),
            high=row.get("high"), unit="runs", source="Exact approved "+source+" endpoint"))


def simulation_grid(unit):
    """Only these historical origins were evaluated for direct estimation."""
    return (unit, 4*unit, 5*unit-1, 9*unit, 10*unit+1, 12*unit, 15*unit, 19*unit-2)


def predict(s, k, x, model):
    """Shadow absolute total at checkpoint or earlier regulation finish."""
    span = k*s.unit-s.n
    if span <= 0 or k*s.unit > s.limit or s.complete or s.target and s.target-s.score <= 3:
        return None
    pred = s.score + span*sum(a*b for a,b in zip(x, model["coefficients"], strict=True))
    if not math.isfinite(pred) or pred < s.score or pred-s.score > 10*span:
        return None
    if s.target and pred > s.target:
        # Match the incumbent's conservative stopping-time guard.
        return None
    q = model.get("q")
    if q is None:
        return (pred, None, None)
    if not math.isfinite(q) or q < 0:
        return None
    width = q*math.sqrt(span)
    lo, hi = max(s.score, math.floor(pred-width)), math.ceil(pred+width)
    if s.target:
        hi = min(hi, s.target+6)
    return pred, lo, hi


def review(m, balls, p, horizons, *, frame=None, artifact=None, profiles=None, eligible_xi=()):
    """Internal only. The caller owns permission and model verification. Never promotes a challenger."""
    hold = dict(version=VERSION, status="Withheld", rows={}, shadow={}, weight=0)
    info = hold
    try:
        clock, actual = _check(m, balls)
        cfg = rules(m["format"])
        if (clock != p.get("clock") or p.get("verified") is not True or p.get("abstained") or
                p.get("complete") or clock["legal"] >= cfg[0] or clock["lost"] >= 10 or
                m.get("target") and clock["score"] >= m["target"]):
            return hold
        if m.get("status") not in (None, "Live", "Replay"):
            return hold
        if m.get("status")=="Live" or m.get("origin")=="Live":
            phase = "2nd innings" if m.get("target") else "1st innings"
            if not frame or str(frame.get("status","")).strip().casefold() not in (phase,"recorded"):
                return hold
        if frame is not None and (not frame.get("id") or not frame.get("complete") or frame.get("terminal") or
                frame.get("super_over") or frame.get("rules", {}).get("revised") or
                frame.get("rules", {}).get("limit") != cfg[0] or frame.get("rules", {}).get("unit") != cfg[1] or
                frame.get("innings") != (2 if m.get("target") else 1) or frame.get("format") != m["format"] or
                frame.get("id") != m.get("state_id") or frame.get("target") != m.get("target") or
                (frame.get("score"), frame.get("legal"), frame.get("wickets")) !=
                (clock["score"], clock["legal"], clock["lost"])):
            return hold
        info = dict(hold, status="Reviewed", clock=clock, limit=cfg[0], rows=reviewed(clock, m, horizons, actual),
                    unit=cfg[1], reason="No authorized direct challenger loaded.")
        if not artifact or clock["legal"] not in simulation_grid(cfg[1]) or not balls[-1]["legal"]:
            return info
        key = group(m)
        if (not key or artifact["version"] != VERSION or artifact["group"] != key or
                date.fromisoformat(m["date"]) <= date.fromisoformat(artifact["through"]) or
                artifact.get("role") != "shadow" or not profiles):
            return info
        import horizons as h
        s = h.State(m)
        for b in balls:
            s.add((b["runs"], b["legal"], b["wicket"], b.get("noball", 0)))
        x = vector(m, balls, s, profiles, eligible_xi)
        shadow = {}
        for k in steps(m):
            model = artifact["rows"].get(str(k))
            if (not model or model.get("q") is None or model.get("train",0)<100 or
                    model.get("games",0)<30 or model.get("calibration",0)<30):
                continue
            row = predict(s, k, x, model)
            if row:
                shadow[str(k)] = dict(value=row[0], low=row[1], high=row[2])
        return dict(info, shadow=shadow, reason="Private shadow only. No validated promotion.")
    except (ArithmeticError, TypeError, KeyError, AttributeError, ValueError, IndexError):
        # A damaged optional experiment cannot invalidate a verified endpoint.
        return info
