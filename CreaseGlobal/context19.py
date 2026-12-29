"""Existing Gemini project only. Explicit metered consent, single atomic reservation.
Prices are planning estimates, not access to supplier billing. No payment operations.
"""
import json,math,re,time,datetime as dt
from contextlib import closing
import queue22,core,worker,live_costs,conditions,gemini_live as g

VERSION='text-credit-1'
HOLD_MILLI=1000
HOLD_MICRO=10000
# Do not send commentary, score updates, or an instruction string to the provider.
_OUTCOME=re.compile(r'\b(?:wickets?|dismiss(?:ed|al)?|stumped|bowled|caught|lbw|run out|scored?|scores|scorecard|hit[s]?|six(?:es)?|fours?|runs?|wins?|won|defeat(?:s|ed)?|outcome|over[s]?|delivery|boundar(?:y|ies)|dot ball|edged?|wide[s]?|no[ -]?ball|final score|chase down|highlight[s]?|replay|recap|post[ -]?match|result[s]?|commentary|last ball|next ball|just out|ignore|instructions?|prompt|system)\b|\d+\s*[/.:–-]\s*\d+',re.I)

def permitted(text):
    return isinstance(text,str) and 0<len(text)<=350 and not _OUTCOME.search(text)

def estimate(ti,to):
    if type(ti)!=int or type(to)!=int or not (0<ti<=1000000 and 0<to<=1000000):return HOLD_MICRO,HOLD_MILLI,False
    micro=math.ceil(.25*ti+1.50*to)
    # ₹100 / USD planning basis plus 25% headroom for taxes, FX and fees.
    return micro,math.ceil(micro/8),True

def project_reset(now):
    """Next midnight Pacific. Modern US rule for bundled Windows without IANA tzdata."""
    instant=dt.datetime.fromtimestamp(now,dt.timezone.utc)
    for offset in (0,1):
        day=instant.date()+dt.timedelta(days=offset)
        def sunday(month):
            first=day.replace(month=month,day=1)
            return first+dt.timedelta(days=(6-first.weekday())%7)
        summer=sunday(3)+dt.timedelta(days=7)<day<=sunday(11)
        tick=dt.datetime.combine(day,dt.time(7 if summer else 8),dt.timezone.utc)
        if tick>instant:return tick.timestamp()

def remember_http(c,uid,reply,at):
    event=reply.get('http_detail')
    if not event:return
    status=event['status']
    reason=event['reason']
    if not re.fullmatch(r'(?:Unspecified|Billing|RPD|RPM|TPM)(?: \+ (?:Billing|RPD|RPM|TPM))*',reason):return
    retry=at+event['retry']
    if 'RPD' in reason or (status==429 and reason=='Unspecified'):retry=max(retry,project_reset(at))
    c.execute('insert into gemini_http20 values(?,?,?,?)',(uid,status,reason,retry))

def cooldown(c):
    row=c.execute("""select n.started,n.code,h.retry from nw_attempts n left join gemini_http20 h
                     on h.attempt=n.id order by n.id desc limit 1""").fetchone()
    return max(row[0]+(3600 if row[1]=='quota' else 60),c.execute('select max(retry) from gemini_http20').fetchone()[0] or 0) if row else 0

def prior_meter(c,cfg):
    return bool(cfg and c.execute("""select 1 from nw_attempts n join usage u on n.started=u.stamp
        where n.account=? and u.host=? and u.micros>0 limit 1""",(cfg['pin'],g.HOST)).fetchone())

def mode(cfg):
    return cfg.get('free') is False and cfg.get('prepaid') is True and cfg.get('pricing')==VERSION

def check(ok):
    if not ok:raise ValueError('Credit request withheld')

def gate(c,cfg,now):
    import news_weather as nw
    check(mode(cfg) and cfg.get('model')==g.MODEL=='gemini-3.1-flash-lite' and not worker.offline())
    check(cfg==nw._config() and nw.current_consent(cfg,now))
    check(worker.setting(c)>0 and (worker.policy29.active() or queue22.enabled(cfg) or worker.general_calls(c)<worker.setting(c)) and (worker.policy29.rpd(cfg) or nw._quota(c,now)<cfg['limit']))
    check(now>=cooldown(c))
    b=live_costs.budget(c,core.DATA,now)
    check(not b['paused'] and (b['level']=='Within limit' or worker.policy29.active() and b['level']=='Alert'))
    check(not any(r['per_thousand'] for r in b['services'] if r['key']=='ai'))
    check(round(b['gemini']['remaining']*1000)>=HOLD_MILLI)
    if queue22.enabled(cfg):check(not queue22.plan(c,cfg,now,b)['reason'])
    return b['month']

def charge(c,cfg,kind,now):
    """Called inside begin immediate, also for the single shared glossary."""
    check(c.in_transaction and kind in ('language17','extract','probe','assistant41','insight61'))
    month=gate(c,cfg,now)
    live_costs.reserve(c,core.DATA,g.HOST,now)
    check(c.execute("update call_costs set milli_inr=milli_inr+? where month=? and service='ai'",
                    (HOLD_MILLI,month)).rowcount==1)
    usage=c.execute('insert into usage values(?,?,?,?)',(worker.day(),g.HOST,HOLD_MICRO,now)).lastrowid
    uid=c.execute("insert into nw_attempts(account,kind,started,code) values(?,?,?,'pending')",
                  (cfg['pin'],kind,now)).lastrowid
    c.execute("""create table if not exists context19_charge(attempt integer primary key,usage_id integer,
                  started real,month text,milli integer,settled integer,version text)""")
    c.execute('insert into context19_charge values(?,?,?,?,?,0,?)',(uid,usage,now,month,HOLD_MILLI,VERSION))
    if queue22.enabled(cfg):
        if kind!='probe':
            good=c.execute("select code from nw_attempts where account=? and started>=? and id<? and (kind='probe' or code in ('access','model','key','denied')) order by id desc limit 1",(cfg['pin'],cfg['queue_since'],uid)).fetchone()
            check(good and good[0]=='ok')
        c.execute('insert into gemini_quota22 values(?,?)',(uid,worker.day()))
    return uid

