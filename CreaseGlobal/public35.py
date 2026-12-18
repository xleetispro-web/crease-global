"""Owner enables mail only on the pinned external TLS gateway after launch checks."""
import time,ssl,smtplib,secrets,json,ipaddress,threading
from email.message import EmailMessage
import core,vault,beta_edge
GATES=('security','licenses','production','mailbox')
def settings(gateway):
    try:
        if not (gateway.secure and gateway.beta_host):return
        import owner_password
        path=core.DATA/'mail35.dpapi'
        owner_password.regular(path)
        if path.stat().st_size>16384:return
        v=json.loads(vault.read(path))
        if not all(v.get(k)is True for k in GATES):return
        if beta_edge.host(v['host'])!=gateway.beta_host or not v['password'] or not v['login']:return
        if type(v['seats'])is not int or not 1<=v['seats']<=100000:return
        beta_edge.host(v['smtp'])
        import beta23
        beta23.email(v['sender'])
        return v
    except Exception:return
def init(c):
    c.execute('create table if not exists attempts35(at real,topic text,subject text,peer text)')
    c.execute('create index if not exists attempts_date35 on attempts35(at)')
def allow(c,topic,email,addr):
    now=time.time();s=core.digest(email);p=core.digest(str(ipaddress.ip_address(addr)))
    with c:
        c.execute('delete from attempts35 where at<?',(now-3600,))
        n,a,b,recent=c.execute('select count(*),sum(subject=?),sum(peer=?),max(case when subject=? then at end) from attempts35 where topic=?',(s,p,s,topic)).fetchone()
        if topic=='mail':
            if n>=180 or (a or 0)>=4 or (b or 0)>=20 or (recent and now-recent<90):return False
        elif n>=1800 or (a or 0)>=15 or (b or 0)>=120:return False
        c.execute('insert into attempts35 values(?,?,?,?)',(now,topic,s,p))
        return True
def deliver(v,e,purpose,code):
    msg=EmailMessage()
    msg['From']=v['sender'];msg['To']=e
    label='sign-up' if purpose=='signup' else 'password reset'
    msg['Subject']='Crease Global '+label
    msg.set_content('Your '+label+' code for '+v['host']+' is '+code+'. It expires in ten minutes. Never share it. If you did not request this, ignore this email.')
    with smtplib.SMTP_SSL(v['smtp'],465,timeout=12,context=ssl.create_default_context()) as client:
        client.login(v['login'],v['password']);client.send_message(msg)
def mail(c,v,e,purpose):
    if purpose not in ('signup','reset'):raise ValueError()
    u=c.execute('select state from beta_accounts where email=?',(e,)).fetchone()
    if (purpose=='signup')==bool(u):return
    if purpose=='reset' and u[0]!='Approved':return
    code=secrets.token_hex(8)
    proof=core.digest(code)
    with c:c.execute('insert or replace into beta_codes values(?,?,?,?)',(e,'mail-'+purpose,proof,time.time()+600))
    def send():
        try:deliver(v,e,purpose,code)
        except Exception:
            with core.db()as conn:
                conn.execute('delete from beta_codes where email=? and proof=?',(e,proof))
                conn.execute('insert into beta_events values(?,?,?)',(time.time(),0,'Email delivery failed'))
    threading.Thread(target=send,daemon=True).start()
def configure():
    import getpass,tls_settings,beta23,sys
    if not (sys.stdin.isatty()and sys.stdout.isatty()):raise ValueError('Use the local Windows console')
    gateway=tls_settings.load(core.DATA)
    import hosting44
    hosting44.attach(gateway)
    if not (gateway.secure and gateway.beta_host):raise ValueError('Set up the pinned TLS host first')
    if getattr(gateway,'managed44',False):hosting44.preflight(gateway,hosting44.read()['policy'])
    else:gateway.validate()
    v=dict(host=gateway.beta_host,smtp=beta_edge.host(input('SMTP TLS hostname > ').strip()),
        sender=beta23.email(input('Verified From address > ')),login=input('Mail account > '),
        password=getpass.getpass('SMTP application password > '),seats=int(input('Maximum registered accounts (1 to 100000). Connection limits are verified separately > ')))
    if not 1<=v['seats']<=100000 or not v['login'] or not v['password'] or len(json.dumps(v))>15000:raise ValueError('Check settings')
    if input('Send a test code to the verified sender? Type SEND to proceed > ')!='SEND':return
    code=secrets.token_hex(8);deliver(v,v['sender'],'signup',code)
    if not secrets.compare_digest(code,getpass.getpass('Received code > ')):return
    if input('Confirm security, licensing, capacity, backup, TLS and launch reviews complete. Type the public host > ')!=v['host']:return
    v.update(dict.fromkeys(GATES,True))
    vault.write(core.DATA/'mail35.dpapi',json.dumps(v))
if __name__=='__main__':configure()
