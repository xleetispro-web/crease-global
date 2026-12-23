"""Optional private review wording. Only a fixed public glossary can leave this host.

No forecast, evidence excerpt, identifier, score, reviewer sentence, user input or
dynamic prompt reaches transport. Gemini may choose vetted sentence openings.
The deterministic reviewer alone owns every numerical/statistical statement.
"""
from collections import OrderedDict
from contextlib import closing
import hashlib,json,math,re,sqlite3,threading,time

import activation,conditions,contextual,core,gemini_live as g,live_costs,news_weather as nw,vault,worker
import context19 as credit

VERSION='hinglish-openings-1'
OPENINGS={
    'attempt':('Agli ball par ','Agli delivery par ','Agli gend par '),
    'window':('Paanch overs mein ','Agle paanch overs mein ','Agle paanch over mein '),
    'state':('Abhi ','Is waqt ','Filhaal '),
    'limit':('Dhyaan rahe, ','Yaad rakhein, ','Ek baat dhyaan mein rakhein, ')}
PROMPT=('For each set of equivalent Hindi-English cricket sentence openings, choose the clearest '
        'short conversational wording for a phone screen. Return only the zero-based choice index '
        'for each key. Preserve uncertainty. You are editing a public phrasebook, never making a prediction.')
_LOCK=threading.Lock()
_jobs={}
_forms=OrderedDict()
_MAX_FORMS=256
TEMPLATE='Local template'
GLOSSARY='Local template + Gemini wording'
MSG={'pending':'Glossary request pending','ok':'Checked glossary','invalid':'Invalid reply',
     'transport':'Glossary service unavailable','quota':'Quota reached','model':'Unexpected model',
     'access':'Access unavailable','key':'Key unavailable','withheld':'Free-use checks withheld the request',
     'denied':'Permission unavailable','offline':'Network disabled','blocked':'Awaiting shared permission, probe or quota',
     'busy':'Shared worker busy','failed':'Glossary unavailable'}
def _body():
    # No arguments. Both user and system turns are completely static.
    schema=dict(type='object',required=list(OPENINGS),additionalProperties=False,
        properties={k:dict(type='integer',minimum=0,maximum=len(v)-1) for k,v in OPENINGS.items()})
    return json.dumps(dict(systemInstruction=dict(parts=[dict(text=PROMPT)]),
        contents=[dict(role='user',parts=[dict(text=json.dumps(OPENINGS))])],
        generationConfig=dict(responseMimeType='application/json',responseJsonSchema=schema,
                              candidateCount=1,maxOutputTokens=512)),separators=(',',':')).encode('ascii')
PROMPT_ID=hashlib.sha256(_body()).hexdigest()

def _check(ok):
    if not ok:raise ValueError('Unsupported language review')

def _clock(n):return type(n) in (int,float) and math.isfinite(n) and 0<n<4102444800
def _consent(cfg,now):
    if not cfg or cfg.get('language17') is not True or not (cfg.get('free') is True or credit.mode(cfg)):return ''
    t,end=cfg.get('language17_since'),cfg.get('until')
    if not (_clock(t) and t<=now and (_clock(end) and now<end or end is None and cfg.get('standing_consent') is True)
            and cfg.get('model')==g.MODEL and cfg.get('pin') and type(cfg.get('limit')) is int
            and 1<=cfg['limit']<=100000000):return ''
    return conditions.digest([cfg['pin'],g.MODEL,t,end]+([credit.VERSION] if credit.mode(cfg) else []))
def _allowed(grant):
    if worker.offline():raise ValueError()
    cfg=nw._config()
    _check(grant and _consent(cfg,time.time())==grant)
    return cfg

def _choices(obj):
    _check(type(obj) is dict and set(obj)==set(OPENINGS))
    for k,i in obj.items():_check(type(i) is int and 0<=i<len(OPENINGS[k]))
    return obj

def _usage(data):
    meta=data.get('usageMetadata') or {}
    def amount(k):
        v=meta.get(k)
        return v if type(v) is int and 0<=v<=1000000 else None
    inp=amount('promptTokenCount');out=amount('candidatesTokenCount')
    thoughts=amount('thoughtsTokenCount') if 'thoughtsTokenCount' in meta else 0
    total=amount('totalTokenCount')
    return dict(input_tokens=inp,output_tokens=out+thoughts if None not in (out,thoughts) else None,
                total_tokens=total,thought_tokens=thoughts,cost_inr=None,estimated_cost_inr=0,
                scope='Single shared glossary request. No invoice access.')