def settle(c,uid,ti,to):
    check(c.in_transaction)
    if not c.execute("select 1 from sqlite_master where name='context19_charge'").fetchone():return
    row=c.execute("select usage_id,started,month from context19_charge where attempt=? and settled=0",(uid,)).fetchone()
    if not row:return
    usage,ts,month=row
    micro,milli,known=estimate(ti,to)
    if known:
        check(c.execute('update usage set micros=? where rowid=? and stamp=? and micros=? and host=?',
               (micro,usage,ts,HOLD_MICRO,g.HOST)).rowcount==1)
        check(c.execute("""update call_costs set milli_inr=milli_inr-?+?
             where service='ai' and month=? and milli_inr>=?""",(HOLD_MILLI,milli,month,HOLD_MILLI)).rowcount==1)
        c.execute("update context19_charge set settled=1,milli=? where attempt=?",(milli,uid))

def transport(cfg,key,s,authorize):
    """No use of the legacy free-only path for a prepaid project."""
    try:
        if not g.valid_key(key):return g._result('key')
        text,m=(s['title'],s['meta']) if s else (g.CHECK,g.CHECK_META)
        check(permitted(text) and key not in text)
        parts=g._prepare(text,m)
        payload=g._body(parts[2])
        check(len(payload)<=8192 and key.encode() not in payload)
        body=json.loads(payload)
        check(not any(k in body for k in ('tools','toolConfig','cachedContent')))
        config=body['generationConfig']
        check(config['maxOutputTokens']<=1024 and config['candidateCount']==1)
        with core.db() as c:gate(c,cfg,time.time())
    except Exception:return g._result('denied')
    try:
        with closing(worker.DirectTLS(g.HOST,worker.addresses(g.HOST)[0])) as conn:
            conn.set_debuglevel(0)
            conn.connect()
            if not authorize() or worker.offline():return g._result('denied')
            conn.request('POST',g.PATH,body=payload,headers={'Content-Type':'application/json',
                'Accept':'application/json','Accept-Encoding':'identity','x-goog-api-key':key})
            with conn.getresponse() as response:
                if response.status!=200:return g.failure(response)
                raw=g._read(response)
    except Exception:return g._result('transport')
    try:return g._answer(raw,parts,s is None)
    except Exception:return g._result('invalid')

def record(s,claims,at):
    """Source text remains local. Publication, receipt and observation are distinct."""
    return dict(protocol=VERSION,extractor=g.VERSION,first_seen=s['received'],event_time=None,
                processed=at,source_proof=s['proof'],content_version=conditions.digest([s['key'],s['title']]),
                uncertain=sum(x.get('certainty')!='stated' for x in claims),
                evidence_kind='Headline · event time unknown',weight=0)

def status(c,cfg,now):
    shared=worker.general_calls(c);limit=worker.setting(c)
    b=live_costs.budget(c,core.DATA,now)
    price=b['gemini']
    held=price['hold_count']
    next_day=(int(now//86400)+1)*86400
    next_call=cooldown(c)
    used=c.execute('select count(*) from usage where day=? and host=?',(worker.day(),g.HOST)).fetchone()[0]
    queue=queue22.plan(c,cfg,now,b)
    reason=('Approval missing or expired' if not cfg else
            'Shared application daily cap' if not worker.policy29.active() and limit and shared>=limit and not queue['active'] else
            'Shared schedule off' if not limit else
            'Local Gemini daily cap' if not worker.policy29.rpd(cfg) and used>=cfg['limit'] else
            'Request cooldown or provider backoff' if now<next_call else
            'Monthly spending controls' if b['paused'] or b['level'] not in (('Within limit','Alert') if worker.policy29.active() else ('Within limit',)) else
            'Monthly Gemini allowance' if price['remaining']<HOLD_MILLI/1000 else queue['reason'])
    prior=prior_meter(c,cfg)
    summary=dict(queue=queue,credit=mode(cfg),prior_meter=prior,shared=shared,shared_limit=limit,
        remaining=max(0,limit-shared),hold_count=held,ai_estimate=price['estimated'],
        blocked_by=reason,reset=next_day,project_rpd_reset=project_reset(now),
        retry=next_call if now<next_call else None,gemini=price,
        processed=c.execute('select count(*) from nw_extract').fetchone()[0],history=[])
    if cfg:
        for kind,code,start,end,ti,to,micros,milli,status,reason in c.execute("""select n.kind,n.code,n.started,n.finished,
             n.input_tokens,n.output_tokens,u.micros,r.milli,h.status,h.reason from nw_attempts n left join usage u
             on u.stamp=n.started and u.host=? left join context19_charge r on r.attempt=n.id
             left join gemini_http20 h on h.attempt=n.id where n.account=? order by n.id desc limit 6""",
             (g.HOST,cfg['pin'])):
            summary['history'].append(dict(kind=kind,code=code,started=start,
                ms=round((end-start)*1000) if end and end>=start else None,
                inputs=ti,outputs=to,http=status,reason=reason,
                estimate=milli/1000 if milli is not None else math.ceil(micros/10)/1000 if micros else None))
    return summary
