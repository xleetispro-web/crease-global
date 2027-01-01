"""Local browser fixtures only. No production host, credentials, feed or external requests."""
from contextlib import closing
import json, os, re, sqlite3, sys, tempfile, time
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlsplit

ROOT=Path(__file__).resolve().parents[1]/'CreaseGlobal'
scratch=tempfile.TemporaryDirectory()
os.environ.update(CREASE_OFFLINE='1',CREASE_DATA=scratch.name)
sys.path.insert(0,str(ROOT))
import guest44,style50,rz_live66,rz_match69,roanuz66
MID='800000000000001'
PLAYER='a'*18
start=int(time.time())
def season():
    names=[('North Falcons','Coast Royals','International Cup','T20','female','Live'),
        ('River Union','City XI','Metro League','T10','male','Live'),
        ('East Stars','Hill Rangers','Domestic Cup','Test','male','Upcoming'),
        ('North Falcons','Coast Royals','International Cup','ODI','female','Upcoming'),
        ('Coast Royals','River Union','Metro League','T20','female','Completed'),
        ('East Stars','City XI','Domestic Cup','T20','male','Completed')]
    rows={}
    for i,(a,b,league,fmt,gender,status) in enumerate(names):
        key=str(int(MID)+i)
        m=rows[key]=dict(id=key,source66='Roanuz',title='Match '+str(i+1),teams=[a,b],format=fmt,gender=gender,
            league=league,status=status,venue=['North Oval','River Park','Capital Ground'][i%3],start=start+[-600,-500,18000,3600,-28000,-49000][i],
            received=start-5,stamp=start-5,periods=[],priority78=1)
        if status=='Live':
            m.update(innings=1,periods=[dict(team=a,innings=1,runs=20,wickets=1,overs=2.0)],toss=a+' elected to bat',_xi80=['Mira North'])
            if i:m['pause']='Rain delay'
        if status=='Completed':
            m.update(result=a+' won by 8 runs',periods=[dict(team=a,innings=1,runs=141,wickets=5,overs=20),dict(team=b,innings=2,runs=133,wickets=7,overs=20)])
    return rows

def evidence():
    db=sqlite3.connect(':memory:')
    roanuz66.init(db)
    game=dict(mid='local',periods=[dict(innings='a_1',team='North Falcons',legal=12,wickets=1,runs=20)],
              people={'A':dict(name='Mira North'),'B':dict(name='Jamie West')},current='a_1',last='11')
    for n in (1,2):
        events=[]
        for j in range(6):
            i=(n-1)*6+j
            v=[1,1,0,4,0,2,1,0,6,1,4,0][i]
            events.append(dict(id=str(i),entry=start-100+i,legal=True,runs=v,bat=v,extras=0,
                wicket=i==11,kind='Caught' if i==11 else None,boundary=v in (4,6),wide=0,noball=0,batter='A',bowler='B'))
        row=dict(innings='a_1',over=n,balls=events)
        roanuz66.put(db,'over:local:a_1_'+str(n),row)
        roanuz66.put(db,'notes69:local:a_1_'+str(n),dict(available=start-2,signature=roanuz66.digest(events),
            text={'11':'Caught at midwicket.','10':'Driven through cover for four.','8':'Six over long-on.'}))
    return db,game

