"""Display-only, private Major trial conditions. No inference, billing, credential or feed writes."""
from collections import defaultdict
from datetime import datetime, timezone
from http.client import HTTPException
import json
import math
import sqlite3
import threading
import time

import conditions
import core
import live_costs
import major_http as net
import meteo_live as met
import news_labels
import rss_live as rss
import worker

INTERVAL = 3600
DAY_MAX = 96
LOCK = threading.Lock()
# Wikidata Q1354676, 15°18'6.8"N, 61°23'3.1"W. Fixed venue, never city geocoding.
WINDSOR = dict(venue='Windsor Park, Roseau, Dominica',lat=15.301889,lon=-61.384194,
               source='https://www.wikidata.org/wiki/Q1354676')
# Exact Sportmonks Cricket v2 /venues records checked 16 Dec 2026. The two spaces
# in Jolimont are intentional. A changed record requires fresh confirmation.
ALIASES = {
    # MR47: exact venue tuple observed in the licensed fixture summary. Wikidata Q3045283.
    (98,'Newlands','Cape Town',146): (dict(venue='Newlands, Cape Town',lat=-33.973700,lon=18.468933,
        source='https://www.wikidata.org/wiki/Q3045283'),('South Africa',)),
    (105,'Boland Park','Paarl',146): (dict(venue='Boland Park, Paarl',lat=-33.741281,lon=18.998247,
        source='https://www.wikidata.org/wiki/Q4938914'),('South Africa',)),
    (12,'Manuka Oval','Manuka,  Canberra, Australian Capital Territory',98): (dict(venue='Manuka Oval, Canberra',lat=-35.318111,lon=149.134694,
        source='https://www.wikidata.org/wiki/Q1891865'),('Australia',)),
    (14,'Bellerive Oval','Bellerive, Hobart, Tasmania',98): (dict(venue='Bellerive Oval, Hobart',lat=-42.877222,lon=147.373611,
        source='https://www.wikidata.org/wiki/Q1134044'),('Australia',)),
    (116,'Windsor Park','Roseau',380155): (WINDSOR,('Dominica',)),
    (46,'Wankhede Stadium','Mumbai',153732): (met.CATALOG['Wankhede Stadium, Mumbai'],('India',)),
    (64,'Eden Gardens','Kolkata',153732): (met.CATALOG['Eden Gardens, Kolkata'],('India',)),
    (34,"Lord's",'London',462): (met.CATALOG["Lord's"],('England','United Kingdom')),
    (11,'Melbourne Cricket Ground','Jolimont,  Melbourne, Victoria',98):
        (met.CATALOG['Melbourne Cricket Ground'],('Australia',))}
ERRORS = (sqlite3.Error,OSError,HTTPException,KeyError,ValueError,TypeError,IndexError,OverflowError,AttributeError)


def _venue_record(name,city,cid):
    record=None
    location=' '.join(city.split())
    if cid==98 and name=='Junction Oval' and location in ('Melbourne','Melbourne, Victoria','St Kilda','St Kilda, Melbourne','St Kilda, Victoria','St Kilda, Melbourne, Victoria','St. Kilda, Melbourne, Victoria','St. Kilda, Victoria'):
        record=(dict(venue='Junction Oval, Melbourne',lat=-37.85583,lon=144.98,
            source='https://en.wikipedia.org/wiki/Junction_Oval'),('Australia',))
    if cid==98 and name=='Sydney Cricket Ground' and location in ('Sydney','Sydney, New South Wales','Moore Park, Sydney, New South Wales'):
        record=(dict(venue='Sydney Cricket Ground',lat=-33.89167,lon=151.22472,
            source='https://en.wikipedia.org/wiki/Sydney_Cricket_Ground'),('Australia',))
    if cid==153732 and name=='Barabati Stadium' and city in ('Cuttack','Cuttack, Orissa','Cuttack, Odisha'):
        record=(dict(venue='Barabati Stadium, Cuttack',lat=20.48111,lon=85.86861,
            source='https://en.wikipedia.org/wiki/Barabati_Stadium'),('India',))
    if cid==98 and name in ('Simonds Stadium','GMHBA Stadium','Kardinia Park') and city in ('Geelong','Geelong, Victoria','South Geelong, Victoria'):
        record=(dict(venue='Kardinia Park, Geelong',lat=-38.15806,lon=144.35472,
            source='https://en.wikipedia.org/wiki/Kardinia_Park_(stadium)'),('Australia',))
    return record


