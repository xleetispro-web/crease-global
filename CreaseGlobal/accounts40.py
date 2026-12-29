"""Server-side accounts, forecast access and opt-in hosted checkout.
Never accept a customer-supplied price, identity, grant, verification flag or payment result.
Only the application database and a Windows-protected configuration are authoritative.
"""
import base64,calendar,datetime as dt,hashlib,hmac,http.client,ipaddress,json,os,re,secrets,sqlite3,ssl,time
from collections import deque
import core,membership,owner_password as pw,public35,vault
PRICE=199
PAISE=100*PRICE
DAY=86400
TRIAL=3
def terms(c):
    import assistant41
    return assistant41.latest(c)[1]
def quoted(c,ref):
    item=c.execute('select paise from orderprices41 where ref=?',(ref,)).fetchone()
    return item[0] if item else PAISE
COMMERCE='commerce40.dpapi'
attempts=deque()
def check(x):
    if not x:raise ValueError('Check account or permission')
def init(c):
    # Avoid executescript: initialization can be part of a larger reversible migration.
    for stmt in (
      """create table if not exists account40(id integer primary key,verified real,activity real,
        granted real,cancelled real)""",
      """create table if not exists logins40(id integer primary key,account integer,at real,ip text,
        browser text,os text,device text,status text)""",
      'create index if not exists logins40_account on logins40(account,at)',
      'create index if not exists logins40_expiry on logins40(at)',
      """create table if not exists unlocked40(account integer,fixture integer,at real,
        primary key(account,fixture)) without rowid""",
      """create table if not exists orders40(ref text primary key,account integer,merchant text,
        link text unique,created real,deadline real,status text,url blob,payment text unique,paid real,
        start real,expires real,refunded integer default 0)""",
      'create table if not exists orderprices41(ref text primary key,paise integer check(paise between 100 and 499900))',
      'create index if not exists pay40_account on orders40(account,status,expires)',
      """create table if not exists verified40(merchant text,event text,sha text unique,at real,
        primary key(merchant,event)) without rowid""",
      """create table if not exists refunds40(merchant text,id text,payment text,amount integer,at real,
        primary key(merchant,id)) without rowid""",
      'create index if not exists refunds40_item on refunds40(merchant,payment)',
      'insert or ignore into account40(id,activity) select id,last from beta_accounts',
      'create index if not exists events40_account on beta_events(account,at)',
    ):c.execute(stmt)
def peer(env):
    # The trusted server gateway pins the reverse proxy and removes arbitrary forwarded headers.
    addr=env.get('crease.ip') or env.get('REMOTE_ADDR') or '127.0.0.1'
    return str(ipaddress.ip_address(addr))
def mask(ip):
    if not ip:return None
    p=ipaddress.ip_address(ip)
    return str(ipaddress.ip_network((p,24 if p.version==4 else 48),strict=False))
def retention(c):
    import audience40
    if c.execute("select 1 from sqlite_master where type='table' and name='portal40'").fetchone():
        return audience40.expiry(c)
    return 14
def retain(c):
    n=retention(c)
    c.execute('delete from logins40 where at<?',(time.time()-DAY*n,))
def login(c,env,account,status):
    retain(c)
    client=env.get('crease.client') or {}
    def clean(k):
        text=str(client.get(k) or 'Unknown')
        return text if re.fullmatch(r'[a-zA-Z0-9 +._()/\-]{1,40}',text) else 'Unknown'
    c.execute("insert into logins40 values(null,?,?,?,?,?,?,?)",
        (account,time.time(),peer(env),clean('browser'),clean('os'),clean('device'),status))
def owner_event(env,op,ok):
    # Do not attempt to persist arbitrary operation names, passwords, request bodies or cookies.
    if op not in ('login','change','reset'):op='access'
    with core.db()as c:
        login(c,env,0,'Owner '+op+(' success' if ok else ' failed'))
        audit(c,0,'Owner '+op+(' success' if ok else ' failed'))
def audit(c,i,label):
    c.execute('insert into beta_events values(?,?,?)',(time.time(),i,label))
