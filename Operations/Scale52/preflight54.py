"""Low-rate guest checks, no signed-in sessions or ramp.
Run only for the owner's authorized viewer origin. No local proxy, credentials,
custom TLS exceptions, redirects, mutation, rate overrides or profile writes.
"""
import argparse
from datetime import datetime,timezone
import gzip
import hashlib
import http.client
import io
import json
import math
from pathlib import Path
import re
import socket
import ssl
import time
import urllib.parse

CAP=2_000_000
def utc():
    return datetime.now(timezone.utc).isoformat()

def quantiles(values):
    v=sorted(values)
    return {str(p):v[math.ceil(len(v)*p/100)-1] for p in (50,95,99)} if v else {}

def ms(t):
    return round(1000*(time.monotonic()-t),2)

def held(rows):
    if not rows:return 'No readings'
    if rows[-1].get('http')!=200 or rows[-1].get('error'):return 'Request or response validation failed'
    if rows[-1]['total']>2500:return 'One request over 2500 ms'
    if rows[-1]['ttfb']+rows[-1]['body']>1500:return 'Headers plus body over 1500 ms'
    if len(rows)>=3 and min(a['total'] for a in rows[-3:])>1000:return 'Three requests over 1000 ms'
    return None

def probe(origin,installed,candidate,recovery=False):
    u=urllib.parse.urlsplit(origin)
    if (u.scheme!='https' or not re.fullmatch(r'[\w.-]{3,200}',u.netloc,re.ASCII)
            or u.path not in ('/','') or u.query or u.fragment):
        raise ValueError('Expected a public HTTPS viewer origin only')
    host=u.hostname
    ctx=ssl.create_default_context()
    rows=[]
    result=dict(start=utc(),origin='https://'+host,scope='Serial unauthenticated public reads. No concurrency or server version certification.',readings=rows)
    ids={}
    con=None
    # Rotate the same three public reads across the requested encoding and socket setup.
    plans=[('script',True,True),('home',True,False)]
    for index in range(4):
        plans+=[('directory',index in (1,2),True),
                ('scheduled',index in (0,2),False),
                ('completed',index in (1,3),False),
                ('directory',index in (0,3),False)]
    if recovery:
        # A separate, quiet recovery measurement. Never resume the ramp automatically.
        plans=[('directory',True,True),('scheduled',True,False),('directory',True,False),
               ('completed',True,False),('directory',True,False)]
        result['scope']='Recovery check only. One gzip connection with five paced public reads at most.'
    try:
        for route,compressed,cold in plans:
            path={'script':'/view34.js','home':'/','directory':'/guest/feed'}.get(route)
            if path is None:
                if route not in ids:continue
                path='/guest/feed/'+ids[route]
            if rows:time.sleep(2.2)
            t=time.monotonic()
            row=dict(view=route,requestedGzip=compressed,utc=utc(),dns=0,tcp=0,tls=0)
            rows.append(row)
            try:
                row['cold']=bool(cold or not con or not con.sock)
                if row['cold']:
                    if con:con.close()
                    con=http.client.HTTPSConnection(host,timeout=5,context=ctx)
                    ad=socket.getaddrinfo(host,443,type=socket.SOCK_STREAM)[0]
                    row['dns']=ms(t)
                    a=time.monotonic()
                    with socket.socket(*ad[:3]) as raw:
                        raw.settimeout(5)
                        raw.connect(ad[4])
                        row['tcp']=ms(a)
                        a=time.monotonic()
                        con.sock=ctx.wrap_socket(raw,server_hostname=host)
                    row['tls']=ms(a)
                    result.update(tls=con.sock.version(),certExpires=con.sock.getpeercert()['notAfter'])
                a=time.monotonic()
                con.request('GET',path,headers={'Accept-Encoding':'gzip' if compressed else 'identity','User-Agent':'Crease-guest-preflight/54'})
                r=con.getresponse()
                row.update(http=r.status,ttfb=ms(a),encoding=r.getheader('Content-Encoding','identity'))
                a=time.monotonic()
                raw=r.read(CAP+1)
                row.update(body=ms(a),total=ms(t),bytes=len(raw))
                if r.status!=200 or len(raw)>CAP:raise ValueError('response')
                if row['encoding']=='gzip':
                    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as f:raw=f.read(CAP+1)
                if len(raw)>CAP:raise ValueError('size')
                if route=='script':
                    key=hashlib.sha256(raw).hexdigest()
                    result['viewer']=dict(sha256=key,matchesInstalled=key==hashlib.sha256(installed.read_bytes()).hexdigest(),matchesStaging=key==hashlib.sha256(candidate.read_bytes()).hexdigest())
                elif route=='directory':
                    obj=json.loads(raw)
                    result['counts']={k:v['count'] for k,v in obj['sections'].items()}
                    result['openData']=obj.get('openData')
                    for k,v in [('scheduled','Upcoming'),('completed','Completed')]:
                        matches=[str(m['id']) for m in obj['sections'].get(v,{}).get('items',[]) if re.fullmatch(r'w[0-9a-f]{12}|c[0-9]+',str(m['id']))]
                        if matches:ids[k]=matches[0]
                        else:ids.pop(k,None)
                elif route!='home':
                    if str(json.loads(raw)['match']['id'])!=ids[route]:raise ValueError('detail identity')
                    row['idMatched']=True
            except Exception as ex:
                row.update(error=type(ex).__name__,total=ms(t))
            if held(rows):
                result['stop']=held(rows)
                break
    finally:
        if con:con.close()
    result.update(end=utc(),pMs=quantiles([row['total'] for row in rows]))
    result['directory']={}
    for cold in (True,False):
        for enc in ('gzip','identity'):
            vals=[r for r in rows if r['view']=='directory' and r['cold']==cold and r.get('encoding')==enc and not r.get('error')]
            result['directory'][('cold' if cold else 'reused')+'_'+enc]=dict(n=len(vals),totalMs=quantiles([r['total'] for r in vals]),bytes=sum(r['bytes'] for r in vals))
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('authorized_viewer_origin')
    p.add_argument('installed_view_js',type=Path)
    p.add_argument('staging_view_js',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--recovery',action='store_true',help='Separate bounded gzip recovery check only')
    opts=p.parse_args()
    with opts.output.open('x',encoding='utf8') as f:
        result=probe(opts.authorized_viewer_origin,opts.installed_view_js,opts.staging_view_js,opts.recovery)
        json.dump(result,f,indent=2)
    print(len(result['readings']),result['pMs'],result.get('stop'),result.get('viewer'),result.get('counts'))
    if result.get('stop'):raise SystemExit(2)

