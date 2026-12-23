"""Private display only. UTC at rest. No imputed zero, pitch observation or issuing hour."""
from datetime import datetime,timezone
ZONES={105:'Africa/Johannesburg',12:'Australia/Sydney',14:'Australia/Hobart',116:'America/Dominica',46:'Asia/Kolkata',64:'Asia/Kolkata',34:'Europe/London',11:'Australia/Melbourne'}
EXTRA={'wind_direction_10m':('direction','°',0,360),'surface_pressure':('pressure','hPa',300,1120),'shortwave_radiation':('solar','W/m²',0,1700)}
def instant(t):
    return datetime.strptime(t,'%Y-%m-%dT%H:%M').replace(tzinfo=timezone.utc).timestamp()
def parse(obj,now,hours=12):
    import evidence
    out=dict(rows=[],sun=[],issued=None)
    specs=dict(evidence.WEATHER_FIELDS,**EXTRA,rain=('liquid_rain_mm','mm',0,1000))
    for section in ('current','hourly'):
        raw=obj.get(section) or {}
        units=obj.get(section+'_units',{})
        hourly=section=='hourly'
        times=raw.get('time',[]) if hourly else [raw.get('time')]
        if not times or len(times)>120:continue
        for i,t in enumerate(times):
            if not t or times.count(t)!=1:continue
            valid=instant(t)
            if not (0<valid-now<=hours*3600 if hourly else 0<=now-valid<=1800):continue
            vals={}
            for key,(name,unit,lo,hi) in specs.items():
                v=raw.get(key)
                if hourly:
                    if not isinstance(v,list) or len(v)!=len(times):continue
                    v=v[i]
                if type(v) in (int,float) and lo<=v<=hi and (not unit or units.get(key)==unit):vals[name]=v
            if 'air_c' in vals and 'dew_c' in vals:vals['spread']=round(vals['air_c']-vals['dew_c'],2)
            sec=3600 if hourly else raw.get('interval')
            if (type(sec)==int and 60<=sec<=3600 and sec%60==0
                    and (hourly or units.get('interval')=='seconds')
                    and ('liquid_rain_mm' in vals or 'rain_mm' in vals)):
                vals['rain_interval_min']=sec//60
                # Grid rain exposure is only a wetting proxy. Covers, drainage and
                # surface moisture are unknown and the two precipitation fields overlap.
                vals['grid_wetting_proxy']='liquid rain' if vals.get('liquid_rain_mm',0)>0 else (
                    'precipitation' if vals.get('rain_mm',0)>0 else 'no precipitation signal')
            if vals:out['rows'].append(dict(valid=valid,kind='forecast' if hourly else 'grid',**vals))
    out['rows'].sort(key=lambda r:r['valid'])
    for k in ('sunrise','sunset'):
        if obj.get('daily_units',{}).get(k)!='iso8601':continue
        for t in obj.get('daily',{}).get(k,[]):
            if t and now-86400<instant(t)<now+86400:out['sun'].append([instant(t),k])
    out['sun'].sort()
    return out

def assess(rows,values):
    flags=['ground_dew','wet_outfield','wet_ball','drying','ball_replaced','rain_wetness','grip','movement']
    reports={k:values[k] for k in flags if k in values}
    trend='Dew risk uncertain. No paired temperatures.'
    if len(rows)>1 and rows[0]['kind']=='grid':
        a,b=rows[:2]
        if all('spread' in x for x in (a,b)) and b['valid']-a['valid']<=5400:
            if b['spread']<a['spread'] and b['air_c']<a['air_c']:
                trend='Cooling and narrowing dew-point gap. Condensation more plausible, surface temperature unknown.'
            elif b['spread']>a['spread']:trend='Dew-point gap widening. No evidence of convergence.'
            else:trend='Cooling with convergence not established. Dew risk uncertain.'
    return dict(trend=trend,reports=reports,weight=0)

def display(c,f,now,values):
    import coord19,major_context as mc,json
    out=assess([],values)
    try:
        pre=f.get('status')=='Upcoming'
        if pre:mc._fixture25(c,f,now,mc.net.pin(mc.core.DATA))
        verified=[] if pre else coord19.weather(c,f,now)
        if not pre and not verified:return out
        loc,scope=mc._location(mc.site(f),mc.net.pin(mc.core.DATA))
        attempted,raw,proof,error=c.execute('select attempted,sample,proof,error from weather_location where location=? and scope=?',(loc,scope)).fetchone()
        if error or (not pre and proof!=verified[0]['proof']) or mc.conditions.digest([loc,scope,attempted,raw,error])!=proof:return out
        sample=json.loads(raw)
        if not attempted<=sample['received']<=now<attempted+3600:return out
        data=sample['atmos25']
        rows=[r for r in data['rows'] if (0<=now-r['valid']<=1800 if r['kind']=='grid' else now<r['valid'])]
        return dict(assess(rows,values),rows=rows,sun=data['sun'],received=sample['received'],zone=ZONES[f['venue_id']],start=f['start'],innings='pre-match' if pre else f['innings'])
    except (LookupError,ValueError,TypeError,AttributeError,mc.sqlite3.Error):return out
