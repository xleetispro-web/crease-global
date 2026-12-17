"""v0.4 session, authorization, backup and oversight regression tests.

All API requests are in-memory WSGI calls. Only disposable profile data is written.
"""
from collections import deque
from contextlib import closing
from datetime import datetime,timedelta,timezone
from http.cookies import SimpleCookie
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import hashlib,io,json,sqlite3,time
import core,integrity,oversight,tls_settings

PUBLIC_READ=[dict(op="search"),dict(op="coverage"),dict(op="upcoming"),
             dict(op="card",game="1535465",number=1)]
RESEARCH_READ=[dict(op="directory",directory="Players"),dict(op="research"),dict(op="audit"),
               dict(op="profile",directory="Players",entity="a4e37e47")]
OWNER_WRITE=[dict(op="open",game="1535465",number=1),dict(op="next",pos=74),
             dict(op="settings",monthly_cents=0,daily_requests=1,viewer_simulator=0),
             dict(op="verify"),dict(op="backup"),dict(op="news"),
             dict(op="add",name="NewViewer"),dict(op="rotate",name="Viewer"),
             dict(op="revoke",name="Viewer"),dict(op="access",name="Viewer",tier="Research")]
ENTRY=dict(op="entry",event="1",stake=5,pos=74)
PRIVATE_FIELDS={"token","health","access","settings","users","usage","backupProof",
                "predictionLog","audit","size","chain"}
UTC=timezone.utc

