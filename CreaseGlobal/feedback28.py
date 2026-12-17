"""Restart-safe offline training supervisor and read-only owner projection."""
import os,sys,time,json,math,sqlite3,statistics
from pathlib import Path
from datetime import datetime,timezone,timedelta
from contextlib import closing
import core
DAY=86400
ROOT=Path(__file__).parent

def due(data,state,now):
    if not (data/'library.db').is_file():return False
    job=state.get('feedback',{});prev=job.get('stamp',0)
    if job.get('status')!='OK' or job.get('report',{}).get('waiting'):return now-prev>=3600
    return (not (data/'learning28.db').is_file() or now-prev>=DAY or
        state.get('archive',{}).get('stamp',0)>prev or utc(now)[:7]!=utc(prev)[:7])
def utc(t):return datetime.fromtimestamp(t,timezone.utc).date().isoformat()
def memory():
    if os.name!='nt':return None
    import ctypes as c
    class Info(c.Structure):
        _fields_=[('size',c.c_ulong),('faults',c.c_ulong)]+[(n,c.c_size_t) for n in 'peak rss a b d e f g'.split()]
    info=Info();info.size=c.sizeof(info)
    if c.windll.psapi.GetProcessMemoryInfo(c.c_void_p(-1),c.byref(info),info.size):return round(info.peak/1048576,2)
def counts(db):
    return [dict(x) for x in db.execute("""select feed,count(distinct id) matches,sum(total) attempts,
       sum((select count(*) from scores where game=id)) votes,
       sum((select count(*) from scores where game=id and free=0)) eligible
       from games where blocked='' group by feed""")]
def proc(db,now,rows,archive,study):
    import selection28 as s,ledger28 as l,form28
    old=db.execute('select version,stamp,decision from fits order by stamp desc limit 1').fetchone()
    previous=l.unpack(old[2]) if old else {}
    info=study['drift']
    new=db.execute("select count(*) from games where blocked='' and feed='Cricsheet update' and day>?",(previous.get('test',{}).get('end',''),)).fetchone()[0]
    ready=not old or (new>=12 and (now-old[1]>=DAY*7 or info['alarm']))
    summary=dict(fresh=new,trigger='Drift' if info['alarm'] else 'Weekly' if old else 'Initial',result='Waiting for more dated matches')
    if ready:
        started=time.perf_counter()
        points=list(s.examples(db))
        job=s.select(points)
        if job:
            model,d=job
            d['trees']=d['version']
            model['form'],d['form']=form28.learn(db,s.split(points))
            model['form_screen']=[name for name,stats in d['form']['candidates'].items()
                if stats['mix']>0 and all(stats['calibrated'][key]<min(d['scores'][b][key] for b in ('Champion','Phase prior')) for key in ('brier','logloss'))]
            d['form_screen']=model['form_screen']
            d['uncertainty']=s.intervals(s.split(points)[-1],model)
            model['selection']=d['trees']
            model['eligible']=d['screen'];model['cutoff']=d['test']['end']
            model['engine']=l.phase27.fingerprint()
            d.update(version=l.digest(model),wall=time.perf_counter()-started,trigger=summary['trigger'])
            if db.execute('insert or ignore into fits values(?,?,?,?)',(d['version'],now,l.pack(model),l.pack(d))).rowcount:
                db.execute('insert into actions values(?,?,?)',(now,d['version'],d['decision']))
                summary.update(result=d['decision'],version=d['version'])
            else:summary.update(result='Duplicate candidate suppressed')
    elif new>=12:summary.update(result='Waiting for weekly review')
    return summary

