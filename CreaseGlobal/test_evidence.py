from email.utils import format_datetime
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import evidence as e


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name)
        self.url = "https://example.org/feed"

    def test_ingestion(self):
        item = (f"<item><title>Fixture preview</title><link>{self.url}</link>"
                f"<pubDate>{format_datetime(e.now())}</pubDate></item>")
        with patch.object(e, "fetch", return_value=f"<rss><channel>{item*2}</channel></rss>"):
            self.assertEqual(e.rss(self.data, "a", self.url, "Fixture"), 1)
            self.assertEqual(e.rss(self.data, "a", self.url, "Another"), 0)
        self.assertEqual(len(e.read(self.data, "a")), 1)
        self.assertFalse(e.read(self.data, "b"))
        with patch.object(e, "now", return_value=e.now()+e.dt.timedelta(days=3)):
            self.assertFalse(e.read(self.data, "a"))

    def test_invalid(self):
        with self.assertRaises(ValueError):
            e.public_url("javascript:alert(1)")
        with patch.object(e, "fetch", return_value="<!DOCTYPE rss><rss/>"):
            with self.assertRaises(ValueError):
                e.rss(self.data, "a", self.url, "Fixture")
        self.assertFalse(e.store(self.data, "a", "pitch", "Dry", self.url,
                                 e.now()+e.dt.timedelta(days=1), "Reported"))

    def test_forecast(self):
        stamp = e.dt.datetime(2026, 5, 1, 23, 45, tzinfo=e.UTC)
        data = dict(zip(e.FIELDS.split(","), [[27], [80], [22], [10], [25]]))
        data["time"] = ["2026-05-02T00:00"]
        with patch.object(e, "fetch", return_value=e.json.dumps({"hourly": data})), patch.object(e, "now", return_value=stamp):
            e.weather(self.data, "a", 1.2, 3.4)
            record = e.read(self.data, "a")[0]
            self.assertIn("precipitation 25%", record["title"])
            self.assertEqual(record["published"], "")

    def test_batch(self):
        d = self.data/"sources"
        d.mkdir()
        cfg = dict(licensed=True,expires=(e.now()+e.dt.timedelta(days=1)).isoformat(),
                   url=self.url, rights_ref="permitted-offline-test",region="Asia",publisher="Example",
                   assessment="Test",fixtures={"live-a":["Alpha","Bravo"],"live-b":["Bravo","Zulu"]})
        for name in ("one","two"):
            (d/(name+".json")).write_text(e.json.dumps(cfg))
        (d/"off.json").write_text(e.json.dumps(dict(cfg,licensed=False,url="https://example.org/skip")))
        item = (f"<item><title>Alpha v Bravo</title><link>{self.url}</link>"
                f"<pubDate>{format_datetime(e.now())}</pubDate></item>")
        with patch.object(e,"fetch",return_value=f"<rss><channel>{item}</channel></rss>") as get:
            stats = e.batch(self.data)
            get.assert_called_once_with(self.url)
        self.assertEqual(stats,dict(sources=2,fetched=1,inserted=1,errors=[]))
        self.assertEqual(e.read(self.data,"live-b"),[])

    def test_claims_and_cutoff(self):
        now = e.now()
        t = now-e.dt.timedelta(hours=8)
        with patch.object(e,"now",return_value=t):
            for stance in ("alpha","bravo"):
                e.store(self.data,"live-a","expert",stance,self.url+stance,t,"Opinion","winner",stance)
        reports = e.read(self.data,"live-a")
        self.assertTrue(all("Conflicting" in r["credibility"] for r in reports))
        self.assertEqual(len(reports),2)
        row=dict(fixture="live-a",kind="expert",baseline=170,enhanced=160,actual=164,
                 forecast=(t+e.dt.timedelta(minutes=1)).isoformat(),
                 start=(t+e.dt.timedelta(hours=1)).isoformat(),settled=now.isoformat())
        self.assertEqual(e.ablate(self.data,[row])["expert"]["mae_reduction"],2)
        self.assertEqual(e.ablate(self.data,[dict(row,forecast=t.isoformat())]),{})
        with self.assertRaises(ValueError):
            e.ablate(self.data,[row,row])
