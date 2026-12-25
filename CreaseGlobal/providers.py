"""Opt-in, two-source cricket polling. Production transport is supplied by worker.

No HTTP client lives here. A denied budget, uncertain rights, stale source,
unknown identifier, changed format or partial event stream inhibits publication.
"""
from contextlib import closing
from contextvars import ContextVar
from datetime import datetime, timezone
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
from tempfile import NamedTemporaryFile
import time
from urllib.parse import urlencode, urlsplit
import feed
import vault


SOURCES = ("sportradar", "sportmonks")
SCHEDULE_SOURCES = (*SOURCES, "opencricket")
OPENCRICKET_TOKEN = r"oc_live_[A-Za-z0-9._~-]{1,504}"
SLOTS = ("primary", "secondary")
FORMATS = {"T10": (10, {"T10"}), "T20": (20, {"T20", "T20I"}), "ODI": (50, {"ODI"})}
TTL = 90
DELIVERY_TYPES=frozenset(("ball","wicket","boundary","six"))
MAX_BYTES = 2 * 1024 * 1024
VALID_ID = re.compile(r"wire-[a-z0-9_-]{1,43}")
AUTHORITY = ContextVar("provider_permission",default=None)


class Reject(ValueError):
    pass


def require(ok, msg="schema"):
    if not ok:
        raise Reject(msg)


def order(cfg):
    """Retain the legacy order when neither role has been supplied."""
    if "primary" not in cfg and "secondary" not in cfg:return SOURCES
    pair=(cfg.get("primary"),cfg.get("secondary"))
    require(pair in (SOURCES,SOURCES[::-1]),"choose two distinct delivery sources")
    return pair


def integer(value, low=0, high=10**16):
    require(type(value) is int and low <= value <= high)
    return value


def label(value):
    require(type(value) is str and 0 < len(value) <= 120 and value == value.strip()
            and value.isprintable() and not set("<>&").intersection(value), "label")
    return value


def instant(value):
    require(type(value) is str and len(value) <= 40, "time")
    t = datetime.fromisoformat(value)
    require(t.tzinfo is not None, "time")
    return t.timestamp()


def overs(value):
    """Convert cricket notation, rejecting decimals such as 3.7 or 3.14."""
    s = str(value)
    require(re.fullmatch(r"[0-9]{1,2}(?:\.[0-6])?", s), "over")
    return int(Decimal(s)) * 6 + (int(s[-1]) if "." in s else 0)


def loads(raw):
    require(type(raw) is bytes and 0 < len(raw) <= MAX_BYTES)
    def reject_constant(_):
        raise Reject("numeric")
    obj = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=feed.unique,
                     parse_constant=reject_constant)
    require(type(obj) is dict)
    return obj


def validate_map(game, vendor):
    cfg = game[vendor]
    sr = vendor == "sportradar"
    common={"fixture","venue","league","teams","batters","bowlers"}
    require(type(cfg) is dict and common<=set(cfg)<=common|({"event_id"} if sr else {"scores"}),"mapping fields")
    def valid(k, prefix):
        if sr:
            require(type(k) is str and re.fullmatch(r"sr:" + prefix + r":[1-9][0-9]{0,14}", k), "mapping")
        else:
            integer(k, 1)
    for name, prefix in (("fixture", "match"), ("venue", "venue"), ("league", "tournament")):
        valid(cfg[name], prefix)
    # Cricket v2 documents an sr:match route and an sr:sport_event body ID.
    # Cross-namespace equality must be confirmed by the supplied mapping.
    if sr and "event_id" in cfg:
        valid(cfg["event_id"],"sport_event")
    require(type(cfg["teams"]) is list and len(cfg["teams"])==2,"teams")
    a, b = cfg["teams"]
    valid(a, "competitor")
    valid(b, "competitor")
    require(a != b, "team")
    seen = set()
    for role in ("batters", "bowlers"):
        players = cfg[role]
        require(isinstance(players, dict) and 1 <= len(players) <= 30)
        for pid, person in players.items():
            if sr:
                valid(pid, "player")
            else:
                require(re.fullmatch(r"[1-9][0-9]{0,14}", pid), "mapping")
            require(pid not in seen and label(person).casefold() not in seen, "ambiguous player")
            seen.update([pid, person.casefold()])
    if not sr:
        require(isinstance(cfg["scores"], dict) and cfg["scores"], "score dictionary")
        for code, row in cfg["scores"].items():
            require(re.fullmatch(r"(?:0|[1-9][0-9]{0,7})", code) and type(row) is list and len(row) in (6,7))
            name, bat, extra, wide, nb, wicket = row[:6]
            label(name)
            require(type(wicket) is bool)
            for k in (bat, extra, wide, nb):
                integer(k, 0, 25)
            require(not (wide and (bat or nb)) and wide+nb <= extra and bat+extra<=25, "score dictionary")
            if len(row)==7:
                provider_runs=integer(row[6],0,25)
                require(provider_runs==bat or (extra>0 and provider_runs<=bat+extra), "score dictionary")


