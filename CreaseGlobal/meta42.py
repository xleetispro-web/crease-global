"""Crease Meta Intelligence. One coordinator inside the existing supervised laptop cycle.
Private metadata and attributable research summaries only. There is no provider client here.
"""
import json,time,sqlite3,os,hashlib,math,shutil,collections as co
from contextlib import closing,contextmanager
import core,network39,control39,reward42,experiment42 as lab
REV='42a'
DAY=86400
DEFAULT=dict(optimization=True,rewards=True,research=True,training=True,suggestions=True,adaptive=True,deployment=False,paused=False,emergency=False)
PERIODS={'Health':180,'Daily':DAY,'Rewards':3*DAY,'Weekly':7*DAY}
# Missions are stable with respect to process IDs and model replacements.
MISSIONS=[
('Measure player form before every innings','Compare career and recent windows with shrinkage'),
('Track improvement and decline over time','Check 6, 12 and 24 month changes against recent games'),
('Identify repeatable batting technique evidence','Join permitted contact and shot observations to prior deliveries'),
('Identify variations and changes in bowling','Test verified pace, spin and variation tags by opponent'),
('Measure repeat batter versus bowler outcomes','Compare static and evolving duels using prior matches only'),
('Separate venue effects from competition effects','Measure global versus league-specific venue priors'),
('Follow documented changes on a playing surface','Find timestamped same-surface observations before the forecast'),
('Assemble weather forecasts available at issue time','Align forecast vintage, stadium and innings'),
('Separate wet-ball reports from atmospheric proxies','Require independently observed dew or wet-ball outcomes'),
('Extract permitted technical commentary','Validate contact tags against independent observations'),
('Identify score and chase pressure','Test pressure residuals by phase and format'),
('Track role, batting order and tactical changes','Compare with past lineups in the same competition'),
('Track partnerships and strike changes','Measure incremental effects after pressure controls'),
('Maintain league, season, ground and phase profiles','Compare hierarchical priors with broad venue fallback'),
('Verify authorized external evidence','Measure freshness, conflicting reports and available timestamps'),
('Track live player behaviour before outcomes','Check short prefixes against player history'),
('Identify repeatable forecast errors','Measure league and phase miscalibration across all six engines'),
('Design and compare bounded challengers','Freeze candidate versions and retain failures as well as gains')]
JOINT=[[1,2],[2,5],[6,14],[7,8,9],[10,3],[10,4],[11,13],[12,16],[17,18]]
def check(x):
    if not x:raise ValueError('Review the request or current state')
def js(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)
def digest(x):return hashlib.sha256(js(x).encode()).hexdigest()
def path():return core.DATA/'meta42.db'
def init(c):
    for sql in (
      'create table if not exists registry(i integer,rev text,body text,primary key(i,rev))',
      'create table if not exists flags(k text primary key,v integer)',
      'create table if not exists journal(seq integer primary key,at real,kind text,ref text,body text)',
      'create table if not exists reviews(seq integer primary key,kind text,at real,body text)',
      'create index if not exists schedule on reviews(kind,at desc)',
      '''create table if not exists work(id text primary key,src text,grouping text,signature text,created real,
         lead integer,config text,status text,priority integer default 0,attempts integer default 0,
         due real default 0,lease real,finished real,detail text,unique(src))''',
      'create index if not exists queue on work(status,due)',
      'create table if not exists artifacts(id text primary key,stamp real,sha text,body text)',
      'create table if not exists advice(id text primary key,at real,job text,kind text,body text,status text,until real)',
      'create index if not exists inbox on advice(at desc)',
      'create table if not exists grants42(id text primary key,scope text,stamp real)',
      'create table if not exists publications42(id text primary key,at real,version text,action text)'):
        c.execute(sql)
    for table in ('registry','reviews','journal','artifacts','publications42'):
        for op in ('update','delete'):
            c.execute(f"create trigger if not exists protect_{table}_{op} before {op} on {table} begin select raise(abort,'immutable');end")
    for i,(mission,obj)in enumerate(MISSIONS,1):
        item=dict(label=network39.MAP[i-1][0],mission=mission,objective=obj,
            partners=sorted({v for pair in JOINT if i in pair for v in pair if v!=i}),
            engines=lab.NAMES[:6],criteria='Independent paired contribution, repeatability, stability and cooldown')
        c.execute('insert or ignore into registry values(?,?,?)',(i,REV,js(item)))
    reward42.init(c)
    c.execute('pragma user_version=1')
