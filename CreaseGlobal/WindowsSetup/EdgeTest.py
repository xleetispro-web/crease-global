"""Run from the extracted app root with bundled Python, a test-only certificate, key and approved Caddy path. No public binding."""
import asyncio,sys,os,json,time,tempfile,socket,ssl,threading,http.client,subprocess,hashlib
from pathlib import Path
from contextlib import ExitStack
from unittest.mock import patch
sys.path.insert(0,str(Path.cwd()))
os.environ['CREASE_OFFLINE']='1'
import stream43,server,core,launch43,tls_settings as tls
from waitress import create_server
from test_stream43 import Isolated,GAME
proxy,cert,key=map(lambda x:Path(x).resolve(),sys.argv[1:])
assert tls.sha(proxy)=='2622e239c79df700b0eb92cbd950d1edee365e155a7859f358f0e55f002df591'
name='crease.example.test'
with ExitStack()as stack:
    scratch=stack.enter_context(tempfile.TemporaryDirectory())
    os.environ.update(SSL_CERT_FILE=str(cert),LOCALAPPDATA=scratch,APPDATA=scratch)
    leaf=tls.memory_handshake(cert,key)
    assert leaf==tls.memory_handshake(cert,key,name)
    b=dict(host=name,bind='192.0.2.11',cert=str(cert),key=str(key),cert_hash=tls.sha(cert),key_hash=tls.sha(key),leaf=leaf)
    files={k:(str(f),tls.sha(f)) for k,f in dict(proxy=proxy,cert=cert,key=key).items()}
    g=tls.Gateway(dict(files=files,leaf=leaf,beta=b))
    args,config=g._arguments('validate')
    def start(args,config,check):
        p=subprocess.Popen(args,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,
                cwd=scratch,creationflags=subprocess.CREATE_NO_WINDOW)
        if check:
            stderr=p.communicate(config,timeout=20)[1]
            if p.returncode:
                print(stderr.decode(errors='replace').replace(g._proof,'[removed]')[-460:])
                raise ValueError('Proxy rejected release configuration')
            return
        stack.callback(lambda:p.wait(timeout=8))
        stack.callback(p.terminate)
        p.stdin.write(config);p.stdin.close()
        return p
    start(args,config,True)
    print('PASS  Caddy validated the exact two-site release template')
    args[1]='run'
    config=config.replace(b'192.0.2.11',b'127.0.0.1').replace(name.encode()+b' {',name.encode()+b':19443 {')
    for a,z in ((8443,19444),(8765,19445),(8766,19446)):config=config.replace((':'+str(a)).encode(),(':'+str(z)).encode())
    for port in range(19443,19447):tls.free_port(port)
    ex=Isolated(stack,8)
    g.port=19444;g.host='127.0.0.1:19444';g.origin='https://'+g.host
    for obj,k,value in [(server,'gateway',g),(server,'HOST',g.host),(server,'ORIGIN',g.origin),(stream43,'PORT',19446)]:
        stack.enter_context(patch.object(obj,k,value))
    now=time.time()
    permit=stack.enter_context(patch.object(launch43,'profile',return_value=None))
    app=create_server(server.app,host='127.0.0.1',port=19445,threads=3)
    threading.Thread(target=app.run,daemon=True).start()
    stack.callback(app.close)
    proc=start(args,config,False)
    def get(path,public=True,cookie='',sse=False):
        conn=http.client.HTTPConnection('127.0.0.1',19443 if public else 19444,timeout=6)
        try:
            conn.connect()
            conn.sock=ssl.create_default_context(cafile=str(cert)).wrap_socket(conn.sock,server_hostname=name if public else '127.0.0.1')
            hd={'Host':name if public else g.host,'Origin':'https://'+name if public else g.origin}
            if cookie:hd['Cookie']='__Host-crease='+cookie
            if sse:hd['Accept']='text/event-stream'
            conn.request('GET',path,headers=hd)
            resp=conn.getresponse()
            data=resp.readline(200000) if sse and resp.status==200 else resp.read()
            return resp.status,data
        finally:conn.close()
    for i in range(100):
        if proc.poll()is not None:raise RuntimeError('Test proxy ended unexpectedly')
        try:code,_=get('/health',False);break
        except ConnectionRefusedError:time.sleep(.05)
    assert code==200,code
    assert get('/')[0]==503
    print('PASS  Private TLS health and closed public gate')
    permit.return_value={'limit':24,'contact':'test@example.test','mode':'beta'}
    stream43.start(server)
    for i in range(60):
        if stream43.GLOBAL and stream43.GLOBAL.limit:break
        time.sleep(.1)
    hub=stream43.GLOBAL
    stack.callback(lambda:asyncio.run_coroutine_threadsafe(hub.close(),hub.timer.get_loop()).result(timeout=6))
    for path in ['/admin','/api/desk','/api/providers43','/api/assistant','/api/shield41','/health']:
        assert get(path)[0]==403,path
    for path in ['/','/privacy','/customer41.js']:
        code,page=get(path)
        assert code==200 and b'/admin' not in page,(path,code)
    print('PASS  Customer pages and six private route exclusions')
    path='/api/stream/'+str(GAME)
    assert get(path,sse=True)[0]==403
    for person,paid in ((1,True),(3,False)):
        code,line=get(path,cookie=ex.session(person),sse=True)
        assert code==200,code
        assert line.startswith(b'data: ')
        detail=json.loads(line[6:])['detail']
        assert ('review'in detail)==paid and 'proof'not in detail
    print('PASS  Anonymous refusal and isolated free vs premium event streams')
    import test_major_schedule as cards,major_live
    from http.cookies import SimpleCookie
    from concurrent.futures import ThreadPoolExecutor
    def request(path,data=None,sid=''):
        conn=http.client.HTTPConnection('127.0.0.1',19443,timeout=16)
        conn.connect()
        conn.sock=ssl.create_default_context(cafile=str(cert)).wrap_socket(conn.sock,server_hostname=name)
        headers={'Host':name,'Origin':'https://'+name,'Sec-Fetch-Site':'same-origin','X-Crease-Client':'web'}
        if sid:headers['Cookie']='__Host-crease='+sid
        if data is None:
            headers['Accept']='text/event-stream'
            conn.request('GET',path,headers=headers)
            response=conn.getresponse()
            assert response.status==200,response.status
            stack.callback(conn.close);stack.callback(response.close)
            return response
        try:
            headers['Content-Type']='application/json'
            conn.request('POST',path,json.dumps(data),headers)
            resp=conn.getresponse()
            payload=json.loads(resp.read())
            assert resp.status==200,(path,resp.status)
            if path=='/api/beta':
                cookie=SimpleCookie(resp.getheader('Set-Cookie'))['__Host-crease']
                assert cookie['secure'] and cookie['httponly'] and cookie['samesite'] and not cookie['domain']
                return cookie.value
            return payload
        finally:conn.close()
    def login(user):
        return request('/api/beta',dict(op='login',email='test%d@example.invalid'%user,password=ex.pwd))
    def feed(count):
        ex.fetch.return_value=[cards.recorded(k,count,ex.started) for k in cards.GAMES],dict(ms=0,pages=1)
        with core.db()as c:c.execute('update major_ctl set next_live=0')
        if not major_live.tick():raise RuntimeError('Replay did not advance')
    def publications():
        with core.db()as c:return c.execute('select count(*) from sm_publication').fetchone()[0]
    feed(41)
    with ThreadPoolExecutor(2)as pool:
        sessions=list(pool.map(login,range(1,9)))
    assert len(set(sessions))==8
    print('PASS  Eight distinct TLS password logins with secure host cookies')
    first=publications();before=ex.fetch.call_count
    streams=[]
    for u,sid in enumerate(sessions,1):
        for k in cards.GAMES:
            allowed=u%4 in (0,1) or (u%4==2 and k==GAME)
            detail=request('/api/matches',dict(action='matchCentre',fixture=k,page=1,filter='Live'),sid)['major']['detail']
            assert detail['id']==k and ('review'in detail)==allowed,(u,k)
            r=request('/api/stream/'+str(k),sid=sid)
            frame=json.loads(r.readline(200000)[6:])['detail']
            assert frame['id']==k and ('review'in frame)==allowed,(k,u)
            streams.append((r,k,allowed,frame['received']))
    assert first==publications() and before==ex.fetch.call_count
    assert get(path,cookie=ex.session(1),sse=True)[0]==503
    print('PASS  Request above the 24-stream test capacity refused')
    feed(42)
    for r,k,allowed,previous in streams:
        for attempt in range(12):
            msg=r.readline(200000)
            if not msg:raise RuntimeError('Stream closed')
            if not msg.startswith(b'data: '):continue
            current=json.loads(msg[6:])['detail']
            assert current['id']==k and (allowed or 'review'not in current)
            if current['received']>previous and ('review'in current)==allowed:break
        else:raise RuntimeError('Fresh snapshot missing')
    assert publications()==first+3 and ex.fetch.call_count==before+1
    print('PASS  Three concurrent replay fixtures, 24 authenticated scorecards and streams, one feed poll and three shared forecast publications')