def inspect(game):
    require(type(game) is dict and set(game)=={"id","format","gender","competition","venue","teams",
            "batting","target","start","regular_conditions_confirmed",*SOURCES},"fixture fields")
    require(VALID_ID.fullmatch(game["id"]), "fixture")
    require(game["format"] in FORMATS and game["gender"] in ("male", "female"), "format")
    label(game["competition"])
    label(game["venue"])
    require(type(game["teams"]) is list and len(game["teams"])==2,"teams")
    a, b = game["teams"]
    require(label(a).casefold()!=label(b).casefold() and len(a+b) <= 116 and " vs " not in a+b, "teams")
    integer(game["batting"], 0, 1)
    if game["target"] is not None:
        integer(game["target"], 1, 2000)
    require(game.get("regular_conditions_confirmed") is True, "conditions")
    instant(game["start"])
    for vendor in SOURCES:
        validate_map(game, vendor)
    for role in ("batters", "bowlers"):
        require(set(game["sportradar"][role].values()) == set(game["sportmonks"][role].values()), "rosters")


def access(right):
    return "t" if right["free"] else "p"


def calls(game, tokens, level="t"):
    require(level in ("t", "p"))
    sr = game["sportradar"]["fixture"]
    sm = game["sportmonks"]["fixture"]
    return (
        (f"https://api.sportradar.com/cricket-{level}2/en/matches/{sr}/timeline.json",
         {"x-api-key":tokens["sportradar"], "Accept":"application/json"}),
        (f"https://cricket.sportmonks.com/api/v2.0/fixtures/{sm}?" +
         urlencode({"include":"runs,balls.score", "api_token":tokens["sportmonks"]}, safe=","),
         {"Accept":"application/json"}),
    )


def ball(cfg, seq, striker, bowler, bat, extra, wide, nb, wicket):
    require(type(wicket) is bool)
    for k in (bat, extra, wide, nb):
        integer(k, 0, 25)
    require(not (wide and (bat or nb)) and wide+nb <= extra and bat+extra <= 25, "extra")
    return dict(seq=seq, batter=cfg["batters"][str(striker)], bowler=cfg["bowlers"][str(bowler)],
                bat=bat, runs=bat+extra, extras=extra, legal=not (wide or nb), wicket=wicket,
                **({"wide":wide} if wide else {}), **({"noball":nb} if nb else {}))


def batting_runs31(e,prior,extra,flag):
    # Two wire encodings exist. Use the event's own total and explicit extra;
    # never create an event from an aggregate scoreboard.
    a=e["batting_params"]
    n=integer(a["runs_scored"],0,25)
    bat=n
    if extra:
        line=e.get("display_score")
        if line is not None:
            require(type(line)is str and bool(re.fullmatch("[0-9]{1,4}/[0-9]{1,2}",line)),"progress")
            change=int(line.split("/")[0])-prior
            if change==n and n>=extra:bat=n-extra
            else:require(change==n+extra,"extras disagreement")
        elif n:
            require(n<extra and flag=="no_ball","ambiguous extras")
        if flag in ("wide","leg_bye","bye"):require(bat==0,"extra plus bat")
    return bat

def check_board(balls, score, lost, display):
    require((sum(b["runs"] for b in balls), sum(b["wicket"] for b in balls), sum(b["legal"] for b in balls))
            == (integer(score), integer(lost), overs(display)), "totals")


def snapshot(game, vendor, balls, stamp):
    require(0 < len(balls) <= 420 and stamp >= instant(game["start"])-3600, "events")
    return dict(id=game["id"], name=" vs ".join(game["teams"]), source=vendor,
                team=game["teams"][game["batting"]], format=game["format"], target=game["target"],
                gender=game["gender"], competition=game["competition"], venue=game["venue"],
                date=datetime.fromtimestamp(instant(game["start"]), timezone.utc).date().isoformat(),
                balls=balls, stamp=stamp)


