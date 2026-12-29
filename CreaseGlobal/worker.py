"""Scheduled retrieval from explicitly authorized sources. No billing or subscription functions."""
from contextlib import closing,contextmanager
import datetime as dt
import hashlib
import http.client
import ipaddress
import json
import os
import re
import socket
import sqlite3
import ssl
import threading
import time
from urllib.parse import urlsplit

import core
import conditions
import discovery
import evidence
import providers
import vault

PROVIDER_INTERVAL = 15
RESEARCH_INTERVAL = 1800
DISCOVERY_INTERVAL = 60
CHANNELS = {"api.sportradar.com":threading.Lock(), "cricket.sportmonks.com":threading.Lock(),
            "opencricketapi.com":threading.Lock()}
NEXT_REQUEST = {}
WEATHER = "api.open-meteo.com"
CUSTOMER_WEATHER = "customer-api.open-meteo.com"
HOST = re.compile(r"(?=.{1,253}$)[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)*")


def day():
    return dt.datetime.now(dt.timezone.utc).date().isoformat()


def offline():
    return os.getenv("CREASE_OFFLINE") == "1" or (core.DATA/"restore-review.pending").exists()


import policy29
def setting(c):
    limit=c.execute("select value from settings where key='daily_requests'").fetchone()[0]
    if limit:return limit
    # A never-configured shared budget used to be zero. A recorded owner stop stays zero.
    import channels44
    if not (core.DATA/'channels44.dpapi').exists():return 0
    if c.execute("select 1 from beta_events where event in ('configure limit','newsWeather limits') limit 1").fetchone():return 0
    return sum((v.get('day') or 0) for k,v in channels44.settings().get('allowances',{}).items()
               if k.startswith('api_') and k!='api_sportmonks')


_manual=threading.local()

@contextmanager
def free_probe(host):
    """One owner click may make one free request on its own thread. Never start polling."""
    if offline() or getattr(_manual,'host',None):raise ValueError()
    import rss_live
    if host not in {WEATHER,"generativelanguage.googleapis.com",*(urlsplit(r["url"]).hostname for r in rss_live.SOURCES.values())}:
        raise ValueError()
    _manual.host=host
    _manual.spent=False
    try:yield
    finally:_manual.host=None

def enabled():
    if offline():
        return False
    with core.db() as c:
        return setting(c) > 0


def usage(c):
    row = c.execute("select count(*),coalesce(sum(micros),0) from usage where day=?", (day(),)).fetchone()
    return dict(calls=row[0], estimated_usd=row[1]/1_000_000,
                configured=sum(1 for _ in (core.DATA/"sources").glob("*.json")))


def general_calls(c,today=None):
    """Keep fixed, zero-rate trial traffic separate from existing daily approvals."""
    today=today or day()
    total=c.execute("select count(*) from usage where day=?",(today,)).fetchone()[0]
    scoped=0
    for table in ('major_quota','radar_trial_quota','gemini_quota22'):
        if c.execute("select 1 from sqlite_master where type='table' and name=?",(table,)).fetchone():
            expr='count(*)' if table=='gemini_quota22' else 'coalesce(sum(n),0)'
            scoped+=c.execute(f"select {expr} from {table} where day=?",(today,)).fetchone()[0]
    return total-scoped if 0<=scoped<=total else total


def reserve(host, micros=0):
    """Legacy explicit accounting only. Automatic callers cannot set a charge."""
    import channels44
    if isinstance(host,str) and host in channels44.HOSTS:
        core.require(not channels44.paused('api_'+channels44.HOSTS[host]),'Connection paused by owner')
    if isinstance(host,str) and host in channels44.HOSTS:
        core.require(channels44.due('api_'+channels44.HOSTS[host],preview=True),'Connection held or allowance reached')
    core.require(type(micros) is int and 0 <= micros <= 100_000_000)
    core.require(isinstance(host,str) and HOST.fullmatch(host))
    with core.db() as c:
        c.execute("begin immediate")
        today = day()
        count = general_calls(c,today)
        manual=getattr(_manual,'host',None)
        if manual:
            if offline() or manual!=host or micros or getattr(_manual,'spent',False):raise ValueError()
            _manual.spent=True
            import live_costs
            service=live_costs.HOSTS.get(host,'headlines')
            cost=live_costs.budget(c,core.DATA,time.time())
            if next(v for v in cost['services'] if v['key']==service)['per_thousand']!=0:raise ValueError()
        import rss_live
        provider_mode=policy29.active() and (setting(c)>0 or manual==host)
        if not provider_mode and count >= (setting(c) or (6 if manual else 0)):
            raise ValueError("Daily limit reached")
        import live_costs
        live_costs.reserve(c,core.DATA,host,time.time())
        c.execute("insert into usage values(?,?,?,?)", (today,host,micros,time.time()))


