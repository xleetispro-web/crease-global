"""Cricket trial budget shared across site, diagnostics and scheduled readers.
Only keyed request fingerprints, counters and transport diagnostics. No provider body or model input."""
import hashlib,time,sqlite3,json,datetime as dt,re,math
from collections import Counter,defaultdict
from contextlib import closing
import core,radar19 as r,radar27 as old,providers,worker
BUDGET=800
FLOOR=194
def check(ok):
    if not ok:raise ValueError('Trial scope, quota or response could not be confirmed')
def key(s):return hashlib.sha256(s.encode('ascii')).hexdigest()
def open_scope():
    now=time.time()
    a=old.authority(now);r._pilot_check(a['pin'])
    with closing(sqlite3.connect(r._path(),timeout=6))as c,c:
        c.execute('begin immediate')
        c.execute('create table if not exists meter31(id integer primary key check(id=1),opened real,expires real,pin text,balance int,ceiling int,baseline int)')
        c.execute('create table if not exists field31(route text primary key,kind text,at real,code integer,ms real,summary text)')
        if c.execute('select count(*) from meter31').fetchone()[0]:return
        balance=min(a['remaining']-old.used(c,a['at']),a['limit']-old.used(c,now-a['period']*86400))
        check(a['period']==30 and a['limit']==1000 and a['included'] and FLOOR<balance<=994)
        c.execute('insert into meter31 values(1,?,?,?,?,?,?)',(now,a['expiry'],a['pin'],balance,min(BUDGET,balance-FLOOR),old.used(c,0)))
def remaining(c,now):
    if not c.execute("select 1 from sqlite_master where type='table' and name='meter31'").fetchone():return None
    begin,end,pin,balance,cap,base=c.execute('select opened,expires,pin,balance,ceiling,baseline from meter31').fetchone()
    spent=old.used(c,begin)
    check(old.used(c,0)==base+spent and 0<=cap<=min(BUDGET,balance-FLOOR))
    left=balance-spent;available=min(cap-spent,left-FLOOR)
    if now<begin or now+30>=end or r._pin()!=pin:available=0
    return dict(started=begin,expires=end,initial=balance,spent=spent,remaining=max(0,left),available=max(0,available),reserve=FLOOR,limit=cap)
def gate(c,now):
    m=remaining(c,now)
    if m is not None:
        check(m['available']>0)
        a=old.authority(now)
        check(a and a['remaining']-old.used(c,a['at'])>FLOOR and a['expiry']>=now+30)
        t=c.execute('select max(stamp) from (select stamp from attempts union all select stamp from scheduled where source=? )',(r.VENDOR,)).fetchone()[0]
        check(not t or now-t>=1.10)
        last=c.execute('select retry from radar_control where id=1').fetchone()
        check(not last or (last[0] or 0)<=now)
