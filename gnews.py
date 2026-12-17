"""Optional prepaid, fixture-specific English headline search. No action on import or save."""
import datetime as dt
import hashlib
import html
import json
import os
from pathlib import Path
import re
import secrets
from tempfile import NamedTemporaryFile
import threading
import time
import unicodedata
from urllib.parse import unquote, urlencode

import activation_sources as sources
import conditions
import core
import evidence
import providers
import vault
import worker

HOST = "gnews.io"
POLICY = "gnews-access.dpapi"
MAX_FIXTURES = 16
INTERVAL = 1800
DAY_CAP = 800
MAX_RESPONSE = 256_000
LOCK = threading.RLock()


def _check(value):
    if not value:
        raise ValueError("Check GNews access, approved terms, expiry and current live match.")


def _file(path, size):
    _check(not path.is_symlink() and not path.is_junction() and path.is_file()
           and path.stat().st_nlink == 1 and 0 < path.stat().st_size <= size)
    return path.read_bytes()


def _credential(data):
    folder = sources.folder(data / "providers")
    blob = _file(folder / "gnews.dpapi", 16384)
    key = vault.transform(blob, False).decode("ascii")
    _check(re.fullmatch(r"[a-zA-Z0-9._~-]{8,512}", key))
    return key, hashlib.sha256(blob).hexdigest()


def _read(data):
    path = sources.folder(data) / POLICY
    if not os.path.lexists(path):
        return None, {}
    raw = _file(path, 128000)
    obj = providers.loads(vault.transform(raw, False))
    routes = obj["fixtures"]
    _check(set(obj) == {"schema", "pin", "fixtures"} and obj["schema"] == "gnews-prepaid-1"
           and re.fullmatch("[a-f0-9]{64}", obj["pin"]) and type(routes) is dict
           and 1 <= len(routes) <= MAX_FIXTURES)
    for name, cfg in routes.items():
        _check(sources.LIVE.fullmatch(name) and type(cfg) is dict and cfg["licensed"] is True
               and cfg["owner_approved"] is True and cfg["prepaid"] is True and cfg["no_overage"] is True
               and cfg["free"] is False and cfg["identity"]["id"] == name)
        conditions.stamp(cfg["expires"])
        _query(cfg["terms"])
    return obj["pin"], routes


def _write(data, pin, routes):
    dest = sources.folder(data) / POLICY
    _check(not dest.is_symlink() and not dest.is_junction())
    if not routes:
        dest.unlink(missing_ok=True)
        return
    policy = dict(schema="gnews-prepaid-1", pin=pin, fixtures=routes)
    raw = json.dumps(policy, sort_keys=True, ensure_ascii=False, allow_nan=False).encode("utf8")
    blob = vault.transform(raw, True)
    _check(len(blob) <= 128000 and vault.transform(blob, False) == raw)
    tmp = None
    try:
        with NamedTemporaryFile(dir=data, prefix=".headlines-", suffix=".pending", delete=False) as h:
            tmp = Path(h.name)
            h.write(blob)
            h.flush()
            os.fsync(h.fileno())
        os.replace(tmp, dest)
    finally:
        if tmp:
            tmp.unlink(missing_ok=True)


def _query(terms):
    _check(type(terms) is list and 2 <= len(terms) <= 5)
    for item in terms:
        _check(sources.text(item, 60) and len(item) >= 2 and item == " ".join(item.split())
               and all(x.isalnum() or x in " .'-’&()" for x in item)
               and any(x.isalpha() for x in item))
    _check(len({s.casefold() for s in terms + ["cricket"]}) == len(terms) + 1)
    query = " AND ".join('"' + term + '"' for term in ["cricket", *terms])
    _check(len(query) <= 200)
    return query


def _identity(c, name, terms):
    row = c.execute("select meta, stamp from matches where id=? and status='Live'", (name,)).fetchone()
    _check(row and -2 <= time.time() - row["stamp"] <= 90)
    meta = json.loads(row["meta"])
    _check(conditions.identified(name, meta))
    teams = meta["name"].split(" vs ")
    _check(len(teams) == 2 and {s.casefold() for s in terms[:2]} == {s.casefold() for s in teams})
    return conditions.identity(name, meta)


def _fresh(routes):
    return {k:v for k,v in routes.items() if conditions.stamp(v["expires"]) > time.time()}


def status(data):
    """Safe for an authenticated owner. No queries, URLs, live IDs, policy text or secrets."""
    try:
        data = Path(data)
        pin, routes = _read(data)
        if not routes:
            return dict(enabled=False, count=0, state="Off", reason="GNews is off.")
        _check(pin == _credential(data)[1])
        active = len(_fresh(routes))
        if not active:
            return dict(enabled=False, count=0, state="Blocked", reason="GNews approvals have expired.")
        return dict(enabled=True, count=active, state="Ready",
                    reason="Approved locally. Only fresh matching live innings with available quota can run.")
    except Exception:
        return dict(enabled=False, count=0, state="Blocked",
                    reason="Check the protected GNews key and renew approval after any changes.")


