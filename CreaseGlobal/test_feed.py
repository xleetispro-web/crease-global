import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import core
import feed


class FeedTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        for context in (patch.object(core,"DATA",Path(folder.name)),
                        patch.dict(os.environ,CREASE_ALLOW_FALLBACK="0")):
            context.start()
            self.addCleanup(context.stop)
        core.init()
        self.snap = core.demo("T20")
        self.snap.update(team="Delhi",gender="male",date="2025-03-01",id="game", stamp=time.time(), balls=[
            dict(b,seq=i) for i,b in enumerate(self.snap["balls"][:116],1)])

    def send(self,*slots,**updates):
        for slot in slots:
            item = dict(self.snap,source=slot)
            item.update(updates)
            (core.DATA/"inbox"/f"game.{slot}.json").write_text(core.dump(item))
        return feed.scan()["game"]

    def test_agreement_and_catchup(self):
        self.assertEqual(self.send("primary","secondary",balls=self.snap["balls"][:-2]),"Live")
        self.assertEqual(self.send("primary"),"Provider disagreement")
        with core.db() as c:
            self.assertFalse(core.prediction(c,"live-game"))
        self.assertEqual(self.send("secondary"),"Live")
        self.assertEqual(feed.scan()["game"],"Unchanged")
        with core.db() as c:
            self.assertEqual(core.metrics(c,"live-game")["n"],1)
            self.assertEqual(c.execute("select count(*) from predictions").fetchone()[0],2)
        self.assertEqual(self.send("primary","secondary",balls=[]),"Rollback or correction")

    def test_invalid(self):
        self.assertNotEqual(self.send("primary","secondary",stamp=time.time()-100),"Live")
        self.assertNotEqual(self.send("primary","secondary",source="duplicate"),"Live")
        self.assertNotEqual(self.send("primary","secondary",balls=self.snap["balls"][1:]),"Live")
        self.assertNotEqual(self.send("primary","secondary",balls=[self.snap["balls"][0]]*2),"Live")
        self.assertNotEqual(self.send("primary","secondary",balls=[dict(self.snap["balls"][0],runs=99)]),"Live")

    def test_fallback(self):
        self.assertNotEqual(self.send("primary","fallback"),"Live")
        os.environ["CREASE_ALLOW_FALLBACK"]="1"
        self.assertEqual(feed.scan()["game"],"Live")
        self.assertEqual(self.send("secondary",name="Delhi vs Rajasthan"),"Provider disagreement")