def request(date=None,event=None):
    check((event is None)!=(date is None))
    if date:
        check(dt.date.fromisoformat(date).isoformat()==date and dt.date.fromisoformat(date)<dt.datetime.now(dt.timezone.utc).date())
        path='schedules/'+date+'/schedule.json';kind='schedule'
    else:
        check(re.fullmatch(r.BODY,event))
        path='matches/'+event+'/timeline.json';kind='timeline'
    route=key(event or path)
    with worker.CHANNELS[r.HOST]:
        now=time.time();a=old.authority(now);pin=a['pin']
        r._pilot_check(pin)
        cfg=dict(plan='trial',limit=a['limit'],hour=a['limit'],match=event or 'schedule',snapshot27=a)
        with closing(sqlite3.connect(r._path())) as c:
            check(remaining(c,now) is not None)
            if c.execute("select 1 from field31 where route=? union all select 1 from radar_sample20 where route=?",(route,route)).fetchone():return None
        t=r.counters(cfg,now)
        delay=max(0,(t['wait_until'] or 0)-now+.12,worker.NEXT_REQUEST.get(r.HOST,0)-time.monotonic())
        check(delay<3)
        if delay:time.sleep(delay)
        start=time.time()
        cfg['claim31']=(route,kind)
        r._reserve(cfg,start,'schedule' if date else None)
        r._trial_usage(True)
        status=0;payload=None;meta={}
        try:
            with closing(worker.DirectTLS(r.HOST,worker.addresses(r.HOST)[0])) as conn:
                conn.set_debuglevel(0);r._pilot_check(pin)
                check(old.authority(time.time())==a and time.time()+30<a['expiry'])
                secret=providers.credentials(core.DATA,(r.VENDOR,))[r.VENDOR]
                check(providers.bindings({r.VENDOR:secret})[r.VENDOR]==pin)
                conn.request('GET','/cricket-t2/en/'+path,headers={'x-api-key':secret,'Accept':'application/json','Accept-Encoding':'identity'})
                with conn.getresponse() as res:
                    status=res.status
                    for k in ('x-ratelimit-remaining','x-quota-remaining','x-requests-remaining'):
                        v=res.getheader(k,'')
                        if v.isdigit() and len(v)<9:meta[k]=int(v)
                    if status!=200:
                        if status!=404:r._cooldown(res.getheader('Retry-After',''),86400 if status in (401,403,429) else 600)
                    else:
                        check(res.getheader('Content-Type','').split(';')[0].lower().strip()=='application/json' and res.getheader('Content-Encoding','identity')=='identity')
                        n=res.getheader('Content-Length');te=res.getheader('Transfer-Encoding')
                        check(te is None or n is None and te.lower()=='chunked')
                        limit=16*1024*1024
                        check(n is None or n.isdigit() and 0<int(n)<=limit)
                        raw=res.read(limit+1)
                        check(len(raw)<=limit and (not n or len(raw)==int(n)))
                        import feed
                        payload=json.loads(raw.decode('utf-8-sig'),object_pairs_hook=feed.unique,parse_constant=lambda _:check(False))
                        check(type(payload)is dict)
            if meta and min(meta.values())<=FLOOR:r._cooldown('',86400);raise ValueError('Check updated provider quota')
            if status not in (200,404):raise ValueError('Provider stopped trial evaluation')
            return (payload,route)
        finally:
            worker.NEXT_REQUEST[r.HOST]=time.monotonic()+1.12
            with closing(sqlite3.connect(r._path())) as c,c:
                c.execute('update field31 set code=?,ms=?,summary=? where route=?',(status,round(1000*(time.time()-start)),json.dumps(meta),route))
def record(route,stats):
    with closing(sqlite3.connect(r._path())) as c,c:
        row=c.execute('select summary from field31 where route=? and code=200',(route,)).fetchone()
        check(row)
        c.execute("update field31 set summary=? where route=?",(json.dumps(dict(json.loads(row[0]),audit=stats),allow_nan=False),route))

REGIONS={'IND':'South Asia','LKA':'South Asia','BAN':'South Asia','PAK':'South Asia','NPL':'South Asia','AUS':'Oceania','NZL':'Oceania','ZAF':'Africa','ZWE':'Africa','KEN':'Africa','ARE':'Middle East','OMN':'Middle East','GBR':'Europe','IRL':'Europe','ENG':'Europe','USA':'Americas','CAN':'Americas','TTO':'Americas','BRB':'Americas','GUY':'Americas','JAM':'Americas'}
def strata(event):
    t=event.get('tournament') or {};venue=event.get('venue') or {}
    fmt=t.get('type','other')
    if fmt not in ('odi','t20i','t20','test','first_class','t10','list_a','the_hundred'):fmt='other'
    gender={'men':'men','women':'women','male':'men','female':'women'}.get(t.get('gender'),'unknown')
    return fmt,gender,REGIONS.get(venue.get('country_code'),'unspecified')