def save(data, config):
    """Upsert a single key-bound fixture. Off without an ID clears all approvals."""
    data = Path(data)
    try:
        with LOCK:
            _check(type(config) is dict and type(config.get("enabled")) is bool)
            _check(data == core.DATA)
            if config["enabled"]:
                _check(set(config) == {"id", "terms", "rights_ref", "expires", "approved",
                                       "enabled", "no_overage"})
                _check(config["no_overage"] is True and config["approved"] is True)
                name, terms = config["id"], config["terms"]
                _check(sources.LIVE.fullmatch(name))
                query = _query(terms)
                key, pin = _credential(data)
                cfg = sources.policy(dict(config, plan="prepaid"))
                _check(key.casefold() not in (query + cfg["rights_ref"]).casefold()
                       and conditions.stamp(cfg["expires"]) > time.time())
                with core.db() as c:
                    cfg.update(terms=terms, identity=_identity(c, name, terms), revision=secrets.token_hex(16))
                old_pin, old = _read(data)
                routes = _fresh(old) if old_pin == pin else {}
                routes[name] = cfg
                _check(len(routes) <= MAX_FIXTURES)
            elif set(config) == {"enabled"}:
                pin, routes = None, {}
            else:
                _check(set(config) == {"enabled", "id"} and sources.LIVE.fullmatch(config["id"]))
                pin, routes = _read(data)
                routes.pop(config["id"], None)
            _write(data, pin, routes)
    except Exception:
        raise ValueError("Check the saved GNews key, prepaid permission, expiry, live ID and terms. Put both exact team names first and use up to 16 fixtures.") from None
    return status(data)


def _due(routes, result):
    """Serialize checks and cadence across manual and scheduled callers, including restarts."""
    with core.db() as c:
        c.execute("begin immediate")
        at = time.time()
        due = []
        for name, cfg in routes.items():
            try:
                if _identity(c, name, cfg["terms"]) != cfg["identity"]:
                    continue
            except (ValueError, TypeError, KeyError):
                continue
            result["eligible"] += 1
            last = c.execute("select attempted from ground_refresh where channel=?", ("gnews:"+name,)).fetchone()
            if last is None or at-last[0] >= INTERVAL:
                due.append((last[0] if last else 0, name))
        if not due:
            return None
        today = worker.day()
        if not worker.policy29.active():
            _check(c.execute("select count(*) from usage where day=? and host=?", (today, HOST)).fetchone()[0] < DAY_CAP)
            _check(worker.general_calls(c,today) < worker.setting(c))
        _check(worker.setting(c)>0)
        # A manual check cannot turn a scheduler tick into a burst.
        if not conditions.due(c, "gnews", 55, at):
            return None
        name = min(due)[1]
        _check(conditions.due(c, "gnews:"+name, INTERVAL, at))
        return name


def _article(item, terms, key):
    title, link = item["title"], item["url"]
    _check(type(title) is str and 1 <= len(title) <= 350 and title.isprintable()
           and "<" not in title and ">" not in title)
    normalized = " ".join(title.casefold().split())
    _check(all(re.search(r"(?<!\w)" + re.escape(t.casefold()) + r"(?!\w)", normalized)
               for t in ["cricket", *terms]))
    target = worker.endpoint(link)
    _check(worker.publisher_host(target.hostname) != HOST and not target.query and "?" not in link
           and "#" not in link and not target.hostname.endswith("." + HOST))
    # Reject simple transport, percent-encoded and HTML echoes before anything reaches SQLite.
    for field in (title, link):
        for _ in range(3):
            _check(key.casefold() not in unicodedata.normalize("NFKC", field).casefold())
            decoded = html.unescape(unquote(field))
            if decoded == field:
                break
            field = decoded
        else:
            raise ValueError
    published = dt.datetime.fromisoformat(item["publishedAt"])
    _check(published.utcoffset() is not None)
    return title, link, published


def run():
    """At most one approved search per tick. All errors are opaque outside this worker."""
    data = core.DATA
    stats = dict(attempted=0, inserted=0, eligible=0)
    try:
        pin, routes = _read(data)
        if not routes or not worker.enabled():
            return dict(stats, state="Off", status="Off")
        key, current = _credential(data)
        _check(pin == current)
        routes = _fresh(routes)
        _check(routes)
        name = _due(routes, stats)
        if name is None:
            return dict(stats, state="Checked", status="Checked")
        cfg = routes[name]

        def authorize():
            _check(not worker.offline() and _credential(data)[1] == pin)
            active, policies = _read(data)
            _check(active == pin and policies.get(name) == cfg and conditions.stamp(cfg["expires"]) > time.time())
            worker.permission(cfg, news=True)
            with core.db() as c:
                _check(worker.setting(c) > 0 and
                       (worker.policy29.active() or worker.general_calls(c,worker.day())
                       <= worker.setting(c)))
                _check(_identity(c, name, cfg["terms"]) == cfg["identity"])

        since = evidence.now() - dt.timedelta(hours=evidence.TTL["news"])
        query = urlencode({"q":_query(cfg["terms"]), "in":"title", "lang":"en", "max":10,
                           "sortby":"publishedAt", "from":since.isoformat().replace("+00:00","Z"),
                           "truncate":"content"})
        endpoint = worker.endpoint("https://" + HOST + "/api/v4/search?" + query)
        authorize()
        worker.reserve(HOST)
        stats["attempted"] = 1
        raw = worker.checked_get(endpoint, {"Accept":"application/json", "X-Api-Key":key},
                                 MAX_RESPONSE, authorize=authorize)
        authorize()
        payload = providers.loads(raw)
        items = payload["articles"]
        _check("errors" not in payload and "error" not in payload and type(items) is list and len(items) <= 10)
        for item in items:
            try:
                article = _article(item, cfg["terms"], key)
            except (ValueError, TypeError, KeyError, OverflowError):
                continue
            authorize()
            stats["inserted"] += int(evidence.store(data, name, "news", *article,
                                   "Unverified headline via GNews",provenance=("GNews",cfg)))
        return dict(stats, state="Checked", status="Checked")
    except Exception:
        # Neither exception strings nor untrusted provider fields may enter status or logs.
        return dict(stats, state="Blocked", status="Blocked")