def cycle(data,state):
    import ledger28 as l,selection28 as s,form28,quality_learning
    if data.resolve()!=core.DATA.resolve():raise ValueError('Unexpected profile')
    start=time.time();cpu=time.process_time();today=utc(start)
    with closing(l.connect(data)) as db:
        with db:
            lease=db.execute("select stamp,state from jobs where name='batch'").fetchone()
            if lease and lease[1]=='Running' and 0<=start-lease[0]<1800:raise ValueError('Active batch')
            db.execute("insert or replace into jobs values('batch',?,'Running','')",(start,))
        try:
            intake=l.refresh(db,start,today)
            with db:
                profiles=l.profiles(db)
                forms=form28.update(db)
            # Bounded recent performance for the dashboard. Keep the underlying ledger.
            obs=[r for r in s.examples(db,limit=120) if r['feed']=='Cricsheet update']
            study=s.summarize(obs)
            study.update(drift=s.drift(obs),windows=s.horizons(db,min((x['day'] for x in obs),default=today)),counts=counts(db),
                profiles=profiles,forms=forms,archive=state.get('archive',{}).get('report',{}),
                alerts=db.execute("select count(*) from alerts").fetchone()[0],
                disputed=db.execute("select count(*) from games where blocked<>''").fetchone()[0])
            now=time.time()
            with db:
                study['training']=proc(db,now,obs,study['archive'],study)
                # Recompute the entire updated month (and open month) instead of slicing by arrival time.
                months={r[0] for r in db.execute("""select distinct substr(day,1,7) from games where feed='Cricsheet update' and
                    (loaded>=? or blocked<>'')""",(state.get('feedback',{}).get('stamp',0),))}
                months.update((today[:7],(datetime.fromtimestamp(start,timezone.utc).replace(day=1)-timedelta(days=1)).strftime('%Y-%m')))
                for month in months:
                    lo=month+'-01';hi=(datetime.fromisoformat(lo)+timedelta(days=32)).date().isoformat()[:7]+'-01'
                    data_rows=[x for x in s.examples(db,lo,limit=-1) if x['day']<hi and x['feed']=='Cricsheet update']
                    rev=s.summarize(data_rows)
                    rev.update(windows=s.horizons(db,lo,hi),drift=s.drift(data_rows))
                    db.execute('insert or replace into reports values(?,?,?)',(month,now,l.pack(rev)))
                track=quality_learning.status(data)
                code=(track.get('action') or 'Waiting')[:120]
                last=db.execute("select action from actions where model='Opening' order by stamp desc limit 1").fetchone()
                if not last or code!=last[0]:db.execute("insert into actions values(?,'Opening',?)",(time.time(),code))
                t=time.time()
                study.update(at=t,intake=intake,cpu=round(time.process_time()-cpu,3),wall=round(t-start,3),peak=memory())
                db.execute('insert into cycles values(?,?)',(t,l.pack(study)))
                db.execute("insert or replace into jobs values('batch',?,'OK',?)",(t,study['training']['result']))
            return dict(at=t,added=intake['added'],waiting=intake['waiting'],failed=intake.get('failed',0),seconds=study['wall'])
        except Exception as e:
            with db:db.execute("insert or replace into jobs values('batch',?,'Failed',?)",(time.time(),type(e).__name__))
            raise

def people(db,key):
    import ledger28 as l,world,form28
    if type(key)!=str or not key.isalnum() or len(key)>32:raise ValueError('Match')
    pick=db.execute("select day,cohort from games where id=? and blocked='' and feed='Cricsheet update'",(key,)).fetchone()
    if not pick:raise ValueError('Match unavailable')
    day,cohort=pick;fmt,gender=cohort.split('/')
    game=world.raw(key)['info'];ids=game['registry']['people']
    names={v:k for k,v in ids.items()}
    forms={};pairs=[]
    for role,pid,other,raw in db.execute('select role,pid,other,features from form28 where game=?',(key,)):
        x=l.unpack(raw)
        if any(d>=day for _,d in x['sources']):raise ValueError('Time')
        if role=='pair':
            if x['attempts']:pairs.append([names.get(pid,pid),names.get(other,other),x['balls'],x['runs'],x['outs'],len(x['sources'])])
        else:forms[pid,role]=[x['n'],x['balls'],x['runs'],x['outs']]
    rows=[]
    for team,players in game['players'].items():
        for name in players:
            pid=ids.get(name)
            ranks={f:[a,b] for f,a,b in db.execute('select format,bat_rank,bowl_rank from ranks28 where day=? and gender=? and pid=?',(day,gender,pid))}
            rows.append(dict(team=team,name=name,bat=forms.get((pid,'bat')),bowl=forms.get((pid,'bowl')),ranks=ranks))
    # This is an audit after prediction. Never substitute observed roles in the input.
    audit=db.execute("""select count(*) n,sum(striker is null) bat_missing,sum(arm is null) bowl_missing,
        coalesce(sum(striker<>batter),0) bat_changed,coalesce(sum(arm<>bowler),0) bowl_changed
        from scores join events using(game,inn,pos) where game=? and free=0""",(key,)).fetchone()
    import selection28
    measured=selection28.compare([dict(r) for r in db.execute("""select base,prior,v0,v1,v2,v3,v4,y
        from scores join events using(game,inn,pos) where game=? and free=0 order by inn,pos""",(key,))]) if audit[0] else {}
    return dict(players=rows,matchups=sorted(pairs,key=lambda r:-r[2]),date=day,cohort=cohort,audit=dict(audit),scores=measured)

