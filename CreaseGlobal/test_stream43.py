"""Disposable offline stream checks, archived delivery prefix and synthetic subscriber accounts."""
from pathlib import Path
from contextlib import ExitStack
from unittest.mock import patch
import core,major_http as h,major_live as live,server,stream43 as s,test_major_schedule as t
import unittest,tempfile,time,os,secrets,beta23,json,socket
GAME=t.GAMES[0]
class Isolated:
    def __init__(self,stack,n=4):
        self.stack=stack
        tmp=stack.enter_context(tempfile.TemporaryDirectory())
        for v in (patch.object(core,'DATA',Path(tmp)),patch.dict(os.environ,CREASE_OFFLINE='1'),
            patch.object(live,'enabled',return_value=True),patch.object(h,'STOP',time.time()+86400),
            patch.object(h,'pin',return_value='isolated'),patch.object(s,'PORT',18766),
            patch.dict(server.sessions,clear=True),patch.dict(server.active_until,clear=True)):
            stack.enter_context(v)
        self.fetch=stack.enter_context(patch.object(h,'fetch'))
        self.started=int(time.time())-1471
        # Only the deterministic replay fixture is allowed to produce network-shaped input.
        self.pwd=secrets.token_urlsafe(26)
        core.init()
        salt,pw=beta23.hashpw(self.pwd)
        with core.db()as c:
            s.init(c)
            c.execute('update beta_policy set live=1,experimental=1')
            c.execute("insert into major_ctl values(1,'isolated',?,1,null,'',0,0,0,null,'Major scoped')",(time.time()+86400,))
            tm=time.time()
            c.executemany("insert into beta_accounts values(?,'Load Test',?,?,?,'Approved',?,?,1)",
                ((i,'test%d@example.invalid'%i,salt,pw,tm,tm)for i in range(1,n+1)))
            c.executemany("insert into account40(id,verified,granted) values(?,?,?)",
                ((i,tm,tm+7200 if i%4==1 else None)for i in range(1,n+1)))
            c.executemany("insert into unlocked40 values(?,?,?)",((i,GAME,tm)for i in range(2,n+1,4)))
            c.executemany("insert into orders40(ref,account,status,start,expires) values(?,?,'Paid',?,?)",
                (('fixture%d'%i,i,tm-10,tm+7200)for i in range(4,n+1,4)))
        self.step(40)
    def step(self,num):
        self.fetch.return_value=[t.recorded(GAME,num,self.started)],dict(ms=0,pages=1)
        with core.db()as c:c.execute('update major_ctl set next_live=0')
        if not live.tick():raise RuntimeError('Offline replay blocked')
    def session(self,i):
        with server.lock:return server.new_session('b:%d:1'%i,time.monotonic())
    def get(self,cookie):
        return (f'GET /api/stream/{GAME} HTTP/1.1\r\nHost: 127.0.0.1:{s.PORT}\r\nOrigin: {server.gateway.origin}\r\nAccept: text/event-stream\r\nCookie: crease_local={cookie}\r\n\r\n').encode()
class Shared(unittest.TestCase):
    def test_snapshot(self):
        with ExitStack()as st:
            ex=Isolated(st)
            auth=s.AccountView();video=s.LiveView()
            st.callback(auth.close);st.callback(video.close)
            users,seen,blocks,flags,free=auth.read()
            self.assertEqual(free,3)
            self.assertEqual(seen[2],{GAME})
            self.assertGreater(users[4][1],time.time())
            self.assertGreater(users[1][1],time.time())
            self.assertEqual(users[3][1],0)
            held=video.read({GAME},flags)
            first=held[GAME][1]
            self.assertIn('review',json.loads(first[True][1]))
            self.assertNotIn('review',json.loads(first[False][1]))
            self.assertEqual(held,video.read({GAME},flags))
            self.assertEqual(video.builds,1)
            with core.db()as c:
                c.execute('update account40 set granted=null where id=1')
                c.execute("update beta_accounts set state='Suspended'where id=2")
            users=auth.read()[0]
            self.assertNotIn(2,users);self.assertEqual(users[1][1],0)
            ex.step(41)
            self.assertNotEqual(first[True][0],video.read({GAME},flags)[GAME][1][True][0])
            self.assertEqual(ex.fetch.call_count,2)
    def test_shared_http_projection(self):
        with ExitStack()as st:
            ex=Isolated(st)
            view=s.PublicCache()
            st.callback(view.close)
            q=dict(action='matchCentre',fixture=GAME,filter='Live',page=1)
            with core.db()as c:flags=beta23.policy(c)
            def projected(eligible):
                return view.project(q,flags,dict(unlocked=eligible,premium=eligible))['major']['detail']
            self.assertNotIn('review',projected(False))
            self.assertIn('review',projected(True))
            self.assertNotIn('review',projected(False))
            self.assertEqual(view.hits,2)
            with core.db()as c:c.execute('update major_ctl set enabled=0')
            self.assertFalse(projected(True).get('review'))
            self.assertEqual(view.builds,2)
    def test_commit_during_projection(self):
        with ExitStack()as st:
            ex=Isolated(st)
            video=s.LiveView();st.callback(video.close)
            original=s.public20.beta
            runs=[]
            def concurrent(*args,**kwargs):
                if not runs:ex.step(41)
                runs.append(1)
                return original(*args,**kwargs)
            flags=dict(live=True,experimental=True,weather=False)
            with patch.object(s.public20,'beta',concurrent):
                held=video.read({GAME},flags)
            self.assertEqual(len(runs),2)
            self.assertIn('review',json.loads(held[GAME][1][True][1]))
            self.assertNotIn('review',json.loads(held[GAME][1][False][1]))
            # Never carry forward a forecast if even the bounded refresh is unstable.
            video.cache.clear()
            def inconsistent(*args,**kwargs):
                data=original(*args,**kwargs)
                data['major']['detail']['stamp']-=1
                return data
            with patch.object(s.public20,'beta',side_effect=inconsistent)as q:
                self.assertEqual(video.read({GAME},flags),{})
                self.assertEqual(q.call_count,3)
    def test_header_session(self):
        with ExitStack()as st:
            ex=Isolated(st)
            raw=ex.get(ex.session(1))
            self.assertEqual(s.authenticate(server,raw)[1],1)
            for bad in [raw.replace(b'Origin: ',b'Origin: http://invalid\r\nOther: '),
                raw.replace(b'Host:',b'Host: invalid\r\nHost:'),raw.replace(b'crease_local',b'crease_control'),
                raw.replace(b'Cookie:',b'Authorization: x\r\nCookie:'),raw.replace(b'GET ',b'POST ')]:
                self.assertRaises(ValueError,s.authenticate,server,bad)
            server.sessions.clear()
            self.assertRaises(ValueError,s.authenticate,server,raw)