def site(f):
    """Return an independently fixed stadium only on an unambiguous provider identity."""
    vid,cid = f.get('venue_id'),f.get('country_id')
    name,city = f.get('venue'),f.get('city')
    if type(vid) is not int or type(cid) is not int or type(name) is not str or type(city) is not str:
        return None
    record = ALIASES.get((vid,name,city,cid))
    if not record and vid>0 and not any(key[0]==vid for key in ALIASES):
        record=_venue_record(name,city,cid)
    if not record or (f.get('country') and f['country'] not in record[1]):
        return None
    return dict(record[0])


def _time(t):
    return datetime.fromtimestamp(t,timezone.utc).strftime('%Y-%m-%d %H:%M UTC')


def _recent(f,now):
    start,at = f.get('start'),f.get('received')
    sides = f.get('teams')
    days = 7 if f.get('format') in ('Test','First-class') else 1
    return bool(f.get('status')=='Live' and f.get('source')=='Sportmonks'
        and all(type(x) in (int,float) and math.isfinite(x) and x>0 for x in (start,at,now))
        and 0<=now-at<90 and 0<=now-start<days*86400
        and f.get('date')==datetime.fromtimestamp(start,timezone.utc).date().isoformat()
        and type(sides) is list and len(sides)==2 and all(type(s) is str and s for s in sides)
        and sides[0].casefold()!=sides[1].casefold() and ' vs '.join(sides)==f.get('title'))


def _identity(f):
    return [f.get(k) for k in ('id','venue_id','venue','city','country_id','country','start','teams','league_id','format','date')]


def _active(c,f,now,pin):
    """Recheck the current cache entry and permission, even after network return."""
    net.exact(pin and not worker.offline() and net.pin(core.DATA)==pin and now<net.deadline())
    cfg = c.execute("select enabled,pin,until,last_live from major_ctl where k=1").fetchone()
    net.exact(cfg and cfg[0] and cfg[1]==pin and now<cfg[2] and cfg[3] and 0<=now-cfg[3]<90)
    current = c.execute("select detail,received from major_fixtures where id=? and status='Live'",(f['id'],)).fetchone()
    net.exact(current and current[0])
    active = json.loads(current[0])
    import major_match
    net.exact(major_match.witnessed(cfg[3],current[1],active.get('detail_receipt'),now))
    net.exact(current[1]==active.get('received') and _recent(active,now) and _identity(f)==_identity(active))
    return active


def _location(station,pin):
    loc = met._loc(station,worker.WEATHER)
    return 'major-'+loc,conditions.digest(['major-private-weather-v1',pin,station,net.deadline()])


def _weather_scope(c,now,pin):
    # A valid stored fixture grant is still necessary. Weather dispatch has
    # its own accounting and must never consult cricket HTTP cooldowns.
    import channels44
    cfg=c.execute('select enabled,pin,until from major_ctl where k=1').fetchone()
    net.exact(cfg and cfg[0] and pin and cfg[1]==pin==net.pin(core.DATA)
        and now<min(net.deadline(c=c),cfg[2]) and not worker.offline()
        and not channels44.paused('weather') and not channels44.paused('api_openmeteo')
        and not c.execute('select paused from live_controls').fetchone()[0])
    shared=worker.setting(c)
    if shared and not worker.policy29.active() and not net.scoped(c):
        net.exact(worker.general_calls(c)<shared,'Shared daily allowance exhausted')
    net.exact(live_costs.budget(c,core.DATA,now)['level'] not in ('Review','Stop'))

def _fixture25(c,f,now,pin):
    if f.get('status')!='Upcoming':return _active(c,f,now,pin)
    _weather_scope(c,now,pin)
    row=c.execute("select summary,received from major_fixtures where id=? and status='Upcoming'",(f['id'],)).fetchone()
    net.exact(row and row[1]==f['received'] and 0<=now-row[1]<86400 and json.loads(row[0])==f)
    import intel38
    net.exact(f['provider_status']=='NS' and 0<f['start']-now<=(172800 if intel38.enabled(c) else 21600) and site(f)
        and f['date']==datetime.fromtimestamp(f['start'],timezone.utc).date().isoformat()
        and len(f['teams'])==2 and len(set(f['teams']))==2 and ' vs '.join(f['teams'])==f['title'])
    net.exact(not c.execute('select paused from live_controls').fetchone()[0])
    return f

def upcoming25(c,now):
    import intel38
    return c.execute("select summary from major_fixtures where status='Upcoming' and start>? and start<=? and received between ? and ? order by start",
                     (now,now+(172800 if intel38.enabled(c) else 21600),now-86400,now)).fetchall()

