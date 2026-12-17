import unittest
import tempfile
import sqlite3
import json
import time
import io
from pathlib import Path
from unittest.mock import patch
import core
import telegram_bot as bot


class BotTests(unittest.TestCase):
    def test_access(self):
        msg = {"from":{"id":4},"chat":{"id":4,"type":"private"},"text":"/ball"}
        self.assertTrue(bot.authorized(msg,{4}))
        self.assertFalse(bot.authorized(msg,{3}))
        msg["chat"]["type"]="group"
        self.assertFalse(bot.authorized(msg,{4}))

    def test_stored_only(self):
        with tempfile.TemporaryDirectory() as d, patch.object(core,"DATA",Path(d)):
            core.init()
            u = bot.Session()
            with core.db() as c:
                self.assertIn("No stored",u.reply(c,"/select T20"))
                self.assertFalse(c.execute("select * from predictions").fetchone())
                p = core.prediction(c,"T20")
                self.assertIn(f"{p['probs']['wicket']:.1%}",u.reply(c,"/ball"))
                u.reply(c,"/alerts on")
                self.assertTrue(u.watch)
                self.assertEqual(u.last,u.cursor(c))
                c.execute("update matches set status='Live',stamp=0")
                self.assertNotEqual(u.last,u.cursor(c))
                self.assertIn("suspended",u.reply(c,"/ball"))


class GlobalBotTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        data=patch.object(core,"DATA",Path(tmp.name))
        data.start()
        self.addCleanup(data.stop)
        core.init()
        self.s=bot.Session()

    def ask(self,text):
        with bot.reader() as c:
            c.execute("begin")
            return self.s.reply(c,text)

    def test_world_filters_and_pagination(self):
        rows=self.ask("/find format=Test; gender=women; scope=international; India")
        self.assertIn("Test female",rows)
        self.assertNotIn("Test male",rows)
        self.assertIn("1543896",rows)
        first=self.ask("/competition indian premier league")
        self.assertIn("Indian Premier League",first)
        second=self.ask("/more")
        self.assertIn("Indian Premier League",second)
        self.assertNotEqual(first,second)
        self.assertIn("T20",self.ask("/format T20I"))
        self.assertIn("Check format",self.ask("/find format=other"))
        self.assertIn("Check format",self.ask("/find invalid=key"))
        self.assertIn("ipl24",self.ask("/matches country=india; gender=men; format=T20; competition=Indian Premier"))
        self.assertNotIn("ipl24",self.ask("/matches gender=women"))

    def test_archive_and_isolation(self):
        self.ask("/select ipl24")
        self.ask("/alerts over")
        card=self.ask("/archive 1543896")
        self.assertIn("South Africa 276/10",card)
        self.assertIn("India 103/6",card)
        self.assertFalse(self.s.watch)
        self.assertIn("Bowler wickets",self.ask("/card 1"))
        self.assertIn("Choose an innings",self.ask("/card 9"))
        self.assertIn("Last delivery",self.ask("/matchup 1"))
        self.assertIn("Gqeberha",self.ask("/ground"))
        self.assertIn("Historical final score",self.ask("/ball"))
        self.assertIn("Unknown archive",self.ask("/archive 99999999999"))
        self.assertIn("Choose a match",self.ask("/archive ../42"))
        self.assertIn("Result",self.ask("/score"))
        with bot.reader() as c:
            self.assertFalse(c.execute("select 1 from predictions").fetchone())
            self.assertEqual(bot.HELP,bot.Session().reply(c,"/score"))
            with self.assertRaises(sqlite3.OperationalError):
                c.execute("update matches set pos=0")

    def test_replay_outputs_and_discrepancy(self):
        with core.db() as c:
            p=core.prediction(c,"ipl24")
        self.assertIn("checks passed",self.ask("/select ipl24"))
        self.assertIn("Local ledger chain intact",self.ask("/verify"))
        engines=self.ask("/engines")
        self.assertEqual(5,len(p["engines"]))
        for e in p["engines"]:
            self.assertIn(e["name"],engines)
        self.assertIn(f"{p['probs']['wicket']:.2%}",engines)
        self.assertIn("Full over",self.ask("/over"))
        self.assertIn("Next over",self.ask("/nextover"))
        self.assertIn("Additional runs",self.ask("/projection"))
        self.assertIn("Regulation only",self.ask("/match"))
        self.assertIn("Chasing side",self.ask("/innings"))
        self.assertIn("Earlier head-to-head",self.ask("/matchup"))
        self.assertIn("Chases won",self.ask("/ground"))
        self.assertIn("unavailable",self.ask("/news"))
        self.assertIn("Settled forecasts",self.ask("/accuracy"))
        with core.db() as c:
            row,m,b=core.current(c,"ipl24")
            b[1]["batter"]="modified"
            c.execute("update matches set balls=? where id='ipl24'",(json.dumps(b),))
        self.assertIn("withheld",self.ask("/ball"))

    def test_full_horizon_and_alerts(self):
        with core.db() as c:
            core.register(c,"new",dict(bot.world.replay("1422119",1),indexed=True),"Replay",0)
            p=core.prediction(c,"new")
        self.ask("/select new")
        text=self.ask("/projection")
        for k in ("6","10","12"):
            self.assertIn(k+" · "+bot.estimate(p["increments"][k]),text)
        self.ask("/alerts wicket")
        with core.db() as c:
            c.execute("update matches set pos=6 where id='new'")
            self.assertEqual(self.s.last,self.s.cursor(c))
            c.execute("update matches set pos=60 where id='new'")
            self.assertNotEqual(self.s.last,self.s.cursor(c))
        self.ask("/alerts over")
        with core.db() as c:
            self.assertEqual(self.s.last,self.s.cursor(c))
            c.execute("update matches set status='Live', stamp=? where id='new'",(time.time()+1000,))
            self.assertEqual("Stale",self.s.cursor(c)[1])
        self.assertIn("suspended",self.ask("/ball"))
        self.ask("/alerts off")
        self.assertFalse(self.s.watch)

    def test_evaluation(self):
        self.assertIn("Brier",self.ask("/report"))
        self.assertLessEqual(len(self.ask("/report")),2000)
        self.ask("/archive 1565673")
        self.assertIn("T20I/male",self.ask("/accuracy"))
        self.assertIn("opening MAE",self.ask("/accuracy"))

    def test_denied_identity(self):
        for msg in (None,{},{"from":{"id":5},"chat":{"id":4,"type":"private"},"text":"/score"},
                    {"from":{"id":5,"is_bot":True},"chat":{"id":5,"type":"private"},"text":"/score"}):
            self.assertFalse(bot.authorized(msg,{5}))

    def test_poll_loop_with_in_memory_transport(self):
        class EndPoll(BaseException):
            pass
        requests=[]
        class FakeTransport:
            def open(self,req,timeout):
                body=json.loads(req.data)
                requests.append(body)
                if "offset" in body:
                    if body["offset"]:
                        raise EndPoll
                    result=[dict(update_id=j,message={
                        "text":"/select ipl24","date":int(time.time())+age,
                        "from":{"id":uid},"chat":{"type":scope,"id":uid}})
                        for j,(uid,scope,age) in enumerate([(8,"private",0),(9,"group",0),
                            (9,"private",-125),(9,"private",300),(9,"private",0)],1)]
                else:
                    result=True
                return io.BytesIO(json.dumps(dict(result=result)).encode())
        with patch.dict(bot.os.environ,{"CREASE_TELEGRAM_TOKEN":"1:fake","CREASE_TELEGRAM_IDS":"9","CREASE_OFFLINE":"0"}), \
             patch.object(bot,"build_opener",return_value=FakeTransport()), \
             patch.object(bot.time,"sleep",side_effect=EndPoll):
            with self.assertRaises(EndPoll):
                bot.run()
        self.assertEqual(len(requests),3)
        self.assertEqual(requests[-1]["offset"],6)
        self.assertEqual(requests[1]["chat_id"],9)
        self.assertTrue(requests[1]["protect_content"])
        self.assertTrue(requests[1]["link_preview_options"]["is_disabled"])
        self.assertIn("No stored",requests[1]["text"])
