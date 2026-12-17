"""Weekly opening-score gate. Freeze first; evaluate only subsequent dates, never tune on them."""
from datetime import datetime,timezone,date,timedelta
from tempfile import NamedTemporaryFile
from pathlib import Path
import hashlib,json,math,os,statistics,time,threading
from collections import defaultdict
import world

LOCK=threading.RLock()
ID='opening-comparison-v1'
def sha(x):return hashlib.sha256(json.dumps(x,sort_keys=True,allow_nan=False,separators=(',',':')).encode()).hexdigest()
def enabled(x):
    return {k:v for k,v in x['groups'].items() if v['method']!='withheld' and v.get('context')}
def cmp(a,b):
    """One-sided paired day-clustered difference, with a conservative multi-group critical value."""
    z=[statistics.mean(y-x for x,y in zip(a[k],b[k],strict=True)) for k in sorted(a)]
    delta=statistics.mean(z)
    radius=3.5*statistics.stdev(z)/math.sqrt(len(z)) if len(z)>1 else None
    return dict(change=delta,upper=delta+radius if radius is not None else None,
                lower=delta-radius if radius is not None else None)
def assess(observed,incumbent,candidate,after,until):
    import retrain
    prev,alt=enabled(incumbent),enabled(candidate)
    if after<max(candidate['through'],incumbent['through']):raise ValueError('Evaluation precedes freeze')
    if not prev or prev.keys()!=alt.keys():return dict(action='Hold',reason='Incomparable groups',groups={})
    samples=defaultdict(lambda:defaultdict(lambda:defaultdict(list)))
    seen=set()
    for r in observed:
        if r['reason'] or not after<r['date']<=r['end']<=until:continue
        if r['id'] in seen:raise ValueError('Duplicate archived match')
        seen.add(r['id'])
        group=retrain.group(r)
        if group not in alt:continue
        x=retrain.context(r)
        y=json.loads(r['innings'])[0][1]
        names={'previous':prev[group],'candidate':alt[group]}
        names.update({n:dict(alt[group],method=n) for n in retrain.BASE})
        for name,spec in names.items():
            value=retrain.projected(spec,x)
            if not math.isfinite(value):raise ValueError('Invalid challenger output')
            samples[group][name][r['date']].append(abs(value-y))
    summary={};proceed=True;drift=False
    for key in sorted(alt):
        s=samples[key]
        days=len(s['candidate']);n=sum(map(len,s['candidate'].values()))
        rec=summary[key]=dict(days=days,matches=n,status='Waiting')
        if days<30 or n<60:
            proceed=False;continue
        mean={k:statistics.mean(i for a in d.values() for i in a) for k,d in s.items()}
        strongest=min(retrain.BASE,key=lambda n:mean[n])
        prior=cmp(s['previous'],s['candidate'])
        others={name:cmp(s[name],s['candidate']) for name in retrain.BASE}
        passed=(mean['candidate']<mean['previous'] and prior['upper']<0 and
                all(v['upper']<=0 and mean['candidate']<=mean[k] for k,v in others.items()))
        deteriorating=prior['lower']>0 and mean['candidate']>mean['previous']
        recent=sorted(s['candidate'])[-30:]
        window=cmp({t:s['previous'][t] for t in recent},{t:s['candidate'][t] for t in recent})
        if window['lower']>0:deteriorating=True
        rec.update(status='Drift' if deteriorating else 'Better' if passed else 'No evidence',
                   mae=mean,previous=prior,baseline=strongest,controls=others,recent=window)
        proceed=proceed and passed and not deteriorating;drift=drift or deteriorating
    complete=all(r['status']!='Waiting' for r in summary.values())
    decision='Drift' if drift else 'Eligible' if proceed else 'Reject' if complete else 'Waiting'
    return dict(action=decision,groups=summary,after=after,until=until)

def path(data):return Path(data)/'models'/'opening-watch.json'
def read(data):
    p=path(data)
    if not p.exists():return {}
    if p.is_symlink() or p.stat().st_size>16*1024*1024:raise ValueError('Invalid watch state')
    d=json.loads(p.read_bytes())
    if d['digest']!=sha(d['state']) or d['state']['schema']!=ID:raise ValueError('Review watch integrity')
    return d['state']
def status(data):
    try:return read(data).get('public',{'action':'Awaiting weekly evaluation'})
    except (OSError,ValueError,KeyError,TypeError):return {'action':'Review watch integrity'}
def store(data,s):
    p=path(data)
    raw=json.dumps(dict(state=s,digest=sha(s)),allow_nan=False).encode()
    if len(raw)>16*1024*1024:raise ValueError('Watch state too large')
    with NamedTemporaryFile(dir=p.parent,suffix='.pending',delete=False) as f:
        t=Path(f.name);f.write(raw);f.flush();os.fsync(f.fileno())
    try:os.replace(t,p)
    finally:t.unlink(missing_ok=True)
def cycle(data,report,now):
    """Do not substitute a new build while its previous challenger awaits untouched outcomes."""
    import retrain
    with LOCK:
        today=datetime.fromtimestamp(now,timezone.utc).date()
        if date.fromisoformat(report['through'])>today:raise ValueError('Future dataset')
        current=retrain.current(data)
        original=current
        replacement=None
        s=read(data)
        def reset(message):
            return dict(schema=ID,after=max(today.isoformat(),current['through']),incumbent=sha(current),
                frozen=report,mode='compare',public=dict(action=message,asof=today.isoformat(),through=report['through']))
        if not s:
            s=reset('Challenger frozen')
        elif s['incumbent']!=sha(current):
            raise ValueError('Incumbent changed outside comparison')
        else:
            a,b=(current,s['frozen']) if s['mode']=='compare' else (s['frozen'],current)
            end=(today-timedelta(days=2)).isoformat()
            with world.database() as db:
                rows=db.execute("select * from games where date>? and end<=? and reason='' order by date,id",(s['after'],end))
                metrics=assess(rows,a,b,s['after'],end)
            msg=metrics['action']
            # Only a brand new paired test may advance an opening model. Never change any wicket model.
            if s['mode']=='watch':
                if msg=='Drift':
                    replacement=a
                    current=a
                    s=reset('Rolled back')
                else:s['public'].update(action='Drift monitoring')
            elif msg=='Eligible':
                retrain.save(current,Path(data)/'models'/('opening-backup-'+sha(current)[:20]+'.json'))
                replacement=b
                s.update(mode='watch',incumbent=sha(b),after=today.isoformat(),frozen=a)
                s['public'].update(action='Advanced after comparison')
            elif msg in ('Drift','Reject','Hold'):
                s=reset('Incumbent retained')
            else:s['public'].update(action='Waiting for later matches')
            s['comparison']=metrics
            s['public'].update(asof=today.isoformat(),outcome=msg,groups=len(metrics['groups']))
        if replacement is not None:
            active=Path(data)/'models'/'opening.json'
            if sha(retrain.current(data))!=sha(original):raise ValueError('Concurrent model update')
            retrain.save(replacement,active)
            try:store(data,s)
            except BaseException:
                retrain.save(original,active)
                raise
        else:store(data,s)
        return s['public']