@contextmanager
def db():
    p=path()
    check(not core.DATA.is_symlink() and not core.DATA.is_junction())
    if os.path.lexists(p):check(p.is_file() and not p.is_symlink() and p.stat().st_nlink==1)
    with closing(sqlite3.connect(p,timeout=4))as c:
        c.row_factory=sqlite3.Row
        c.execute('pragma trusted_schema=off')
        if c.execute('pragma user_version').fetchone()[0]!=1:
            with c:init(c)
        with c:yield c
def prefs(c):
    cfg=DEFAULT|{k:bool(v)for k,v in c.execute('select k,v from flags')}
    cfg['training']=(core.DATA/'manager35'/'auto').is_file()
    return cfg
def enabled(cfg):return cfg['optimization'] and not cfg['paused']and not cfg['emergency']
def stopped():
    if (core.DATA/'server35.flag').exists():return True
    with db()as c:
        p=prefs(c)
        return not (enabled(p)and p['training']and p['research'])
def journal(c,kind,key,v):
    c.execute('insert into journal(at,kind,ref,body)values(?,?,?,?)',(time.time(),kind,key,js(v)))
def suggest(c,kind,fields,job=None):
    if not prefs(c)['suggestions']:return
    key=digest([kind,job,fields.get('key')])[:22]
    c.execute("insert or ignore into advice values(?,?,?,?,?,'Open',0)",(key,time.time(),job,kind,js(fields)))
def latest(c,kind):
    return c.execute('select at,body from reviews where kind=? order by at desc limit 1',(kind,)).fetchone()
def due(c,kind,now):
    v=latest(c,kind)
    return not v or now-v[0]>=PERIODS[kind]-(2 if kind=='Health' else 0)
def review(c,kind,now,text,**metrics):
    c.execute('insert into reviews(kind,at,body)values(?,?,?)',(kind,now,js(dict(summary=text,**metrics))))
def scorecard(net):
    s=net.get('study',{})
    return [dict(name=name,previous=v[0],brier=v[1],loss=v[3],n=s.get('positions',0))for name,v in zip(lab.NAMES,s.get('metrics',[]))]
def inspect(c,net,now,system):
    metrics=scorecard(net);staff=net.get('workers',[])
    for w in staff:
        if w.get('missing'):
            suggest(c,'evidence',dict(key=w['i'],worker=w['label'],evidence=w['missing']))
    for k,values in net.get('windows',{}).items():
        fit,n,metric,old,new,*_=values
        if n>=200 and new>old:
            suggest(c,'bias',dict(key=digest([k,values]),worker='Horizon '+k,evidence=f'Historical n={n} · {metric} {old:.6f} → {new:.6f}'))
    if metrics:
        weak=max(metrics[:6],key=lambda v:v['brier']-v['previous'])
        if weak['brier']>=weak['previous']:
            suggest(c,'bias',dict(key=digest(metrics),worker=weak['name'],evidence=f"Replay n={weak['n']} · {weak['previous']:.8f} → {weak['brier']:.8f}"))
    if not system.get('paired'):suggest(c,'pair',dict(evidence='Laptop / server · no transfer acknowledgement'))
    if system.get('live')==0:suggest(c,'forward',dict(evidence='Paired prospective matches · 0'))
    advisor(c,staff,system)
    return metrics
