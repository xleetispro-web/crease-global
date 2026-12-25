"""Time-aligned stadium conditions. No network, source elevation, training or live overrides."""
from math import floor
from datetime import datetime,timezone

HOUR=3600

def current_met(frames,now,lat,lon):
    """Read the latest available forecast for the current clock hour only.
    MET supplies precipitation over the following hour. It is not a rain sensor.
    """
    from match_weather49 import light,dew
    start=floor(now/HOUR)*HOUR
    for g in reversed(frames):
        if not 0<g['issued']<=g['fetched']<=now or now-g['issued']>=86400:continue
        by={r['valid']:r for r in g['rows']}
        if start not in by:continue
        r=dict(by[start],fetched=g['fetched'],issued=g['issued'],slot=-1,end=start+HOUR)
        r['dawn']=r['day'] and not light(start-7200,lat,lon)
        previous=[by.get(start-i*HOUR,{}).get('rain') for i in (1,2)]
        if all(x is not None for x in previous):r['recentRain']=round(sum(previous),2)
        r['dew'],r['why']=dew(r)
        return r

def meteo(sample,station,now):
    """The free Open-Meteo grid stays in the private permission boundary.
    Its precipitation probability covers the preceding hour, ending at the provider timestamp.
    Do not call a model forecast an observation or reconstruct an old forecast after the event.
    """
    from match_weather49 import dew,light,num
    received=sample.get('received')
    if not num(received,now-HOUR-300,now):return
    rows=sample.get('matchHours') or sample.get('atmos25',{}).get('rows',[])
    grid=sample.get('grid')
    lat,lon=station['lat'],station['lon']
    if not grid or len(grid)!=2 or not num(grid[0],lat-.5,lat+.5) or not num(grid[1],lon-.5,lon+.5):return
    # The latest instant is independent of the time window used for rain.
    clock=floor(now/HOUR)*HOUR
    past=[r for r in rows if r.get('kind') in ('grid','forecast') and num(r.get('valid'),clock,now)]
    selected=max(past,key=lambda r:r['valid'],default={})
    hours=[r for r in rows if r.get('kind')=='forecast' and r.get('valid')==clock+HOUR]
    if len(hours)>1:return
    rain=hours[0] if hours else {}
    if not selected:return
    valid=selected.get('valid')
    result=dict(received=received,issued=None,valid=valid,fromTime=clock,until=clock+HOUR,
                source='Open-Meteo',weight=0,kind='Private grid estimate')
    for k,name,lo,hi in (('air_c','air',-90,65),('dew_c','point',-110,65),('humidity','humidity',0,100),
                         ('wind_kmh','wind',0,500),('cloud_pct','cloud',0,100)):
        if num(selected.get(k),lo,hi):result[name]=selected[k]
    for k,name,hi in (('rain_probability_pct','chance',100),('rain_mm','rain',1000)):
        if num(rain.get(k),0,hi):result[name]=rain[k]
    if valid:
        result['day']=light(valid,lat,lon)
        result['dawn']=result['day'] and not light(valid-7200,lat,lon)
    if num(selected.get('rain_mm'),0,1000):result['recentRain']=selected['rain_mm']
    result['dew'],result['why']=dew(result)
    return result

def brief(r):
    if not r:return ''
    def val(k,unit):
        return f'{r[k]:g}{unit}' if k in r else 'unavailable'
    end=datetime.fromtimestamp(r['until'],timezone.utc).strftime('%H:%M UTC')
    return f"🌦️ {val('air',' °C')} · 💧 Humidity {val('humidity','%')} · 🌧️ Precipitation {val('chance','%')} for hour ending {end} · 🌿 Dew risk {r['dew']} (estimate only)"

def signal(hours,span):
    """Count moderate and high signals across complete start-hour bins. Never the probability of dew forming."""
    bins={v.get('slot'):v.get('dew') for v in hours if type(v.get('slot')) is int and 0<=v['slot']<span}
    if len(bins)!=span or any(level not in ('High','Low','Moderate') for level in bins.values()):return
    return dict(high=sum(level=='High' for level in bins.values()),elevated=sum(level in ('High','Moderate') for level in bins.values()),total=span)

