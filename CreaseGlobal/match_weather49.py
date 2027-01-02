"""Public atmospheric forecasts only. No customer triggers, player data or model changes."""
from datetime import datetime,timezone
from email.utils import parsedate_to_datetime,formatdate
from contextlib import closing
import math,time,json,sqlite3,threading,hashlib
import core,worker,channels44 as ch,open_match43 as diary

HOST='api.met.no'
PRODUCT='/weatherapi/locationforecast/2.0/complete'
LOCK=threading.Lock()
PREFIX='sky49:'
# Exact ground names in the public fixture ledger. Coordinates from the named
# stadium pages, rounded to four decimals as required by Locationforecast.
GROUNDS={
 'Dr PVG Raju ACA Sports Complex, Vizianagaram':(18.0654,83.4062,'Asia/Kolkata'),
 'ACA-VDCA Stadium, Visakhapatnam':(17.7974,83.3522,'Asia/Kolkata'),
 'Seddon Park, Hamilton':(-37.7867,175.2742,'Pacific/Auckland'),
 'Molyneux Park, Alexandra':(-45.2425,169.3843,'Pacific/Auckland'),
 'SuperSport Park, Centurion':(-25.8597,28.1953,'Africa/Johannesburg'),
 'Hagley Oval, Christchurch':(-43.5340,172.6190,'Pacific/Auckland'),
 'Senwes Park, Potchefstroom':(-26.6957,27.1008,'Africa/Johannesburg'),
 'Shere Bangla National Stadium, Mirpur':(23.8069,90.3636,'Asia/Dhaka'),
 'Junction Oval, Melbourne':(-37.8558,144.9800,'Australia/Melbourne'),
 'Windsor Park, Roseau, Dominica':(15.3019,-61.3842,'America/Dominica'),
 'Barabati Stadium, Cuttack':(20.4811,85.8686,'Asia/Kolkata'),
 'Maharashtra Cricket Association Stadium, Pune':(18.6744,73.7067,'Asia/Kolkata'),
 'Sydney Cricket Ground, Sydney':(-33.8917,151.2247,'Australia/Sydney'),
 'Sydney Showground Stadium, Sydney':(-33.8431,151.0678,'Australia/Sydney'),
 'Perth Stadium, Perth':(-31.9511,115.8892,'Australia/Perth'),
 'The Gabba, Brisbane':(-27.4858,153.0381,'Australia/Brisbane'),
 'Bellerive Oval, Hobart':(-42.8772,147.3736,'Australia/Hobart'),
 'Adelaide Oval, Adelaide':(-34.9156,138.5961,'Australia/Adelaide'),
 'Melbourne Cricket Ground, Melbourne':(-37.8199,144.9834,'Australia/Melbourne'),
 'Docklands Stadium, Melbourne':(-37.8164,144.9475,'Australia/Melbourne'),
 'Kardinia Park, Geelong':(-38.1581,144.3547,'Australia/Melbourne'),
 'Manuka Oval, Canberra':(-35.3181,149.1347,'Australia/Sydney'),
 'Carrara Stadium, Gold Coast':(-28.0064,153.3672,'Australia/Brisbane'),
 'Wankhede Stadium, Mumbai':(18.9389,72.8257,'Asia/Kolkata'),
 'Eden Gardens, Kolkata':(22.5644,88.3433,'Asia/Kolkata'),
 'Newlands, Cape Town':(-33.9737,18.4689,'Africa/Johannesburg'),
 'Boland Park, Paarl':(-33.7413,18.9982,'Africa/Johannesburg'),
 "Lord's, London":(51.5294,-.1727,'Europe/London'),
}
# Only map reviewed provider tuples for the stadium forecast. Never infer
# historical venue IDs or player records from a label.
_RZ_ID={'Perth Stadium':'Perth Stadium, Perth','Adelaide Oval':'Adelaide Oval, Adelaide',
        'Brisbane Cricket Ground':'The Gabba, Brisbane'}
_RZ_NAMES={
 'Big Bash League':{'Manuka Oval':'Manuka Oval, Canberra','Sydney Showground':'Sydney Showground Stadium, Sydney',
    'Sydney Showground Stadium':'Sydney Showground Stadium, Sydney','Sydney Cricket Ground':'Sydney Cricket Ground, Sydney',
    'Docklands Stadium':'Docklands Stadium, Melbourne','Perth Stadium':'Perth Stadium, Perth',
    'Melbourne Cricket Ground':'Melbourne Cricket Ground, Melbourne','Adelaide Oval':'Adelaide Oval, Adelaide',
    'The Gabba':'The Gabba, Brisbane','Bellerive Oval':'Bellerive Oval, Hobart'},
 'Vijay Hazare Trophy':{'Dr PVG Raju Sports Complex':'Dr PVG Raju ACA Sports Complex, Vizianagaram',
    'Dr. Y.S.Rajashekar Reddy Cricket Stadium':'ACA-VDCA Stadium, Visakhapatnam'}}
