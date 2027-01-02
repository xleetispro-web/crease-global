"""Three loopback-only browser test surfaces, each bound to a different synthetic actor.
No production data/credentials. Run with Python 3.11+ in an isolated local test environment.
"""
import json, os, sys, tempfile, time, threading, contextlib
from pathlib import Path
from urllib.parse import urlsplit,parse_qsl
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from http.cookies import SimpleCookie
from http import HTTPStatus
ROOT=Path(__file__).resolve().parents[1]/'CreaseGlobal'
sys.path.insert(0,str(ROOT))
import playdb as db
from test_play import setup,fixture
from playrules import Problem
class Site(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def send(self,data,kind='application/json',status=200):
        b=data if isinstance(data,bytes) else json.dumps(data,ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header('Content-Type',kind+'; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Security-Policy',"default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'")
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Content-Length',str(len(b)))
        self.end_headers()
        self.wfile.write(b)
    def do_GET(self):
        try:
            host='127.0.0.1:'+str(self.server.server_port)
            if self.headers.get('Host')!=host:return self.send({},status=403)
            url=urlsplit(self.path);p=url.path
            if p=='/api/play/v1':
                if self.command=='POST':
                    if self.headers.get('Origin')!='http://'+host or self.headers.get('X-Crease-Client')!='web' or self.headers.get('Content-Type')!='application/json':return self.send({},status=403)
                    n=int(self.headers.get('Content-Length',0))
                    if not 0<n<=65536:return self.send({},status=413)
                    q=json.loads(self.rfile.read(n))
                else:
                    q=dict(parse_qsl(url.query,keep_blank_values=True))
                    if q.get('op') not in db.READ:return self.send({},status=403)
                actor=self.server.actor
                return self.send(db.dispatch(self.server.path,actor,actor,q))
            if p=='/favicon.ico':return self.send(b'','image/png',204)
            if p in ('/play/app.css','/play/app.js'):
                ext=p.split('.')[-1]
                return self.send((ROOT/('playapp.'+ext)).read_bytes(),'text/css' if ext=='css' else 'text/javascript')
            if p in ('/','/play') or p.startswith('/play/'):return self.send((ROOT/'playapp.html').read_bytes(),'text/html')
            return self.send({},status=404)
        except Problem as e:self.send(e.body,status=e.code)
        except Exception:self.send({},status=400)
    do_POST=do_GET
def serve():
    with tempfile.TemporaryDirectory() as tmp,contextlib.ExitStack() as stack:
        path=Path(tmp)/'qa.db'
        setup(path)
        def act(op,a='scorer',**q):return db.dispatch(path,a,a,dict(op=op,**q))
        for a in ['scorer','umpire']:
            u=act('enrol',a,consent=True,adult=True)['user']
        i=act('fixture',**fixture(start=int(time.time())))['id']
        link=act('invite',id=i,user=u,role='umpire')['invite']
        act('redeem','umpire',token=link.split('#')[1])
        a,b=act('record',id=i)['match']['squads']
        r=act('acquire',id=i)
        for n,(k,d) in enumerate([('start',dict(toss=0,decision='bat',striker=a[0],partner=a[1],bowler=b[0]))]+[('ball',{'runs':x}) for x in [1,4,0,2]]):
            act('commit',id=i,key=db.uid(),epoch=r['epoch'],rev=n,type=k,data=d)
        for num,actor in enumerate(['','scorer','umpire']):
            srv=stack.enter_context(ThreadingHTTPServer(('127.0.0.1',18786+num),Site))
            srv.actor=actor;srv.path=path
            threading.Thread(target=srv.serve_forever,daemon=True).start()
        print(i,flush=True)
        try:time.sleep(5400)
        except KeyboardInterrupt:pass
if __name__=='__main__':serve()