def advisor(c,staff,system):
    """Only evidence-backed opportunities. No API calls, control changes or automated purchases."""
    if not prefs(c)['suggestions']:return
    if system.get('live')==0:
        suggest(c,'coverage43',dict(key='clock-pairs',evidence='0 independent settlements · delivery occurrence timestamps required'))
    missing=[w['label']for w in staff if w.get('missing')and w.get('label') and w.get('i') in (3,4,7,8,9,10,15)]
    if missing:
        suggest(c,'dataset43',dict(key=digest(sorted(missing)),evidence='Missing eligible observations · '+', '.join(missing)[:220]))
    if system.get('ram') is not None and system['ram']<1500*1024**2:
        suggest(c,'infra43',dict(key='low-memory',evidence=f"Free memory {system['ram']//1048576} MiB · optional training waits below 1,500 MiB"))
    for v in system.get('latency')or ():
        if v['stage']=='Receipt to publication' and v['n']>=20 and v['p95']>200:
            suggest(c,'infra43',dict(key='receipt-delay',evidence=f"Receipt to issue · n={v['n']} · p95 {v['p95']:.1f} ms"))
    seen=set()
    for sha,body in c.execute('select sha,body from artifacts order by stamp desc limit 24'):
        check(hashlib.sha256(body.encode()).hexdigest()==sha)
        r=json.loads(body)
        if r['group'] in seen:continue
        seen.add(r['group'])
        x,y=r['old'][-1],r['new'][-1]
        if y['loss']>x['loss'] or y['ece']>x['ece']:
            suggest(c,'model43',dict(key=sha,worker=r['group'],evidence=f"Development n={y['n']} · loss {x['loss']:.6f} → {y['loss']:.6f} · ECE {x['ece']:.6f} → {y['ece']:.6f}"))
def fresh_split(prev,split):
    # A changed wrapper hash or a new protected result must not retrain unchanged development games.
    prior={sig for batch in prev.get('cases',[]) for _,sig in batch}
    return any(r['sig']not in prior for batch in split for r in batch)
def plan(c,mem):
    # At most one experiment per immutable development input and implementation revision.
    # The primary queue is unaffected. The priority is advisory for this optional lane only.
    for source,group,sha in mem.execute("""select id,g,sha from experiment39 e where finished is not null and
        finished=(select max(finished) from experiment39 n where n.g=e.g) order by g='T20/male' desc,g='T20/female' desc,g"""):
        src=digest([lab.REV,source,sha])
        if c.execute('select 1 from work where src=?',(src,)).fetchone():continue
        data=lab.sources(mem,group)
        if data is None:continue
        sig,split,_=data
        key=digest([lab.REV,sig])[:24]
        if c.execute('select 1 from work where id=? or signature=?',(key,sig)).fetchone():continue
        league=co.Counter(r['comp']for r in split[-1]).most_common(1)[0][0] or 'Multiple'
        count=sum(len(x)for x in split)
        # Route the next eligible cohort to an observed weakness. Only earlier development
        # evidence can choose a focus. Every arm still runs and is reported, including losses.
        previous=c.execute('''select a.sha,a.body from work w join artifacts a on a.id=w.id
               where grouping=? order by a.stamp desc limit 1''',(group,)).fetchone()
        focus='Compare short and long player histories across phases'
        lead=14 if group.startswith('T20/') else min((1,2,5,6,11,13,16,17,18),
            key=lambda i:c.execute('select count(*) from work where lead=?',(i,)).fetchone()[0])
        if previous:
            check(hashlib.sha256(previous[1].encode()).hexdigest()==previous[0])
            prev=json.loads(previous[1])
            if not fresh_split(prev,split):continue
            candidate={'career':1,'recency':2,'evolving matchup':5,'global venue':6,'league venue':14,
                       'pressure left':11,'pressure right':13,'behaviour':16,'phase selector':17}
            key0=max(candidate,key=lambda k:prev['contrasts'][k][1])
            diff=prev['contrasts'][key0][1]
            if diff>0:
                lead=candidate[key0]
                focus=f'Recheck {key0} on new data after development Brier increased by {diff:.8f}'

        cfg=dict(objective='Compare phase selection with calibrated, loss-weighted and context-specific alternatives on fresh evidence.',
          workers=[1,2,5,6,11,13,14,16,17,18],league='Multiple',format=group,engine='All six',
          evidence=f'{count} eligible development games · {league} · {focus}',
          method='Earlier fit → calibration → later match blocks. Compare each engine, joint and individual arms. Day-cluster intervals with family correction.',
          dataset='Cricsheet · '+sig[:12],benefit='Lower Brier and log loss with stable calibration',resources='Laptop · one low-priority slot, bounded whole matches')
        c.execute("""insert into work(id,src,grouping,signature,created,lead,config,status)
            values(?,?,?,?,?,?,?,'Queued')""",(key,src,group,sig,time.time(),lead,js(cfg)))
        journal(c,'Assigned',key,dict(lead=lead,workers=cfg['workers'],signature=sig))
        suggest(c,'experiment',dict(worker=group,evidence=cfg['evidence']),key)