def _parse(raw):
    usage=_usage({})
    try:
        d=contextual.decode(raw)
        _check(type(d) is dict)
        usage=_usage(d)
        version=d.get('modelVersion')
        if type(version) is not str or not re.fullmatch(re.escape(g.MODEL)+r'(?:-0[0-9]{2})?',version):
            return dict(code='model',usage=usage)
        _check(not (d.get('promptFeedback') or {}).get('blockReason'))
        candidates=d['candidates']
        _check(type(candidates) is list and len(candidates)==1 and candidates[0]['finishReason']=='STOP')
        parts=candidates[0]['content']['parts']
        _check(type(parts) is list and len(parts)==1 and set(parts[0])<={'text','thoughtSignature'})
        result=_choices(contextual.decode(parts[0]['text'].encode('utf8')))
        return dict(code='ok',choices=result,model=version,usage=usage)
    except Exception:return dict(code='invalid',usage=usage)

def _stored(c,grant):
    if not c.execute("select 1 from sqlite_master where type='table' and name='review17_glossary'").fetchone():return
    row=c.execute('select attempt,body,seal from review17_glossary where approval=?',(grant,)).fetchone()
    if not row:return
    uid,raw,seal=row
    _check(seal==conditions.digest([grant,uid,raw]))
    obj=json.loads(raw)
    _check(obj['code'] in MSG and obj['prompt']==PROMPT_ID and obj['version']==VERSION)
    if obj['code']=='ok':_choices(obj['choices'])
    return obj

def report(c,cfg):
    """Small read-only owner status. Never schedules work."""
    try:
        grant=_consent(cfg,time.time())
        if not grant:return 'Off'
        obj=_stored(c,grant)
        if not obj:
            with _LOCK:job=_jobs.get(grant)
            return MSG[job['code']] if job else 'Awaiting eligible review'
        usage=obj.get('usage') or {}
        def amount(k):return 'unknown' if usage.get(k) is None else str(usage[k])
        return (MSG[obj['code']]+' · '+amount('input_tokens')+' input, '+amount('output_tokens')+
                ' output tokens · '+str(obj.get('elapsed_ms','unknown'))+' ms · local estimate ₹'+amount('estimated_cost_inr')+' · invoice unknown')
    except Exception:return MSG['failed']

def _preflight(c,cfg,now):
    """Mirror the shared free-only checks inside the same reservation transaction."""
    import queue22
    _check(not worker.offline() and worker.setting(c)>0 and (worker.policy29.active() or queue22.enabled(cfg) or worker.setting(c)>worker.general_calls(c)))
    _check(worker.policy29.rpd(cfg) or nw._quota(c,now)<cfg['limit'])
    a=c.execute('select started,code from nw_attempts order by id desc limit 1').fetchone()
    _check(a and now>=credit.cooldown(c))
    # A successful probe of this exact key must follow any credential/model rejection.
    valid=c.execute("""select code from nw_attempts where account=? and started>=? and started<=?
        and (kind='probe' or code in ('access','model','key','denied')) order by id desc limit 1""",
        (cfg['pin'],cfg['queue_since'] if queue22.enabled(cfg) else cfg['since'],now)).fetchone()
    _check(valid and valid[0]=='ok')
    b=live_costs.budget(c,core.DATA,now)
    _check(not b['paused'] and b['level'] not in ('Review','Stop'))
    ai=next(v for v in b['services'] if v['key']=='ai')
    if credit.mode(cfg):
        credit.gate(c,cfg,now)
    else:
        _check(not credit.prior_meter(c,cfg) and not any(ai.get(k) for k in ('per_thousand','committed','actual','floor','milli')))

