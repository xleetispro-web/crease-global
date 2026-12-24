"""Private provider setup and claim triage. No purchases, activation of feeds, training or publication.
Only fixed anonymized research packets leave this process after a confirmed owner request.
"""
import hashlib,json,os,re,threading,time
from tempfile import NamedTemporaryFile
import accounts40,activation,activation_cricket,assistant_transport41 as google,core,language43 as lang
import live_costs as costs,news_weather as nw,vault,worker
from language43 import check

DAY=86400
AGE=30*DAY
LOCK=threading.Lock()
EXTERNAL=('openai','anthropic','groq')
PREFIX={'openai':r'sk-(?!ant-)|sk-proj-', 'anthropic':'sk-ant-', 'groq':'gsk_'}
def init(c):
    # Never executescript: do not implicitly release a writer reservation.
    c.execute("""create table if not exists route43(
        provider text primary key, cfg text not null, pin text not null, version integer not null)""")
    c.execute("""create table if not exists request43(
        id integer primary key, provider text, model text, version integer, task text, kind text,
        started real, month text, milli integer, status text, retry real,
        ms real, tin integer, tout integer, challenge text, gemini integer)""")
    c.execute('create index if not exists recent43 on request43(provider,started)')
    c.execute('create index if not exists challenge43 on request43(provider,version,task,kind,id)')
    c.execute('create index if not exists spend43 on request43(provider,month)')
    c.execute('create table if not exists audit43(at real,verb text,detail text)')
    for action in ('delete','update'):
        c.execute(f"""create trigger if not exists audit43_{action} before {action} on audit43
                      begin select raise(abort,'append only');end""")
def audit(c,verb,detail):
    c.execute('insert into audit43 values(?,?,?)',(time.time(),verb,lang.js(detail)))
def path(provider):
    root=activation.keypath(core.DATA,'gemini')
    if provider=='gemini':return root
    check(provider in EXTERNAL)
    loc=root.with_name('model43-'+provider+'.dpapi')
    check(not loc.is_symlink() and not loc.is_junction() and (not loc.exists() or
         loc.is_file() and loc.stat().st_nlink==1 and 0<loc.stat().st_size<=16384))
    return loc
def pin(provider):
    loc=path(provider)
    return hashlib.sha256(loc.read_bytes()).hexdigest() if loc.exists()else ''
def valid(provider,key):
    if provider=='gemini':return lang.g.valid_key(key)
    return type(key)is str and re.fullmatch('(?:'+PREFIX[provider]+r')[A-Za-z0-9_-]{16,480}',key)is not None
def write(provider,key):
    check(provider in EXTERNAL and valid(provider,key))
    loc=path(provider)
    blob=vault.transform(key.encode('ascii'),True)
    check(vault.transform(blob,False)==key.encode('ascii'))
    tmp=None
    loc.parent.mkdir(exist_ok=True)
    try:
        with NamedTemporaryFile(dir=loc.parent,prefix='.model43-',suffix='.tmp',delete=False)as f:
            tmp=f.name
            f.write(blob)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp,loc)
    finally:
        if tmp and os.path.exists(tmp):os.unlink(tmp)
def profile(c,p):
    check(type(p)is str and p in lang.MODELS)
    row=c.execute('select cfg,pin,version from route43 where provider=?',(p,)).fetchone()
    if row is None:return dict(tasks=[],model=lang.MODELS[p][0],monthly=0,daily=0,per=0), '',0
    d=json.loads(row[0])
    check(set(d)=={'tasks','model','monthly','daily','per'} and d['model']in lang.MODELS[p] and all(t in lang.TASKS for t in d['tasks']))
    return d,row[1],row[2]
