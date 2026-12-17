"""Private, non-commercial prospective venue-day forecasts for offline studies.
Only independent ground references. Never submit a match, player or provider ID."""
import datetime as dt,time,math,statistics as stats,json
from urllib.parse import urlencode
from contextlib import closing
import core,worker,live_costs,providers,major_context as mc,archive29 as ar,history36 as h
SOURCE='Open-Meteo CC BY 4.0 • https://open-meteo.com/ • UTC day forecasts and derived temperature spreads'
FIELDS={'temperature_2m':('°C',-70,65),'dew_point_2m':('°C',-90,60),'relative_humidity_2m':('%',0,100),
        'wind_speed_10m':('km/h',0,350),'precipitation':('mm',0,400)}
def setup(c):
    c.executescript("""
    create table if not exists weather(venue,day,attempt,received,sha,body,status,primary key(venue,day));
    create table if not exists weather_pairs(game primary key,src,day,g,n,sha,body);
    """)
def midnight(day):
    return dt.datetime.fromisoformat(day+'T00:00:00+00:00').timestamp()
def parse(obj,site,day,received):
    # Archive only full UTC days with a 14-hour margin before earliest possible local midnight.
    if not 0<received<midnight(day)-14*3600 or obj['utc_offset_seconds']!=0:raise ValueError('Clock')
    if not all(abs(obj[n]-site[k])<=.35 for n,k in [('latitude','lat'),('longitude','lon')]):raise ValueError('Grid')
    data=obj['hourly']
    if data['time']!=[day+f'T{i:02d}:00'for i in range(24)]:raise ValueError('Hours')
    for k,(unit,a,b) in FIELDS.items():
        if obj['hourly_units'][k]!=unit or len(data[k])!=24 or not all(type(x)in(float,int)and a<=x<=b for x in data[k]):raise ValueError('Values')
    spread=[a-b for a,b in zip(data['temperature_2m'],data['dew_point_2m'])]
    # Neither saturation nor low temperature spread proves dew on the field.
    x=[stats.fmean(data[k])/v for k,v in zip(FIELDS,[40,40,100,50,10])]+[min(spread)/20,stats.fmean(spread)/20]
    sky={}
    for key,unit,maximum in (('cloud_cover','%',100),('shortwave_radiation','W/m²',2000)):
        seq=data.get(key)
        if (obj['hourly_units'].get(key)==unit and isinstance(seq,list) and len(seq)==24
                and all(type(z)in (float,int) and 0<=z<=maximum for z in seq)):
            sky[key]=stats.fmean(seq)
    return dict(venue=site['venue'],day=day,received=received,sky=sky,grid=[obj['latitude'],obj['longitude']],
                geo=site.get('source'),units=obj['hourly_units'],data=data,x=x,source=SOURCE)
def allow():
    if worker.offline() or not worker.enabled() or not worker.policy29.active() or (core.DATA/'server35.flag').exists():raise ValueError('Private only')
    with core.db()as c:
        b=live_costs.budget(c,core.DATA,time.time())
        if b['paused'] or b['level']in ('Stop','Review') or next(s for s in b['services']if s['key']=='openmeteo')['per_thousand']:raise ValueError('Weather paused')
        if c.execute("select count(*) from major_fixtures where status='Live'").fetchone()[0]:raise ValueError('Live priority')
        worker.policy29.weather(c,time.time())
def collect(c,db):
    setup(c)
    if ar.read(db,'blocked'):return 0
    day=(dt.datetime.now(dt.timezone.utc).date()+dt.timedelta(days=2)).isoformat()
    n=0
    # Use only the fixed, reviewed independent coordinate catalogue.
    for site,_ in mc.ALIASES.values():
        venue=site['venue']
        if not site.get('source','').startswith('https://www.wikidata.org/'):continue
        if c.execute('select 1 from weather where venue=? and day=?',(venue,day)).fetchone():continue
        if not db.execute("select 1 from audited where ground=? and day>'2026-01-01' and excluded=''",(venue,)).fetchone():continue
        allow()
        u=worker.endpoint('https://'+worker.WEATHER+'/v1/forecast?'+urlencode(dict(latitude=site['lat'],longitude=site['lon'],
          hourly=','.join([*FIELDS,'cloud_cover','shortwave_radiation']),timezone='UTC',start_date=day,end_date=day)))
        with c:
            if c.execute("insert or ignore into weather values(?,?,?,null,null,null,'Reserved')",(venue,day,time.time())).rowcount!=1:continue
        try:
            worker.reserve(worker.WEATHER)
            raw=worker.checked_get(u,{'Accept':'application/json'},131072,allow)
            now=time.time();blob=ar.pack(parse(providers.loads(raw),site,day,now))
            with c:c.execute("update weather set received=?,sha=?,body=?,status='OK' where venue=? and day=?",(now,ar.digest(blob),blob,venue,day))
            n+=1
        except Exception as exc:
            with c:c.execute('update weather set status=? where venue=? and day=?',(type(exc).__name__,venue,day))
            break
        time.sleep(1.15)
    return n
def link(c,g,game,day,ground,schema,events):
    row=c.execute("select sha,body,received from weather where venue=? and day=? and status='OK'",(ground,day)).fetchone()
    if not row:return
    sha,body,received=row
    if ar.digest(body)!=sha or received>=midnight(day)-14*3600:raise ValueError('Weather')
    obj=ar.unpack(body)
    if (obj['venue'],obj['day'],obj['received'])!=(ground,day,received):raise ValueError('Identity')
    # Matched game, not 200 independent meteorological observations. Weather is a day-level covariate.
    pairs=[]
    for _,x,q,y in events:
        w=obj['x']
        pairs.append((q,y,x[:5],w+[a*x[48]for a in w]+[x[47]*w[5],x[5]*w[2]]))
    raw=ar.pack([sha,pairs])
    with c:c.execute('insert or replace into weather_pairs values(?,?,?,?,?,?,?)',(game,schema,day,g,len(pairs),ar.digest(raw),raw))