def _reserve(grant,deadline):
    """No DNS, provider I/O or waits inside the database transaction."""
    cfg=_allowed(grant)
    with core.db() as c:
        c.execute('pragma busy_timeout=20')
        c.execute('begin immediate')
        now=time.time()
        _check(now<deadline and _consent(cfg,now)==grant)
        prior=_stored(c,grant)
        if prior:return None,prior
        _preflight(c,cfg,now)
        c.execute("""create table if not exists review17_glossary(
            approval text primary key,attempt integer unique not null,body text not null,seal text not null)""")
        # One atomic charge to the existing shared daily and monthly ledgers.
        if credit.mode(cfg):uid=credit.charge(c,cfg,'language17',now)
        else:
            live_costs.reserve(c,core.DATA,g.HOST,now)
            c.execute('insert into usage values(?,?,?,?)',(worker.day(),g.HOST,0,now))
            uid=c.execute("insert into nw_attempts(account,kind,started,code) values(?,'language17',?,'pending')",
                          (cfg['pin'],now)).lastrowid
        obj=dict(code='pending',started=now,version=VERSION,prompt=PROMPT_ID)
        raw=conditions.dump(obj)
        c.execute('insert into review17_glossary values(?,?,?,?)',(grant,uid,raw,conditions.digest([grant,uid,raw])))
        return uid,obj

def _finish(grant,uid,obj):
    raw=conditions.dump(obj)
    usage=obj['usage']
    with core.db() as c:
        c.execute('pragma busy_timeout=50')
        c.execute('begin immediate')
        credit.settle(c,uid,usage['input_tokens'],usage['output_tokens'])
        credit.remember_http(c,uid,obj,obj['finished'])
        c.execute("update nw_attempts set finished=?,code=?,input_tokens=?,output_tokens=? where id=? and kind='language17'",
            (obj['finished'],obj['code'],usage['input_tokens'],usage['output_tokens'],uid))
        c.execute('update review17_glossary set body=?,seal=? where approval=? and attempt=?',
                  (raw,conditions.digest([grant,uid,raw]),grant,uid))

def _transport(grant,deadline):
    """One attempt on the same pinned endpoint as Gemini news, no retries or redirects."""
    try:
        _allowed(grant)
        ip=worker.addresses(g.HOST)[0]
        cfg=_allowed(grant)
        key=vault.read(activation.keypath(core.DATA,'gemini'))
        if not g.valid_key(key) or key.encode('ascii') in _body():return dict(code='key')
        with closing(worker.DirectTLS(g.HOST,ip)) as conn:
            conn.set_debuglevel(0)
            _check(_allowed(grant)==cfg and time.time()<deadline)
            conn.request('POST',g.PATH,body=_body(),headers={'Content-Type':'application/json',
                'Accept':'application/json','Accept-Encoding':'identity','x-goog-api-key':key})
            with conn.getresponse() as response:
                if response.status!=200:
                    rejected=g.failure(response)
                    return dict(code=rejected['code'],http_detail=rejected['http_detail'])
                raw=g._read(response)
        return _parse(raw)
    except Exception:return dict(code='transport')

def _resolve(grant,deadline):
    cfg=_allowed(grant)
    with core.db() as c:
        c.execute('pragma busy_timeout=20')
        previous=_stored(c,grant)
        if previous:return previous
        _preflight(c,cfg,time.time())
    if not nw.LOCK.acquire(False):return dict(code='busy')
    try:uid,obj=_reserve(grant,deadline)
    finally:nw.LOCK.release()
    # The durable reservation protects the shared quota. Leave pause and key rotation
    # available while DNS or TLS is waiting, then recheck the grant before accepting.
    if not uid:return obj
    start=time.perf_counter()
    try:result=_transport(grant,deadline)
    except Exception:result=dict(code='transport')
    try:_allowed(grant)
    except Exception:result=dict(code='denied',usage=result.get('usage',_usage({})))
    obj.update(result,finished=time.time(),elapsed_ms=round((time.perf_counter()-start)*1000,2))
    obj.setdefault('usage',_usage({}))
    if credit.mode(cfg):
        u=obj['usage']
        _,amount,known=credit.estimate(u['input_tokens'],u['output_tokens'])
        u.update(estimated_cost_inr=amount/1000,cost_pending=not known)
    # Only the local receipt may be retried. A transport operation is never repeated.
    for pause in (0,.1,.4):
        if pause:time.sleep(pause)
        try:_finish(grant,uid,obj);break
        except sqlite3.OperationalError:
            if pause==.4:
                obj.pop('choices',None)
                obj['code']='failed'
    return obj