def save(c,q):
    p=q['provider']
    d,bound,version=profile(c,p)
    check(q['version']==version and type(q['version'])is int)
    if q['op']=='disable':
        d['tasks']=[]
        if q.get('forget')is True:
            check(p in EXTERNAL)
            path(p).unlink(missing_ok=True)
            bound=''
    else:
        tasks=q['tasks']
        check(type(tasks)is list and 1<=len(tasks)<=len(lang.TASKS) and len(set(tasks))==len(tasks) and set(tasks)<=set(lang.TASKS))
        check(q['model'] in lang.MODELS[p] and q['authorized'] is True)
        d.update(tasks=tasks,model=q['model'])
        if p in EXTERNAL:
            d.update(monthly=costs.check(q['monthly'],1,100000000),daily=costs.check(q['daily'],1,1000000),
                     per=costs.check(q['per'],1,100000000))
            check(d['per']<=100*d['monthly'])
            if q.get('secret'):write(p,q['secret'])
        else:
            check(not q.get('secret'))
        bound=pin(p)
        check(bound)
    c.execute('insert or replace into route43 values(?,?,?,?)',(p,lang.js(d),bound,version+1))
    audit(c,q['op'],dict(provider=p,profile=d,version=version+1))
def ceiling(c,q):
    total=costs.check(q['cap'],0,100000000)
    gem=costs.check(q['gemini'],0,100000000)
    alert=costs.check(q['alert'],1,100)
    old=costs.budget(c,core.DATA,time.time())
    check(q['prior']==[old['cap'],old['gemini']['cap'],old['alert'],old['ceiling']])
    check(gem<=total or gem==old['gemini']['cap'])
    if total>old['cap'] or gem>old['gemini']['cap'] or alert>old['alert']:
        check(q.get('raiseApproved')is True)
    c.execute("create table if not exists approval48(seq integer primary key,at real,total integer,ai integer,alert integer,previous integer,prior_ai integer)")
    c.execute('insert into approval48(at,total,ai,alert,previous,prior_ai) values(?,?,?,?,?,?)',
              (time.time(),total,gem,alert,*costs.saved_limits(c)))
    c.execute('insert or replace into limits43 values(1,?,?)',(total,gem))
    c.execute('update live_controls set cap=?,alert=? where id=1',(total,alert))
    audit(c,'limits',dict(previous=q['prior'],total=total,gemini=gem,alert=alert))
def latest(c,p,v,t,now):
    r=c.execute("""select started,status,ms,challenge from request43 where provider=? and version=? and task=?
        and kind='bench' order by id desc limit 1""",(p,v,t)).fetchone()
    if not r:return None
    d=json.loads(r[3])if r[3]else {}
    return dict(d,at=r[0],ms=r[2],code=r[1],eligible=bool(r[1]=='ok' and d.get('rev')==lang.REV and
                d.get('passed') and now-AGE<=r[0]<=now))
def usage(c,p,now):
    held=c.execute('select coalesce(sum(milli),0) from request43 where provider=? and month=?',(p,costs.month(now))).fetchone()[0]
    n=c.execute('select count(*) from request43 where provider=? and started>?',(p,now-DAY)).fetchone()[0]
    retry=c.execute('select max(retry) from request43 where provider=?',(p,)).fetchone()[0] or 0
    return dict(used=held/1000,calls=n,next=retry if retry>now else None)
def availability(c,p,cfg,pinned,now,b):
    import channels44
    if channels44.paused('api_'+p):return 'Connection paused by owner'
    if not cfg['tasks']:return 'Off'
    if not pinned or pin(p)!=pinned:return 'Save approval for the current key'
    if worker.offline()or b['paused']or worker.setting(c)<=0:return 'Requests paused'
    if b['level'] in ('Stop','Review'):return 'Check overall spending limit'
    u=usage(c,p,now)
    if u['next']:return 'Cooldown'
    if p=='gemini':
        if not nw._config().get('enabled'):return 'Check Gemini setup'
        return google.meter(c).get('reason')or ''
    if u['calls']>=cfg['daily']:return 'Rolling 24-hour limit'
    if worker.general_calls(c)>=worker.setting(c) and not worker.policy29.active():return 'Shared daily limit'
    if round(u['used']*1000)+cfg['per']*10>cfg['monthly']*1000:return 'Provider limit'
    if cfg['per']*10>round(b['uncommitted']*1000):return 'Protect Gemini and monthly allowance'
    if any(v['key']=='language43' and v['per_thousand'] for v in b['services']):return 'Clear duplicate model pricing'
    return ''
