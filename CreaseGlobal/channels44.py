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
CHANNELS.update(form34='Form research',evolution35='Evolution research',licensed35='Licensed context',
                deep36='Deep research',players='Player histories',commentary='Commentary analysis',
                incremental='Incremental refit',wire='Commentary import')
HOSTS={'api.telegram.org':'telegram','api.sportradar.com':'sportradar','cricket.sportmonks.com':'sportmonks',
       'opencricketapi.com':'opencricket','generativelanguage.googleapis.com':'gemini',
       'api.openai.com':'openai','api.anthropic.com':'anthropic','api.groq.com':'groq',
       'api.open-meteo.com':'openmeteo','customer-api.open-meteo.com':'openmeteo',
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
    return db


def due(name):
    """Reserve before dispatch. Counters survive resets and cannot grant provider rights."""
    if name not in CHANNELS:return True
    try:
        with LOCK:
            data=settings()
            if blocked(data,name):return False
            gap,cap=data.get('limits',{}).get(name,[0,0])
            now=time.time()
            day=int(now//86400)
            with closing(ledger()) as db,db:
                db.execute('begin immediate')
                row=db.execute('select day,runs,stamp from meter where name=?',(name,)).fetchone()
                count=row[1] if row and row[0]==day else 0
                if (cap and count>=cap) or (row and gap and now-row[2]<gap):return False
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
            if action=='pause':active.add(name)
            elif action=='training' and name=='memory37' and q.get('confirm') is True:
                cfg=q['training']
                if set(cfg)!=set(DEFAULT_TRAINING) or not all(type(cfg[k])is int and low<=cfg[k]<=high
                    for k,low,high in [('start',0,23),('end',0,23),('ram',1500,1048576),('disk',2,10000)]):
                    raise ValueError('Invalid training schedule')
                data['training']=cfg
            elif action=='resume':active.discard(name)
            elif action=='disable':disabled.add(name)
            elif action=='enable':disabled.discard(name)
            elif action=='configure' and name not in ENGINES and name!='gating44':
                gap,cap=q['gap'],q['cap']
                if not all(type(v)is int and 0<=v<=mx for v,mx in ((gap,86400),(cap,100000))):
                    raise ValueError('Invalid limits')
                limits[name]=[gap,cap]
            elif action=='reset' and q.get('confirm') is True:
                limits.pop(name,None)
                disabled.discard(name)
                active.add(name)
            else:raise ValueError('Invalid action')
            if len(set(ENGINES)-active-disabled)<2:raise ValueError('Keep two shadow engines available')
            data['disabled']=sorted(disabled)
            data['paused'] = sorted(active)
            data['history'] = (data['history']+[dict(at=time.time(),name=name,action=action,limits=limits.get(name))])[-120:]
            release31.write(core.DATA/'channels44.dpapi',vault.transform(json.dumps(data).encode(),True))
        with closing(ledger()) as db:
            meters={k:dict(runs=n if day==int(time.time()//86400) else 0,stamp=t,success=s,errors=e)
                    for k,day,n,t,s,e in db.execute('select * from meter')}
            events={}
            for name,t,state in db.execute('select name,at,state from events order by id desc'):
                events.setdefault(name,[]).append(dict(at=t,state=state))
        return dict(history=data['history'],training=data.get('training',DEFAULT_TRAINING),channels=[
            dict(name=name,label=label,hold=name in data['paused'],disabled=name in disabled,
                 limits=None if name in ENGINES or name=='gating44' else limits.get(name,[0,0]),
                 meter=meters.get(name,{}),events=events.get(name,[]))
            for name,label in CHANNELS.items()])