def endpoint(url):
    u = urlsplit(evidence.public_url(url))
    core.require(u.port in (None,443) and not u.fragment and url.isascii()
                 and not any(ord(ch) < 33 or ord(ch)==127 for ch in url)
                 and HOST.fullmatch(u.hostname) and u.netloc.lower() in (u.hostname,u.hostname+":443"),
                 "Expected HTTPS host")
    return u


def addresses(host):
    import channels44
    if host in channels44.HOSTS:
        core.require(not channels44.paused('api_'+channels44.HOSTS[host]),'Connection paused by owner')
    records = socket.getaddrinfo(host,443,type=socket.SOCK_STREAM)
    core.require(records, "Unresolved host")
    ips = []
    for row in records:
        addr = ipaddress.ip_address(row[4][0])
        core.require(addr.is_global and not addr.is_multicast and not addr.is_unspecified
                     and not (addr.version==6 and (addr.ipv4_mapped or addr.teredo or addr.sixtofour
                                                    or addr.scope_id or addr in ipaddress.ip_network("64:ff9b::/96")))
                     and not addr.is_reserved and not addr.is_link_local and not addr.is_loopback,
                     "Unroutable address")
        ips.append(str(addr))
    return ips


def external(url):
    host = endpoint(url).hostname
    addresses(host)
    return host


class DirectTLS(http.client.HTTPConnection):
    """Use only a previously checked address. Authenticate TLS against the exact DNS name."""
    default_port = 443

    def _outcome(self,status,retry=None):
        if self.channel:
            import collector34,channels44
            collector34.transport(self.channel,status,retry)
            channels44.observed(self.channel,'HTTP success' if 200<=status<300 or status==304 else 'HTTP failure')

    def request(self,*args,**kwargs):
        import channels44
        self.channel='api_'+channels44.HOSTS[self.host] if self.host in channels44.HOSTS else None
        if self.channel:
            core.require(channels44.due(self.channel),'Connection paused or owner limit reached')
        try:return super().request(*args,**kwargs)
        except Exception:
            self._outcome(0)
            raise

    def getresponse(self,*args,**kwargs):
        import channels44
        try:res=super().getresponse(*args,**kwargs)
        except Exception:
            self._outcome(0)
            raise
        self._outcome(res.status,res.getheader('Retry-After'))
        if self.channel:
            import collector34
            remaining=res.getheader('X-RateLimit-Remaining') or res.getheader('X-Quota-Remaining')
            collector34.measured(self.channel[4:],responses=1,unchanged=int(res.status==304),
                  remaining=int(remaining) if isinstance(remaining,str) and re.fullmatch('[0-9]{1,12}',remaining) else None)
        return res

    def __init__(self, host, ip):
        super().__init__(host, port=443, timeout=8)
        self.ip = ip

    def connect(self):
        ctx = ssl.create_default_context()
        sock = socket.create_connection((self.ip,443), timeout=self.timeout)
        try:
            self.sock = ctx.wrap_socket(sock, server_hostname=self.host)
        except BaseException:
            sock.close()
            raise


def free_get(u, headers, maximum):
    core.require(not offline(), "Offline")
    reserve(u.hostname)
    return checked_get(u, headers, maximum)


class FeedBody(bytes):
    """Conditional RSS metadata. No response headers except short, validated validators escape."""
    def __new__(cls,data,res=None):
        b=super().__new__(cls,data)
        b.unchanged=False;b.validators={}
        if res is not None:
            b.unchanged=res.status==304
            for name,pattern in [('ETag',r'(?:W/)?"[!-~]{1,128}"'),('Last-Modified',r'[A-Za-z]{3}, [0-9]{2} [A-Za-z]{3} [0-9]{4} [0-9:]{8} GMT')]:
                val=res.getheader(name)
                if type(val)==str and re.fullmatch(pattern,val):b.validators[name]=val
        return b

