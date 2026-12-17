"""Opt-in, private non-commercial historical weather research. No scheduler or live inputs."""
from pathlib import Path
from urllib.parse import urlencode
from datetime import datetime,timezone
import json,time,math
import core,worker,providers,live_costs,major_context as ctx,atmos25
HOST='single-runs-api.open-meteo.com'
MODEL='ecmwf_ifs025'
def request(day,site):
    return worker.endpoint('https://'+HOST+'/v1/forecast?'+urlencode(dict(latitude=site['lat'],longitude=site['lon'],
        models=MODEL,run=day+'T00:00',hourly='temperature_2m,dew_point_2m,relative_humidity_2m,wind_speed_10m,cloud_cover,precipitation',
        timezone='UTC',forecast_days=1)))
def parse(obj,site,day):
    t=atmos25.instant(day+'T00:00')
    if obj.get('utc_offset_seconds')!=0 or not (abs(obj['latitude']-site['lat'])<=.5 and abs(obj['longitude']-site['lon'])<=.5):raise ValueError('grid')
    stamps=obj['hourly']['time']
    if not stamps or stamps[0]!=day+'T00:00' or len(set(stamps))!=len(stamps):raise ValueError('run')
    rows=[r for t0 in (t-1,t+43200-1) for r in atmos25.parse(obj,t0)['rows'] if r['kind']=='forecast']
    if len(rows)!=24 or any(r['valid']!=t+3600*i or 'spread' not in r for i,r in enumerate(rows)):raise ValueError('hours')
    return dict(run=t,model=MODEL,available=None,retrieved=time.time(),source='https://open-meteo.com/en/docs/single-runs-api',
                credit='Open-Meteo / ECMWF · CC BY 4.0 · subset and derived spread',rows=rows,grid=[obj['latitude'],obj['longitude']])
def asof(record,cut,valid):
    # A run time alone is NOT an availability timestamp. These archive downloads
    # cannot retrospectively establish availability.
    if not record['run']<=record['retrieved']<=cut<=valid:return None
    return next((r for r in record['rows'] if r['valid']==valid),None)
def sample(folder,private_research=False):
    if private_research is not True:raise ValueError('Private non-commercial only')
    def check():
        with core.db() as c:
            b=live_costs.budget(c,core.DATA,time.time())
            if worker.offline() or b['paused'] or b['level'] in ('Stop','Review') or next(s for s in b['services'] if s['key']=='openmeteo')['per_thousand']:raise ValueError('Weather paused')
    import world
    for key,vid in [('1529312',46),('1529313',64)]:
        file=Path(folder)/('grid26-'+key+'.json')
        if file.exists():continue
        check()
        site=next(s[0] for k,s in ctx.ALIASES.items() if k[0]==vid)
        g=world.game(key)
        if g['venue']!=site['venue'] or g['date']!='2026-05-24':raise ValueError('Venue mismatch')
        u=request(g['date'],site)
        worker.reserve(worker.WEATHER)
        raw=worker.checked_get(u,{'Accept':'application/json'},256000,check)
        data=parse(providers.loads(raw),site,g['date'])
        with file.open('x',encoding='utf8') as out:json.dump(data,out,allow_nan=False)
        print(key,len(data['rows']),data['grid'])
        time.sleep(1)
