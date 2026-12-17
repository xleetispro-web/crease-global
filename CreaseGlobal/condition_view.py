"""Compact alternative rendering of the same saved condition projection used by the web client."""
from datetime import datetime, timezone
from conditions import UNITS
NAMES={'air_c':'Air temperature','humidity':'Relative humidity','dew_c':'Dew point','spread_c':'Temperature spread',
       'ground_dew':'Ground dew','severity':'Dew severity','wet_ball':'Wet ball','wet_surface':'Wet surface',
       'grip':'Grip difficulty','wind_kmh':'Wind','gust_kmh':'Gusts','cloud_pct':'Cloud','rain_mm':'Precipitation',
       'rain_interval_min':'Precipitation period','rain_probability_pct':'Rain probability','daylight':'Daylight',
       'pitch':'Pitch','style':'Bowling style','ball_age':'Ball age','dew_risk':'Reported dew outlook'}
def stamp(v):
    return datetime.fromtimestamp(v,timezone.utc).strftime('%d %b %H:%M:%S UTC') if v is not None else 'Unknown'
def display(k,v):
    if v is None:return 'Unknown'
    if type(v)==bool:return 'Yes' if v else 'No'
    return (str(v)+' '+UNITS.get(k,'')).strip()
def telegram(s):
    out=['Current ground conditions','Dew chance: not estimated','Official condition adjustment · unavailable']
    if s.get('newsSignals'):
        n=s['newsSignals']
        out.append(f"Reviewed news · {n['facts']} facts · {n['opinions']} opinions · "+('used in research only' if n['used'] else 'withheld' if n['facts']+n['opinions'] else 'unavailable'))
    if any(x.get('source')=='Open-Meteo' for x in s.get('records',[])):
        out.append('Weather by Open-Meteo · https://open-meteo.com/ · CC BY 4.0')
    reports={r['proof']:r for r in s.get('records',[])}
    for mode in ('values','forecast'):
        items=s.get(mode) or {}
        if mode=='forecast':
            if not any(v is not None for v in items.values()):continue
            out.append('Forecast only · future valid time')
        for k,n in NAMES.items():
            if items.get(k) is None and (mode=='forecast' or k not in ('air_c','humidity','dew_c','spread_c','ground_dew','wet_ball','wind_kmh','pitch')):continue
            name=('forecast.' if mode=='forecast' else '')+k
            rec=reports.get(s.get('sources',{}).get(name))
            source=(' · '+rec['kind']+' · '+stamp(rec['valid'])) if rec else ''
            use='shadow only' if name.replace('.','_') in s['used'] else 'unused'
            out.append(n+' · '+display(k,items.get(k))+source+' · '+use)
    if s['conflicts']:out.append('Conflicting · '+', '.join(s['conflicts']))
    if s['stale']:out.append(str(s['stale'])+' stale or expired')
    out+=['Last received · '+stamp(s.get('latest')),s['status']+' · '+s['reason'],s.get('detail','')]
    if s.get('revision'):out.append('Review '+str(s['revision'])+' · '+stamp(s['cutoff']))
    if s.get('changed'):out.append('Changed fields · '+', '.join(s['changed']))
    if s.get('shadow'):
        out.append('Experimental only · no prospective calibration. Original → shadow')
        for k,v in s['shadow'].items():
            if k in s['base'] and type(v) in (float,int) and isinstance(s['base'][k],(float,int)):
                out.append(f"{k} · {s['base'][k]:.4g} → {v:.4g}")
    for r in list(reports.values())[:3]:
        out.append(f"{r['source']} · {r['mode']} · {r['kind']} · valid {stamp(r['valid'])} · received {stamp(r['received'])}")
        if r.get('ref','') and r['ref'].startswith('https://'):out.append(r['ref'])
    return '\n'.join(out)[:3600]