def location(f):
    if f.get('mid'):
        import rz_match69
        site=rz_match69.SITES.get(f.get('ground'),(None,None))[1]
        if site:return _RZ_ID.get(site,site if site in GROUNDS else None)
        league=str(f.get('league','')).split(',')[0]
        import re
        league=re.sub(r' [0-9]{4}[-/][0-9]{2,4}$','',league)
        return _RZ_NAMES.get(league,{}).get(f.get('venue'))
    name=f.get('venue')
    if f.get('origin') in ('bbl','tour'):
        return name if name in GROUNDS else None
    # Provider names alone are ambiguous. Accept only the exact, reviewed site tuple.
    import major_context
    station=major_context.site(f)
    if station:
        for key,(lat,lon,zone) in GROUNDS.items():
            if (round(station['lat'],4),round(station['lon'],4))==(lat,lon):return key

def stamp(value):
    dt=datetime.fromisoformat(value)
    if dt.tzinfo is None:raise ValueError()
    return dt.timestamp()

def num(x,lo,hi):
    return type(x) in (int,float) and lo<=x<=hi

def light(ts,lat,lon):
    """Approximate solar elevation from the fractional year, never a pitch sensor."""
    d=datetime.fromtimestamp(ts,timezone.utc)
    hour=d.hour+d.minute/60
    g=2*math.pi/(366 if d.year%4==0 else 365)*(d.timetuple().tm_yday-1+(hour-12)/24)
    s,c=math.sin,math.cos
    eq=229.18*(.000075+.001868*c(g)-.032077*s(g)-.014615*c(2*g)-.040849*s(2*g))
    dec=.006918-.399912*c(g)+.070257*s(g)-.006758*c(2*g)+.000907*s(2*g)-.002697*c(3*g)+.00148*s(3*g)
    phi=math.radians(lat)
    a=math.radians(hour*15+eq/4+lon-180)
    return s(phi)*s(dec)+c(phi)*c(dec)*c(a)>0

def parse(raw,site,now):
    obj=json.loads(raw)
    lat,lon,_=GROUNDS[site]
    x,y,*_=obj['geometry']['coordinates']
    if not num(x,lon-.12,lon+.12) or not num(y,lat-.12,lat+.12):raise ValueError()
    data=obj['properties'];meta=data['meta'];units=meta['units']
    issued=stamp(meta['updated_at'])
    if not (0<=now-issued<=86400) or not 1<=len(data['timeseries'])<=300:raise ValueError()
    rows={}
    for entry in data['timeseries']:
        t=stamp(entry['time'])
        if t%3600 or not now-10800<t<=now+62*3600:continue
        if t in rows:raise ValueError()
        block=entry['data'];at=block['instant']['details'];rain=block.get('next_1_hours',{}).get('details',{})
        row={'valid':t,'day':light(t,lat,lon)}
        for field,label,unit,lo,hi,src in (
            ('air_temperature','air','celsius',-90,65,at),('dew_point_temperature','point','celsius',-110,65,at),
            ('relative_humidity','humidity','%',0,100,at),('wind_speed','wind','m/s',0,140,at),
            ('wind_speed_of_gust','gust','m/s',0,160,at),
            ('cloud_area_fraction','cloud','%',0,100,at),('precipitation_amount','rain','mm',0,1000,rain),
            ('probability_of_precipitation','chance','%',0,100,rain)):
            v=src.get(field)
            if units.get(field)==unit and num(v,lo,hi):row[label]=round(v*3.6 if label in ('wind','gust') else v,2)
        if len(row)>2:rows[t]=row
    if not rows:raise ValueError()
    return dict(issued=issued,fetched=now,rows=list(rows.values()))

def dew(r):
    """Qualitative screening only. Lack of rain evidence never means dry turf."""
    if any(k not in r for k in ('air','point','wind','cloud','day')):
        return 'Not enough evidence','Missing weather inputs'
    gap=round(r['air']-r['point'],2)
    if gap<0:return 'Not enough evidence','Inconsistent dew point'
    if (r.get('rain') or 0)>0 or (r.get('recentRain') or 0)>0:
        return 'Not enough evidence','Forecast rain can also cause wetness'
    if 'rain' not in r:return 'Not enough evidence','No precipitation estimate for this hour'
    if gap>=5 or r['wind']>=25:return 'Low','Large temperature gap or strong mixing'
    if gap<=2 and r['wind']<=12 and (not r['day'] or r.get('dawn')) and r['cloud']<=65:
        return 'High','Near saturation, light wind and limited sunlight'
    if gap<=4:return 'Moderate','Air close to its dew point'
    return 'Low','Air above its dew point'