def _validate_weather(c,f,now,pin,calendar):
    if not calendar:return _fixture25(c,f,now,pin)
    import stadium53
    _weather_scope(c,now,pin)
    net.exact(f in stadium53.calendar(c,now))

def _reserve(f,station,pin,calendar=False):
    with core.db() as c:
        c.execute('begin immediate')
        now = time.time()
        _weather_scope(c,now,pin)
        _validate_weather(c,f,now,pin,calendar)
        b = live_costs.budget(c,core.DATA,now)
        net.exact(not any(s['per_thousand'] for s in b['services'] if s['key']=='openmeteo'))
        count = c.execute('select count(*) from usage where day=? and host=?',(worker.day(),worker.WEATHER)).fetchone()[0]
        net.exact(worker.policy29.active() or count<DAY_MAX)
        # Coordinate with the existing weather worker; segregate the cache by permission.
        wait=INTERVAL
        if not calendar:
            import context39
            # Drain satisfied requests without overriding the hourly limit.
            context39.grid_interval(c,f,now,INTERVAL)
        # Inspect local state only. Short backoff after an unsuccessful call can recover missing grids.
        # Even a changed toss or another match here must not refetch a fresh grid.
        key,scope=_location(station,pin)
        last,sample,error=met._stored(c,key,scope)
        if last and sample and not error and last<=sample.get('received',0)<=now:
            if now-last<INTERVAL:return None
        if not last or error or not sample or now-last>=INTERVAL+300:
            wait=min(wait,900)
        if not conditions.due(c,'weather:'+met._loc(station,worker.WEATHER),wait,now):
            return None
        live_costs.reserve(c,core.DATA,worker.WEATHER,now)
        net.track(c,worker.WEATHER,now)
        return now


def refresh():
    """Bounded to the owner-enabled private trial. No global scheduler or paid route."""
    stats = dict(requests=0,fresh=0,blocked=0)
    if worker.offline() or not LOCK.acquire(False):
        return stats
    try:
        pin = net.pin(core.DATA)
        with core.db() as c:
            now = time.time()
            _weather_scope(c,now,pin)
            rows = c.execute("""select detail from major_fixtures where status='Live'
                and detail is not null and received between ? and ? order by received desc limit 64""",
                (now-90,now)).fetchall()
            rows.extend(upcoming25(c,now))
            import stadium53
            jobs=[(raw,None) for raw, in rows]
            try:jobs.extend((None,f) for f in stadium53.calendar(c,now))
            except ERRORS:stats['blocked']+=1
        queued=set();due=[]
        for raw,f in jobs:
            if len(due)>=4:break
            try:
                calendar=raw is None
                if calendar:station=stadium53.open_station(f)
                else:
                    f = json.loads(raw)
                    station = site(f)
                    if f.get('status')!='Upcoming' and not _recent(f,now):continue
                if not station:continue
                key,scope = _location(station,pin)
                if key in queued:continue
                attempted = _reserve(f,station,pin,calendar)
                queued.add(key)
                if attempted is None:
                    continue
                due.append((f,station,key,scope,attempted,calendar))
            except ERRORS:
                stats['blocked']+=1
        if due:
            def check_one(item):
                fixture,_,_,_,_,is_open=item
                with core.db() as c:
                    _validate_weather(c,fixture,time.time(),pin,is_open)
                    b=live_costs.budget(c,core.DATA,time.time())
                    net.exact(b['level'] not in ('Review','Stop') and
                              not any(s['per_thousand'] for s in b['services'] if s['key']=='openmeteo'))
            group=[]
            for item in due:
                try:check_one(item);group.append(item)
                except ERRORS:stats['blocked']+=1
            if not group:return stats
            def check():
                for item in group:check_one(item)
            # Each site still consumes its own quota reservation. Never debit a multi-grid
            # request as one provider unit or retry the whole batch as individual requests.
            stats['requests']=1
            try:
                if len(group)==1:samples=[met._get(group[0][1],check,strict=True)]
                else:
                    stats['locationsReserved']=len(due)
                    samples=met._batch([item[1] for item in group],check)
            except ERRORS:
                stats['blocked']+=len(group)
                return stats
            for item,sample in zip(group,samples,strict=True):
                try:
                    f,station,key,scope,attempted,calendar=item
                    net.exact(bool(sample))
                    check_one(item)
                    met._remember(key,scope,attempted,sample,'')
                    stats['fresh']+=1
                    if not calendar and f['status']=='Live':
                        import situation
                        situation.refresh(f['id'])
                except ERRORS:stats['blocked']+=1
    except ERRORS:
        stats['blocked'] += 1
    finally:
        LOCK.release()
    return stats