def registered(c,i,verified,env):
    now=time.time()
    c.execute('insert or ignore into account40(id,verified,activity)values(?,?,?)',(i,now if verified else None,now))
    login(c,env,i,'Registered')
def touch(c,i):
    now=time.time()
    v=c.execute('select activity from account40 where id=?',(i,)).fetchone()
    if v and (not v[0] or v[0]<now-300):c.execute('update account40 set activity=? where id=?',(now,i))
def reauth(c,current):
    # Independent throttle, shared scrypt mutex with password reset. A missing verifier cannot authorize a grant.
    check(type(current)is str and 1<=len(current)<=128)
    with pw.mutex:
        check(membership.limit(attempts,time.monotonic(),6))
        doc=pw.read(core.DATA,pw.owner(c,core.DATA))
        check(pw.matches(doc,pw.normalize(current)))
        attempts.clear()
    return True
def configured(c):
    return bool(pw.read(core.DATA,pw.owner(c,core.DATA)).get('password'))
def legacy_guard(c,q):
    if configured(c):reauth(c,q.get('current'))
def endrow(c,i,now):
    # Complimentary access is recorded separately from money received.
    granted=c.execute('select granted from account40 where id=?',(i,)).fetchone()
    paid=c.execute("""select max(expires) from orders40 where account=? and status='Paid'
                and start<=? and expires>?""",(i,now,now)).fetchone()[0]
    return max(granted[0]or 0 if granted else 0,paid or 0) or None
def verified(c,i):
    row=c.execute('select verified from account40 where id=?',(i,)).fetchone()
    return bool(row and row[0])
def summary(c,r):
    i=r['id'];now=time.time()
    used=c.execute('select count(*) from unlocked40 where account=?',(i,)).fetchone()[0]
    expiry=endrow(c,i,now)
    premium=bool(expiry and expiry>now and r['state']=='Approved')
    prepaid=c.execute("select max(expires) from orders40 where account=? and status='Paid' and start>?",(i,now)).fetchone()[0]
    if prepaid and premium:expiry=max(expiry,prepaid)
    offer=terms(c)
    return dict(remaining=max(0,offer["free"]-used),used=used,premium=premium,expires=expiry,price=offer["price"],
                checkout=bool(r['state']=='Approved' and (expiry or 0)<=now+7*DAY and not prepaid and verified(c,i)
                    and config() and c.execute('select live from beta_policy where k=1').fetchone()[0]),
                ads=False,manual=True)
def access(c,r,fixture):
    d=summary(c,r)
    trial=bool(type(fixture)is int and 0<fixture<2**53 and
        c.execute('select 1 from unlocked40 where account=? and fixture=?',(r['id'],fixture)).fetchone())
    d['allowed']=d['unlocked']=bool(d['premium'] or trial)
    return d
def restrict(c,person,out,q):
    import public20
    if q.get('action')=='matchCentre':
        public20.restrict(out,access(c,person,q.get('fixture')))
    return out
def unlock(c,r,fixture,*,member_site=None):
    import beta23,public20
    check(type(fixture)is int and 0<fixture<2**53)
    flags=beta23.policy(c)
    if member_site is None:
        # Private invitation beta uses its own, independently controlled feed.
        check(flags['live'])
        if not access(c,r,fixture)['unlocked']:
            check(public20.unlockable(fixture,flags['live'],flags['experimental']))
    if not c.in_transaction:c.execute('begin immediate')
    check(beta23.who(c,beta23.key(r)) and flags==beta23.policy(c))
    d=access(c,r,fixture)
    if member_site is not None:
        # The request supplies no policy or entitlement. Re-evaluate the same
        # approved match under the writer lock before spending a free choice.
        import members44,connections62 as cx,hosting44,guest44
        signed=hosting44.read()['policy']
        check(members44.valid(member_site) and cx.same(member_site,signed))
        p=cx.effective(signed,c)
        check(all(p.get(k) is True for k in ('fixtures','scores','forecasts')))
        if cx.public_forecasts(p):
            return dict(d,allowed=True,public65=True)
        if not d['unlocked']:
            doc=guest44.read(p,str(fixture),'',time.time()) or {}
            card=doc.get('match') or {}
            fc=card.get('forecast') or {}
            check(not doc.get('openData') and str(card.get('id'))==str(fixture)
                  and card.get('status')=='Live' and not card.get('pause')
                  and fc.get('reference52') and fc['reference52']==card.get('revision52')
                  and time.time()+2<min(fc.get('expires',0),card.get('freshUntil',0),p.get('until',0)))
            check(members44.valid(member_site) and cx.same(p,cx.effective(hosting44.read()['policy'],c)))
    if not d['unlocked']:
        check(d['remaining']>0)
        c.execute('insert into unlocked40 values(?,?,?)',(r['id'],fixture,time.time()))
        audit(c,r['id'],'Prediction match unlocked')
    return access(c,r,fixture)