class Sessions(TestCase):
    def setUp(self):
        self.folder=Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(core,"DATA",self.folder))
        import server
        self.server=server
        self.enterContext(patch.multiple(server,DATA=self.folder,sessions={},active_until={},
            per_session={},launch=None,requests=deque(),mistakes=deque(),health={},
            gateway=tls_settings.Gateway(),HOST="",ORIGIN=""))
        self.gateway(False)
        core.init()
        self.owner=core.vault.read(self.folder/"owner.dpapi")
        self.viewer=self.action(self.owner,op="add",name="Viewer")["token"]

    def gateway(self,secure):
        gateway=tls_settings.Gateway({} if secure else None)
        self.server.gateway=gateway
        self.server.HOST=gateway.host
        self.server.ORIGIN=gateway.origin

    def call(self,q,key=None,status=200,*,web=False,cookie=None,raw=None,headers=None):
        gateway=self.server.gateway
        env=dict(PATH_INFO="/api",HTTP_HOST=gateway.host,HTTP_ORIGIN=gateway.origin,
                 REQUEST_METHOD="POST",REMOTE_ADDR="127.0.0.1",CONTENT_TYPE="application/json")
        if gateway.secure:env["HTTP_X_CREASE_GATEWAY"]=gateway._proof
        if web:env["HTTP_X_CREASE_CLIENT"]="web"
        if cookie is not None:env["HTTP_COOKIE"]=cookie
        if key is not None:env["HTTP_AUTHORIZATION"]="Bearer "+key
        for k,v in (headers or {}).items():
            if v is None:env.pop(k,None)
            else:env[k]=v
        env["wsgi.input"]=io.BytesIO(json.dumps(q).encode() if raw is None else raw)
        out=[]
        body=b"".join(self.server.app(env,lambda s,h:out.append((int(s[:3]),dict(h)))))
        self.assertEqual(len(out),1)
        code,self.headers=out[0]
        self.assertEqual(code,status,(q.get("op","view"),code,status))
        self.assertEqual(self.headers["Cache-Control"],"no-store")
        self.assertEqual(self.headers["X-Content-Type-Options"],"nosniff")
        self.assertEqual(self.headers["Referrer-Policy"],"no-referrer")
        self.assertIn("frame-ancestors 'none'",self.headers["Content-Security-Policy"])
        if gateway.secure:self.assertIn("Strict-Transport-Security",self.headers)
        if hasattr(self,"owner"):self.assertFalse(self.owner.encode() in body)
        if hasattr(self,"viewer"):self.assertFalse(self.viewer.encode() in body)
        data=json.loads(body)
        if status!=200:
            self.assertFalse(set(data)-{"error"})
            self.assertNotIn("Set-Cookie",self.headers)
        return data

    def action(self,key,status=200,**q):
        return self.call(dict({"panel":"Forecasts"},**q),key,status)

    def grant(self,tier,until=""):
        return self.action(self.owner,op="access",name="Viewer",tier=tier,until=until)

    def test_cookie_lifetime_web_and_logout(self):
        for use_tls in (False,True):
            with self.subTest(secure=use_tls):
                self.gateway(use_tls)
                data=self.call(dict(panel="Forecasts"),self.owner,web=True)
                self.assertTrue(data["owner"])
                self.assertNotIn("session",data)
                name="__Host-crease" if use_tls else "crease_local"
                item=SimpleCookie(self.headers["Set-Cookie"])[name]
                self.assertEqual((item["path"],item["samesite"],item["max-age"]),("/","Strict","14400"))
                self.assertTrue(item["httponly"])
                self.assertEqual(bool(item["secure"]),use_tls)
                self.assertFalse(item["domain"])
                self.assertNotEqual(item.value,self.owner)
                session=name+"="+item.value
                self.assertIn(core.digest(item.value),self.server.sessions)
                self.assertNotIn(item.value,self.server.sessions)
                self.call({},cookie=session,status=401)
                self.call(dict(op="search"),web=True,cookie=session)
                self.assertNotIn("Set-Cookie",self.headers)
                self.call(dict(op="logout"),web=True,cookie=session)
                self.assertEqual(SimpleCookie(self.headers["Set-Cookie"])[name]["max-age"],"0")
                self.call({},web=True,cookie=session,status=401)

    def test_web_request_boundary_and_json_validation(self):
        for h in ({"HTTP_ORIGIN":None},{"HTTP_ORIGIN":"https://example.invalid"},
                  {"CONTENT_TYPE":"text/plain"},{"HTTP_SEC_FETCH_SITE":"cross-site"},
                  {"HTTP_HOST":"example.invalid"},{"REMOTE_ADDR":"192.0.2.1"}):
            with self.subTest(header=list(h)):
                self.call({},self.owner,403,web=True,headers=h)
        self.call({},self.owner,400,raw=b'{"op":"view","op":"view"}')
        self.call({},self.owner,400,raw=b'{"page":true}')
        self.call({},self.owner,400,raw=b'[]')
        self.call({},self.owner,404,headers={"REQUEST_METHOD":"GET"})
        self.call({},self.owner,404,headers={"PATH_INFO":"/unknown"})
        self.gateway(True)
        self.call({},self.owner,403,web=True,headers={"HTTP_X_CREASE_GATEWAY":None})

    def test_session_idle_and_absolute_deadlines(self):
        with patch.object(self.server.time,"monotonic",return_value=10) as clock:
            session=self.action(self.viewer)["session"]
            sid=core.digest(session)
            self.assertEqual(self.server.sessions[sid][1],14410)
            self.assertEqual(self.server.active_until[sid],1810)
            clock.return_value=1810
            self.action(session,401)
            self.assertNotIn(sid,self.server.sessions)
            session=self.action(self.viewer)["session"]
            sid=core.digest(session)
            for i in range(1,9):
                clock.return_value=1810+1700*i
                self.action(session)
            self.assertEqual(self.server.sessions[sid][1],16210)
            clock.return_value=16210
            self.action(session,401)
            self.assertNotIn(sid,self.server.active_until)
            self.assertNotIn(sid,self.server.per_session)

    def test_launch_is_single_use_and_time_limited(self):
        self.server.launch=("local-fixture",time.monotonic()+60)
        session=self.action("local-fixture")["session"]
        self.assertTrue(self.action(session)["owner"])
        self.action("local-fixture",401)
        self.server.launch=("stale-fixture",time.monotonic()-1)
        self.action("stale-fixture",401)

    def test_throttle_windows(self):
        session=self.action(self.viewer)["session"]
        with patch.object(self.server.time,"monotonic",return_value=200) as clock:
            self.server.requests.clear()
            self.server.per_session[core.digest(session)]=deque([200]*300)
            self.action(session,429)
            self.action(self.owner)
            clock.return_value=260
            self.action(session)
            self.server.requests=deque([260]*1600)
            self.action(self.owner,429)
            clock.return_value=320
            self.action(session)

    def test_all_read_operations_and_panels(self):
        for q in PUBLIC_READ+RESEARCH_READ:
            with self.subTest(op=q["op"]):
                self.call(q,status=401)
                self.call(q,self.owner)
                self.call(q,self.viewer)
        self.action(self.viewer,403,panel="Admin")
        # Private 20 moves the full engine trace to the owner dashboard.
        self.action(self.viewer,403,panel="Engines")
        for panel in ("Intelligence","Sources","Simulator"):
            data=self.action(self.viewer,panel=panel)
            self.assertFalse(PRIVATE_FIELDS.intersection(data))
            self.assertEqual(data["tier"],"Research")
        self.grant("Standard")
        for q in PUBLIC_READ:self.call(q,self.viewer)
        for q in RESEARCH_READ:self.call(q,self.viewer,403)
        for panel in ("Admin","Intelligence","Sources","Engines","Simulator","Directory","Accuracy"):
            self.action(self.viewer,403,panel=panel)
        for panel in ("","Forecasts","Scorecard","Timeline","Matches","Switch"):
            data=self.action(self.viewer,panel=panel)
            self.assertEqual(data["tier"],"Standard")
            self.assertFalse(data["canEnter"] or data["owner"] or data["lab"] or data["intel"])
            self.assertFalse(PRIVATE_FIELDS.intersection(data))
            self.assertFalse({"expanded","engines","engine_spread","guarded","news","study",
                              "identity","raw_wicket"}.intersection(data["forecast"]))

    def test_owner_writes_and_research_simulator_scope(self):
        for q in OWNER_WRITE:self.call(q,status=401)
        self.call(ENTRY,status=401)
        for tier in ("Research","Standard"):
            self.grant(tier)
            for q in OWNER_WRITE:
                with self.subTest(tier=tier,op=q["op"]):
                    self.action(self.viewer,403,**q)
        self.action(self.viewer,403,**ENTRY)
        self.assertEqual(list((self.folder/"backups").iterdir()),[])
        with core.db() as c:
            self.assertEqual(c.execute("select count(*) from entries").fetchone()[0],0)
            self.assertEqual(c.execute("select count(*) from audit where user='Viewer'").fetchone()[0],0)
        self.grant("Research")
        data=self.action(self.viewer,panel="Simulator",**ENTRY)
        self.assertTrue(data["canEnter"])
        self.assertEqual(data["lab"][0],995)
        self.assertEqual(self.action(self.owner,panel="Simulator")["lab"][0],1000)
        self.action(self.owner,op="settings",monthly_cents=0,daily_requests=0,viewer_simulator=0)
        self.assertFalse(self.action(self.viewer)["canEnter"])
        self.action(self.viewer,400,**ENTRY)
        self.action(self.owner,op="next",pos=74)
        self.assertEqual(self.action(self.viewer)["pos"],75)
        self.assertEqual(self.action(self.owner,op="open",game="1535465",number=1)["pos"],0)

    def test_news_requires_owner(self):
        import sports_news
        item=dict(op="news",id="live-test",category="Injury",subject="Fixture player",
                  side="batting",claim="out",rights="yes",link="https://news.example.org/test",
                  publisher="Test fixture",summary="Local regression fixture",
                  published=sports_news.iso(int(time.time())-60))
        fixture=dict(core.demo("T20"),date=datetime.now(UTC).date().isoformat(),
                     gender="male",balls=[],team="Mumbai")
        with core.db() as c:core.register(c,item["id"],fixture,"Live",0)
        self.action(self.viewer,403,**item)
        self.action(self.owner,**item)
        with core.db() as c:self.assertEqual(c.execute("select count(*) from news").fetchone()[0],1)

    def test_downgrade_suspend_and_reinstate(self):
        sessions=[self.action(self.viewer)["session"] for _ in range(2)]
        self.grant("Standard")
        for s in sessions:self.action(s,401)
        self.call({"op":"research"},self.viewer,403)
        session=self.action(self.viewer)["session"]
        self.grant("Suspended")
        self.action(session,401)
        for q in PUBLIC_READ+RESEARCH_READ+OWNER_WRITE+[ENTRY,{}]:
            self.call(q,self.viewer,403)
        self.grant("Research")
        self.action(session,401)
        self.assertEqual(self.action(self.viewer)["tier"],"Research")

    def test_expiry_utc_boundary_on_existing_session(self):
        today=datetime.now(UTC).date()
        end=(today+timedelta(days=2)).isoformat()
        cutoff=datetime.combine(today+timedelta(days=3),datetime.min.time(),UTC).timestamp()
        result=self.grant("Standard",end)
        self.assertEqual(result["access"],[dict(name="Viewer",tier="Standard",until=end,expired=False)])
        self.action(self.owner,400,op="access",name="Viewer",tier="Standard",until=(today-timedelta(days=1)).isoformat())
        self.action(self.owner,400,op="access",name="Viewer",tier="Owner")
        session=self.action(self.viewer)["session"]
        with patch.object(self.server.time,"time",return_value=cutoff-1) as wall:
            self.action(session)
            wall.return_value=cutoff
            for q in PUBLIC_READ+RESEARCH_READ+[{},ENTRY]:self.call(q,session,403)
            self.action(self.viewer,403)
            self.assertTrue(self.action(self.owner,panel="Admin")["access"][0]["expired"])
            self.call({"op":"logout"},session)
            self.action(session,401)

    def test_rotation_and_retirement(self):
        session=self.action(self.viewer)["session"]
        other=self.action(self.owner)["session"]
        token=self.action(other,op="rotate",name="Viewer")["token"]
        self.assertNotEqual(token,self.viewer)
        for k in (session,self.viewer):self.action(k,401)
        session=self.action(token)["session"]
        self.action(other,op="revoke",name="Viewer")
        for k in (token,session):self.action(k,401)
        self.assertEqual(self.action(other,panel="Admin")["users"],[])
        self.action(other,409,op="add",name="Viewer")

    def test_backup_digest_verified_ledger_and_restricted_visibility(self):
        self.action(self.owner,op="next",pos=74)
        chain=self.action(self.owner,op="verify")["chain"]
        proof=self.action(self.owner,op="backup")["backupProof"]
        self.assertEqual(set(proof),{"name","sha256"})
        self.assertRegex(proof["name"],r"^[0-9]+[.]db$")
        output=self.folder/"backups"/proof["name"]
        self.assertEqual(hashlib.sha256(output.read_bytes()).hexdigest(),proof["sha256"])
        with closing(sqlite3.connect(output.as_uri()+"?mode=ro",uri=True)) as c:
            self.assertEqual(c.execute("pragma integrity_check").fetchone()[0],"ok")
            self.assertEqual(integrity.verify(c),chain)
        self.assertNotIn("backupProof",self.call({},self.viewer))
        self.assertIsNone(self.action(self.owner,panel="Admin")["backupProof"])

    def test_corrupt_ledger_cannot_get_backup_proof(self):
        with core.db() as c:
            c.execute("update matches set meta=json_set(meta,'$.venue','Revised') where id='ipl24'")
        self.action(self.owner,400,op="verify")
        self.action(self.owner,400,op="backup")
        self.assertEqual(list((self.folder/"backups").iterdir()),[])