def checked_get(u, headers, maximum, authorize=None):
    """Merge overlapping volatile reads. Each consumer must still pass its own permission check."""
    import collector34,channels44
    if u.hostname in CHANNELS or u.hostname=='api.telegram.org':
        return _checked_get(u,headers,maximum,authorize)
    core.require(not offline(),'Offline')
    if authorize is not None:authorize()
    provider=channels44.HOSTS.get(u.hostname,'licensed_news')
    raw=collector34.shared(provider,[u.geturl(),headers,maximum],
            lambda:_checked_get(u,headers,maximum,authorize))
    if authorize is not None:authorize()
    return raw

def _checked_get(u, headers, maximum, authorize=None):
    """HTTPS after a caller reserves a daily slot. Use one checked DNS result for this connection."""
    core.require(not offline(), "Offline")
    ip = addresses(u.hostname)[0]
    path = (u.path or "/") + ("?"+u.query if u.query else "")
    with closing(DirectTLS(u.hostname,ip)) as conn:
        core.require(not offline(), "Offline")
        if u.hostname in CHANNELS:
            providers.check_request(u.geturl(),headers)
        if authorize is not None:
            authorize()
        conn.request("GET", path, headers=headers)
        with conn.getresponse() as res:
            import channels44,collector34
            provider=channels44.HOSTS.get(u.hostname)
            rss=provider in ('cricinfo','akashvani','bbc','hindustan') and headers.get('Accept','').startswith('application/rss+xml')
            if rss and res.status==304 and ('If-None-Match' in headers or 'If-Modified-Since' in headers):
                return FeedBody(b'',res)
            if u.hostname in CHANNELS and res.status in (401,403,429,503):
                wait=res.getheader("Retry-After","")
                delay=int(wait) if wait.isascii() and wait.isdigit() and len(wait)<=8 else 300
                NEXT_REQUEST[u.hostname]=time.monotonic()+max(60,delay)
            core.require(res.status == 200 and res.getheader("Content-Encoding","identity")=="identity",
                         "Unusable response")
            length = res.getheader("Content-Length")
            transfer = res.getheader("Transfer-Encoding")
            core.require(transfer is None or (length is None and transfer.lower()=="chunked"),"Framing")
            if length is not None:
                core.require(length.isdigit() and 0<int(length)<=maximum, "Size")
            raw = res.read(maximum+1)
            core.require(0<len(raw)<=maximum and (length is None or len(raw)==int(length)), "Size")
            if provider:collector34.measured(provider,size=len(raw))
            return FeedBody(raw,res) if rss else raw


def provider_request(url, headers):
    import collector34,channels44
    u=endpoint(url)
    core.require(u.hostname in CHANNELS and not offline())
    # A standalone caller without a policy can never consume an approved result.
    if providers.AUTHORITY.get() is None:return _provider_request(url,headers)
    providers.check_request(url,headers)
    result=collector34.shared(channels44.HOSTS[u.hostname],[url,headers],lambda:_provider_request(url,headers))
    providers.check_request(url,headers)
    return result

