"""Emulator-only customer DOM fixture. No data, provider or account access."""
import json, sys, time
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlsplit
ROOT=Path(__file__).resolve().parents[1]/'CreaseGlobal'

sys.path.insert(0,str(ROOT))
import brand87

class Shell(BaseHTTPRequestHandler):
    def do_GET(self):
        path=urlsplit(self.path).path
        if path in ('/check/home','/check/more','/check/wide','/check/version'):
            Path(path.rsplit('/',1)[1]+'.seen').touch()
            self.send_response(204)
            self.end_headers()
            return
        if path=='/':
            data=b'''<!doctype html><html data-crease-theme="obsidian-gold" data-mode="dark">
            <head><meta name="viewport" content="width=device-width,initial-scale=1">
            <link rel="stylesheet" href="/view34.css"><link rel="stylesheet" href="/look50.css">
            <script src="/view34.js" defer></script>
            <script>
              const sent=new Set();
              function check(view,ok){
                if(!ok){sent.delete(view);return}
                if(sent.has(view))return;
                sent.add(view);
                fetch('/check/'+view);
              }
              setInterval(()=>{
                const shown=s=>document.querySelector(s)?.getBoundingClientRect().width>0;
                check('home',document.querySelector('.emblem87 img')?.naturalWidth>0 && shown('.mast87 h1') && document.querySelector('.mast87 h1').textContent==='Match centre');
                check('more',shown('.directory87') && document.querySelector('.directory87').innerText.includes('Browse series'));
                check('wide',shown('.directory87') && innerWidth>innerHeight);
                check('version',navigator.userAgent.includes('CreaseGlobal/1.0.1-qa'));
              },250);
            </script></head>
            <body><header><div class="wrap top"><a class="brand" href="/"><i class="mark87" aria-hidden="true"></i><strong>CREASE</strong><span>GLOBAL</span></a></div></header>
            <main class="wrap" id="matches"><div id="notice" hidden></div><div id="filters" hidden></div><div id="board"></div></main></body></html>'''
            kind='text/html'
        elif path in ('/guest/ui50/crease87.webp','/guest/ui50/small87.webp'):
            data=brand87.asset(path.split('/')[-1])
            kind='image/webp'
        elif path=='/guest/feed':
            t=time.time()
            data=json.dumps(dict(now=t,until=t+120,sections={s:dict(items=[],count=0,pages=1,page=1) for s in ('Live','Upcoming','Completed')})).encode()
            kind='application/json'
        elif path in ('/view34.js','/view34.css','/look50.css'):
            data=(ROOT/path[1:]).read_bytes()
            kind='text/javascript' if path.endswith('js') else 'text/css'
        else:return self.send_error(404)
        self.send_response(200)
        self.send_header('Content-Type',kind+'; charset=utf-8')
        self.end_headers()
        self.wfile.write(data)
ThreadingHTTPServer(('127.0.0.1',18786),Shell).serve_forever()