def recover(c,now):
    for row in c.execute("select id,attempts from work where status='Running' and lease<?",(now-180,)).fetchall():
        fail(c,row,now,'Interrupted')
def fail(c,row,now,kind):
    state='Held' if row['attempts']>=3 else 'Retry'
    c.execute('update work set status=?,detail=?,due=?,lease=null where id=?',
        (state,kind,now+180*max(row['attempts'],1),row['id']))
    journal(c,state,row['id'],dict(reason=kind))
def pick(c,now,bonus):
    choices=c.execute("select * from work where status in ('Queued','Retry') and due<=? order by priority desc,created",(now,)).fetchall()
    if not choices:return
    # Every third assignment goes to the oldest waiting task. Bounded waiting time outweighs any boost.
    turn=c.execute("select count(*)from journal where kind='Started'").fetchone()[0]
    def rank(v):
        share=bonus.get(v['lead'],{}).get('allocation',1)
        return (v['priority']*4+min(2,max(0,share-1))+(now-v['created'])/540,-v['created'])
    row=min(choices,key=lambda v:v['created']) if turn%3==2 else max(choices,key=rank)
    check(c.execute("update work set status='Running',lease=?,attempts=attempts+1 where id=? and status in ('Queued','Retry')",(now,row['id'])).rowcount==1)
    journal(c,'Started',row['id'],dict(priority=rank(row)[0],worker=row['lead'],pid=os.getpid(),turn=turn))
    return dict(row,attempts=row['attempts']+1)
def finish(c,row,r):
    check(r['weight']==0 and row['signature']==r['inputs'] and lab.m.ident(r['model'])==r['digest'])
    extra=r.get('correction43')
    if extra:
        check(extra['weight']==0 and extra['plan']['reference']==r['digest'] and lab.m.ident(extra['plan'])==extra['seal'])
        check(extra['n']==r['parts'][2])
    check(c.execute("select status from work where id=?",(row['id'],)).fetchone()[0]=='Running')
    body=js(r);now=time.time()
    c.execute("insert into artifacts values(?,?,?,?)",(row['id'],now,hashlib.sha256(body.encode()).hexdigest(),body))
    x=r['old'][-1];y=r['new'][-1];ci=r['contrasts']['phase selector']
    gain=ci[-1]!=None and ci[-1]<0 and y['loss']<x['loss'] and y['ece']<=x['ece']
    text=f"Development n={y['n']} · Brier {x['brier']:.8f} → {y['brier']:.8f} · ECE {x['ece']:.5f} → {y['ece']:.5f} · {r['model']['recent']}"
    decision='Qualify for independent research only' if gain else 'Retain baseline'
    if extra:
        s=extra['scores']['likelihood blend']
        text+=f" · Loss blend Brier {s['brier']:.8f}, loss {s['loss']:.8f}, ECE {s['ece']:.8f} · research only"
    c.execute("update work set status='Evaluated',finished=?,lease=null,detail=? where id=?",(now,text,row['id']))
    journal(c,'Evaluated',row['id'],dict(decision=decision,digest=r['digest'],seconds=r['seconds']))
    c.execute("update advice set status=? where job=? and status not in ('Rejected','Resolved')",(decision,row['id']))
    suggest(c,'analysis',dict(worker=row['grouping'],evidence=text,key=row['id'],decision=decision),row['id'])
def system_status():
    import manager35,major_live,live_costs
    out=dict(paired=manager35.status()['paired'],free=shutil.disk_usage(core.DATA).free)
    if (core.DATA/'crease.db').exists():
        with core.db()as c:
            out.update(live=major_live.verified(c,time.time()),target=c.execute('select target from live_controls').fetchone()[0])
            b=live_costs.budget(c,core.DATA,time.time())
            out.update(spend=b['estimated'],cap=b['cap'],alert=b['alert_inr'])
    return out