def span(f):
    return {'T10':3,'T20':5,'T20I':5,'Hundred':5,'ODI':10,'List A':10,'Test':10}.get(f.get('format'),6)

def interval(start,now,live=False):
    # One hourly check per ground in the match window. Expires and retry floors still win.
    return 3600 if live or start-now<=21600 else 21600

def usable(f,now):
    return f.get('status') in ('Live','Upcoming','Scheduled') and not f.get('dateOnly') and (
        num(f.get('start'),now-(6*86400 if f.get('format')=='Test' and f.get('status')=='Live' else span(f)*3600),now+172800)) and not f.get('displayStatus')

def key(site):
    return PREFIX+hashlib.sha256(str(GROUNDS[site]).encode()).hexdigest()[:16]

def project(doc,f,site,now):
    """Use only forecasts already available by each slot. Keep earlier issued hours."""
    if not usable(f,now):return
    start=f['start'];lat,lon,zone=GROUNDS[site]
    if f.get('format')=='Test' and f.get('status')=='Live' and now-start>10*3600:
        start=math.floor(now/3600)*3600
    frames=[g for g in doc.get('history',[]) if 0<g['issued']<=g['fetched']<=now]
    if not frames:return
    latest=doc.get('checked',frames[-1]['fetched'])
    until=latest+max(3600,interval(start,now,f['status']=='Live'))+900
    if latest>now or now>=until or now-frames[-1]['issued']>86400:return
    slots=[]
    for n in range(span(f)+1):
        when=start+3600*n
        # Half-hour zones need an actual grid timestamp. Never interpolate a probability.
        t=math.floor((when+1800)/3600)*3600
        for g in reversed(frames):
            if g['fetched']>min(now,when,t) or g['issued']>t:continue
            by_time={v['valid']:v for v in g['rows']}
            if t not in by_time:continue
            row=dict(by_time[t],slot=n,issued=g['issued'],fetched=g['fetched'])
            row['dawn']=row['day'] and not light(t-7200,lat,lon)
            rain=[by_time.get(t-3600*i,{}).get('rain') for i in (1,2)]
            if all(v is not None for v in rain):row['recentRain']=round(sum(rain),2)
            row['dew'],row['why']=dew(row)
            slots.append(row);break
    import stadium53
    current=stadium53.current_met(frames,now,lat,lon) if f['status']=='Live' or start-21600<=now else None
    if slots or current:return dict(zone=zone,source='MET Norway',start=start,until=until,checked=latest,
                         weight=0,observations=[],hours=slots,current53=current,signal53=stadium53.signal(slots,span(f)),checkInterval=interval(start,now,f['status']=='Live'))

def attach(c,card,now,identity=None):
    if not usable(card,now):return card
    try:
        site=location(identity or card)
        if site:
            packet=project(diary.get(c,key(site),now),card,site,now)
            if packet:return dict(card,weather49=packet)
    except (ValueError,KeyError,TypeError,AttributeError,sqlite3.Error):pass
    return card

def roanuz_weather(p):
    import rz_live66
    try:
        with core.db() as c:return bool(rz_live66.grant(c,p,time.time()))
    except (sqlite3.Error,KeyError,ValueError):return False

def allowed():
    import hosting44
    p=hosting44.read()['policy']
    return (not worker.offline() and (core.DATA/'server35.flag').is_file() and p.get('online')
        and p.get('guests') and not p.get('maintenance') and p['until']>time.time()
        and (diary.archive.permit(p) or p.get('fixtures') or roanuz_weather(p)) and not ch.paused('weather')
        and not ch.paused('calendar43') and not ch.paused('api_metnorway'))

def permit(c,now):
    import live_costs
    b=live_costs.budget(c,core.DATA,now)
    limit=worker.setting(c)
    return allowed() and limit>0 and (worker.policy29.active() or worker.general_calls(c)<limit) and not b['paused'] and b['level'] not in ('Stop','Review') and ch.due('api_metnorway',preview=True)

