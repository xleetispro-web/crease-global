"""One private horizon queue on the existing Major channel. No browser-triggered requests."""
import json,time,sqlite3,threading,math,context39 as flow
from datetime import datetime,timezone
import core,major_http as net,major_context as ctx,major_schedule as schedule,meteo_live as met,worker
from pulse_archive38 import digest
LOCK=threading.Lock()
TABLE='cg_ext_intel38'
AGENTS=[
 ('Match Horizon','major_live / major_schedule','Server','fixtures → coverage','180s',[]),
 ('Match Research','rss_live / news_weather','Server','licensed headlines → reviewed topics','source TTL',[10,15]),
 ('Ground Weather','major_context / atmos25','Server','coordinates → match hours','15 min live',[6,7,8,9]),
 ('Player Evolution','evolution38 / pulse_profiles38','Both','as-of archive → role windows','new prefix',[1,2,3,4,5]),
 ('League Venue Evolution','network39 / referee38','Laptop','league, venue → priors','new archive',[14]),
 ('Evidence Relay','intel38 / relay38','Both','revisions → as-of packet','material change',[15]),
 ('Sixth Sense','review17 / pulse_runtime38','Server','prefix → explanation','issued estimate',[11,12,13,16]),
 ('Learning Coach','pulse_jobs38 / laptop_cycle','Laptop','eligible origins → candidate','hourly check',[17,18]),
 ('Performance Referee','reward42 / pulse_audit38','Laptop','settled comparison → rank','locked blocks',[17]),
 ('Master Supervisor','worker / control39','Both','queues → recovery','180s',[])]
def schema(c):
    c.execute("create table if not exists cg_ext_intel38 (id text primary key,v_body TEXT,v_end REAL)")
def exists(c):
    return bool(c.execute("select 1 from sqlite_master where name=? and type='table'",(TABLE,)).fetchone())
def get(c,k,now=0):
    row=c.execute('select v_body from cg_ext_intel38 where id=? and v_end>?',(str(k),now)).fetchone()
    return json.loads(row[0]) if row else {}
def put(c,k,value,end=1e12):
    c.execute('insert or replace into cg_ext_intel38(id,v_body,v_end) values(?,?,?)',
              (str(k),json.dumps(value,separators=(',',':'),allow_nan=False),end))
def enabled(c):
    return exists(c) and get(c,'master').get('enabled',True) is True
def toggle(c,value):
    if type(value)!=bool:raise ValueError()
    schema(c);put(c,'master',dict(enabled=value,at=time.time()))
def interval(f,now):
    if f['status']!='Upcoming':return 900
    left=f['start']-now
    return 21600 if left>21600 else 3600 if left>3600 else 900
def next_time(f,now):
    if f['status']=='Live':return now+180
    if f['status']!='Upcoming':return None
    dates=[f['start']-3600,f['start']] # cheap watch and weather only
    return min([t for t in dates if t>now]+[now+interval(f,now)])
def access(c,now):
    cfg=c.execute('select enabled,pin,until from major_ctl where k=1').fetchone()
    if (worker.offline() or not cfg or not cfg[0] or now>=min(net.deadline(),cfg[2]) or not cfg[1]
        or cfg[1]!=net.pin(core.DATA) or c.execute('select paused from live_controls').fetchone()[0]):return
    return cfg[1],min(net.deadline(),cfg[2])
def weather(c,f,now,pin):
    site=ctx.site(f)
    if not site:return {'hold':'No exact stadium coordinates'}
    key,scope=ctx._location(site,pin)
    attempt,s,e=met._stored(c,key,scope)
    import stadium53
    expires=attempt+ctx.INTERVAL+300 if attempt else 0
    if not attempt or e or not attempt<=s.get('received',0)<=now<expires:
        return {'hold':'Grid unavailable or stale'}
    anchor=max(now,f['start']);hours=s.get('matchHours',s.get('atmos25',{}).get('rows',[]))
    rows=[v for v in hours if anchor-3600<v['valid']<=anchor+3600*(9 if f.get('format')!='T20' else 5)]
    if not rows:return {'hold':'No forecast in match hours'}
    units=dict(met.UNITS,air_c='°C',dew_c='°C',spread='°C',rain_interval_min='min')
    return dict(source='Open-Meteo',station=site,received=s['received'],issued=None,valid=rows[0]['valid'],
        expires=expires,current53=stadium53.meteo(s,site,now),hours=rows,grid=s['grid'],units={k:units[k] for k in rows[0] if k in units},
        kind='model grid; surface and dew unconfirmed')