def sportradar(game, payload):
    cfg = game["sportradar"]
    event, status = payload["sport_event"], payload["sport_event_status"]
    number = 2 if game["target"] is not None else 1
    tournament = event["tournament"]
    require(event["id"] == cfg.get("event_id",cfg["fixture"]) and tournament["id"] == cfg["league"]
            and event["venue"]["id"] == cfg["venue"]
            and instant(event["scheduled"]) == instant(game["start"]), "identity")
    require(event.get("start_time_tbd",False) is False and event.get("status","live")=="live","not playing")
    for parent in (event,payload):
        if "coverage" in parent:
            coverage=parent["coverage"]
            require(type(coverage) is dict,"coverage")
            for group in (coverage,coverage.get("sport_event_property",{}),coverage.get("sport_event_properties",{})):
                for prop in group if type(group) is list else (group,):
                    require(type(prop) is dict,"coverage")
                    if "level" in prop:require(prop["level"] in ("core","advanced","fielding"),"coverage")
    require(tournament["type"].upper() in FORMATS[game["format"]][1], "format")
    require(tournament["gender"] == {"female":"women","male":"men"}[game["gender"]], "division")
    teams = event["competitors"]
    require(len(teams)==2 and {x["id"] for x in teams} == set(cfg["teams"])
            and {x["qualifier"] for x in teams} == {"home", "away"}
            and all(x.get("virtual",False) is False and x.get("gender",game["gender"])==game["gender"]
                    for x in teams), "teams")
    side = next(x["qualifier"] for x in teams if x["id"] == cfg["teams"][game["batting"]])
    stage = ("first" if number==1 else "second") + "_innings_" + side
    require(status["status"]=="live" and status["match_status"] in (stage, stage+"_team")
            and integer(status["current_inning"])==number, "not playing")
    periods = status["period_scores"]
    require(len(periods)==number and integer(status["allotted_overs"])==FORMATS[game["format"]][0]
            and all(p["innings_type"]=="regular" and integer(p["number"])==i
                    and integer(p["allotted_overs"])==FORMATS[game["format"]][0]
                    for i,p in enumerate(periods,1)), "conditions")
    if number==2:
        prev = "away" if side=="home" else "home"
        require(integer(periods[0][prev+"_score"])+1 == game["target"], "target")
    balls, seen = [], set()
    stamp = 0
    score_total=wickets=0
    for e in payload["timeline"]:
        kind = e["type"]
        if kind not in DELIVERY_TYPES:
            require(not e.get("batting_params") and not e.get("bowling_params"), "event type")
            continue
        inning = integer(e["inning"],1,number)
        if inning != number:
            continue
        require(type(e["id"]) in (str,int) and str(e["id"]) and str(e["id"]) not in seen
                and instant(e["time"]) >= stamp, "sequence")
        seen.add(str(e["id"]))
        stamp = instant(e["time"])
        a, z = e["batting_params"], e["bowling_params"]
        extra = integer(z.get("extra_runs_conceded",0))
        flag = z.get("extra_runs_type")
        require((not extra and not flag) or (extra and flag in ("wide","no_ball","bye","leg_bye")), "extra")
        dismiss = e.get("dismissal_params",{}).get("dismissal_details")
        wicket = kind=="wicket" or bool(dismiss)
        if wicket:
            require(dismiss and dismiss["type"] in ("bowled","caught","leg_before_wicket","run_out",
                                                     "hit_wicket","stumped","obstructing_field","hit_twice"), "dismissal")
        bat=batting_runs31(e,score_total,extra,flag)
        if kind=="six":require(bat==6,"six inconsistent")
        if kind=="boundary":require(bat==4 or extra>=4,"boundary inconsistent")
        balls.append(ball(cfg, len(balls)+1, a["striker"]["id"], z["bowler"]["id"], bat, extra,
                          extra if flag=="wide" else 0, extra if flag=="no_ball" else 0, wicket))
        if "hit_to_boundary" in a and bat in (4,6):
            require(type(a["hit_to_boundary"]) is bool,"boundary")
            if not a["hit_to_boundary"]:balls[-1]["non_boundary"]=True
        require(len(balls)<=420, "events")
        score_total+=balls[-1]["runs"]
        wickets+=int(wicket)
        if "display_score" in e:
            require(e["display_score"] == f"{score_total}/{wickets}", "progress")
    check_board(balls, periods[-1][side+"_score"], periods[-1][side+"_wickets"], status["display_overs"])
    require(status["display_score"] == f"{score_total}/{wickets}", "totals")
    period=periods[-1]
    if "display_overs" in period:require(overs(period["display_overs"])==overs(status["display_overs"]),"totals")
    if "display_score" in period:require(period["display_score"]==status["display_score"],"totals")
    packet=snapshot(game, "sportradar", balls, stamp)
    times=[instant(e['time']) for e in payload['timeline'] if e['type'] in DELIVERY_TYPES and e['inning']==number]
    if len(times)==len(balls) and all(b>a for a,b in zip(times,times[1:])):packet['event_times']=times
    return packet


def innings_number(row):
    """Sportmonks runs can use a numeric inning or the corresponding scoreboard code."""
    value=row["inning"]
    if value in ("S1","S2"):return int(value[1])
    return integer(value,1,2)


def paired_order(game,payload):
    # Use the Major reader's reviewed legal-slot and multi-illegal rules.
    from major_match import ordered
    board='S2' if game['target'] is not None else 'S1'
    events=payload['data']['balls']
    require(type(events) is list and len(events)<=840,'events')
    for e in events:
        require(integer(e['fixture_id'])==game['sportmonks']['fixture'] and e['scoreboard'] in ('S1',board),'identity')
    # The independent paired feed may have a reviewed seventh raw-value field
    # for byes. Validate that mapping before legal-slot ordering. Keep the
    # original event for the later crosswalk, timing and scorecard checks.
    rows=[];original={}
    for e in events:
        if e['scoreboard']!=board:continue
        code=integer(e['score_id']);score=e['score']
        approved=game['sportmonks']['scores'].get(str(code),())
        row=e
        if len(approved)==7 and (score.get('bye') or score.get('leg_bye')) and score.get('runs'):
            name,bat,extra,wide,nb,wicket,raw=approved
            require(code==integer(score['id']) and score['name']==name and score['is_wicket']is wicket and
                bat==wide==0 and raw==integer(score['runs']) and
                integer(score['bye'])+integer(score['leg_bye'])+nb==extra and
                integer(score['noball'])==int(bool(nb)) and integer(score.get('noball_runs',int(bool(nb))))==nb and
                score.get('four')is False and score.get('six')is False,'score dictionary')
            row=dict(e,score=dict(score,runs=0))
        rows.append(row);original[id(row)]=e
    return [original[id(v)]for v in ordered(rows)[0]]

