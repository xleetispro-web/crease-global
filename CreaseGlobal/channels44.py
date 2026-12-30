"""Owner scheduling holds. Every dispatch still needs its existing provider grants."""
import threading
import sqlite3
from contextlib import closing
from engine_global import NAMES
import time
import json
import core
import release31
import vault

CHANNELS = {
    'gating44':'Dynamic Context-Aware Engine Gating (shadow)',
    'providers':'Live providers', 'discovery':'Fixture discovery', 'major':'Sportmonks Major',
    'major_context':'Major context', 'public_rss':'RSS news', 'gemini':'Gemini news and weather',
    'weather':'Open-Meteo weather', 'conditions':'Condition bulletins', 'pitch':'Pitch intelligence',
    'intel':'News intelligence', 'gnews':'Headlines', 'research':'Evidence collection',
    'trial_fields':'Provider field checks', 'trial_history':'Provider history',
    'local_topics':'Local research', 'live_validation':'Independent validation',
    'meta42':'Meta research', 'memory37':'Learning worker', 'offsite38':'Offsite backups',
    'paired_sync':'Paired synchronization', 'outcomes34':'Outcome reconciliation',
    'relay38':'Relay', 'util35':'Resource monitoring', 'feeds':'Commentary and local feeds'
}
CHANNELS['weather49']='Stadium forecast · open weather'
CHANNELS['calendar43']='Open fixtures and recent results'
CHANNELS.update(form34='Form research',evolution35='Evolution research',licensed35='Licensed context',
                deep36='Deep research',players='Player histories',commentary='Commentary analysis',
                incremental='Incremental refit',wire='Commentary import')
HOSTS={'api.telegram.org':'telegram','api.sportradar.com':'sportradar','cricket.sportmonks.com':'sportmonks',
       'opencricketapi.com':'opencricket','generativelanguage.googleapis.com':'gemini',
       'api.openai.com':'openai','api.anthropic.com':'anthropic','api.groq.com':'groq',
       'api.met.no':'metnorway','api.open-meteo.com':'openmeteo','customer-api.open-meteo.com':'openmeteo',
       'single-runs-api.open-meteo.com':'openmeteo','cricsheet.org':'cricsheet','en.wikipedia.org':'wikimedia',
       'gnews.io':'gnews','www.cricinfo.com':'cricinfo','newsonair.gov.in':'akashvani',
       'www.hindustantimes.com':'hindustan','feeds.bbci.co.uk':'bbc'}
ENGINES={'engine'+str(i):name for i,name in enumerate(NAMES)}
CHANNELS.update({'api_'+v:'Connection · '+v for v in HOSTS.values()})
CHANNELS.update({k:'Shadow · '+v for k,v in ENGINES.items()})
LOCK = threading.RLock()
DEFAULT_TRAINING=dict(start=0,end=0,ram=1500,disk=2)

def training():
    with LOCK:return settings().get('training',DEFAULT_TRAINING)

def training_ready():
    import meta42,shutil
    try:
        cfg=training()
        start,end=cfg['start'],cfg['end']
        hour=time.gmtime().tm_hour
        inside=(start==end or start<=hour<end or (start>end and (hour>=start or hour<end)))
        return (inside and not paused('memory37') and (meta42.available_memory() or 0)>=cfg['ram']*1024**2
                and shutil.disk_usage(core.DATA).free>=cfg['disk']*1024**3)
    except Exception:return False


def settings():
    path = core.DATA/'channels44.dpapi'
    if not path.exists():
        return dict(paused=['gating44'], history=[])
    return json.loads(vault.read(path))


def paused(name):
    if name not in CHANNELS:
        return False
    with LOCK:
        try:
            return blocked(settings(),name)
        except (ValueError, KeyError, TypeError, OSError):
            return True


def blocked(data,name):
    return name in data['paused'] or name in data.get('disabled',[])


def ledger():
    db=sqlite3.connect(core.DATA/'dispatch44.sqlite',timeout=2)
    db.execute('create table if not exists meter(name text primary key, day int, runs int, stamp real, success real, errors int)')
    db.execute('create table if not exists events(id integer primary key,name text,at real,state text)')
    db.execute('create table if not exists usage46(name text,period text,bucket int,n int,primary key(name,period))')
    import collector34
    collector34.tables(db)
    return db