def venue_time(f,ts):
    # UTC and IST are always available; do not guess a city's offset.
    zones={98:{'Melbourne':'Australia/Melbourne','Geelong':'Australia/Melbourne','Hobart':'Australia/Hobart',
        'Canberra':'Australia/Sydney'},153732:{'':'Asia/Kolkata'},146:{'':'Africa/Johannesburg'},
        462:{'':'Europe/London'},380155:{'':'America/Dominica'}}
    zones[98].update({'Sydney':'Australia/Sydney','Kilda':'Australia/Melbourne'})
    for text,name in zones.get(f.get('country_id'),{}).items():
        if text in (f.get('city') or ''):
            try:
                from zoneinfo import ZoneInfo
                return datetime.fromtimestamp(ts,ZoneInfo(name)).isoformat()
            except (ImportError,KeyError,OSError):
                fixed={'Asia/Kolkata':19800,'Africa/Johannesburg':7200,'America/Dominica':-14400}
                if name in ('Australia/Sydney','Australia/Melbourne','Australia/Hobart'):
                    # Exact 2026/27 AEDT interval in UTC, for embedded Windows without zoneinfo data.
                    if datetime(2026,10,3,16,tzinfo=timezone.utc).timestamp()<=ts<datetime(2027,4,3,16,tzinfo=timezone.utc).timestamp():
                        fixed[name]=39600
                if name in fixed:
                    from datetime import timedelta
                    return datetime.fromtimestamp(ts,timezone(timedelta(seconds=fixed[name]))).isoformat()
    return None

def descriptive(f):
    # Context lookup only, never an automatic production-model alias.
    import quality_venues as q
    loc=ctx.site(f)
    aliases={'Junction Oval, Melbourne':('6a114331','Australia'),
             'Barabati Stadium, Cuttack':('6cbe6b49','India'),'Sydney Cricket Ground':('3198489d','Australia')}
    if not loc or loc['venue'] not in aliases or f.get('format') not in q.FORMAT or f.get('gender') not in ('male','female'):return
    vid,country=aliases[loc['venue']]
    if datetime.fromtimestamp(f['start'],timezone.utc).date().isoformat()!=f['date']:return
    stat=q._load(vid,country,f['format'],f['gender'],f['date'])
    if not stat['n']:return
    summary=f"{loc['venue']} · {stat['n']} earlier matches through {stat['latest']} · first innings median {stat['first_total']['median']}"
    return dict(n=stat['n'],summary=summary,vid=vid,status='descriptive only')

def compile_packet(f,old,now,until,weather,news,brief,scope,claims=None):
    src,reference=flow.canonical(f)
    key=f['id'];start=f['start'];seen=f['received']
    if (type(key)!=int or key<=0 or type(seen) not in (int,float) or not 0<seen<=now<until
        or not math.isfinite(start) or start<=0):raise ValueError()
    fields=('id','start','league','league_id','season','season_id','format','gender','teams','team_ids','venue','venue_id',
            'country_id','city','status','provider_status','toss','xi_confirmed','target','revised','innings','legal','score','gaps','corrections')
    snap={k:f.get(k) for k in fields}
    snap['players']=[[x.get('team_id'),x.get('player_id')] for x in f.get('lineup') or [] if x.get('player_id')]
    if brief.get('start')!=start or brief.get('at',now)>now:brief={}
    if old.get('scope')!=scope:old={}
    # Receipt time does not change a content identity. Keep previous observation and actual revision times distinct.
    stable={k:v for k,v in snap.items() if k not in ('score','legal','provider_status','gaps','corrections','players')}
    stable['players']=sorted(snap['players'],key=str)
    identity=digest([src,reference,stable,flow.anchors(f),{k:v for k,v in weather.items() if k not in ('received','expires')},
                     news,claims or [],{k:v for k,v in brief.items() if k!='at'}])
    revised=identity!=old.get('revision')
    versions=old.get('versions',[])
    if revised:
        versions=(versions+[dict(at=now,id=identity,start=start,venue=snap['venue_id'],
                  weather=digest(weather.get('hours')),xi=digest(snap['players']))])[-24:]
    missing=[k for k in ('team_ids','venue_id','league_id','season','format','gender','toss','xi_confirmed') if not snap.get(k)]
    if not brief:missing.append('prior archive')
    if not weather.get('hours'):missing.append('match weather')
    if not news.get('Pitch'):missing.append('reported strip')
    if not news.get('Experts'):missing.append('attributed expert')
    ttl=90 if snap['status']=='Live' else 86400
    archived=dict(ground=brief.get('ground',{}).get('summary'),groundN=brief.get('ground',{}).get('n'),
                  teamForm=brief.get('teams'),players=len(brief.get('players',{})),at=brief.get('at'))
    v=dict(schema=1,revision=identity,serial=old.get('serial',0)+int(revised),versions=versions,
        first=old.get('first',now),changed=now if revised else old['changed'],received=seen,
        available=now if revised else old['available'],checked=now,due=next_time(f,now),stale=now-seen>=ttl,
        published=f.get('stamp'),effective=start,stadiumTime=venue_time(f,start),missing=missing,
        scope=scope,allowed='Private context only',expires=min(until,now+48*3600),
        numerical=False,independent=False,source=src,reference=reference,
        identity='provider fixture ID; cross-source equivalence unconfirmed',fixture=snap,weather=weather,
        archive=archived,news=news,grade='provisional',contradiction='review' if snap.get('gaps') else 'unknown')
    archived['form39']=brief.get('form39',{})
    archived['note']=brief.get('note')
    archived['prior39']=brief.get('prior39',{})
    return flow.revise(v,old,f,now,claims or [])