def sportmonks(game, payload):
    cfg = game["sportmonks"]
    event = payload["data"]
    number = 2 if game["target"] is not None else 1
    require(integer(event["id"]) == cfg["fixture"] and integer(event["league_id"]) == cfg["league"]
            and integer(event["venue_id"]) == cfg["venue"]
            and instant(event["starting_at"]) == instant(game["start"]), "identity")
    require(event["type"] in FORMATS[game["format"]][1], "format")
    require({integer(event["localteam_id"]),integer(event["visitorteam_id"])} == set(cfg["teams"]), "teams")
    require(event["status"] == ("1st Innings" if number==1 else "2nd Innings")
            and type(event["live"]) in (int,bool) and event["live"]==1
            and event["super_over"] is False, "not playing")
    require(not event.get("rpc_overs") and not event.get("rpc_target")
            and not any(any((event[key] or {}).values()) for key in ("localteam_dl_data","visitorteam_dl_data")), "conditions")
    periods = sorted(event["runs"], key=innings_number)
    require(len(periods)==number and all(innings_number(p)==i and integer(p["fixture_id"])==cfg["fixture"]
            for i,p in enumerate(periods,1)), "period")
    board = periods[-1]
    team = cfg["teams"][game["batting"]]
    require(integer(board["team_id"]) == team, "batting team")
    if number==2:
        require(integer(periods[0]["team_id"])==cfg["teams"][1-game["batting"]]
                and integer(periods[0]["score"])+1==game["target"], "target")
    balls, seen = [], set()
    stamp = 0
    legal=0
    for e in paired_order(game,payload):
        require(integer(e["fixture_id"]) == cfg["fixture"] and e["scoreboard"] in ("S1","S2"), "identity")
        if number==2 and e["scoreboard"]=="S1":
            continue
        require(e["scoreboard"]==f"S{number}" and integer(e["team_id"])==team, "batting team")
        require(integer(e["id"],1) not in seen, "sequence")
        seen.add(e["id"])
        score = e["score"]
        code = integer(score["id"])
        require(code == integer(e["score_id"]), "score id")
        approved=cfg["scores"][str(code)]
        title, bat, extra, wide, nb, wicket = approved[:6]
        require(score["name"] == title and score["is_wicket"] is wicket, "score dictionary")
        # Some aggregate codes include extras in the provider's runs field. Require
        # explicit crosswalk approval for those alternate raw values.
        if len(approved)==7:
            require(integer(score["runs"])==approved[6],"score dictionary")
        elif wide or nb:
            require(integer(score["runs"]) in (bat,bat+extra),"score dictionary")
        else:
            require(integer(score["runs"])==bat,"score dictionary")
        byes,leg_byes=integer(score["bye"]),integer(score["leg_bye"])
        require(not (byes and leg_byes) and byes+leg_byes+wide+nb==extra,"score dictionary")
        require(integer(score["noball"])==int(bool(nb)), "score dictionary")
        if "noball_runs" in score:
            require(integer(score["noball_runs"])==nb, "score dictionary")
        b = ball(cfg, len(balls)+1, integer(e["batsman_id"]), integer(e["bowler_id"]),
                 bat, extra, wide, nb, wicket)
        for field,runs in (("four",4),("six",6)):
            if field not in score:continue
            require(type(score[field]) is bool and (not score[field] or bat==runs),"boundary")
            if bat==runs and not score[field]:b["non_boundary"]=True
        require(overs(e["ball"]) == 1+legal, "progress")
        legal+=int(b["legal"])
        balls.append(b)
        require(len(balls)<=420, "events")
        updated = instant(e["updated_at"])
        # A correction may update an earlier attempt later. Never use update
        # order or the maximum update to make an old final delivery fresh.
        require(instant(game['start'])-3600<=updated<=time.time()+2,'sequence')
        stamp = updated
    check_board(balls, board["score"], board["wickets"], board["overs"])
    return snapshot(game, "sportmonks", balls, stamp)


def valid_at(right,now):
    """A documented continuing grant needs an explicit declaration. Missing dates never imply it."""
    if right.get("no_expiry") is True:return right.get("expires",False) is None
    return now<instant(right["expires"])

