"""Local entitlements. No checkout, automatic billing or monetary transactions."""
import datetime as dt,time,secrets,json
from pathlib import Path
from collections import deque
import re
UTC=dt.timezone.utc
TIERS=('Standard','Research','Suspended')
class Denied(ValueError):pass
def check(c,u,q):
    owner=u['role']=='owner'
    if owner:return 'Owner'
    rule=c.execute("select tier,expires from access_rules where name=?",(u['name'],)).fetchone()
    tier,expiry=rule if rule else ('Research',None)
    if tier not in TIERS[:2] or (expiry is not None and time.time()>=expiry):raise Denied('Access suspended or expired')
    if q.get('panel')=='Admin':raise Denied('Owner access required')
    if tier=='Standard':
        if q.get('op') in ('entry','research','directory','profile','audit') or q.get('panel','') not in ('Forecasts','Conditions','Scorecard','Timeline','Matches','Switch',''):
            raise Denied('Research access required')
        if not q.get('panel'):q['panel']='Forecasts'
    return tier
def change(c,q):
    name=q.get('name','');tier=q.get('tier');until=q.get('until','')
    if not c.execute("select 1 from users where name=? and role='viewer'",(name,)).fetchone() or tier not in TIERS:raise ValueError('Invalid viewer or tier')
    expiry=None
    if until:
        d=dt.date.fromisoformat(until)
        if d.isoformat()!=until or not dt.datetime.now(UTC).date()<=d<dt.date(2100,1,1):raise ValueError('Use a current or future date')
        expiry=dt.datetime.combine(d+dt.timedelta(days=1),dt.time.min,UTC).timestamp()
    c.execute('insert or replace into access_rules(name,tier,expires,changed) values(?,?,?,?)',(name,tier,expiry,time.time()))
    return name+' · '+tier+' · '+(until or 'open-ended')
def list_access(c):
    return [dict(name=n,tier=t or 'Research',until=dt.datetime.fromtimestamp(e-1,UTC).date().isoformat() if e else '',
           expired=e is not None and e<=time.time()) for n,t,e in c.execute("""select name,tier,expires from users left join access_rules using(name)
           where role='viewer' order by name""")]
def limit(queue,now,amount,period=60):
    while queue and queue[0]<=now-period:queue.popleft()
    if len(queue)>=amount:return False
    queue.append(now);return True
def cookie_name(secure,private):
    if private:
        import instance49
        if secure and instance49.separate():return '__Host-crease30_control'
        return '__Host-crease_control' if secure else 'crease_control'
    return '__Host-crease' if secure else 'crease_local'
def cookie(secure,token,ttl,private=False):
    return cookie_name(secure,private)+'='+token+'; Path=/; HttpOnly; SameSite=Strict; Max-Age='+str(ttl)+('; Secure' if secure else '')
def session_key(env,secure):
    from http.cookies import SimpleCookie
    auth=env.get('HTTP_AUTHORIZATION','')
    if auth:
        if not auth.startswith('Bearer ') or len(auth)>200:return ''
        return auth[7:]
    if env.get('HTTP_X_CREASE_CLIENT')!='web' or len(env.get('HTTP_COOKIE',''))>4096:return ''
    try:
        morsel=SimpleCookie(env.get('HTTP_COOKIE','')).get(cookie_name(secure,env.get('crease.private')))
        return morsel.value if morsel and re.fullmatch('[a-zA-Z0-9_-]{43}',morsel.value) else ''
    except Exception:return ''
def no_duplicates(pairs):
    d=dict(pairs)
    if len(pairs)!=len(d):raise ValueError('Duplicate request fields')
    return d