def detail(payload,mid,now):
    check(payload.get('sport_event',{}).get('id')==mid)
    if payload.get('timeline') is None:payload=dict(payload,timeline=[])
    doc=r.profile(payload,mid,now)
    event=payload['sport_event']
    fmt,gender,region=strata(event)
    teams=event.get('competitors',[])
    team=len(teams)==2 and all(re.fullmatch(r'sr:competitor:[0-9]+',str(x.get('id',''))) for x in teams)
    phase=Counter();types=Counter();seen=flags=valid=0;last={};reasons=Counter()
    corrected=failed=without_score=extra_rows=0
    innings=set()
    ground=(event.get('venue') or {}).get('id') or ''
    tournament=(event.get('tournament') or {}).get('id') or ''
    for x in payload['timeline']:
        typ=x.get('type')
        if typ not in providers.DELIVERY_TYPES:continue
        types[typ]+=1
        a=x.get('batting_params') or {};b=x.get('bowling_params') or {}
        over=x.get('over_number');inning=x.get('inning')
        label='unknown'
        if type(over)is int and over>0:
            if fmt in ('t20','t20i'):label='early' if over<=6 else 'middle' if over<=15 else 'late'
            elif fmt in ('odi','list_a'):label='early' if over<=10 else 'middle' if over<=40 else 'late'
            elif fmt in ('test','first_class'):label='long'
        phase[label]+=1
        if type(inning)is not int:continue
        innings.add(inning)
        prior=last.get(inning,0);line=str(x.get('display_score','')).split('/')[0]
        if line.isdigit():
            score=int(line);last[inning]=score
            bat=a.get('runs_scored');ex=b.get('extra_runs_conceded',0)
            if type(bat)is int and type(ex)is int:
                seen+=1;flags+=int(score-prior!=bat+ex)
                try:
                    extra_rows+=int(ex>0)
                    flag=b.get('extra_runs_type')
                    if (ex and flag not in ('wide','no_ball','bye','leg_bye')) or (not ex and flag):raise ValueError()
                    norm=providers.batting_runs31(x,prior,ex,flag)
                    if norm+ex!=score-prior or typ=='six' and norm!=6 or typ=='boundary' and norm!=4 and ex<4:raise ValueError()
                    corrected+=1
                except (ValueError,KeyError,TypeError,providers.Reject):failed+=1
                if score-prior!=bat+ex:
                    code=b.get('extra_runs_type')
                    mode='inclusive' if score-prior==bat and ex else 'extras-only' if score-prior==ex and ex else 'unexplained'
                    reasons[mode+'/'+(code if code in ('wide','no_ball','bye','leg_bye') else 'unknown')]+=1
                if typ in ('boundary','six'):valid+=int(score-prior>=4)
    doc.update(checked_v2=corrected,errors_v2=failed,extras=extra_rows,innings=len(innings),
        ground=key(ground) if re.fullmatch('sr:venue:[0-9]+',ground) else '',
        competition=key(tournament) if re.fullmatch('sr:tournament:[0-9]+',tournament) else '')
    doc.update(fmt=fmt,gender=gender,region=region,team_ids=team,phases=dict(phase),types=dict(types),
        checked=seen,score_flags=flags,differences=dict(reasons),boundary_progress=valid,version=31)
    return doc

def sample(date,slots=5):
    result=request(date=date)
    if not result or not result[0]:return []
    obj,k=result
    audit,_=r._schedule(obj,time.time())
    record(k,audit)
    with closing(sqlite3.connect(r._path())) as c:
        seen=old.unseen(c,time.time())
    pending=[]
    for x in obj['sport_events']:
        mid=x.get('id')
        if not re.fullmatch(r.BODY,mid or '') or key(mid) in seen or x.get('status') not in ('closed','ended','finished'):continue
        fmt,g,reg=strata(x)
        league=x.get('tournament',{}).get('name','').lower()
        level=r._level({},x)
        if level in ('post','Conflicting'):continue
        preferred=any(s in league for s in ('big bash','premier league','world cup','super league','super smash','t20 blast','smat','mushtaq','vijay hazare','ranji','the hundred','caribbean premier','sa20','ilt20','super league','t20 league','blast','championship','psl','pakistan super','the ashes'))
        priority=(level not in ('advanced','fielding'),not preferred and fmt not in ('test','odi','t20i'),g!='women',mid)
        pending.append((priority,(fmt,g,reg),mid))
    used=Counter();data=[]
    while pending and len(data)<slots:
        candidate=min(pending,key=lambda s:(s[0][0],used[s[1]],*s[0][1:]))
        pending.remove(candidate)
        _,co,mid=candidate
        if used[co]>=2:continue
        used[co]+=1
        result=request(event=mid)
        if not result or not result[0]:continue
        packet,route=result
        s=detail(packet,mid,time.time());record(route,s)
        import field_watch44
        field_watch44.secondary(s,time.time())
        data.append((s['level'],s['fmt'],s['gender'],s['region'],s['delivery_events'],s['other_parameter_events'],s['checked'],s['score_flags']))
    return data