def entitlement(right, now, purpose):
    """Use existing owner-provided agreements only. Nothing can start or renew billing."""
    base = {"free","overages","auto_renew","total_inr","expires","max_calls","permission_ref"}
    uses = {"private_storage_display_and_model_use","schedule_storage_display"}
    paid = {"owner_approved","prepaid","approval_ref","hourly_calls"}
    require(purpose in uses and type(right) is dict and base <= set(right)
            and set(right) <= base | uses | {"no_expiry"} | (paid if right["free"] is False else set()), "rights fields")
    require(type(right.get("no_expiry",False)) is bool,"expiry declaration")
    require(right["overages"] is False and right["auto_renew"] is False
            and right.get(purpose) is True and label(right["permission_ref"]), "rights")
    if right["free"] is True:
        integer(right["total_inr"],0,0)
        integer(right["max_calls"],1,1000)
    else:
        require(right["free"] is False and paid <= set(right) and right["owner_approved"] is True
                and right["prepaid"] is True and label(right["approval_ref"]), "premium approval")
        integer(right["total_inr"],1)
        integer(right["hourly_calls"],1,2000)
        integer(right["max_calls"],1)
    require(valid_at(right,now), "expiry")


def configuration(path):
    require(path.is_file() and not path.is_symlink() and not path.is_junction()
            and path.stat().st_nlink==1 and path.stat().st_size<=256000, "configuration")
    return loads(path.read_bytes())


def schedule_entitlement(cfg,vendor,now):
    require(vendor in SCHEDULE_SOURCES,"source")
    right=cfg["rights"][vendor]
    entitlement(right,now,"schedule_storage_display")
    if vendor=="opencricket":
        # Their Starter tier excludes fixtures. ESPN schedule rights do not confer live rights.
        require(right["free"] is False and right.get("private_storage_display_and_model_use",False) is False,
                "OpenCricket requires separate prepaid schedule rights")


def authorized_get(data,cfg,vendor,purpose,request,url,headers):
    """Bind the network call to this specific approval and recheck it after transport waits."""
    def check():
        require(configuration(data/"providers.json")==cfg,"permission changed")
        routes={"sportradar":"api.sportradar.com","sportmonks":"cricket.sportmonks.com",
                "opencricket":"opencricketapi.com"}
        target=urlsplit(url)
        require(vendor in routes and target.scheme=="https" and target.netloc==routes[vendor],"source route")
        token=None
        if "_approved_keys" in cfg:
            token=approved_credentials(data,cfg,(vendor,))[vendor]
            if vendor=="sportradar":require(headers.get("x-api-key")==token,"key approval changed")
            if vendor=="sportmonks":require(target.query.endswith("&api_token="+token),"key approval changed")
        if purpose=="schedule_storage_display":
            schedule_entitlement(cfg,vendor,time.time())
            require(cfg["discovery"]["enabled"] is True and vendor in cfg["discovery"]["sources"]
                    and cfg["enabled"] is True,"schedule permission")
            if vendor=="sportradar":
                require(target.path.startswith("/cricket-"+access(cfg["rights"][vendor])+"2/en/schedules/"),
                        "schedule route")
            if vendor=="sportmonks":require(target.path=="/api/v2.0/fixtures","schedule route")
            if vendor=="opencricket":
                token=token or approved_credentials(data,cfg,(vendor,))[vendor]
                require(target.path=="/v1/fixtures" and headers.get("Authorization")=="Bearer "+token,
                        "schedule credential")
        else:
            require(vendor in SOURCES and purpose=="private_storage_display_and_model_use","source")
            validate(cfg,time.time())
            if vendor=="sportradar":
                root="/cricket-"+access(cfg["rights"][vendor])+"2/en/matches/"
                allowed={root+g[vendor]["fixture"]+"/timeline.json" for g in cfg["fixtures"]}
            else:
                allowed={"/api/v2.0/fixtures/"+str(g[vendor]["fixture"]) for g in cfg["fixtures"]}
            require(target.path in allowed,"delivery route")
    check()
    token=AUTHORITY.set((url,headers.copy(),check))
    try:
        return request(url,headers)
    finally:
        AUTHORITY.reset(token)


def check_request(url,headers):
    scope=AUTHORITY.get()
    require(scope is not None and (url,headers)==scope[:2],"missing authority")
    scope[2]()


def validate(cfg, now):
    order(cfg)
    require(cfg["enabled"] is True and cfg["independent"] is True and
            label(cfg["independence_ref"]), "independence")
    integer(cfg["interval_seconds"], 15, 60)
    for name in SOURCES:
        entitlement(cfg["rights"][name],now,"private_storage_display_and_model_use")
    games = cfg["fixtures"]
    require(type(games) is list and 1 <= len(games) <= 8, "fixtures")
    for game in games:
        inspect(game)
    require(len({g["id"] for g in games})==len(games), "duplicate fixture")
    for vendor in SOURCES:
        require(len({g[vendor]["fixture"] for g in games})==len(games), "duplicate vendor fixture")
    events=[g["sportradar"]["event_id"] for g in games if "event_id" in g["sportradar"]]
    require(len(events)==len(set(events)),"duplicate vendor event")