def _weather(c,f,now,pin):
    station = site(f)
    if not station:
        return ''
    key,scope = _location(station,pin)
    if not c.execute("select 1 from sqlite_master where type='table' and name='weather_location'").fetchone():
        return ''
    attempt,sample,error = met._stored(c,key,scope)
    if not attempt or error or not attempt<=sample.get('received',0)<=now<attempt+INTERVAL+300:
        return ''
    report = met._reading(station,attempt,sample,error,now)
    # Do not imply that a future hourly forecast is a current station reading.
    blocks = [report[k] for k in ('estimate','forecast') if report[k]]
    if not blocks:
        return ''
    summary,_ = met._summary(dict(blocks=blocks),net.deadline())
    import stadium53
    line=stadium53.brief(stadium53.meteo(sample,station,now))
    return (summary+(' · '+line if line else '')+' · received '+_time(sample['received'])+
            '. Model grid near '+station['venue']+'. Ground dew and ball condition unknown.')


def _games(c,f):
    day = datetime.fromtimestamp(f['start'],timezone.utc).replace(hour=0,minute=0,second=0,microsecond=0).timestamp()
    choices = c.execute("""select id,summary from major_fixtures where start>=? and start<? limit 257""",
                        (day,day+86400)).fetchall()
    if len(choices)>256:
        return []
    games = []
    for key,raw in choices:
        data = json.loads(raw)
        if not data.get('title') or not data.get('venue'):
            continue
        games.append((key,dict(name=data['title'],venue=data['venue'],gender=data.get('gender'),
                               date=f['date'],competition=data.get('league') or '')))
    return games


def _news(c,f,now):
    """Use only current licensed snippets. No external model or article retrieval."""
    if f.get('gender') not in ('male','female') or f.get('venue') in ('','Unknown','Unconfirmed',None):
        return {}
    rows = []
    grants = 0
    with rss.LOCK:
        for source in rss.SOURCES:
            policy = rss._cfg(core.DATA,source)
            if not policy['enabled'] or not policy['ai']:
                continue
            grants += 1
            for item in rss._fresh(core.DATA,source,rss._read(core.DATA,source),policy,now):
                if now-item['published']<86400:
                    rows.append((source,item))
    if not grants:
        return {'News':'No RSS permission for automated analysis. Private reading stays separate.'}
    games = _games(c,f)
    matched = {}
    for source,item in sorted(rows,key=lambda x:(x[1]['received'],x[0])):
        if [k for k,m in games if rss._matches(m,item)]==[f['id']]:
            matched.setdefault(rss._sig(item['title']),(source,item))
    if not matched:
        return {'News':'No unique current match in authorized RSS headlines.'}
    newest = max(matched.values(),key=lambda x:x[1]['published'])
    out = {'News':f"{len(matched)} licensed RSS matches for review. Latest from {rss.SOURCES[newest[0]]['label']} · "+
                   _time(newest[1]['published'])+'. Unverified, no model weight.'}
    topics = defaultdict(set)
    for src,item in matched.values():
        for label in news_labels.extract(item['title']):
            k = label['category']
            if k in news_labels.VOICES or label['kind']=='opinion':
                topics['Experts'].add(k)
            elif k=='Pitch' and label['claim']!='unknown' and label['kind']=='report':
                topics[k].add(label['claim'])
            elif k in news_labels.SIDES:
                topics['Teams'].add(k)
    if topics['Pitch']:
        phrase = 'conflicting descriptions' if len(topics['Pitch'])>1 else next(iter(topics['Pitch']))
        out['Pitch'] = 'Licensed headline for review · '+phrase+'. No measured pitch evidence.'
    if topics['Experts']:
        out['Experts'] = 'Opinion references only · '+', '.join(sorted(topics['Experts']))+'. No predictive weight.'
    if topics['Teams']:
        out['News'] += ' Topics for review · '+', '.join(sorted(topics['Teams']))+'.'
    return out


def context(c,fixture,now):
    """No network or provider write from the owner page. Never change a prediction."""
    try:
        pin = net.pin(core.DATA)
        if not _recent(fixture,now):
            return {}
        _active(c,fixture,now,pin)
    except ERRORS:
        return {}
    out = {}
    try:
        message = _weather(c,fixture,now,pin)
        if message:
            out['Weather'] = message
    except ERRORS:
        pass
    try:
        out.update(_news(c,fixture,now))
    except ERRORS:
        pass
    return out