def _provider_request(url, headers):
    """Restrict polling to five JSON routes. Never forward cookies, redirects or arbitrary URLs."""
    try:
        u = endpoint(url)
        core.require(headers.get("Accept")=="application/json" and not offline())
        day_pattern=r"[0-9]{4}-[0-9]{2}-[0-9]{2}"
        token=r"[a-zA-Z0-9._~-]{8,512}"
        if u.hostname == "api.sportradar.com":
            core.require(set(headers)=={"Accept","x-api-key"} and not u.query
                         and re.fullmatch(token,headers["x-api-key"])
                         and re.fullmatch(r"/cricket-[tp]2/en/(?:matches/sr:match:[1-9][0-9]{0,14}/timeline"
                                          r"|schedules/"+day_pattern+r"/schedule)\.json",u.path))
        elif u.hostname == "cricket.sportmonks.com":
            detail=(re.fullmatch(r"/api/v2\.0/fixtures/[1-9][0-9]{0,16}",u.path)
                    and re.fullmatch(r"include=runs,balls\.score&api_token="+token,u.query))
            fixtures=(u.path=="/api/v2.0/fixtures" and re.fullmatch(
                r"include=localteam,visitorteam,league,venue&filter%5Bstarts_between%5D="+day_pattern+r","+
                day_pattern+r"&page=(?:[1-9]|1[0-9]|20)&api_token="+token,u.query))
            core.require(set(headers)=={"Accept"} and (detail or fixtures))
        elif u.hostname == "opencricketapi.com":
            window=re.fullmatch(r"from=("+day_pattern+r")&to=("+day_pattern+r")",u.query)
            core.require(u.path=="/v1/fixtures" and window and set(headers)=={"Accept","Authorization"}
                         and re.fullmatch("Bearer "+providers.OPENCRICKET_TOKEN,headers["Authorization"]))
            first,last=(dt.date.fromisoformat(d) for d in window.groups())
            core.require(0<=(last-first).days<=13)
        else:
            raise ValueError("Host")
        with CHANNELS[u.hostname]:
            # One worker per installation. Pace schedules and deliveries together, including failures.
            pause=NEXT_REQUEST.get(u.hostname,0)-time.monotonic()
            core.require(pause<=1.1,"Provider cooling down")
            if pause>0:
                time.sleep(pause)
            try:
                return free_get(u,headers,providers.MAX_BYTES)
            finally:
                NEXT_REQUEST[u.hostname]=max(NEXT_REQUEST.get(u.hostname,0),time.monotonic()+1.05)
    except Exception:
        raise ValueError("Provider request denied or failed") from None


def permission(cfg, *, news=False, customer_weather=False):
    prepaid=((news or customer_weather) and cfg.get("free") is False and cfg.get("prepaid") is True
             and cfg.get("owner_approved") is True and cfg.get("no_overage") is True)
    core.require((cfg.get("free") is True or prepaid) and type(cfg.get("cost_usd_micros")) is int
                 and cfg["cost_usd_micros"]==0 and isinstance(cfg.get("rights_ref"),str)
                 and cfg["rights_ref"].strip() and dt.datetime.fromisoformat(cfg["expires"]) > evidence.now(),
                 "No valid entitlement")


def read_config(path):
    core.require(not path.is_symlink() and not path.is_junction() and path.is_file() and path.stat().st_size<=256_000)
    return providers.loads(path.read_bytes())


def publisher_host(host):
    """Syntax check without DNS. The socket gateway checks every resolved IP before connection."""
    core.require(type(host) is str and HOST.fullmatch(host) and
                 re.fullmatch("[a-z]{2,63}",host.split(".")[-1]) and "." in host and
                 not host.endswith((".local",".internal",".localhost",".home.arpa",".onion",".invalid")) and
                 host not in CHANNELS and host not in (WEATHER,CUSTOMER_WEATHER),"Publisher domain required")
    return host


def approve_news(url, cfg):
    permission(cfg,news=True)
    u = endpoint(url)
    allowed = cfg.get("allowed_hosts")
    core.require(cfg.get("licensed") is True and url == cfg["url"] and isinstance(allowed,list)
                 and publisher_host(u.hostname) in allowed and not u.query and "?" not in url and "#" not in url,
                 "Source denied")
    return u


def news_request(url, cfg, policy_file):
    try:
        u = approve_news(url,cfg)
        def current():
            core.require(not policy_file.parent.is_symlink() and not policy_file.parent.is_junction()
                         and read_config(policy_file)==cfg and enabled())
            approve_news(url,cfg)
        current()
        reserve(u.hostname)
        return checked_get(u,{"Accept":"application/rss+xml, application/xml, text/xml"},
                           1_000_000,authorize=current).decode("utf-8-sig")
    except Exception:
        raise ValueError("News request denied or failed") from None


def run():
    """Read-only preflight of all active definitions before evidence.batch shares its URL cache."""
    if not enabled():
        return {"status":"Off"}
    folder = core.DATA/"sources"
    try:
        core.require(not folder.is_symlink() and not folder.is_junction())
        approved={}
        for path in sorted(folder.glob("*.json"))[:100]:
            cfg = read_config(path)
            if cfg.get("licensed") is True:
                approve_news(cfg["url"],cfg)
                evidence.news_details(cfg)
                approved[conditions.digest(cfg)]=path
        def request(url,cfg):
            return news_request(url,cfg,approved[conditions.digest(cfg)])
        result = evidence.batch(core.DATA,request)
        # Neither filenames nor exception text should leave the worker.
        result["errors"] = ["Rejected"]*len(result["errors"])
        result["status"] = "Partial" if result["errors"] else ("Checked" if result["sources"] else "Off")
        return result
    except Exception:
        return {"status":"Blocked","errors":["Check approved news definitions"]}


