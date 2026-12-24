"""Laptop only. Anonymous public read with verified TLS. No redirects, cookies or private API."""
import http.client,ssl,socket,json,time,ipaddress,re
from pathlib import Path
def witness(client,live):
    """One extra customer read on an existing health check, no upstream requests or retained content."""
    item=next((v for v in live.get('items',[]) if v.get('status')=='Live'
               and re.fullmatch('[1-9][0-9]{0,14}',str(v.get('id','')))),None)
    if not item:return dict(stage='No provider row')
    key=str(item['id'])
    if client.sock is None:return dict(stage='Connection ended')
    client.request('GET','/guest/feed/'+key,headers={'Accept':'application/json','User-Agent':'Crease-Health/48'})
    reply=client.getresponse()
    if reply.status!=200:return dict(stage='Detail held',status=reply.status)
    data=reply.read(524289)
    if len(data)>524288:raise ValueError('Size')
    d=json.loads(data);m=d.get('match') or {}
    if d.get('mode')!='provider' or m.get('id')!=key or m.get('status')!='Live':return dict(stage='Fixture changed')
    f=m.get('forecast') or {};issued=f.get('published')
    if not f:return dict(stage='Revised' if m.get('revised') else 'Forecast held')
    if (not re.fullmatch('[a-f0-9]{24}',str(f.get('trace',''))) or
        not 0<f['generated']<=issued<=time.time()<f['expires'] or
        not any(k in f for k in ('runs','wicket','over','inningsTotal','window'))):
        return dict(stage='Unconfirmed timing')
    return dict(stage='Customer response observed',trace=f['trace'],issued=issued,seen=time.time())
def inspect(settings):
    ip=str(ipaddress.IPv4Address(settings['address']))
    host=settings['host']
    if (not ipaddress.ip_address(ip).is_global or not re.fullmatch(r'[a-z0-9][a-z0-9.-]{2,150}[a-z0-9]',host)
        or '..' in host or not host.endswith('.sslip.io') and '.' not in host):raise ValueError('Endpoint')
    if {r[4][0]for r in socket.getaddrinfo(host,443)}!={ip}:raise ValueError('DNS')
    start=time.monotonic()
    ctx=ssl.create_default_context()
    client=http.client.HTTPSConnection(host,timeout=4,context=ctx)
    try:
        client.connect()
        if client.sock.getpeername()[0]!=ip:raise ValueError('Peer')
        expires=ssl.cert_time_to_seconds(client.sock.getpeercert()['notAfter'])
        client.request('GET','/guest/feed',headers={'Accept':'application/json','User-Agent':'Crease-Health/46'})
        r=client.getresponse()
        if r.status!=200:raise ValueError('HTTP '+str(r.status))
        body=r.read(524289)
        if len(body)>524288:raise ValueError('Size')
        payload=json.loads(body);mode=payload.get('mode')
        if mode not in ('open','provider'):raise ValueError('Suspended feed')
        n=payload['sections']['Live']['count']
        if type(n)!=int or n<0:raise ValueError('Feed')
        delta=int((expires-time.time())//86400)
        witness48=dict(stage='Waiting for public provider match')
        if n and mode=='provider':
            try:witness48=witness(client,payload['sections']['Live'])
            except (OSError,ValueError,KeyError,TypeError,AttributeError,http.client.HTTPException):
                witness48=dict(stage='Check detail response')
        return dict(at=int(time.time()),witness48=witness48,state='Renewal due' if delta<7 else 'OK',mode=mode,live=n,
                    certificateDays=delta,ms=round(1000*(time.monotonic()-start)))
    finally:client.close()

def tick(state,home):
    import channels44,worker
    if worker.offline() or channels44.settings().get('pauseCalls'):return
    p=home/'viewer-watch.json'
    if not p.exists() or p.is_symlink() or p.stat().st_size>1024:return
    settings=json.loads(p.read_bytes())
    if settings.get('enabled') is not True or time.time()>=settings['until']:return
    entries=state.setdefault('checks46',[])
    if entries and time.time()-entries[-1]['at']<840:return
    try:item=inspect(settings)
    except (OSError,ValueError,KeyError,TypeError,http.client.HTTPException) as e:
        item=dict(at=int(time.time()),state='Check '+(str(e) if type(e)==ValueError and str(e) in ('DNS','Peer','Feed','Size','Endpoint','Suspended feed') else type(e).__name__))
    state['checks46']=[e for e in entries if time.time()-e['at']<86400][-95:]+[item]
    state['website46']=time.strftime('%H:%M UTC',time.gmtime(item['at']))+' · '+item['state']
    if 'live' in item:
        state['website46']+=' · '+item['mode']+' · '+str(item['live'])+' live · TLS '+str(item['certificateDays'])+' days · '+str(item['ms'])+' ms'