def prepare(db):
    # Preserve all previous paired reservations on upgrade. Each one counts against both sources.
    db.execute("create table if not exists attempts(fixture text, stamp real)")
    db.execute("create index if not exists observed on attempts(stamp)")
    db.execute("create index if not exists recent on attempts(fixture,stamp)")
    db.execute("create table if not exists scheduled(source text, stamp real)")
    db.execute("create index if not exists discovered on scheduled(source,stamp)")


def quota(db, cfg, vendor, now):
    right = cfg["rights"][vendor]
    windows=[(3600,right.get("hourly_calls",1000)),(30*86400,right["max_calls"])]
    if vendor=='sportradar':
        import policy29,radar27
        shared=False
        if radar27.path().exists():
            try:shared=radar27.shared_gate(db,now)
            except (ValueError,OSError,KeyError,TypeError) as exc:raise Reject('Cricket v2 account limit, expiry or cooldown') from exc
        if not shared and not policy29.active():windows.append((86400,500))
        else:
            import trial31
            trial31.gate(db,now)
            previous=db.execute("select max(stamp) from (select stamp from attempts union all select stamp from scheduled where source='sportradar')").fetchone()[0]
            require(previous is None or now-previous>=1.0,'provider rate')
    for window,limit in windows:
        cutoff = now-window
        live,t1 = (0,None)
        if vendor in SOURCES:
            live,t1 = db.execute("select count(*),max(stamp) from attempts where stamp>=?", (cutoff,)).fetchone()
        elif vendor=="opencricket" and window>3600:
            # Keep the rolling limit and also cover their UTC calendar-month quota on day 31.
            month=datetime.fromtimestamp(now,timezone.utc).replace(day=1,hour=0,minute=0,second=0,microsecond=0)
            cutoff=min(cutoff,month.timestamp())
        search,t2 = db.execute("select count(*),max(stamp) from scheduled where source=? and stamp>=?",
                               (vendor,cutoff)).fetchone()
        require(max(t1 or 0,t2 or 0) <= now, "clock regression")
        require(live+search < limit,"quota")


def reserve_search(db, cfg, vendor, now):
    with db:
        db.execute("begin immediate")
        schedule_entitlement(cfg,vendor,now)
        quota(db,cfg,vendor,now)
        db.execute("insert into scheduled values(?,?)",(vendor,now))


def reserve(db, cfg, game, now, plan=None):
    """Reserve physical calls before transport. A cached response is never billed twice."""
    with db:
        db.execute("begin immediate")
        old = db.execute("select max(stamp) from attempts where fixture=?", (game["id"],)).fetchone()[0]
        import quota54
        shared=quota54.shared_attempts(db,now).get(game['id'])
        if shared is not None:
            require(shared<=now,"clock regression")
            old=max(old or 0,shared)
        if old is not None and 0 <= now-old < cfg["interval_seconds"]:
            return False
        for name in SOURCES:
            entitlement(cfg["rights"][name],now,"private_storage_display_and_model_use")
            if not plan:quota(db,cfg,name,now)
        if plan:
            quota54.reserve_pair(db,cfg,game,now,plan)
        else:db.execute("insert into attempts values(?,?)", (game["id"],now))
    return True


def stage(folder, obj):
    with NamedTemporaryFile(mode="w", encoding="utf8", dir=folder, delete=False) as f:
        json.dump(obj, f, ensure_ascii=False, allow_nan=False)
        f.flush()
        os.fsync(f.fileno())
    return Path(f.name)


def location(folder, ident, slot):
    require(VALID_ID.fullmatch(ident) and slot in SLOTS)
    return folder/f"{ident}.{slot}.json"


def suspend(folder, ident):
    # Replace only files generated in our reserved namespace, never a manual provider slot.
    for slot in SLOTS:
        target = location(folder, ident, slot)
        if target.exists() and not target.is_symlink():
            try:
                obj = configuration(target)
                vendor=obj.get("source")
                if obj.get("id")==ident and vendor in SOURCES and obj.get("stamp")!=0:
                    stage(folder, {"id":ident,"source":vendor,"stamp":0}).replace(target)
            except (OSError,ValueError):
                continue


def publish(folder, pair):
    require(len(pair)==2 and tuple(v["source"] for v in pair) in (SOURCES,SOURCES[::-1]),"source pair")
    ident = pair[0]["id"]
    tmp = []
    try:
        for obj in pair:
            tmp.append(stage(folder,obj))
        now = time.time()
        x,y = [feed.read(file, ident, now) for file in tmp]
        require(x[2]==y[2] and x[0]!=y[0], "disagreement")
        # feed.scan makes its own comparison before it invokes the scoring engine.
        for slot, file in zip(SLOTS,tmp):
            file.replace(location(folder,ident,slot))
    finally:
        for file in tmp:
            file.unlink(missing_ok=True)