def profile(c,r):
    i=r['id'];now=time.time()
    out=dict(id=i,name=r['name'],email=r['email'],verified=verified(c,i),**summary(c,r))
    history=[]
    for item in c.execute("select * from orders40 where account=? order by created desc limit 36",(i,)):
        label=item['status']
        if label in ('Pending','Creating')and now>=item['deadline']:label='Expired'
        if label=='Paid' and item['refunded']:label='Partially refunded'
        history.append(dict(at=item['paid']or item['created'],amount=quoted(c,item["ref"])//100,status=label,
                            expires=item['expires'],refund=item['refunded']/100))
    cancellation=c.execute('select cancelled from account40 where id=?',(i,)).fetchone()
    out.update(history=history,cancelled=bool(out['premium'] and cancellation and cancellation[0]))
    return out
def erase(c,i):
    # Do not sever a still-payable order from its customer.
    check(not c.execute("""select 1 from orders40 where account=? and
          ((status in ('Pending','Creating')and deadline>?)or(status='Paid' and expires>?))""",
          (i,time.time(),time.time())).fetchone())
    for table,key in (('account40','id'),('unlocked40','account'),('logins40','account')):
        c.execute('delete from '+table+' where '+key+'=?',(i,))
    c.execute('update orders40 set account=null,url=null where account=?',(i,))
    if (core.DATA/'audience40.db').exists():
        from contextlib import closing
        import audience40
        with closing(audience40.connect())as logs,logs:
            logs.execute('delete from requests where account=?',(i,))
def audit_rows(c):
    return [dict(x)for x in c.execute('select at,event,account from beta_events order by rowid desc limit 50')]
def logins(c,i,reveal=False):
    result=[]
    for row in c.execute('select at,ip,browser,os,device,status from logins40 where account=? order by at desc limit 20',(i,)):
        item=dict(row)
        if not reveal:item['ip']=mask(item['ip'])
        result.append(item)
    return result
def info(c,r,reveal=False):
    i=r['id']
    data=summary(c,r)
    recent=logins(c,i,reveal)
    def last(status):
        v=c.execute("select ip,browser,os,device from logins40 where account=? and status=? order by at desc limit 1",(i,status)).fetchone()
        return dict(v)if v else {}
    reg=last('Registered');last_login=last('Login')
    device=last_login or reg
    def addr(record):
        ip=record.get('ip')
        return ip if reveal else mask(ip)
    return dict(id=i,name=r['name'],email=r['email'],state=r['state'],verified=verified(c,i),joined=r['joined'],last=r['last'],
                registration_ip=addr(reg),login_ip=addr(last_login),logins=recent,browser=device.get('browser'),
                os=device.get('os'),device=device.get('device'),activity=r['activity'],**data)
SUBJECTS="""with records as (select a.*,b.activity,case when a.state='Approved' then
    max(ifnull(b.granted,0),ifnull((select max(expires)from orders40 o
     where o.account=a.id and o.status='Paid' and o.start<=:now),0)) else 0 end as deadline
    from beta_accounts a left join account40 b using(id)) """