def refresh(c,now,pin,until):
    scope=digest(['private38',pin,until])
    count=changed=errors=idle=0
    c.execute("delete from cg_ext_intel38 where v_end<=?",(now,))
    # Read slim rows. Reuse detail only for current XI and venue. An earlier cancellation closes its job.
    rows=c.execute("""select id,status,summary,received from major_fixtures where status='Live' or
           (status='Upcoming' and start between ? and ?) order by start""",(now-86400,now+172800)).fetchall()
    active={str(row[0]) for row in rows}
    for k, in c.execute("select id from cg_ext_intel38 where id glob '[0-9]*'").fetchall():
        if k not in active:c.execute('delete from cg_ext_intel38 where id=?',(k,))
    import open_form43
    try:reports=open_form43.read(c,now)
    except (ValueError,TypeError,AttributeError,KeyError,sqlite3.Error,OSError):reports=[]
    for fid,status,raw,receipt in rows:
        try:
            f=json.loads(raw)
            if f['id']!=fid or f['status']!=status or receipt!=f['received']:raise ValueError()
            old=get(c,fid,now)
            if old.get('scope')!=scope:old={}
            if f.get('xi_confirmed') or f.get('toss') or status=='Live' or not f.get('city'):
                detail=c.execute('select detail from major_fixtures where id=?',(fid,)).fetchone()[0]
                if detail:
                    more=json.loads(detail)
                    if all(f.get(k)==more.get(k) for k in ('id','start','venue_id','teams','status','received')):f=more
            if status=='Upcoming' and (old.get('schema')!=2 or old.get('fixture',{}).get('start')!=f['start']):
                c.execute('update major_watch set prepare=?,brief=null where id=?',(now,fid))
            brief=schedule.brief(c,fid)
            try:w=weather(c,f,now,pin)
            except ctx.ERRORS:w={'hold':'Grid check failed'}
            try:news=ctx._news(c,f,now)
            except ctx.ERRORS:news={'News':'Headline review unavailable'}
            try:claims=flow.extracted(c,f,now)
            except ctx.ERRORS:claims=[];news['Extraction']='Awaiting checked evidence'
            claims.extend(x for x in reports if x['entity']==fid)
            v=compile_packet(f,old,now,until,w,news,brief,scope,claims)
            c.execute('delete from cg_ext_intel38 where id=?',('due:'+str(fid),))
            if v['revision']==old.get('revision'):
                idle+=1
                if old.get('due') and now<old['due']:
                    v['due']=old['due']
                    if (old['received']==receipt and old['stale']==v['stale'] and old['weather']==w and old.get('stateRevision')==v['stateRevision']):
                        count+=1
                        continue
            else:changed+=1
            if v['revision']!=old.get('revision'):
                # Append a compact immutable revision receipt. Never replicate a headline or private grid.
                log='rev:'+str(fid)+':'+str(v['serial'])+':'+v['revision']
                if not get(c,log):
                    put(c,log,{k:v[k] for k in ('serial','revision','received','available','lastCause','source','reference','scope')},v['expires'])
            put(c,fid,v,v['expires']);count+=1
        except ctx.ERRORS:
            errors+=1
            c.execute("delete from cg_ext_intel38 where id=?",(str(fid),))
    return dict(at=now,due=now+180,count=count,changed=changed,unchanged=idle,errors=errors)
def tick():
    if worker.offline() or not LOCK.acquire(False):return
    try:
        with core.db() as c:
            schema(c);now=time.time()
            if not enabled(c):return
            allowed=access(c,now)
            if not allowed:
                c.execute('delete from cg_ext_intel38 where v_end<=?',(now,))
                put(c,'run',dict(at=now,due=now+180,hold='Primary fixture collection paused or expired'));return
            last=get(c,'run')
            if 0<=now-last.get('at',0)<60 and not c.execute("select 1 from cg_ext_intel38 where id like 'due:%' and v_end>? limit 1",(now,)).fetchone():return
            result=refresh(c,now,*allowed)
            result['ms']=round((time.time()-now)*1000,2)
            put(c,'run',result)
        try:
            import tools38
            tools38.discover()
        except Exception:pass
        return result
    finally:LOCK.release()

