"""Emulator-only customer DOM fixture. No data, provider or account access."""
import json, time
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlsplit
ROOT=Path(__file__).resolve().parents[1]/'CreaseGlobal'

class Shell(BaseHTTPRequestHandler):
    def do_GET(self):
        path=urlsplit(self.path).path
        if path=='/':
            data=b'''<!doctype html><html data-crease-theme="obsidian-gold" data-mode="dark">
            <head><meta name="viewport" content="width=device-width,initial-scale=1">
            <link rel="stylesheet" href="/view34.css"><link rel="stylesheet" href="/look50.css">
            <script src="/view34.js" defer></script></head>
            <body><header><div class="wrap top"><a class="brand" href="/">Emulator QA</a></div></header>
            <main class="wrap" id="matches"><div id="notice"></div><div id="filters" hidden></div><div id="board"></div></main></body></html>'''
            kind='text/html'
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