def totals(rows):
    acc=Counter();pitch=Counter();phase=Counter();types=Counter();areas=Counter();formats=Counter();genders=Counter()
    for row in rows:
        acc.update(row['counts']);pitch.update({k:int(v)for k,v in row['fields'].items()})
        phase.update(row['phases']);types.update(row['types']);areas[row['region']]+=1
        formats[row['fmt']]+=1;genders[row['gender']]+=1
    return dict(games=len(rows),events=sum(types.values()),counts=dict(acc),conditions=dict(pitch),phases=dict(phase),types=dict(types),regions=dict(areas),formats=dict(formats),divisions=dict(genders),
        teams=sum(bool(r['team_ids'])for r in rows),ordered=sum(bool(r['times_in_order'])for r in rows),
        extras=sum(r.get('extras',0)for r in rows),scored=sum(r.get('checked_v2',0)for r in rows),
        rejected=sum(r.get('errors_v2',0)for r in rows),formerly=sum(r.get('score_flags',0)for r in rows if 'checked_v2'in r),
        grounds=len({r['ground']for r in rows if r.get('ground')}),competitions=len({r['competition']for r in rows if r.get('competition')}),
        tagged=sum(bool(r.get('ground')) for r in rows))
def report():
    path=r._path()
    if not path.exists():return {}
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)) as c:
        c.execute('begin');now=time.time()
        m=remaining(c,now)
        if m is None or now>=m['expires']:return {}
        rows=list(c.execute("select kind,code,at,ms,summary from field31 order by at"))
        values=[json.loads(x[4]).get('audit',{})for x in rows if x[0]=='timeline']
        valid=[v for v in values if v.get('version')==31 and v['delivery_events']]
        levels=sorted({v['level']for v in valid})
        d=[i[2]for i in rows];times=sorted(r[3]for r in rows if r[3])
        scheduled=c.execute("select stamp from scheduled where source='sportradar' and stamp>=? order by stamp",(m['started'],)).fetchall()
        return dict(meter=m,timelines=len(values),schedules=len(rows)-len(values),codes=dict(Counter(str(r[1])for r in rows)),
           unique=len(valid),prior_schema=sum(bool(v) and v.get('version')!=31 for v in values),
           skipped=len(values)-len(valid),accepted_for_training=0,training_used=[0]*6,
           min_interval=min((b[0]-a[0] for a,b in zip(scheduled,scheduled[1:])),default=None),
           median_http=times[len(times)//2] if times else None,
           header_count=sum(any(k.startswith('x-') for k in json.loads(x[4])) for x in rows),
           totals=totals(valid),levels={k:totals([v for v in valid if v['level']==k])for k in levels})
def expire():
    # Remove expired trial diagnostics, retain the non-content accounting ledger.
    if not r._path().exists():return
    with closing(sqlite3.connect(r._path()))as c,c:
        if c.execute("select 1 from sqlite_master where type='table' and name='meter31'").fetchone():
            row=c.execute("select expires from meter31").fetchone()
            if row and time.time()>=row[0]:
                c.execute("delete from field31")
                c.execute("delete from radar_receipt24 where at<=?",(row[0],))