def request(site,doc):
    # Fixed host and public ground coordinates only. Never send team names or IDs.
    lat,lon,_=GROUNDS[site]
    hdr={'User-Agent':'CreaseGlobal/20.49 (https://github.com/xleetispro-web/crease-global)','Accept':'application/json'}
    if doc.get('modified') and doc.get('history'):hdr['If-Modified-Since']=formatdate(doc['modified'],usegmt=True)
    ip=next(iter(sorted(worker.addresses(HOST),key=lambda v:':' in v)))
    with closing(worker.DirectTLS(HOST,ip)) as conn:
        conn.request('GET',PRODUCT+f'?lat={lat:.4f}&lon={lon:.4f}',headers=hdr)
        res=conn.getresponse()
        doc['http61']=res.status
        def header(name):
            try:
                v=parsedate_to_datetime(res.getheader(name))
                if v.tzinfo is not None:return v.timestamp()
            except (ValueError,OverflowError,TypeError,AttributeError,OSError):pass
        expires=header('Expires')
        doc['expires61']=expires
        now=time.time()
        wait=res.getheader('Retry-After') or ''
        retry=now+int(wait) if wait.isdigit() and len(wait)<=9 else header('Retry-After')
        doc['floor']=max(now+900,expires or 0,retry or 0)
        if res.status not in (200,304):raise ValueError('Provider hold')
        raw=res.read(1000001)
        if len(raw)>1000000:raise ValueError()
        now=time.time()
        if res.status==304:
            if 'If-Modified-Since' not in hdr or not doc.get('history') or now-doc['history'][-1]['issued']>=86400:
                doc.pop('modified',None)
                raise ValueError('Missing usable cached representation')
        else:
            frame=parse(raw,site,now)
            history=[v for v in doc.get('history',[]) if v['fetched']>=now-72*3600]
            if history and history[-1]['issued']>frame['issued']:raise ValueError()
            # Never pair an older cached body with the validator of a rejected response.
            modified=header('Last-Modified')
            if modified and 0<modified<=now:doc['modified']=modified
            else:doc.pop('modified',None)
            if not history or frame['rows']!=history[-1]['rows'] or frame['issued']!=history[-1]['issued']:
                history.append(frame)
                doc['unchanged78']=False
            else:doc['unchanged78']=True
            doc['history']=history[-290:]
        doc.update(checked=now,error='',errors=0)

def update(site,fixtures,now):
    period=min(interval(f['start'],now,f['status']=='Live') for f in fixtures)
    marker=sorted([int(f['start']),bool(f.get('toss')),bool(f.get('xi_confirmed'))] for f in fixtures)
    k=key(site)
    with core.db() as c:
        c.execute('begin immediate')
        diary.init(c)
        doc=diary.get(c,k,now)
        import reliability78
        changed=doc.get('marker')!=marker
        period=reliability78.weather_period(doc,any(x['status']=='Live' for x in fixtures),min(period,3600) if changed else period,changed)
        if now<max(doc.get('floor',0),doc.get('retry',0),doc.get('checked',0)+period):return False
        if not permit(c,now):return False
        doc.update(attempt=now,retry=now+1800,http61=None,expires61=None)
        c.execute('insert into usage values(?,?,?,?)',(worker.day(),HOST,0,now))
        diary.put(c,k,doc,now+72*3600)
    try:
        if not allowed():return False
        request(site,doc)
        doc.update(marker=marker,retry=0)
    except Exception as e:
        count=min(5,doc.get('errors',0)+1)
        doc.update(errors=count,retry=max(doc.get('floor',0),now+min(21600,900*2**count)),error=type(e).__name__)
    with core.db() as c:
        diary.put(c,k,doc,now+72*3600)
    return True

def diagnostics(c,now):
    results=[]
    try:
        for site in GROUNDS:
            doc=diary.get(c,key(site),now)
            if not doc:continue
            results.append(dict(site=site,**{k:doc.get(k) for k in
                ('checked','attempt','errors','error','floor','retry','modified','http61','expires61')}))
    except (sqlite3.Error,ValueError,KeyError,TypeError):pass
    return sorted(results,key=lambda v:-(v['attempt'] or 0))

def tick():
    if not allowed() or not LOCK.acquire(False):return {'status':'Off'}
    try:
        import hosting44,guest44
        import connections62
        p=connections62.effective(hosting44.read()['policy']);now=time.time()
        items=list(diary.snapshot(now)[0].values()) if diary.archive.permit(p) else []
        if p.get('fixtures'):
            with core.db() as c:
                if guest44._source(c,now):
                    items.extend(json.loads(r[0]) for r in c.execute(
                        "select summary from major_fixtures where status in ('Live','Upcoming') and start between ? and ? order by start limit 512",
                        (now-36000,now+172800)))
        try:
            import rz_live66,roanuz66
            with core.db() as c:
                if rz_live66.grant(c,p,now):
                    items.extend(m for _,m,_,end,_ in roanuz66.listing(c,'fixture:') if end>now and m.get('status') in ('Live','Upcoming'))
        except (sqlite3.Error,ValueError,KeyError):pass
        grouped={}
        for f in items:
            if usable(f,now) and (site:=location(f)):grouped.setdefault(site,[]).append(f)
        for site in sorted(grouped,key=lambda k:min(abs(f['start']-now) for f in grouped[k])):
            if update(site,grouped[site],now):return {'status':'Forecast check'}
        return {'status':'Cached or awaiting ground'}
    finally:LOCK.release()