def private_card(sample,station,f,now):
    """Open-Meteo personal research only. No grant to guest or billing routes."""
    from match_weather49 import dew,light,num,span,GROUNDS
    start=f.get('start')
    if not num(start,now-3600*span(f),now+48*HOUR) or f.get('status') not in ('Upcoming','Live','Scheduled') or f.get('dateOnly'):return
    lat,lon=station['lat'],station['lon']
    zone=next((z for a,b,z in GROUNDS.values() if (round(lat,4),round(lon,4))==(a,b)),None)
    if not zone:return
    if f.get('origin') in ('bbl','tour') and GROUNDS.get(f.get('venue'))!=(round(lat,4),round(lon,4),zone):return
    current=meteo(sample,station,now)
    if not current:return
    seen=sample['received']
    if current.get('valid'):
        current.update(slot=-1,end=current['until'],fetched=seen)
    else:current=None
    hours=[v for v in sample.get('matchHours',[]) if v.get('kind')=='forecast']
    index={r['valid']:r for r in hours}
    if len(index)!=len(hours):return
    slots=[]
    for slot in range(span(f)+1):
        when=start+slot*HOUR
        grid=floor((when+1800)/HOUR)*HOUR
        if min(when,grid)<seen or grid not in index:continue
        r=index[grid]
        at=dict(valid=grid,slot=slot,issued=None,fetched=seen,day=light(grid,lat,lon))
        at['dawn']=at['day'] and not light(grid-7200,lat,lon)
        for k,name,lo,hi in (('air_c','air',-90,65),('humidity','humidity',0,100),('cloud_pct','cloud',0,100),
                               ('dew_c','point',-110,65),('wind_kmh','wind',0,500)):
            if num(r.get(k),lo,hi):at[name]=r[k]
        # Align end-stamped accumulation / probability with the displayed hour.
        next_hour=index.get(grid+HOUR,{})
        for key,name,hi in [('rain_probability_pct','chance',100),('rain_mm','rain',1000)]:
            value=next_hour.get(key)
            if num(value,0,hi):at[name]=value
        recent=[index.get(g,{}).get('rain_mm') for g in (grid-HOUR,grid)]
        if all(num(i,0,1000) for i in recent):at['recentRain']=round(sum(recent),2)
        at['dew'],at['why']=dew(at)
        slots.append(at)
    if not slots and not current:return
    return dict(zone=zone,source='Open-Meteo',personal53=True,weight=0,start=start,observations=[],
        hours=slots,current53=current,checked=seen,until=min(seen+HOUR+300,now+HOUR+300),
        checkInterval=HOUR,signal53=signal(slots,span(f)))

def calendar(c,now):
    # Use the authorised local calendar only.
    import core,channels44 as ch,hosting44,open_match43 as diary
    from match_weather49 import usable,location
    if not (core.DATA/'server35.flag').is_file() or ch.paused('calendar43'):return []
    p=hosting44.read()['policy']
    if not (p.get('online') and p.get('guests') and not p.get('maintenance') and p.get('until',0)>now
            and diary.archive.permit(p)):return []
    fixtures=[]
    if not c.execute("select 1 from sqlite_master where type='table' and name='cg_ext_open43'").fetchone():return []
    for origin in ('bbl','tour'):
        doc=diary.current(c,origin,now)
        for f in doc.get('cards',{}).values():
            if f.get('origin')!=origin or not usable(f,now) or not location(f):continue
            if f.get('scheduleOnly') and f['start']<=now:
                if f.get('format')!='T20' or now-f['start']>=5*HOUR:continue
                f=dict(f,status='Scheduled')
            fixtures.append(f)
    return sorted(fixtures,key=lambda f:abs(f['start']-now))

def open_station(f):
    # Match paired private station coordinates.
    import major_context as ctx
    from match_weather49 import GROUNDS,location
    site=location(f)
    if not site:return
    a,b,_=GROUNDS[site]
    stations=[r[0] for r in ctx.ALIASES.values()]
    for station in stations:
        if (round(station['lat'],4),round(station['lon'],4))==(a,b):return dict(station)
    # Reviewed aliases use the exact coordinates within the private worker as well.
    if site in ('Junction Oval, Melbourne','Sydney Cricket Ground, Sydney','Barabati Stadium, Cuttack','Kardinia Park, Geelong'):
        name,city=site.split(', ')
        record=ctx._venue_record(name,city,153732 if city=='Cuttack' else 98)
        if record:return dict(record[0])
        return
    lat,lon=a,b
    return dict(venue=site,lat=lat,lon=lon,source='match_weather49.GROUNDS')

def owner(c,now):
    """Project existing shared data for private admin. No upstream work in a web request."""
    import major_context as ctx,major_http as net,core,meteo_live as met,json
    pin=net.pin(core.DATA)
    ctx._weather_scope(c,now,pin)
    if not c.execute("select 1 from sqlite_master where type='table' and name='weather_location'").fetchone():return []
    rows=c.execute("""select case when status='Live' then detail else summary end from major_fixtures
          where status in ('Live','Upcoming') and start between ? and ? order by start limit 512""",
          (now-36000,now+172800))
    seen=set();cards=[]
    jobs=[(raw,None) for raw, in rows]
    try:jobs.extend((None,f) for f in calendar(c,now))
    except ctx.ERRORS:pass
    for raw,f in jobs:
        try:
            if raw:
                f=json.loads(raw)
                station=ctx.site(f)
            else:station=open_station(f)
            if not station:continue
            key,scope=ctx._location(station,pin)
            game=(key,f.get('start'))
            if game in seen:continue
            attempted,sample,error=met._stored(c,key,scope)
            if error or not attempted or not attempted<=sample.get('received',0)<=now:continue
            packet=private_card(sample,station,f,now)
            if packet:
                seen.add(game)
                cards.append(dict(stadium=station['venue'],forecast=packet))
        except ctx.ERRORS:continue
    return cards