def card(c,p,now,b):
    cfg,pinned,v=profile(c,p)
    try:
        saved=bool(pin(p))
        reason=availability(c,p,cfg,pinned,now,b)
    except Exception:
        saved=False
        reason='Review protected settings'
    return dict(cfg,provider=p,label=lang.NAMES[p],options=lang.MODELS[p],version=v,saved=saved,reason=reason,
                usage=usage(c,p,now),benchmarks={t:latest(c,p,v,t,now)for t in lang.TASKS})
def status():
    with core.db()as c:
        init(c)
        now=time.time()
        b=costs.budget(c,core.DATA,now)
        us=dict(month=b['month'],cap=b['cap'],ceiling=b['ceiling'],estimated=b['estimated'],alert=b['alert'],
                threshold=b['alert_inr'],saved48=costs.saved_limits(c),gemini=b['gemini']['cap'],geminiUsed=b['gemini']['estimated'],
                remaining=b['uncommitted'],level=b['level'])
        recent=[dict(r)for r in c.execute("""select started,provider,model,task,kind,status,ms,milli,tin,tout
                  from request43 order by id desc limit 12""")]
        feeds=activation_cricket.status(core.DATA)
        return dict(budget=us,providers=[card(c,p,now,b)for p in lang.NAMES],tasks=lang.TASKS,
            local={t:lang.local(t)for t in lang.TASKS},recent=recent,
            cricket=[dict(name=p,key=f['key'],state=feeds['state'],live=f['live'],schedule=f['schedule'])
                     for p,f in feeds['providers'].items()])
def route(c,t):
    now=time.time()
    b=costs.budget(c,core.DATA,now)
    candidates=[]
    for p in lang.NAMES:
        try:row=card(c,p,now,b)
        except (ValueError,TypeError,KeyError,OSError):continue
        test=row['benchmarks'][t]
        if t in row['tasks']and not row['reason']and test and test['eligible']:
            candidates.append((-test['hits'],test['ms'],p,row['version']))
    return [(p,v)for _,_,p,v in sorted(candidates)]
def reserve(c,p,v,t,kind):
    now=time.time()
    c.execute('begin immediate')
    cfg,bound,rev=profile(c,p)
    check(v==rev and t in cfg['tasks'] and kind in ('bench','review'))
    b=costs.budget(c,core.DATA,now)
    check(not availability(c,p,cfg,bound,now,b))
    if kind=='review':check((latest(c,p,v,t,now)or {}).get('eligible'))
    # Re-read under the same serialized writer reservation. An account change requires reapproval.
    blob=path(p).read_bytes()
    check(hashlib.sha256(blob).hexdigest()==bound)
    key=vault.transform(blob,False).decode('ascii')
    check(valid(p,key))
    uid=google_cfg=None
    if p=='gemini':
        google_cfg=nw._config()
        check(google_cfg.get('pin')==bound)
        c.commit()
        uid=google.reserve(c,google_cfg)
        milli=c.execute('select milli from assist41_meter where attempt=?',(uid,)).fetchone()[0]
        c.execute('begin immediate')
    else:
        # Count the full owner-declared per-call ceiling, even after errors, no speculative release.
        milli=cfg['per']*10
        costs.reserve(c,core.DATA,lang.HOST[p],now)
        check(c.execute("""update call_costs set milli_inr=milli_inr+?
                   where month=? and service='language43'""",(milli,b['month'])).rowcount==1)
        c.execute('insert into usage values(?,?,?,?)',(worker.day(),lang.HOST[p],0,now))
    rid=c.execute("""insert into request43(provider,model,version,task,kind,started,month,milli,status,retry,gemini)
           values(?,?,?,?,?,?,?,?,'pending',?,?)""",(p,cfg['model'],v,t,kind,now,b['month'],milli,now+120,uid)).lastrowid
    c.commit()
    return rid,key,cfg['model'],google_cfg,uid,bound
def attempt(p,v,t,kind,rows):
    # Gemini retains its project quota, opt-in, cooldown, assistant sublimit and charge settlement.
    if p=='gemini':
        if not nw.LOCK.acquire(False):return dict(provider=p,code='withheld')
        try:return perform(p,v,t,kind,rows)
        finally:nw.LOCK.release()
    return perform(p,v,t,kind,rows)