def credentials(data, sources=SOURCES):
    tokens = {}
    root=data/"providers"
    require(not root.is_symlink() and not root.is_junction(),"paths")
    for vendor in sources:
        require(vendor in SCHEDULE_SOURCES)
        path = data/"providers"/(vendor+".dpapi")
        require(path.is_file() and not path.is_symlink() and not path.is_junction()
                and path.stat().st_nlink==1 and path.stat().st_size<=16384,"key unavailable")
        key = vault.read(path)
        pattern=OPENCRICKET_TOKEN if vendor=="opencricket" else r"[a-zA-Z0-9._~-]{8,512}"
        require(re.fullmatch(pattern,key),"key format")
        tokens[vendor] = key
    return tokens


def bindings(tokens):
    # Local comparison only. Never put tokens or their digests in a public response.
    return {name:hashlib.sha256(("cricket/"+name+"\0"+value).encode()).hexdigest()
            for name,value in tokens.items()}


def approved_credentials(data,cfg,sources=SOURCES):
    tokens=credentials(data,sources)
    if "_approved_keys" in cfg:
        pins=cfg["_approved_keys"]
        require(type(pins) is dict and set(pins)<=set(SCHEDULE_SOURCES) and
                all(pins.get(k)==v for k,v in bindings(tokens).items()),"key approval changed")
    else:
        # A legacy hand-edited file must have been saved after key installation.
        approved=(data/"providers.json").stat().st_mtime_ns
        for name in sources:
            path=data/"providers"/(name+".dpapi")
            if path.exists():
                stamp=path.stat()
                require(max(stamp.st_mtime_ns,getattr(stamp,"st_birthtime_ns",0))<=approved,"key approval changed")
    return tokens


def allow_key_change(data):
    path=Path(data)/"providers.json"
    require(not path.is_symlink() and (not path.exists() or configuration(path).get("enabled") is False),
            "Pause cricket sources before saving a key.")