def report(c,data,q):
    import maintenance,live_costs,radar27,ledger28 as l,quality_learning
    if set(q)=={'op','pid','role','day'}:
        import commentary32
        with closing(commentary32.cp.connect(data,True))as db:return commentary32.evolution(db,q['pid'],q['role'],q['day'])
    if set(q)=={'op','game'}:
        with closing(l.connect(data,True)) as db:return people(db,q['game'])
    if set(q)!={'op'}:raise ValueError('Unexpected arguments')
    now=time.time();state=maintenance.read();b=live_costs.budget(c,data,now)
    weekly=state.get('training',{}).get('report',{})
    context=weekly.get('conditions',{}).get('study',{})
    news=weekly.get('news',{})
    report=dict(research=dict(conditions=context.get('eligible_rows'),news=news.get('enabled'),
        observed=c.execute('select count(*) from situation_log').fetchone()[0] if c.execute("select 1 from sqlite_master where type='table' and name='situation_log'").fetchone() else 0,
        published=c.execute('select count(*) from sm_publication').fetchone()[0]),
       schedule={k:{j:v.get(j) for j in ('status','stamp','error')} for k,v in state.items() if k in ('training','feedback','archive','six')},
       pending=due(data,state,now),opening=quality_learning.status(data),
       spending={k:b[k] for k in ('estimated','cap','fixed','alert_inr','uncommitted')},gemini=b['gemini']['cap'],
       services=[[x['label'],x['calls']] for x in b['services']],radar=radar27.status(),
       live=[{k:json.loads(a[1]).get(k) for k in ('forecasts','scored','unclocked','missed','late','credit')}|{'fixture':a[0]} for a in c.execute('select fixture,metrics from sm_cursor order by seen desc limit 25')],
       rights=l.RIGHTS,engine=l.eg.VERSION,dbsize=0,cycle=None)
    import loop29,policy29,major_live
    report.update(six=loop29.report(data),provider_mode=policy29.active(),verified=major_live.verified(c,now),
        actual=dict(recorded=b['recorded'],reported=b['reported']))
    if report.get('six'):
        import study30
        report['checked30']=study30.owner(data)
        import study31,cycles31,trial31
        report['research31']=study31.owner()
        report['cycles31']=cycles31.report(data)
        try:report['trial31']=trial31.report()
        except (ValueError,OSError,KeyError,sqlite3.Error,TypeError):report['trial31']={}
        report['process31']=dict(peak=memory(),cpu_seconds=round(time.process_time(),2))
    import intake31,commentary32,research34
    for key,method in (('util35','report'),('evolution35','report'),('manager35','status'),('training35','report'),('sources35','report'),('context35','report'),('deep36','report'),('auto37','report'),('owner38','report'),('control39','report'),('relay38','report'),('offsite38','report')):
        try:report[key]=getattr(__import__(key),method)()
        except Exception as exc:report[key]=dict(error=type(exc).__name__)
    try:report['evolution34']=research34.report()
    except Exception as exc:report['evolution34']=dict(error=type(exc).__name__)
    report['commentary32']=commentary32.report(data)
    try:report['intake31']=intake31.report(c,data,report)
    except Exception as exc:report['intake31']=dict(error=type(exc).__name__)
    if not l.path(data).exists():return report
    with closing(l.connect(data,True)) as db:
        db.execute('begin')
        report['dbsize']=round(l.path(data).stat().st_size/1048576,2)
        report['job']=[list(x) for x in db.execute("select state,stamp,detail from jobs where name='batch'")]
        row=db.execute('select summary from cycles order by stamp desc limit 1').fetchone()
        if not row:return report
        recent=report['cycle']=l.unpack(row[0])
        recent['games']=list(recent['games'])
        report['proofs']=[]
        for v in db.execute('''select game,inn,pos,day,cohort,version,base,detail,y from scores join events using(game,inn,pos)
           join games on game=id where blocked='' and feed='Cricsheet update' and free=0 order by day desc,game,inn,pos desc limit 1'''):
            event=l.unpack(v['detail'])
            report['proofs'].append(dict(game=v['game'],position=v['pos'],inning=v['inn'],day=v['day'],group=v['cohort'],
                version=v['version'],base=v['base'],outcome=v['y'],engines=[dict(item,inputs=trace['inputs'],us=trace['us'],error=trace['error'])
                for item,trace in zip(event['votes'],event['trace'],strict=True)]))
        report['history']=[dict(at=t,scores=l.unpack(z)['scores']) for t,z in db.execute('select stamp,summary from cycles order by stamp desc limit 8')]
        report['actions']=[list(x) for x in db.execute('select * from actions order by stamp desc limit 12')]
        report['months']=[dict(month=m,at=t,scores=l.unpack(z)['scores']) for m,t,z in db.execute('select * from reports order by month desc limit 12')]
        report['games']=[list(x) for x in db.execute("select id,day,cohort,venue from games where blocked='' and feed='Cricsheet update' order by day desc,id limit 120")]
        row=db.execute('select stamp,decision from fits order by stamp desc limit 1').fetchone()
        if row:
            report.update(trained=row[0],candidate=l.unpack(row[1]),next_review=row[0]+7*DAY)
            trees=json.loads((ROOT/'trees28.json').read_bytes())
            if trees['version']==report['candidate']['trees']:report['trees']=trees
        report['weather']=json.loads((ROOT/'weather28.json').read_bytes())
    return report