class OversightChecks(TestCase):
    def row(self,**change):
        result=dict(status="Enabled",value=4,low=1,high=7,candidates=[4]*5,
                    weights=[.2]*5,prior_weight=.2,loss=.2,baseline_loss=.25,n=100)
        result.update(change)
        return result

    def inspect(self,rows,scope="2026 retrospective",target=None,group="T20_male",match=None):
        p=dict(clock=oversight.clock([]),expanded=dict(scope=scope,group=group,horizons=rows),match=match)
        return oversight.inspect(p,dict(target=target),[])

    def test_weights_probability_bounds_baseline_and_clock(self):
        for params in (dict(weights=[.1]*5),dict(candidates=[3]*4),dict(loss=.25),dict(n=0),
                       dict(low=5),dict(value=float("inf")),dict(baseline_loss=float("nan"))):
            with self.subTest(field=list(params)):
                row=self.row(**params)
                self.assertIn("current",self.inspect({"current":row})["suppressed"])
                self.assertEqual((row["value"],row["candidates"],row["status"]),(None,[],"Withheld"))
        with self.assertRaises(ValueError):oversight.inspect({"clock":{}},{},[])
        for key,row in (("ball",self.row(value={"0":1})),("chase",self.row(value=.5))):
            self.assertIn(key,self.inspect({key:row})["suppressed"])

    def test_forward_disagreement_and_interval_controls(self):
        for scope,expected in (("2026 retrospective","Enabled"),("Post-test research","Withheld")):
            row=self.row(warning="Disagreement")
            self.inspect({"6":row},scope)
            self.assertEqual(row["status"],expected)
        for group,key in (("ODI_male","innings"),("T20_male","12")):
            row=self.row()
            self.inspect({key:row},group=group)
            self.assertEqual((row["low"],row["high"],row["value"]),(None,None,4))
        row=self.row(value=10,candidates=[10]*5,high=25)
        self.inspect({"innings":row},target=10)
        self.assertEqual(row["high"],16)
        row=self.row(value=18,candidates=[18]*5,high=25)
        self.inspect({"innings":row},target=10)
        self.assertEqual(row["status"],"Withheld")

    def test_first_innings_guard(self):
        valid=dict(status="Enabled",team1="A",team2="B",win1=.48,win2=.5,tie=.02,
                   brier=.4,baseline_brier=.5,score_interval=dict(low=130,mean=150,high=170,n=200))
        self.assertFalse(self.inspect({},match=valid)["suppressed"])
        for change in (dict(win1=.8),dict(team2="A"),dict(brier=.51)):
            match=dict(valid,**change)
            self.assertIn("match",self.inspect({},match=match)["suppressed"])
            self.assertIsNone(match["win1"])
        match=dict(valid,score_interval=dict(low=150,mean=120,high=180,n=2))
        self.inspect({},match=match)
        self.assertIsNone(match["score_interval"])
        match=dict(valid)
        self.inspect({},target=123,match=match)
        self.assertEqual(match["status"],"Withheld")
        self.assertIsNone(match["score_interval"])

    def test_preview_omits_unannounced_batting_order(self):
        fixture=dict(format="T20",gender="male",date="2026-10-10",teams=["A","B"],
                     team="A",target=120,number=2,result="B",toss={"winner":"A"},first=[120])
        with patch("match_forecast.forecast",return_value={}) as predict:
            oversight.preview(fixture)
        meta,balls=predict.call_args.args
        self.assertEqual(set(meta),{"format","gender","date","teams"})
        self.assertEqual(balls,[])

