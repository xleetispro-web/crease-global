"""Owner-declared INR spending. No subscription, exchange-rate service or external invoice access."""
import datetime as dt, time
from pathlib import Path
import core
IST=dt.timezone(dt.timedelta(hours=5,minutes=30))
MAX_MONTH=9000
AI_CAP=500
SPORT_PLAN=3625
SERVICES={'sportradar':'Sportradar','sportmonks':'Sportmonks','opencricket':'OpenCricket',
 'openmeteo':'Open-Meteo','gnews':'GNews','headlines':'Licensed RSS','ai':'Gemini','other':'Other / archive',
 'language43':'Additional research models'}
HOSTS={'generativelanguage.googleapis.com':'ai','api.sportradar.com':'sportradar','cricket.sportmonks.com':'sportmonks','opencricketapi.com':'opencricket',
       'api.open-meteo.com':'openmeteo','customer-api.open-meteo.com':'openmeteo','gnews.io':'gnews','cricsheet.org':'other','en.wikipedia.org':'other',
       'api.openai.com':'language43','api.anthropic.com':'language43','api.groq.com':'language43'}
def init(c):
    c.executescript((Path(__file__).parent/'migration_live.sql').read_text(encoding='utf8'))
    for table in ('cost_records','live_decisions','live_receipts','live_issues'):
        for verb in ('UPDATE','DELETE'):
            c.execute(f"""create trigger if not exists lock_{table}_{verb} before {verb} on {table}
                        begin select raise(abort,'append only'); end""")
def month(t):
    return dt.datetime.fromtimestamp(t,IST).strftime('%Y-%m')
def check(v,a,b):
    if type(v)!=int or not a<=v<=b:raise ValueError("Outside policy")
    return v
def grants(data):
    import worker
    p=data/'providers.json'
    if not p.exists():return {}
    cfg=worker.read_config(p)
    if cfg.get('enabled') is not True:return {}
    return {k:check(r.get('total_inr'),0,100000000) for k,r in cfg['rights'].items()
            if k in SERVICES and r.get('free') is False}
def saved_limits(c):
    if c.execute("select 1 from sqlite_master where type='table' and name='limits43'").fetchone():
        r=c.execute('select ceiling,gemini from limits43 where id=1').fetchone()
        if r:return check(r[0],0,100000000),check(r[1],0,100000000)
    return MAX_MONTH,AI_CAP
def policy48(c):
    # Keep the saved settings for audit. Only a fresh, reauthenticated budget
    # decision may lift the agreed limits. Never raise an existing lower limit.
    cap,ai=saved_limits(c)
    if c.execute("select 1 from sqlite_master where type='table' and name='approval48'").fetchone():
        row=c.execute('select total,ai,alert from approval48 order by seq desc limit 1').fetchone()
        if row and tuple(row)[:2]==(cap,ai):
            return cap,ai,check(row[2],1,100)
    return min(MAX_MONTH,cap),min(AI_CAP,ai),80

def limits(c):return policy48(c)[:2]