def _work(grant,deadline):
    try:result=_resolve(grant,deadline)
    except sqlite3.Error:result=dict(code='busy')
    except Exception:result=dict(code='blocked')
    with _LOCK:
        result['retry_at']=time.time()+60 if result['code'] in ('blocked','busy') else None
        _jobs[grant]=result

def _lookup(grant,deadline,enqueue):
    """At most one daemon worker. Blocked SQL, provider timeouts and stale jobs keep the fallback."""
    launch=False
    with _LOCK:
        job=_jobs.get(grant)
        if enqueue and (not job or job.get('retry_at') and time.time()>=job['retry_at']):
            if any(v.get('running') for v in _jobs.values()):return dict(code='busy')
            _jobs.clear()
            job=_jobs[grant]=dict(code='pending',running=True)
            launch=True
    if launch:
        try:
            threading.Thread(name='Crease glossary',daemon=True,target=_work,args=(grant,deadline)).start()
        except Exception:
            with _LOCK:_jobs.pop(grant,None)
            return dict(code='failed')
    return job

def _slots(packet,lines):
    refs=packet.get('evidence_refs')
    _check(type(refs) is dict and 2<=len(lines)<=4)
    slots=[]
    for line in lines:
        _check(type(line) is str and line.isprintable() and len(line)<=512)
        keys=re.findall(r'\[(E\d+)\]',line)
        _check(keys and all(refs.get(k) for k in keys) and re.search(r'\[E\d+\]\.?$',line))
        slots.append(next((k for k,v in OPENINGS.items() if line.startswith(v[0])),None))
    _check(any(slots))
    return slots

def explain(packet,bullets,enqueue=False):
    """Return immediately. Call with enqueue=True only on new, deterministically reviewed live packets."""
    now=time.time()
    lines=list(bullets) if type(bullets) in (list,tuple) else []
    result=dict(summary=lines,method=TEMPLATE,status='No eligible language review',generated_at=now,age_seconds=0,
                cache_key='',usage=dict(input_tokens=None,output_tokens=None,cost_inr=None,estimated_cost_inr=0))
    try:
        _check(type(packet) is dict)
        created,expiry=packet.get('generated_at'),packet.get('expires')
        cache=conditions.digest([VERSION,PROMPT_ID,packet,lines])
        result.update(cache_key=cache)
        if not (_clock(created) and _clock(expiry) and created<=now<expiry and packet.get('forecast_id')
                and packet.get('review_status') in ('CHECKS PASSED','WARNING')):
            result.update(status='No current eligible review')
            return result
        result.update(generated_at=created,age_seconds=round(now-created,3))
        slots=_slots(packet,lines)
        cfg=nw._config()
        grant=_consent(cfg,now)
        if not grant or worker.offline():
            result['status']='Optional Gemini wording off'
            return result
        job=_lookup(grant,expiry,enqueue is True)
        if not job:
            result['status']='No cached glossary'
            return result
        result['status']=MSG[job['code']]
        if job.get('usage'):result['usage']=dict(job['usage'])
        if job['code']!='ok':return result
        choices=_choices(job['choices'])
        _check(cfg['language17_since']<=job['started']<=job['finished']<=now and
               job['version']==VERSION and job['prompt']==PROMPT_ID)
        cache=conditions.digest([cache,grant,choices,job['model']])
        composed=[]
        for line,slot in zip(lines,slots):
            if slot is None:composed.append(line);continue
            opts=OPENINGS[slot]
            # Every fact, number, reference and proper name remains byte-for-byte in this suffix.
            composed.append(opts[choices[slot]]+line[len(opts[0]):])
        with _LOCK:
            stamped=_forms.setdefault(cache,now)
            _forms.move_to_end(cache)
            if len(_forms)>_MAX_FORMS:_forms.popitem(last=False)
        _check(created<=stamped<=now<expiry)
        result.update(summary=composed,cache_key=cache,method=GLOSSARY if composed!=lines else TEMPLATE,
                      status='Checked Gemini wording' if composed!=lines else 'Original wording retained',
                      generated_at=stamped,age_seconds=round(now-stamped,3),model=job['model'],
                      prompt_id=PROMPT_ID,glossary_at=job['finished'],request_ms=job.get('elapsed_ms'))
    except Exception:
        result.update(summary=lines,method=TEMPLATE,status=MSG['failed'])
    return result