def weather_host(cfg):
    """A prepaid weather account must be explicitly routed to the customer API."""
    if cfg.get("customer_api") is True:
        permission(cfg,customer_weather=True)
        core.require(cfg.get("free") is False and cfg.get("noncommercial") is False
                     and cfg.get("licensed") is True,"Check customer weather permissions")
        return CUSTOMER_WEATHER
    permission(cfg)
    core.require(cfg.get("customer_api",False) is False and cfg.get("noncommercial") is True)
    return WEATHER


def weather_credential(data):
    folder=data/"providers"
    path=folder/"openmeteo.dpapi"
    core.require(not folder.is_symlink() and not folder.is_junction() and path.is_file()
                 and not path.is_symlink() and not path.is_junction() and path.stat().st_nlink==1
                 and 0<path.stat().st_size<=16384)
    raw=path.read_bytes()
    key=vault.transform(raw,False).decode("ascii")
    core.require(type(key) is str and re.fullmatch(r"[a-zA-Z0-9._~-]{8,512}",key))
    return key,hashlib.sha256(raw).hexdigest()


def weather_key(data,cfg):
    key,pin=weather_credential(data)
    core.require(cfg.get("key_pin")==pin,"Reapprove changed customer weather key")
    return key


def weather_policy(cfg):
    host=weather_host(cfg)
    interval=cfg.get("interval_minutes",30)
    core.require(type(interval) is int and 15<=interval<=180)
    fixtures=cfg["fixtures"]
    core.require(type(fixtures) is dict and 1<=len(fixtures)<=32)
    core.require(type(cfg.get("model_use",True)) is bool)
    return host,interval,fixtures


def weather_mapping(key,mapping):
    core.require(re.fullmatch(r"live-[a-z0-9_-]{1,48}",key) and mapping["verified"] is True)
    conditions.label(mapping["venue"])
    lat,lon=mapping["lat"],mapping["lon"]
    core.require(type(lat) in (float,int) and type(lon) in (float,int)
                 and -90<=lat<=90 and -180<=lon<=180)
    return lat,lon


def live_weather():
    """Only verified coordinates for a currently fresh, explicitly mapped live stadium."""
    import meteo_live
    return meteo_live.collect()


def live_providers():
    if (core.DATA/'observations26.db').exists():
        import observation26
        try:observation26.cleanup(core.DATA,time.time())
        except (ValueError,OSError,sqlite3.Error):
            # Observation expiry never suspends the live score worker.
            import logging
            logging.warning('Observation expiry maintenance failed')
    if not enabled():
        return {"status":"Off"}
    result = providers.poll(core.DATA,provider_request)
    # Expose aggregate health and counts only. No raw exception, request or fixture identifiers.
    return dict(status=result["status"], configured=result["configured"],
                published=result["published"], errors=["Rejected"]*len(result["errors"]))


def upcoming():
    if not enabled():
        return {"status":"Off"}
    return discovery.poll(core.DATA,provider_request)


def condition_bulletins():
    if offline():
        return {"status":"Off"}
    return conditions.collect(core.DATA)


def update(health, name, action):
    try:
        result = action()
    except Exception:
        result = {"status":"Blocked","errors":["Worker unavailable"]}
    health.update({name:result, name+"_checked":time.time()})


def periodic(health, stop, interval, actions, initial_delay=0):
    """Never overlap calls within one channel or replay missed ticks in a burst."""
    if initial_delay and stop.wait(initial_delay):return
    while not stop.is_set() and not offline():
        start = time.monotonic()
        for name,action in actions:
            if stop.is_set() or offline():
                return
            import channels44
            if not channels44.due(name):
                health[name] = {'status':'Held or limited'}
                continue
            update(health,name,action)
            result = health.get(name)
            state = result.get('status') if isinstance(result,dict) else None
            channels44.observed(name,state)
        stop.wait(max(1, interval-(time.monotonic()-start)))


