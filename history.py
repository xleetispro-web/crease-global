"""Conservative Cricsheet JSON import. Reject unsupported changes to playing conditions."""
import json
from datetime import date
from pathlib import Path
from engine_rules import rules, canonical, phase


def load(path):
    path = Path(path)
    return parse(json.loads(path.read_bytes()), path.stem)


def parse(game, match_id):
    info = game["info"]
    competition = info.get("event", {}).get("name") or info["match_type"]
    fmt = canonical("Hundred" if info.get("balls_per_over")==5 and info.get("overs")==20
                    and info["match_type"]=="T20" else info["match_type"])
    cfg = rules(fmt)
    if info["overs"] * info["balls_per_over"] != cfg[0] or info["balls_per_over"] != cfg[1]:
        raise ValueError("nonstandard length")
    if info.get("outcome", {}).get("method") or len(info["dates"]) != 1:
        raise ValueError("revised conditions or multiple dates")
    day = date.fromisoformat(info["dates"][0]).isoformat()
    venue = info.get("venue", "Unknown")
    people = info.get("registry", {}).get("people", {})
    result = []
    target = None
    for innings in game["innings"]:
        if innings.get("super_over"):
            continue
        if len(result) >= 2 or any(innings.get(k) for k in
                                   ("penalty_runs", "miscounted_overs", "forfeited", "declared")):
            raise ValueError("unsupported innings")
        chase = innings.get("target", {})
        if chase.get("runs", target) != target or chase.get("overs", info["overs"]) != info["overs"]:
            raise ValueError("revised target")
        balls = []
        legal = score = outs = 0
        for index, over in enumerate(innings["overs"]):
            if over["over"] != index or legal != index * info["balls_per_over"]:
                raise ValueError("over gap")
            for d in over["deliveries"]:
                if legal >= cfg[0] or outs >= 10 or (target and score >= target):
                    raise ValueError("delivery after innings")
                runs = d["runs"]
                extra = d.get("extras", {})
                if any(type(v) != int or v < 0 for v in
                       [runs["total"], runs["batter"], runs["extras"], *extra.values()]):
                    raise ValueError("invalid run value")
                if sum(extra.values()) != runs["extras"] or runs["total"] != runs["batter"] + runs["extras"]:
                    raise ValueError("run mismatch")
                lost = [w for w in d.get("wickets", []) if w["kind"] != "retired hurt"]
                if len(lost) > 1:
                    raise ValueError("multiple dismissals")
                valid = not (extra.get("wides") or extra.get("noballs"))
                if (extra.get("wides") and (extra.get("noballs") or runs["batter"])):
                    raise ValueError("conflicting extras")
                balls.append(dict(runs=runs["total"], bat=runs["batter"], legal=valid,
                                  extras=runs["extras"], wicket=bool(lost), batter=d["batter"],
                                  bowler=d["bowler"], venue=venue, phase=phase(legal,cfg), match_id=match_id,
                                  non_striker=d.get("non_striker"), player_out=lost[0].get("player_out") if lost else None,
                                  batter_id=people.get(d["batter"]), bowler_id=people.get(d["bowler"]),
                                  non_striker_id=people.get(d.get("non_striker")),
                                  wide=extra.get("wides",0), noball=extra.get("noballs",0),
                                  dismissal=lost[0]["kind"] if lost else "",
                                  non_boundary=runs.get("non_boundary", False)))
                score += runs["total"]
                legal += valid
                outs += bool(lost)
        if not balls:
            raise ValueError("empty innings")
        result.append(dict(name=innings["team"] + " · " + day, format=fmt,
                           gender=info.get("gender"), team=innings["team"],
                           competition=competition, venue=venue, target=target, balls=balls,
                           date=day, match_id=match_id))
        target = score + 1
    if not result:
        raise ValueError("no playable innings")
    return result