def windows(now):
    return dict(minute=int(now//60),hour=int(now//3600),day=int(now//86400),month=int(time.strftime('%Y%m',time.gmtime(now))))

def resources():
    import ctypes,shutil
    out={'free':shutil.disk_usage(core.DATA).free//2**30}
    try:
        k=ctypes.windll.kernel32
        m=(ctypes.c_uint64*8)()
        m[0]=64
        if k.GlobalMemoryStatusEx(ctypes.byref(m)):
            out.update(total=m[1]//2**20,available=m[2]//2**20)
        def sample():
            a,b,c=[ctypes.c_uint64() for _ in range(3)]
            if not k.GetSystemTimes(*(ctypes.byref(v) for v in (a,b,c))):raise OSError()
            return a.value,b.value+c.value
        i,t=sample()
        time.sleep(.12)
        j,u=sample()
        if u>t:out['cpu']=round(100*(1-(j-i)/(u-t)),1)
        pm=(ctypes.c_size_t*9)()
        if ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(-1),ctypes.byref(pm),ctypes.sizeof(pm)):
            out['rss']=pm[2]//2**20
    except (AttributeError,OSError):pass
    return out


def due(name,*,preview=False):
    """Reserve before dispatch. Counters survive resets and cannot grant provider rights."""
    if name in ('major','trial_fields','trial_history','major_context','discovery','incremental'):
        import roanuz66
        if not roanuz66.legacy_auto():return False
    if name not in CHANNELS:return True
    try:
        with LOCK:
            data=settings()
            if blocked(data,name):return False
            if name in ('major','providers','discovery','live_validation'):
                import pipeline47
                if not pipeline47.running(data,time.time()):return False
            if name.startswith('api_') and data.get('pauseCalls'):return False
            if name in ('meta42','deep36','evolution35','form34','incremental','local_topics','licensed35'):
                import meta42
                if (meta42.available_memory() or 0)<data.get('training',DEFAULT_TRAINING)['ram']*2**20:return False
            gap,cap=data.get('limits',{}).get(name,[0,0])
            now=time.time()
            day=int(now//86400)
            with closing(ledger()) as db,db:
                db.execute('begin immediate')
                row=db.execute('select day,runs,stamp from meter where name=?',(name,)).fetchone()
                count=row[1] if row and row[0]==day else 0
                if (cap and count>=cap) or (row and gap and now-row[2]<gap):return False
                if name.startswith('api_'):
                    import collector34
                    if not collector34.local_dispatch():return False
                    gate=db.execute('select retry,hold from transport34 where name=?',(name,)).fetchone()
                    if gate and (gate[0]>now or gate[1]):return False
                    cfg=data.get('allowances',{}).get(name,{})
                    usage={k:(bucket,n) for k,bucket,n in db.execute('select period,bucket,n from usage46 where name=?',(name,))}
                    pending=[]
                    for k,bucket in windows(now).items():
                        prev,n=usage.get(k,(-1,0))
                        if prev!=bucket:n=0
                        if k=='day':n=max(count,n)
                        if cfg.get(k) is not None and n>=cfg[k]:return False
                        pending.append((name,k,bucket,n+1))
                    if preview:return True
                    db.executemany('insert or replace into usage46 values(?,?,?,?)',pending)
                if preview:return True
                db.execute('insert into meter values(?,?,?,?,null,0) on conflict(name) do update set day=excluded.day,runs=excluded.runs,stamp=excluded.stamp',
                           (name,day,count+1,now))
                return True
    except (sqlite3.Error,OSError,ValueError,TypeError,KeyError):
        return False


def observed(name,state):
    if name not in CHANNELS:return
    if state not in ('Off','Blocked','OK','Paused','Error','Partial','Checked','HTTP success','HTTP failure','Unavailable'):
        state='Checked'
    try:
        with LOCK,closing(ledger()) as db,db:
            now=time.time()
            if state in ('Blocked','Error','Partial','HTTP failure','Unavailable'):
                db.execute('update meter set errors=errors+1 where name=?',(name,))
            elif state in ('OK','HTTP success'):
                db.execute('update meter set success=? where name=?',(now,name))
            db.execute('insert into events(name,at,state) values(?,?,?)',(name,now,state))
            db.execute('delete from events where name=? and id not in (select id from events where name=? order by id desc limit 12)',(name,name))
    except (sqlite3.Error,OSError):
        pass


def selection():
    with LOCK:
        data=settings()
        return [v for k,v in ENGINES.items() if not blocked(data,k)]


def control(q):
    with LOCK:
        data = settings()
        disabled=set(data.get('disabled',[]))
        limits=data.setdefault('limits',{})
        if q['op'] in ('hold44','manage44'):
            name = q['channel']
            if name not in CHANNELS:
                raise ValueError('Unknown channel')
            active = set(data['paused'])
            if q['op']=='hold44':
                if type(q['hold']) is not bool:raise ValueError('Invalid hold')
                action='pause' if q['hold'] else 'resume'
            else:
                action=q['action']
            if name=='major' and action in ('collect','pauseCapture','stopCapture','scheduleCapture','pauseCalls','resumeCalls','alertStop','alertWarn') and q.get('confirm') is True:
                import pipeline47 as pipe
                if action=='scheduleCapture':
                    if not all(type(q[k])==int and 0<=q[k]<=23 for k in ('start','end')):raise ValueError('Invalid UTC schedule')
                    data['hours']=[q['start'],q['end']]
                elif action in ('pauseCalls','resumeCalls'):data['pauseCalls']=action=='pauseCalls'
                elif action in ('alertStop','alertWarn'):data['alertStop']=action=='alertStop'
                elif action=='collect':
                    active.difference_update(pipe.WORK)
                    disabled.difference_update(pipe.WORK)
                elif action=='pauseCapture':active.update(pipe.WORK)
                else:
                    active.difference_update(pipe.WORK)
                    disabled.update(pipe.WORK)
            elif action in ('startStudy','pauseValidation','stopValidation') and name=='live_validation' and q.get('confirm') is True:
                if action=='startStudy':
                    disabled.discard(name)
                    active.discard(name)
                elif action=='pauseValidation':active.add(name)
                else:
                    disabled.add(name)
                    active.discard(name)
            elif action=='pause':active.add(name)
            elif action=='training' and name=='memory37' and q.get('confirm') is True:
                cfg=q['training']
                if set(cfg)!=set(DEFAULT_TRAINING) or not all(type(cfg[k])is int and low<=cfg[k]<=high
                    for k,low,high in [('start',0,23),('end',0,23),('ram',1500,1048576),('disk',2,10000)]):
                    raise ValueError('Invalid training schedule')
                data['training']=cfg
            elif action=='resume':active.discard(name)
            elif action=='disable':disabled.add(name)
            elif action=='enable':disabled.discard(name)
            elif action=='allowance' and name.startswith('api_') and q.get('confirm') is True:
                cfg=q['allowance']
                gap=q['gap']
                if (type(cfg)!=dict or set(cfg)!=set(windows(time.time())) or type(gap)!=int or not 0<=gap<=86400
                    or any(v is not None and (type(v)!=int or not 0<=v<=100000000) for v in cfg.values())):
                    raise ValueError('Invalid request limits')
                data.setdefault('allowances',{})[name]=cfg
                limits[name]=[gap,0]
            elif action=='configure' and not name.startswith('api_') and name not in ENGINES and name!='gating44':
                gap,cap=q['gap'],q['cap']
                if not all(type(v)is int and 0<=v<=mx for v,mx in ((gap,86400),(cap,100000))):
                    raise ValueError('Invalid limits')
                limits[name]=[gap,cap]
            elif action=='reset' and q.get('confirm') is True:
                limits.pop(name,None)
                data.get('allowances',{}).pop(name,None)
                disabled.discard(name)
                active.add(name)
            else:raise ValueError('Invalid action')
            if len(set(ENGINES)-active-disabled)<2:raise ValueError('Keep two shadow engines available')
            data['disabled']=sorted(disabled)
            data['paused'] = sorted(active)
            data['history'] = (data['history']+[dict(at=time.time(),name=name,action=action,limits=limits.get(name),allowance=data.get('allowances',{}).get(name),hours=data.get('hours'))])[-120:]
            release31.write(core.DATA/'channels44.dpapi',vault.transform(json.dumps(data).encode(),True))
        with closing(ledger()) as db:
            meters={k:dict(runs=n if day==int(time.time()//86400) else 0,stamp=t,success=s,errors=e)
                    for k,day,n,t,s,e in db.execute('select * from meter')}
            events={}
            periods=windows(time.time())
            for name,k,b,n in db.execute('select name,period,bucket,n from usage46'):
                if periods.get(k)==b:meters.setdefault(name,{})[k]=n
            for name,t,state in db.execute('select name,at,state from events order by id desc'):
                events.setdefault(name,[]).append(dict(at=t,state=state))
        return dict(history=data['history'],pauseCalls=bool(data.get('pauseCalls')),training=data.get('training',DEFAULT_TRAINING),channels=[
            dict(name=name,label=label,hold=name in data['paused'],disabled=name in disabled,
                 limits=None if name in ENGINES or name=='gating44' else limits.get(name,[0,0]),
                 allowance=data.get('allowances',{}).get(name,dict(day=limits.get(name,[0,0])[1] or None)),
                 meter=meters.get(name,{}),events=events.get(name,[]))
            for name,label in CHANNELS.items()])