def monitor(health, stop=None):
    stop = stop if stop is not None else threading.Event()
    if offline():
        for name in ("providers","discovery","weather","conditions","research"):
            update(health,name,lambda:{"status":"Off"})
        return
    # Blocking publisher or weather operations cannot queue ahead of the delivery poller.
    import gnews,news_intel,news_weather,rss_live
    import major_live
    workers=[]
    def start_channel(name,interval,actions,initial_delay=0):
        t=threading.Thread(target=periodic,daemon=True,name=name,args=(health,stop,interval,actions,initial_delay))
        t.start()
        workers.append(t)
    last_grid=[0.]
    def major_context_worker():
        import major_context,intel38
        # Check the local event outbox cheaply. Empty ticks must not create upstream work.
        if time.monotonic()<last_grid[0]:
            with core.db() as c:
                if not intel38.enabled(c) or not c.execute("select 1 from cg_ext_intel38 where id like 'due:%' and v_end>? limit 1",(time.time(),)).fetchone():
                    return {'status':'Idle'}
        last_grid[0]=time.monotonic()+180
        try:return major_context.refresh()
        finally:intel38.tick()
    try:
        major=threading.Thread(target=major_live.monitor,daemon=True,name="CreaseMajor",args=(stop,))
        major.start()
        workers.append(major)
        import incremental31
        intake=threading.Thread(target=incremental31.monitor,daemon=True,name="CreasePrimaryResearch",args=(stop,))
        intake.start()
        workers.append(intake)
        import commentary32,players33,research34,intake31
        if (core.DATA/'server35.flag').exists():
            import open_match43,match_weather49,style50
            threading.Thread(name='BrandMedia50',target=style50.warm,daemon=True).start()
            import rz_collector66
            rz_collector66.start(stop)
            start_channel("CreaseStadiumWeather",180,(("weather49",match_weather49.tick),),initial_delay=36)
            start_channel("CreaseCalendar",600,(("calendar43",open_match43.tick),),initial_delay=20)
        start_channel("CreaseOutcomes",15,(("outcomes34",intake31.auto_score),))
        import util35,evolution35,sources35,context35,deep36
        import match60
        start_channel("CreaseUtilization",30,(("util35",util35.tick),("prematch60",match60.tick)))
        import manager35,auto37,relay38,offsite38,meta42
        start_channel("CreaseRelay",60,(("relay38",relay38.tick),),initial_delay=12)
        start_channel("CreaseOffsite",900,(("offsite38",offsite38.tick),),initial_delay=90)
        start_channel("CreasePairedSync",300,(("paired_sync",manager35.sync_tick),))
        start_channel("CreaseMemory",180,(("meta42",meta42.monitor),("memory37",auto37.wake)),initial_delay=45)
        if not (core.DATA/'server35.flag').exists():
            start_channel("CreaseForm",3600,(("form34",research34.tick),("evolution35",evolution35.tick),("licensed35",context35.run),("deep36",deep36.tick)))
            start_channel("CreasePlayers",3600,(("players",lambda:dict(status='OK',added=players33.update(100)[0])),))
            start_channel("CreaseCommentary",300,(("commentary",commentary32.run),))
        import research24,radar27
        start_channel("CreaseTrialFieldChecks",300,(("trial_fields",radar27.tick),("trial_history",sources35.trial_tick)))
        start_channel("CreaseMajorContext",20,(("major_context",major_context_worker),))
        start_channel("CreaseLocalTopics",180,(("local_topics",research24.run),))
        def pitch_worker():
            import pitch18
            return pitch18.tick()
        start_channel("CreasePublicNews",60,(("public_rss",rss_live.run),("gemini",news_weather.run),("pitch",pitch_worker)))
        start_channel("CreaseIntelligence",180,(("intel",news_intel.run),))
        start_channel("CreaseHeadlines",60,(("gnews",gnews.run),))
        start_channel("CreaseEvidence",RESEARCH_INTERVAL,(("research",run),))
        start_channel("CreaseWeather",60,(("weather",live_weather),))
        start_channel("CreaseBulletins",15,(("conditions",condition_bulletins),))
        start_channel("CreaseSchedules",DISCOVERY_INTERVAL,(("discovery",upcoming),))
        periodic(health,stop,PROVIDER_INTERVAL,(("providers",live_providers),))
    finally:
        stop.set()
        # Allow in-flight SQLite operations to close before the profile is released.
        deadline=time.monotonic()+5
        for t in workers:t.join(max(0,deadline-time.monotonic()))