def evidence(doc,evolution=None):
    s=doc['state'];key=s['fixture'];cut=doc['cutoff']
    if type(key)!=int or not (0<cut<=time.time()):return
    with core.db() as c:
        c.execute('pragma busy_timeout=30')
        if not enabled(c):return
        auth=access(c,time.time())
        if not auth:return
        v=get(c,key,time.time())
        if not v or v['scope']!=digest(['private38',*auth]):return
    f=v['fixture']
    # Only compatible contextual evidence crosses score revisions, never XI or score state.
    if (not v['available']<=cut or not 0<=cut-v['received']<(900 if f['status']=='Live' else 86400)
        or f['format']!=s['format'] or f['venue']!=s['venue'] or set(f['teams'])!=set(s['teams'])
        or f['gender']!=s['category'] or f['league']!=s['competition']
        or datetime.fromtimestamp(f['start'],timezone.utc).date().isoformat()!=s['date'] or f['gaps']):return
    import tools38
    if v['stale']:return
    args=dict(fixture=key,revision=v['revision'])
    roles=dict(asOf=v['available'],revision=v['revision'],snapshot=evolution) if evolution and evolution['cutoff']==s['date'] else None
    bundle={k:tools38.resolve(k,args,v,cut,roles) for k in tools38.NAMES}
    weather=bundle['get_venue_forecast']
    if v.get('claims'):
        import news_weather
        consent=news_weather._config()
        if not (consent.get('major') and consent.get('enabled')):v['claims']=[]
        import rss_live
        v['claims']=[x for x in v['claims'] if rss_live.valid(x['proof'],cut)]
    fields,states=flow.features(v,cut,weather,roles)
    return dict(ref=v['revision'],available=v['available'],received=v['received'],weather=digest(weather['hours']) if weather else None,
                vectorDigest=digest(fields),status39=states,watermark=cut,
                inputs={k:digest(x) for k,x in bundle.items() if x},use='local explanation audit only',weight=0)
def rewards(now):
    import meta42,reward42
    with meta42.db() as c:
        scores=reward42.snapshot(c,now)
    return {k:{a:x.get(a) for a in ('level','points','last','reason','changed','pending')} for k,x in scores.items()}
def report(c,now):
    status=dict(enabled=enabled(c),agents=AGENTS,run={},queue=[],catalog={},limits=[])
    if not exists(c):return status
    status.update(run=get(c,'run'),catalog=get(c,'catalog'))
    try:
        for t,body in c.execute("select at,detail from audit43 where verb='limits' order by at desc limit 3"):
            x=json.loads(body);status['limits'].append([t,x['previous'][0],x['total'],x['alert'],x['gemini']])
    except ctx.ERRORS:pass
    try:auth=access(c,now)
    except ctx.ERRORS:auth=None
    if auth:
        import open_form43
        try:reports=open_form43.read(c,now)
        except (ValueError,TypeError,AttributeError,KeyError,sqlite3.Error,OSError):reports=[]
        for row, in c.execute("select v_body from cg_ext_intel38 where id glob '[0-9]*' and v_end>?",(now,)):
            v=json.loads(row)
            if v['scope']!=digest(['private38',*auth]):continue
            # Never display expired claim details between scheduled polls.
            if v.get('claims'):
                try:v['claims']=flow.extracted(c,dict(v['fixture'],date=datetime.fromtimestamp(v['effective'],timezone.utc).date().isoformat()),now)
                except ctx.ERRORS:v['claims']=[]
                v['claims'].extend(x for x in reports if x['entity']==v['fixture']['id'] and x['available']<=v['available'])
            if v.get('weather',{}).get('expires',1e12)<=now:v['weather']={'hold':'Grid expired'}
            status['queue'].append(v)
        status['queue'].sort(key=lambda v:v['effective'])
        status['sources43']={}
        if c.execute("select 1 from sqlite_master where name='cg_ext_open43'").fetchone():
            import open_match43
            for name in open_match43.archive.SOURCES:
                rec=open_match43.get(c,name,now)
                status['sources43'][name]=dict(at=rec.get('at'),error=rec.get('error'),retry=rec.get('next'),reported=len(rec.get('notes',[])))
        status['coverage39']=flow.coverage(c,status['queue'],now)
        if c.execute("select 1 from sqlite_master where name='sm_cursor'").fetchone():
            a=c.execute("""select sum(coalesce(json_extract(metrics,'$.context39.count'),0)),sum(coalesce(json_extract(metrics,'$.scored'),0)),
                sum(coalesce(json_extract(metrics,'$.unclocked'),0)),sum(coalesce(json_extract(metrics,'$.late'),0))
                from sm_cursor where json_valid(metrics)""").fetchone()
            status['settled39']=[v or 0 for v in a]
    return status