def perform(p,v,t,kind,rows):
    with core.db()as c:
        try:rid,key,model,gcfg,uid,bound=reserve(c,p,v,t,kind)
        except Exception:
            c.rollback()
            return dict(provider=p,code='withheld')
        start=time.perf_counter()
        result=dict(code='transport')
        try:
            check((not uid or gcfg==nw._config()) and profile(c,p)[1:]==(bound,v))
            check(pin(p)==bound and not c.execute('select paused from live_controls').fetchone()[0])
            result=lang.request(p,model,key,rows)
        except Exception:pass
        finally:del key
        ms=round((time.perf_counter()-start)*1000,2)
        now=time.time()
        if uid:google.finish(c,gcfg,uid,result)
        c.execute('begin immediate')
        try:
            valid_state=pin(p)==bound and profile(c,p)[1:]==(bound,v) and (not uid or gcfg==nw._config())
        except Exception:valid_state=False
        if not valid_state:result=dict(code='denied',retry=result.get('retry'))
        code=result['code']
        check(code in lang.g.MESSAGES)
        wait=max(result.get('retry')or 0, {'ok':2,'quota':3600,'access':DAY,'model':DAY,'key':DAY}.get(code,120))
        challenge=None
        if kind=='bench' and code=='ok':challenge=lang.js(dict(lang.score(t,result['answers']),rev=lang.REV))
        c.execute("""update request43 set status=?,retry=?,ms=?,tin=?,tout=?,challenge=?,
          milli=coalesce((select milli from assist41_meter where attempt=?),milli)where id=? and status='pending'""",
          (code,now+wait,ms,result.get('input_tokens'),result.get('output_tokens'),challenge,uid,rid))
        out=dict(provider=p,model=model,code=code,ms=ms)
        if kind=='review' and code=='ok':out['label']=lang.safe(rows[0],result['answers'][0])
        return out
def review(q):
    t=q['task']
    row=lang.packet(t,q['text'])
    check(type(q['hosted'])is bool and q['permitted']is True)
    trace=[]
    if q['hosted']:
        # Every fallback must also be authorized for this task and this owner request.
        with core.db()as c:candidates=route(c,t)
        check(type(q['approved'])is dict)
        for p,v in candidates:
            if q['approved'].get(p)!=v:continue
            out=attempt(p,v,t,'review',[row])
            trace.append(out)
            if out['code']=='ok':
                return dict(task=t,cue=row['cue'],label=out['label'],provider=p,trace=trace)
            if len(trace)>=2:break
    return dict(task=t,cue=row['cue'],label=lang.safe(row,lang.rules(row)),provider='local',trace=trace)
def dispatch(q):
    check(type(q)is dict)
    if q=={'op':'status'}:return status()
    op=q['op']
    check(op in ('limits','save','disable','bench','review') and q['confirm']is True)
    with core.db()as c:
        accounts40.reauth(c,q.get('current'))
    with LOCK:
        with core.db()as c:
            init(c)
            if op in ('limits','save','disable'):
                c.execute('begin immediate')
                if op=='limits':ceiling(c,q)
                else:save(c,q)
        if op in ('bench','review'):
            check(q['task']in lang.TASKS)
            if op=='review':
                output=review(q)
                return dict(status(),result=output)
            p=q['provider']
            check(p in lang.MODELS and type(q['version'])is int)
            res=attempt(p,q['version'],q['task'],'bench',lang.probes(q['task']))
            return dict(status(),message='Capability check · '+res['code'])
        return dict(status(),message='Saved locally. No billing changes.')
def handle(env,respond):
    import membership
    try:
        raw=env['wsgi.input'].read(6145)
        check(len(raw)<=6144)
        q=json.loads(raw,object_pairs_hook=membership.no_duplicates)
        return respond('200 OK',dispatch(q))
    except (ValueError,TypeError,KeyError,AttributeError,OverflowError,RecursionError):
        return respond('403 Forbidden',dict(error='Check password, authorization, key and current limits. Use one short English claim.'))
    except Exception:return respond('503 Service Unavailable',dict(error='Provider data unavailable. Refresh the ledger before retrying.'))