def maintenance(c,net,now,sys):
    cfg=prefs(c)
    if not enabled(cfg):return
    recover(c,now)
    if due(c,'Health',now):
        if sys.get('latency'):
            for v in sys['latency']:
                if v['stage']=='Receipt to publication' and v['n']>=20 and v['p95']>200:
                    suggest(c,'latency',dict(key=int(now/DAY),evidence=f"n={v['n']} · p95 {v['p95']:.1f} ms"))
        review(c,'Health',now,'Checked queue leases, disk, service and worker heartbeat',system=sys,master=net.get('master'))
        if sys.get('spend',0)>=sys.get('alert',1):suggest(c,'budget',dict(evidence='Monthly ledger reached alert level'))
    if due(c,'Daily',now):
        metrics=inspect(c,net,now,sys)
        review(c,'Daily',now,f'{len(metrics)} historical model rows reviewed · protected live results separate',scores=metrics,issues=net.get('alerts',[]))
    if due(c,'Rewards',now) and cfg['rewards']:
        state=reward42.review(c,now,adaptive=cfg['adaptive'])
        review(c,'Rewards',now,f"{sum(v['score']is not None for v in state.values())} workers with verified results",
          allocations={i:v['allocation']for i,v in state.items()},system=sys)
    if due(c,'Weekly',now):
        paired=net.get('study',{}).get('paired',{})
        review(c,'Weekly',now,f'{len(paired)} block comparisons · {len(net.get("windows",[]))} forecast horizons',
           collaboration=JOINT,paired=paired,research=summary(c),engines=scorecard(net),windows=net.get('windows',[]))
def run(mem,stop=lambda:False):
    if (core.DATA/'server35.flag').exists() or stop():return 'Paused'
    now=time.time()
    net=control39.details(mem)
    system=system_status()
    with db()as c:
        c.execute('begin immediate')
        maintenance(c,net,now,system)
        cfg=prefs(c)
        if not enabled(cfg) or not cfg['research'] or not cfg['training']:return 'Paused'
        memory=available_memory()
        if memory is not None and memory<1500*1024**2:return 'Waiting for RAM'
        if system['free']<1024**3:return 'Waiting for disk space'
        plan(c,mem)
        alloc=reward42.snapshot(c,now) if cfg['adaptive']and cfg['rewards'] else {}
        row=pick(c,now,alloc)
    if not row:return 'Unchanged'
    start=time.monotonic()
    try:
        def halted():
            if stop()or stopped():return True
            if time.monotonic()-start>90:raise TimeoutError()
            return False
        import research43
        report=research43.run(mem,row['grouping'],row['signature'],halted)
        if halted():raise InterruptedError()
        with db()as c:
            c.execute('begin immediate')
            cfg=prefs(c)
            if not enabled(cfg) or not cfg['research']:raise InterruptedError()
            finish(c,row,report)
        return 'Evaluated'
    except InterruptedError:
        with db()as c:
            c.execute("update work set status='Queued',lease=null,attempts=attempts-1 where id=?",(row['id'],))
            journal(c,'Paused',row['id'],{})
        return 'Paused'
    except Exception as exc:
        with db()as c:fail(c,row,time.time(),type(exc).__name__)
        raise

def available_memory():
    if os.name!='nt':return None
    import ctypes
    x=(ctypes.c_uint64*8)()
    x[0]=ctypes.sizeof(x)
    if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(x)):return x[2]
def summary(c):
    results=[]
    for ref,sha,body in c.execute('select id,sha,body from artifacts order by stamp desc limit 20'):
        check(hashlib.sha256(body.encode()).hexdigest()==sha)
        d=json.loads(body)
        results.append(dict(job=ref,format=d['group'],old=d['old'],new=d['new'],contrasts=d['contrasts'],
          support=d['model']['support'],observed={k:[v['best'],v['n']]for k,v in d['slices'].items()}))
    return results
def monitor():
    import timing42
    now=time.time()
    sys=system_status()
    sys.update(latency=[r for r in timing42.report()if r['n']],ram=available_memory())
    net=control39.report()
    with db()as c:
        c.execute('begin immediate')
        maintenance(c,net,now,sys)
        count=c.execute("select count(*) from work where status in ('Retry','Queued','Running')").fetchone()[0]
        return dict(status='Active' if enabled(prefs(c))else 'Paused',pending=count)