def budget(c,data,now,period=None):
    current=month(now)
    date=period or current
    cap,alert,target,paused=c.execute('select cap,alert,target,paused from live_controls').fetchone()
    ceiling,gemini,alert_max=policy48(c)
    alert=min(alert,alert_max)
    cap=min(cap,ceiling)
    cost={k:dict(key=k,label=v,committed=0,actual=None,per_thousand=0,calls=0,milli=0,floor=0)
          for k,v in SERVICES.items()}
    # Unit prices persist until changed. Invoices are for the selected period only.
    if date==current:
        for k,rate in c.execute('select service,per_thousand from cost_records where seq in (select max(seq) from cost_records where month<=? group by service)',(date,)):
            cost[k]['per_thousand']=rate
            cost[k]['price_known']=True
    for k,fixed,paid,rate,mark in c.execute("""select service,committed,actual,per_thousand,milli
         from cost_records left join invoice_checkpoint20 using(seq)
         where seq in (select max(seq) from cost_records where month=? group by service)""",(date,)):
        cost[k].update(committed=fixed,actual=paid,per_thousand=rate,at_invoice=mark or 0)
    # A prior Sportmonks commitment carries forward in IST even if polling stops.
    # A fresh unconfigured profile has no subscription. A same-month invoice
    # replaces the planning provision. A cancellation needs an explicit zero record.
    radar=c.execute("select committed,month from cost_records where service='sportradar' and month<=? order by month desc,seq desc limit 1",(date,)).fetchone()
    if radar and radar[0]:
        cost['sportradar'].update(committed=radar[0],carry_from=radar[1] if radar[1]!=date else None)
    sport=cost['sportmonks']
    latest=c.execute("""select committed,month from cost_records where service='sportmonks'
            and month<=? order by month desc,seq desc limit 1""",(date,)).fetchone()
    if latest and latest[0]:
        sport['committed']=max(latest[0],SPORT_PLAN)
        sport['carry_from']=latest[1] if latest[1]!=date else None
    invalid=False
    if date==current:
        try:
            for k,f in grants(data).items():cost[k]['floor']=f
        except Exception:invalid=True
    for k,n,value,floor in c.execute('select service,calls,milli_inr,peak_commitment from call_costs where month=?',(date,)):
        cost[k].update(calls=n,milli=value,floor=max(cost[k]['floor'],floor))
    holds,held=c.execute('select count(*),coalesce(sum(milli),0) from context19_charge where month=? and settled=0',(date,)).fetchone()
    if held>cost['ai']['milli']:invalid=True
    total=fixed=variable=0
    for r in cost.values():
        declared=r['committed']
        if r is sport and declared==SPORT_PLAN and r['actual'] is not None:
            declared=r['actual']
        minimum=max(declared,r['floor'])
        r['fixed']=minimum
        r['reserved']=held/1000 if r['key']=='ai' else 0
        r['metered']=max(0,r['milli']/1000-r['reserved'])
        # Do not hide subsequent calls under an older invoice total.
        invoice=(r['actual'] or 0)*1000+max(0,r['milli']-r.get('at_invoice',0))
        counted=max(minimum*1000+r['milli'],invoice)
        r['estimated']=counted/1000
        r['known']=bool(counted or r.get('price_known') or r['actual'] is not None)
        fixed+=minimum
        variable+=r['milli']
        total+=counted
    # All enabled Gemini operations are text-only. The transport forbids tools.
    ai=cost['ai']
    ai_left=max(0,gemini*1000-round(ai['estimated']*1000))
    remaining=max(0,cap*1000-total)
    allowance=dict(cap=gemini,estimated=ai['estimated'],remaining=min(remaining,ai_left)/1000,
                   reserved=held/1000,hold_count=holds,metered=ai['metered'],tools=0,tools_enabled=False)
    level='Review' if invalid else 'Stop' if total>=cap*1000 else 'Alert' if total*100>=alert*cap*1000 else 'Within limit'
    import channels44
    try:
        cfg=channels44.settings() if data==core.DATA else {}
        stop=cfg.get('alertStop',False)
        manual=cfg.get('pauseCalls',False)
    except (ValueError,OSError):
        manual=True
        stop=True
    if date==current and (manual or stop and level=='Alert'):level='Stop'
    return dict(stopAtAlert=stop,manual=manual,month=date,cap=cap,ceiling=ceiling,alert=alert,target=target,paused=bool(paused),level=level,
                services=list(cost.values()),estimated=total/1000,remaining=remaining/1000,
                alert_inr=alert*cap/100,fixed=fixed,metered=max(0,variable-held)/1000,reserved=held/1000,
                uncommitted=max(0,remaining-ai_left)/1000,gemini=allowance,fx_tax_buffer=25,
                renewal='Major trial ends 30 Dec 2026 per owner. Verify auto-renewal in provider account.' if latest and latest[0] else 'Unknown',
                recorded=sum(r['actual'] or 0 for r in cost.values()),reported=sum(r['actual'] is not None for r in cost.values()))
def screen(c,data,now):
    b=budget(c,data,now)
    b['previous']=[]
    for i in range(3):
        t=dt.datetime.fromtimestamp(now,IST).replace(day=1)-dt.timedelta(days=1)
        now=t.timestamp()
        old=budget(c,data,now+32*86400,month(now))
        b['previous'].append({k:old[k] for k in ('month','recorded','reported','estimated')})
    return b
def reserve(c,data,host,now):
    if host=='api.open-meteo.com':
        import policy29
        if policy29.active():policy29.weather(c,now)
    b=budget(c,data,now)
    k=HOSTS.get(host,'headlines')
    line=next(r for r in b['services'] if r['key']==k)
    delta=line['per_thousand']
    if k=='ai' and (b['gemini']['remaining']<=0 or delta>round(b['gemini']['remaining']*1000)):
        raise ValueError('Review the monthly Gemini spending limit')
    if b['level'] in ('Review','Stop') or round(b['estimated']*1000)+delta>b['cap']*1000:
        raise ValueError('Review the monthly API spending limit')
    for r in b['services']:
        if r['key']!=k and not r['floor']:continue
        c.execute("""insert into call_costs values(?,?,?,?,?) on conflict(month,service) do update set
             calls=calls+excluded.calls,milli_inr=milli_inr+excluded.milli_inr,
             peak_commitment=max(peak_commitment,excluded.peak_commitment)""",
             (b['month'],r['key'],int(r['key']==k),delta if r['key']==k else 0,r['floor']))
def approve(c,settings,now):
    if settings.get('month')!=month(now):raise ValueError('Refresh current month')
    if set(settings)=={'month','cap','alert','target','higher'}:
        cap=check(settings['cap'],0,limits(c)[0])
        c.execute('update live_controls set cap=?,alert=?,target=?',
                  (cap,check(settings['alert'],1,100),check(settings['target'],50,10000)))
        return
    if set(settings)!={'month','key','committed','actual','per_thousand'} or settings['key'] not in SERVICES:
        raise ValueError('Check service')
    actual=settings['actual']
    seq=c.execute('insert into cost_records(month,service,committed,actual,per_thousand,recorded) values(?,?,?,?,?,?)',
              (settings['month'],settings['key'],check(settings['committed'],0,100000000),
               check(actual,0,100000000) if actual is not None else None,check(settings['per_thousand'],0,10000000),now)).lastrowid
    if actual is not None:
        key=settings['key']
        line=next(r for r in budget(c,core.DATA,now)['services'] if r['key']==key)
        mark=line['milli']-round(line['reserved']*1000)
        previous=c.execute("""select r.actual,i.milli from cost_records r left join invoice_checkpoint20 i using(seq)
                  where month=? and service=? and seq<? order by seq desc limit 1""",(settings['month'],key,seq)).fetchone()
        if previous and previous[0]==actual:mark=previous[1] or 0
        c.execute('insert into invoice_checkpoint20 values(?,?)',(seq,mark))