def poll(data, request):
    """Publish only fully supported pairs. Never propagate untrusted exception text."""
    data = Path(data)
    import source_health
    status = dict(status="Off", configured=0, published=0, errors=[])
    path, folder = data/"providers.json", data/"inbox"
    counter = data/"provider-quota.db"
    if not path.exists() and not counter.exists():
        return status
    try:
        cfg = {}
        problem = None
        if path.exists():
            try:
                cfg = configuration(path)
                if cfg.get("enabled") is True and cfg.get("fixtures",[]) != []:
                    validate(cfg, time.time())
                else:
                    cfg = {}
            except Exception as exc:
                problem = str(exc) if isinstance(exc, Reject) else "configuration"
                cfg = {}
        if not cfg and not counter.exists():
            if problem:
                status.update(status="Blocked", errors=[problem])
            return status
        require(not counter.is_symlink() and not folder.is_symlink() and not folder.is_junction(), "paths")
        folder.mkdir(exist_ok=True)
        with closing(sqlite3.connect(counter, timeout=4)) as db:
            prepare(db)
            active = {x["id"] for x in cfg.get("fixtures",[])}
            import quota54
            recent={ident for (ident,) in db.execute("select distinct fixture from attempts where stamp>=?",(time.time()-2*TTL,))}
            for ident in recent.union(quota54.shared_attempts(db,time.time())):
                if ident not in active:
                    suspend(folder,ident)
            if not cfg:
                if problem:
                    status.update(status="Blocked", errors=[problem])
                return status
            status.update(status="Checked", configured=len(active))
            tokens = approved_credentials(data,cfg)
            roles=order(cfg)
            for game in cfg["fixtures"]:
                ident = game["id"]
                pair_start=None
                try:
                    now = time.time()
                    # Permit delivery collection only during the declared match window.
                    elapsed = now-instant(game["start"])
                    require(-300 <= elapsed <= {"ODI":12,"T20":7,"T10":4}[game["format"]]*3600, "outside fixture")
                    changed=False
                    for slot, vendor in zip(SLOTS,roles):
                        dest = location(folder,ident,slot)
                        require(not dest.is_symlink(), "paths")
                        if dest.exists():
                            old = configuration(dest)
                            require(old["source"] in SOURCES and old["id"]==ident, "occupied slot")
                            changed |= old["source"]!=vendor
                    if changed:suspend(folder,ident)
                    try:
                        plan=quota54.candidate(data,game,cfg,now)
                        if not reserve(db,cfg,game,now,plan):continue
                    except Exception:
                        if not (data/'condition-study.json').is_file():raise
                        status["errors"].append(ident+" · Verification held. Check the private quota panel.")
                        continue  # No outbound validation request. Existing observations expire as usual.
                    pair_start=time.monotonic()
                    pair = []
                    radar_payload = monks_payload = None
                    routes = dict(zip(SOURCES,calls(game,tokens,access(cfg["rights"]["sportradar"]))))
                    parsers={"sportradar":sportradar,"sportmonks":sportmonks}
                    for vendor in roles:
                        url,headers=routes[vendor]
                        parse=parsers[vendor]
                        require(cfg==configuration(path),"permission changed")
                        require(valid_at(cfg["rights"][vendor],time.time()), "expiry")
                        # Do not log uncensored error strings, URLs, headers or response bodies.
                        begin=time.monotonic();state='unavailable';age=None
                        try:
                            try:
                                size=None
                                if plan:quota54.guard(data,plan,vendor)
                                if plan and vendor=='sportmonks' and plan.get('body'):
                                    raw=plan['body']
                                else:
                                    raw = authorized_get(data,cfg,vendor,"private_storage_display_and_model_use",
                                                         request,url,headers)
                                    size=len(raw)
                            except Exception:
                                raise Reject("transport or budget") from None
                            state='rejected'
                            payload = loads(raw)
                            if vendor=="sportradar":radar_payload=payload
                            else:
                                monks_payload=payload
                                try:
                                    import intake31
                                    if not (plan and plan['body']):
                                        intake31.response('paired fixtures',payload.get('data'),True)
                                except Exception:pass
                            obj = parse(game,payload)
                            state='stale'
                            age=time.time()-obj["stamp"]
                            require(-2 <= age <= TTL, "stale")
                            pair.append(obj)
                            state='ok'
                        finally:
                            source_health.record(db,time.time(),vendor,state,time.monotonic()-begin,age)
                            if plan:
                                try:quota54.finish(db,vendor,now,state,size)
                                except sqlite3.Error:pass  # Committed reservations remain charged.
                    require(cfg==configuration(path),"permission changed")
                    require(tokens==approved_credentials(data,cfg),"key approval changed")
                    require(all(valid_at(cfg["rights"][v],time.time()) for v in SOURCES), "expiry")
                    import observation26
                    if plan:quota54.guard(data,plan,"sportmonks")
                    paired=observation26.align(game,radar_payload,monks_payload,pair,time.time())
                    publish(folder,pair)
                    try:
                        import field_watch44,radar19
                        receipt=time.time()
                        field_watch44.secondary(radar19.profile(radar_payload,game['sportradar']['fixture'],receipt),receipt)
                    except Exception:pass  # Optional diagnostics cannot interrupt the verified observation path.
                    if cfg.get("observations26"):
                        try:
                            observation26.capture(data,cfg,game,paired,time.time())
                            if (data/'commentary32.json').is_file():
                                import field32
                                field32.wire(data,cfg,game,radar_payload,paired,time.time())
                        except Exception:status["errors"].append(ident+" · observations withheld")
                    status["published"] += 1
                    source_health.record(db,time.time(),'pair','ok',time.monotonic()-pair_start)
                    try:
                        import wire_commentary
                        wire_commentary.capture(data,game,cfg,radar_payload,pair)
                    except Exception:
                        pass  # Independent opt-in review must never suspend an accepted score.
                except Exception as exc:
                    suspend(folder,ident)
                    if pair_start is not None:
                        code=str(exc) if isinstance(exc,Reject) and str(exc) in ('disagreement','stale') else 'rejected'
                        source_health.record(db,time.time(),'pair',code,time.monotonic()-pair_start)
                    status["errors"].append(ident+" · "+(str(exc) if isinstance(exc,Reject) else "payload rejected"))
    except Exception as exc:
        for ident in locals().get("active",()):
            suspend(folder, ident)
        status["errors"].append(str(exc) if isinstance(exc,Reject) else "configuration or credential")
    if status["errors"]:
        status["status"] = "Partial" if status["published"] else "Blocked"
    return status


if __name__=="__main__":
    import core, getpass, sys, warnings
    if len(sys.argv)!=2 or sys.argv[1] not in SCHEDULE_SOURCES or not sys.stdin.isatty():
        raise SystemExit("Run locally in an interactive console. Choose sportradar, sportmonks or opencricket.")
    folder=core.DATA/"providers"
    if not (core.DATA/"owner.dpapi").exists() or folder.is_symlink() or folder.is_junction():
        raise SystemExit("Initialize the private installation with Start.cmd first.")
    try:allow_key_change(core.DATA)
    except Exception:raise SystemExit("Pause cricket sources before saving a key.")
    folder.mkdir(exist_ok=True)
    warnings.simplefilter("error", getpass.GetPassWarning)
    secret=getpass.getpass("API key (hidden): ")
    pattern=OPENCRICKET_TOKEN if sys.argv[1]=="opencricket" else r"[a-zA-Z0-9._~-]{8,512}"
    if not re.fullmatch(pattern, secret):
        raise SystemExit("Check credential format.")
    target = folder/(sys.argv[1]+".dpapi")
    for path in (target,target.with_suffix(".new")):
        if path.is_symlink() or path.is_junction() or (path.exists() and path.stat().st_nlink!=1):
            raise SystemExit("Check credential storage.")
    try:allow_key_change(core.DATA)
    except Exception:raise SystemExit("Pause cricket sources before saving a key.")
    vault.write(target, secret)
    print("Stored for the current Windows account. Polling requires separate permission configuration.")