def counts(c):
    now=time.time()
    reg,active,paying,soon,approved=c.execute(SUBJECTS+"""select count(*),
      count(case when state='Approved' and activity>=:month then 1 end),
      count(case when deadline>:now then 1 end),count(case when deadline>:now and deadline<=:cut then 1 end),
      count(case when state='Approved' then 1 end) from records""",dict(now=now,month=now-30*DAY,cut=now+7*DAY)).fetchone()
    money=c.execute("select coalesce(sum(coalesce((select paise from orderprices41 p where p.ref=orders40.ref),?)-refunded),0)from orders40 where paid is not null",(PAISE,)).fetchone()[0]
    return dict(registered=reg,active=active,premium=paying,expiring=soon,free=approved-paying,revenue=money/100)
def users(c,q,gateway):
    import beta23
    check(set(q)<={'op','id','state','page','search'})
    search=q.get('search','');state=q.get('state','');page=q.get('page',1);id_=q.get('id')
    check(type(page)is int and 1<=page<=100000 and type(search)is str and len(search)<=200)
    check(id_ is None or type(id_)is int and 0<id_<2**53)
    check(state in ('','Free','Premium','Approved','Suspended','Blocked','Declined','Pending','Delete requested'))
    retain(c)
    term=search.strip().lower()
    where="""from records where (:id is null or id=:id)
        and (instr(lower(name),:q)>0 or instr(lower(email),:q)>0 or cast(id as text)=:q)
        and (:state='' or state=:state or (:state='Free' and state='Approved' and deadline<=:now)
        or (:state='Premium' and deadline>:now))"""
    args=dict(id=id_,q=term,state=state,now=time.time())
    n=c.execute(SUBJECTS+'select count(*) '+where,args).fetchone()[0]
    pages=max(1,(n+24)//25);page=min(page,pages)
    rows=c.execute(SUBJECTS+'select * '+where+' order by id desc limit 25 offset :offset',dict(args,offset=(page-1)*25)).fetchall()
    return dict(page=page,pages=pages,total=n,users=[info(c,v)for v in rows],audit=audit_rows(c),
                policy=beta23.policy(c),counts=counts(c),mail=bool(public35.settings(gateway)))
def manage(c,q,gateway):
    import beta23
    check(set(q)<={'op','action','id','current','confirm','until'}and q['confirm']is True)
    i=q['id'];op=q['action']
    check(type(i)is int and 0<i<2**53 and op in ('approve','decline','suspend','block','restore','revoke','erase','recover','grant','cancel','reveal'))
    reauth(c,q['current'])
    r=c.execute("select a.*,b.activity from beta_accounts a left join account40 b using(id) where id=?",(i,)).fetchone()
    check(r)
    if op=='recover':
        config=public35.settings(gateway)
        check(config and verified(c,i) and r['state']=='Approved')
        check(public35.allow(c,'mail',r['email'],'127.0.0.1'))
        public35.mail(c,config,r['email'],'reset')
    elif op=='reveal':
        retain(c);audit(c,i,'Viewed security addresses')
        return dict(ok=True,user=info(c,r,True))
    elif op=='grant':
        check(r['state']=='Approved' and type(q['until'])is str)
        end=dt.date.fromisoformat(q['until'])
        check(end.isoformat()==q['until']and dt.datetime.now(dt.timezone.utc).date()<=end<dt.date(2100,1,1))
        until=dt.datetime.combine(end+dt.timedelta(days=1),dt.time.min,dt.timezone.utc).timestamp()
        c.execute('update account40 set granted=? where id=?',(until,i))
    elif op=='cancel':
        # Revoke only the discretionary grant. Never revoke a verified paid entitlement this way.
        c.execute('update account40 set granted=null where id=?',(i,))
    else:
        beta23.manage(c,dict(op=op,id=i),gateway=gateway)
        return dict(ok=True)
    audit(c,i,op)
    return dict(ok=True)
def security(c,others):
    retain(c)
    return dict(others=others,password=configured(c),twofactor=True,recovery='Windows one-time code',
                events=audit_rows(c),logins=logins(c,0),retention=retention(c))

def config(gateway=None,*,notifications=False):
    """Closed by default. Only a DPAPI-protected configuration for this launch-approved host."""
    try:
        path=core.DATA/COMMERCE
        if os.environ.get('CREASE_OFFLINE')=='1' or not path.exists():return
        if gateway is None:
            import tls_settings
            gateway=tls_settings.load(core.DATA)
        if not public35.settings(gateway):return
        if not notifications:
            import launch43
            if not launch43.commercial(gateway):return
        pw.regular(path)
        check(path.stat().st_size<16384)
        v=json.loads(vault.read(path),object_pairs_hook=membership.no_duplicates)
        validate_config(v,gateway.beta_host)
        return v
    except Exception:return
def validate_config(v,host):
    check(v['host']==host and v['approved']is True)
    check(re.fullmatch(r'acc_[a-zA-Z0-9]{6,60}',v['merchant']))
    check(re.fullmatch(r'rzp_live_[a-zA-Z0-9]{6,60}',v['key']))
    check(v['secret']!=v['webhook'] and all(re.fullmatch(r'[\x21-\x7e]{24,120}',v[k])for k in ('secret','webhook')))
def configure():
    import tls_settings,getpass,sys
    check(sys.stdin.isatty() and sys.stdout.isatty())
    gateway=tls_settings.load(core.DATA)
    gateway.validate()
    check(public35.settings(gateway))
    check(input('Merchant KYC, terms, provider sandbox, signed webhooks, refund and launch review completed? Type the approved public host > ')==gateway.beta_host)
    v=dict(host=gateway.beta_host,approved=True)
    for name in ('merchant','key','secret','webhook'):
        v[name]=getpass.getpass('Razorpay '+name+' > ')
    validate_config(v,gateway.beta_host)
    check(input('Enable hosted INR 199 monthly passes on this host? Type ENABLE > ')=='ENABLE')
    path=core.DATA/COMMERCE
    if os.path.lexists(path):pw.regular(path)
    vault.write(path,json.dumps(v))
def valid_url(url):
    check(re.fullmatch(r'https://rzp\.io/(?:rzp|i)/[A-Za-z0-9_-]{4,100}',url))
    return url
def payment_link(v,ref,deadline,expected=PAISE):
    # Fixed endpoint. No redirects, browser secrets, network retries or merchant-set amounts.
    payload=dict(amount=expected,currency='INR',description='Crease Global Premium - one month',
            reference_id=ref,accept_partial=False,expire_by=deadline,reminder_enable=False,
            notify=dict(sms=False,email=False))
    token=base64.b64encode((v['key']+':'+v['secret']).encode()).decode()
    con=http.client.HTTPSConnection('api.razorpay.com',timeout=5,context=ssl.create_default_context())
    try:
        con.request('POST','/v1/payment_links/',body=json.dumps(payload).encode(),
                    headers={'Authorization':'Basic '+token,'Content-Type':'application/json'})
        response=con.getresponse()
        check(response.status in (200,201))
        raw=response.read(131073)
        check(len(raw)<=131072)
        return json.loads(raw,object_pairs_hook=membership.no_duplicates)
    finally:con.close()
def amount(item,expected=PAISE):
    check(item['currency']=='INR' and type(item['amount'])is int and item['amount']==expected)
def link_identity(link,expected=PAISE):
    amount(link,expected)
    check(link['accept_partial']is False and re.fullmatch(r'plink_[a-zA-Z0-9]{6,60}',link['id']))
    check(re.fullmatch(r'[0-9a-f]{32}',link['reference_id']))
def checkout(c,r,gateway):
    import beta23
    v=config(gateway);check(v)
    if not c.in_transaction:c.execute('begin immediate')
    i=r['id'];now=time.time()
    check(verified(c,i) and beta23.who(c,beta23.key(r)) and beta23.policy(c)['live'])
    # Passes are renewed manually, during the last seven days or after expiry.
    check((endrow(c,i,now)or 0)<=now+7*DAY)
    check(not c.execute("select 1 from orders40 where account=? and status='Paid' and start>?",(i,now)).fetchone())
    pending=c.execute("""select * from orders40 where account=? and deadline>? and
        status in ('Creating','Pending') limit 1""",(i,now)).fetchone()
    if pending:
        check(pending['merchant']==v['merchant'] and pending['status']=='Pending')
        return dict(url=valid_url(vault.transform(pending['url'],False).decode('ascii')))
    check(c.execute('select count(*) from orders40 where account=? and created>?',(i,now-DAY)).fetchone()[0]<6)
    ref=secrets.token_hex(16);deadline=int(now)+3600
    c.execute("""insert into orders40(ref,account,merchant,created,deadline,status)
                 values(?,?,?,?,?,'Creating')""",(ref,i,v['merchant'],now,deadline))
    expected=100*terms(c)['price']
    c.execute('insert into orderprices41 values(?,?)',(ref,expected))
    c.commit()
    # No DB lock held while contacting the gateway. A lost response cannot trigger a second payable link.
    link=payment_link(v,ref,deadline) if expected==PAISE else payment_link(v,ref,deadline,expected)
    link_identity(link,expected)
    check(link['reference_id']==ref and link['status']=='created' and link['amount_paid']==0
          and link['expire_by']==deadline)
    url=valid_url(link['short_url'])
    protected=vault.transform(url.encode('ascii'),True)
    c.execute("update orders40 set url=?,link=?,status='Pending' where ref=? and status='Creating'",
              (protected,link['id'],ref))
    check(beta23.who(c,beta23.key(r)) and beta23.policy(c)['live'])
    return dict(url=url)
def cancel(c,r):
    # No payment mandate is held. Paid access remains valid to the period end.
    i=r['id'];now=time.time()
    check((endrow(c,i,now)or 0)>now)
    if c.execute('update account40 set cancelled=? where id=? and cancelled is null',(now,i)).rowcount:
        audit(c,i,'End at expiry, no automatic renewal')
    return dict(ok=True)
def following_month(t):
    day=dt.datetime.fromtimestamp(t,dt.timezone.utc)
    y,m=day.year+(day.month==12),day.month%12+1
    return day.replace(year=y,month=m,day=min(day.day,calendar.monthrange(y,m)[1])).timestamp()
def refunds(c,merchant,payment):
    total=c.execute('select coalesce(sum(amount),0) from refunds40 where merchant=? and payment=?',
                    (merchant,payment)).fetchone()[0]
    ref=c.execute('select ref from orders40 where merchant=? and payment=?',(merchant,payment)).fetchone()
    expected=quoted(c,ref[0]) if ref else 499900
    check(total<=expected)
    c.execute("""update orders40 set refunded=?,status=case when ?=? then 'Refunded' else 'Paid' end
              where merchant=? and payment=?""",(total,total,expected,merchant,payment))
    return total
def refund(c,item,merchant,now):
    check(item['currency']=='INR' and item['status']=='processed' and type(item['amount'])is int
        and 0<item['amount']<=499900 and re.fullmatch(r'rfnd_[a-zA-Z0-9]{6,60}',item['id'])
        and re.fullmatch(r'pay_[a-zA-Z0-9]{6,60}',item['payment_id']))
    pid=item['payment_id']
    if not c.execute('select 1 from orders40 where merchant=? and payment=?',(merchant,pid)).fetchone():
        # Do not store unrelated merchant refunds. Accept an out-of-order notification only when
        # a matching payment link is present or an already issued link could still be reconciled.
        check(c.execute("""select 1 from orders40 where merchant=? and link is not null
             and payment is null and created>?""",(merchant,now-7*DAY)).fetchone())
    old=c.execute('select payment,amount from refunds40 where merchant=? and id=?',(merchant,item['id'])).fetchone()
    if old:check(tuple(old)==(pid,item['amount']))
    else:c.execute('insert into refunds40 values(?,?,?,?,?)',(merchant,item['id'],pid,item['amount'],now))
    refunds(c,merchant,pid)
def paid(c,payload,row,now):
    link=payload['payment_link']['entity'];p=payload['payment']['entity']
    expected=quoted(c,row["ref"])
    amount(p,expected)
    check(link['status']=='paid' and link['amount_paid']==expected and
          p['status']=='captured' and p['captured']is True and re.fullmatch(r'pay_[a-zA-Z0-9]{6,60}',p['id'])
          and re.fullmatch(r'order_[a-zA-Z0-9]{6,60}',p['order_id']) and p['order_id']==link['order_id'])
    check(type(p['created_at'])is int and row['created']-300<=p['created_at']<=min(row['deadline']+300,now+300))
    if row['payment']:
        check(row['payment']==p['id'])
        return
    check(row['status']=='Pending' and row['account']is not None)
    check(not c.execute('select 1 from orders40 where payment=?',(p['id'],)).fetchone())
    i=row['account'];start=max(now,endrow(c,i,now)or 0)
    c.execute("""update orders40 set status='Paid',url=null,payment=?,paid=?,start=?,expires=? where ref=?""",
              (p['id'],p['created_at'],start,following_month(start),row['ref']))
    check(refunds(c,row['merchant'],p['id'])>=p['amount_refunded'])
    c.execute('update account40 set cancelled=null where id=?',(i,))
    audit(c,i,'Signed payment received')
def process(c,v,event,signature,raw):
    """Verify the exact body before parsing. Caller commits only on successful return."""
    check(0<len(raw)<=131072 and re.fullmatch(r'[\w.-]{1,128}',event,re.ASCII))
    check(re.fullmatch('[0-9a-f]{64}',signature) and
        hmac.compare_digest(hmac.new(v['webhook'].encode(),raw,hashlib.sha256).hexdigest(),signature))
    merchant=v['merchant'];sha=hashlib.sha256(raw).hexdigest();now=time.time()
    if not c.in_transaction:c.execute('begin immediate')
    old=c.execute('select sha from verified40 where merchant=? and event=?',(merchant,event)).fetchone()
    if old:
        check(old[0]==sha)
        return
    if c.execute('select 1 from verified40 where sha=?',(sha,)).fetchone():return
    body=json.loads(raw.decode('utf-8'),object_pairs_hook=membership.no_duplicates)
    check(body['entity']=='event' and body['account_id']==merchant)
    check(type(body['created_at'])is int and 0<body['created_at']<=now+300)
    kind=body['event'];payload=body['payload']
    if kind=='refund.processed':
        refund(c,payload['refund']['entity'],merchant,now)
    else:
        link=payload['payment_link']['entity']
        row=c.execute('select * from orders40 where merchant=? and ref=? and link=?',
                      (merchant,link['reference_id'],link['id'])).fetchone()
        check(row and row['created']-300<=body['created_at'])
        link_identity(link,quoted(c,row['ref']))
        if kind=='payment_link.paid':paid(c,payload,row,now)
        else:
            state={'payment_link.expired':'expired','payment_link.cancelled':'cancelled'}[kind]
            check(link['status']==state and link['amount_paid']==0)
            c.execute("update orders40 set url=null,status=? where ref=? and status='Pending'",
                      (state.title(),row['ref']))
    c.execute('insert into verified40 values(?,?,?,?)',(merchant,event,sha,now))
def notify(env,respond):
    if not env.get('crease.external') or env.get('REQUEST_METHOD')!='POST' or env.get('QUERY_STRING') or env.get('HTTP_AUTHORIZATION'):
        return respond('403 Forbidden',{})
    try:
        check(env['CONTENT_TYPE'].split(';')[0].strip().lower()=='application/json')
        event=env['HTTP_X_RAZORPAY_EVENT_ID']
        signature=env['HTTP_X_RAZORPAY_SIGNATURE']
        raw=env['wsgi.input'].read(131073)
        # Keep reconciliation available on a downgrade. This never creates a charge.
        v=config(notifications=True)
        if not v:return respond('403 Forbidden',{})
        with core.db()as c:process(c,v,event,signature,raw)
        return respond('200 OK',dict(ok=True))
    except (ValueError,TypeError,KeyError,AttributeError,RecursionError,OverflowError,sqlite3.IntegrityError):
        return respond('400 Bad Request',{})
    except Exception:return respond('503 Service Unavailable',{})
if __name__=='__main__':
    try:configure()
    except Exception:raise SystemExit('Checkout configuration not completed.') from None