def packet(key,q):
    rows=season()
    if not key:return guest44._select(rows,q.removeprefix('archive=1').lstrip('&'),True,start)
    f=rows[key]
    f.pop('_xi80',None)
    if q=='player82='+PLAYER:
        stat=[8,7,4,211,153,18,6,23,44,48,3,16,3,2,0,1,2,1]
        test=[5,5,4,112,93,9,1,20,12,17,1,4,2,1,0,0,1,0]
        return dict(edition83='edition-qa',fixture86=key,person82=PLAYER,until82=start+86400,
            player82=dict(format='T20',circuit='International',before='2026-12-01',duels=[],positions=[],
                blocks=dict(Formats=[['T20 · International',stat],['ODI · International',test]])))
    if key==MID:
        db,m=evidence()
        try:
            pages=[roanuz66.get(db,'over:local:a_1_'+str(i)) for i in (1,2)]
            seq=rz_live66.ev.reconcile(m,pages)
            publication=roanuz66.digest([rz_match69.identity(m),seq])
            if q.startswith('curve87='):return dict(rz_live66.trajectory87(db,m,publication),publication87=publication)
            f.update(publication87=publication)
            f.update(scoreRevision69=rz_match69.identity(m),edition83='edition-qa',
                notes69=rz_match69.notes(db,m,dict(display=True,commentary=True,rolling68=True),time.time()),
                sheet69=dict(confirmed=False,players=[dict(id=PLAYER,side=0,name='Mira North',roles74=['batter']),
                    dict(id='b'*18,side=1,name='Jamie West',roles74=['bowler'])],sheets=[dict(team='North Falcons',
                    bat=[dict(id=PLAYER,name='Mira North',runs=20,balls=12,fours=2,sixes=1,strike_rate=166.67,out='Caught')],
                    bowl=[dict(id='b'*18,name='Jamie West',balls=12,maiden_overs=0,runs=20,wickets=1,economy=10)],
                    falls=[dict(score=20,n=1,name='Mira North')],partnerships=[],extras={})]),
                news71=[dict(source='Roanuz · team update',kind='squad',at=start-800,text='Squad announced for the opening fixture.')])
        finally:db.close()
    return dict(match=f)

def html():
    body=guest44.render('',lambda _,body,kind:body,False,True,False)
    with closing(sqlite3.connect(Path(scratch.name)/'crease.db')) as c, c:
        style50.init(c)
        style50.put(c,'site',dict(style50.SITE,introMode='first-session'))
    return style50.page(body,'visitor').replace(b'<title>',b'<title>Sample fixtures | ')

class Preview(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_GET(self):
        if self.headers.get('Host') not in (f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}'):return self.send_error(403)
        u=urlsplit(self.path)
        name=u.path.removeprefix('/guest/ui50/').lstrip('/')
        if u.path.startswith('/guest/ui50/') and name in ('small87.webp','crease87.webp','energy87.mp4','manifest.json'):
            def media_response(status,headers):
                self.send_response(int(status[:3]))
                for k,v in headers:self.send_header(k,v)
                self.end_headers()
            env={'PATH_INFO':u.path}
            if 'Range' in self.headers:env['HTTP_RANGE']=self.headers['Range']
            self.wfile.write(b''.join(style50.asset(env,media_response)))
            return
        if name in ('publicbase41.css','view34.css','view34.js','look50.js','look50.css'):
            body=(ROOT/name).read_bytes()
            kind='text/javascript' if name.endswith('js') else 'text/css'
        elif u.path=='/' or re.fullmatch('/guest/match/[0-9]{15}',u.path):
            body=html()
            kind='text/html'
        elif match:=re.fullmatch('/guest/feed(?:/([0-9]{15}))?',u.path):
            try:result=packet(match[1],u.query)
            except (KeyError,ValueError):return self.send_error(400)
            body=json.dumps(dict(result,now=time.time(),until=start+86400,stream=False)).encode()
            kind='application/json'
        else:return self.send_error(404)
        self.send_response(200)
        self.send_header('Content-Type',kind+'; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Length',str(len(body)))
        self.send_header('Content-Security-Policy',"default-src 'self'; style-src 'self' 'unsafe-inline'; object-src 'none'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)
if __name__=='__main__':
    if '--verify' in sys.argv:
        import threading, subprocess
        with ThreadingHTTPServer(('127.0.0.1',0),Preview) as httpd:
            threading.Thread(target=httpd.serve_forever,daemon=True).start()
            try:
                for script in ('browser.cjs','performance.cjs'):
                    subprocess.run(['node',str(Path(__file__).with_name(script))],check=True,
                        env=dict(os.environ,QA_PORT=str(httpd.server_port)))
            finally:httpd.shutdown()
    else:
        ThreadingHTTPServer(('127.0.0.1',18786),Preview).serve_forever()
