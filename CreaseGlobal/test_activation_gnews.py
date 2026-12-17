"""Disposable Windows credentials only. Exercise the real worker gateway with fake DNS and TLS."""
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from urllib.parse import urlsplit, parse_qs

import core
import evidence
import gnews
from test_worker03 import Reply
import vault
import worker


class GNewsTests(TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(core, "DATA", self.root))
        self.enterContext(patch.dict(os.environ, CREASE_OFFLINE="0"))
        self.now = datetime(2026, 12, 15, 9, 23, tzinfo=timezone.utc)
        self.enterContext(patch("time.time", side_effect=lambda: self.now.timestamp()))
        self.enterContext(patch.object(evidence, "now", side_effect=lambda: self.now))
        self.enterContext(patch.object(worker.socket, "create_connection", side_effect=AssertionError("No sockets")))
        self.enterContext(patch.object(worker.socket, "getaddrinfo", return_value=[(0,0,0,0,("8.8.8.8",443))]))
        self.tls = self.enterContext(patch.object(worker, "DirectTLS", return_value=self))
        core.init()
        self.token = "offlineDummyKey930"
        self.key = self.root/"providers"/"gnews.dpapi"
        self.key.parent.mkdir(exist_ok=True)
        vault.write(self.key, self.token)
        self.net = []
        self.meta = dict(name="New Zealand vs India", venue="North Oval", date=self.now.date().isoformat(),
                         team="India", format="T20", target=None, competition="Local league", gender="female")
        self.name = "live-match"
        self.cfg = dict(id=self.name, terms=["India","New Zealand"], enabled=True, approved=True,
                        no_overage=True, rights_ref="private-reference",
                        expires=(self.now+timedelta(hours=5)).isoformat())
        self.article = dict(title="Cricket live from India as New Zealand visit", url="https://example.org/article",
                            content="article body must not be saved", description="private summary",
                            publishedAt=(self.now-timedelta(minutes=2)).isoformat())
        self.payload = self.articles(self.article)
        self.register(self.name)
        self.limit(10)

    def articles(self, *rows):
        return json.dumps(dict(totalArticles=len(rows), articles=list(rows))).encode()

    def close(self):
        pass

    def request(self, method, path, headers):
        self.net.append((method,path,headers))

    def getresponse(self):
        return Reply(self.payload)

    def register(self, name):
        with core.db() as c:
            core.register(c, name, dict(self.meta, balls=[]), "Live", 0)

    def limit(self, n):
        with core.db() as c:
            c.execute("update settings set value=? where key='daily_requests'", (n,))

    def spent(self):
        with core.db() as c:
            return [tuple(r) for r in c.execute("select host,micros from usage")]

    def advance(self, seconds):
        self.now += timedelta(seconds=seconds)
        with core.db() as c:
            c.execute("update matches set stamp=? where status='Live'", (self.now.timestamp(),))

    def activate(self, **overrides):
        result = gnews.save(self.root, dict(self.cfg, **overrides))
        for hidden in (self.token, "New Zealand", "private-reference", self.name):
            self.assertNotIn(hidden, json.dumps(result))
            self.assertNotIn(hidden.encode(), (self.root/gnews.POLICY).read_bytes())
        self.assertTrue(result["enabled"])
        return result["count"]

    def test_disabled_authorization_and_input_validation(self):
        self.assertFalse(gnews.status(self.root)["enabled"])
        self.assertEqual(gnews.run()["status"], "Off")
        for changes in (dict(approved=False), dict(approved=1), dict(no_overage=0),
                        dict(enabled=1), dict(free=True), dict(rights_ref=""), dict(rights_ref=self.token),
                        dict(plan="trial"), dict(url="https://example.org"), dict(id="live-fake"),
                        dict(id="ipl24"), dict(expires=self.now.isoformat()), dict(expires="2030-04-05"),
                        dict(terms=["India","New Zealand","India"]), dict(terms=["India"]),
                        dict(terms=["India","England"]), dict(terms=["India","New Zealand",self.token]),
                        dict(terms=["India","New Zealand",'abc" OR "x']),
                        dict(terms=["India","New Zealand","ab","cd","ef","gh"]),
                        dict(terms=["India","New Zealand","a"*60,"b"*60,"c"*60])):
            with self.subTest(fields=list(changes)):
                with self.assertRaises(ValueError) as err:
                    gnews.save(self.root, dict(self.cfg, **changes))
                self.assertNotIn(self.token, str(err.exception))
        self.key.unlink()
        with self.assertRaises(ValueError):
            gnews.save(self.root, self.cfg)
        self.assertEqual(self.spent(), [])
        self.assertFalse(self.tls.called)

    def test_pinned_request_counts_and_minimal_headline_only(self):
        self.assertEqual(self.activate(), 1)
        self.assertEqual(self.spent(), [])
        result = gnews.run()
        self.assertEqual(result, dict(status="Checked", state="Checked", attempted=1, inserted=1, eligible=1))
        self.tls.assert_called_once_with("gnews.io","8.8.8.8")
        method, path, headers = self.net[0]
        self.assertEqual(method, "GET")
        self.assertEqual(headers, {"Accept":"application/json", "X-Api-Key":self.token})
        self.assertNotIn(self.token, path)
        self.assertNotIn(self.name, path)
        self.assertNotIn("private-reference", path)
        self.assertEqual(urlsplit(path).path, "/api/v4/search")
        query = parse_qs(urlsplit(path).query)
        self.assertEqual(query["q"], ['"cricket" AND "India" AND "New Zealand"'])
        self.assertEqual(query["in"], ["title"])
        self.assertEqual(query["max"], ["10"])
        self.assertEqual(self.spent(), [("gnews.io",0)])
        reports = evidence.read(self.root, self.name)
        self.assertEqual(reports[0]["title"], self.article["title"])
        self.assertEqual(reports[0]["kind"], "news")
        self.assertIn("Unverified", reports[0]["credibility"])
        self.assertNotIn("topic", reports[0])
        raw = (self.root/"evidence.db").read_bytes()
        for value in (self.token, self.article["description"], self.article["content"]):
            self.assertNotIn(value.encode(), raw)
        self.assertEqual(gnews.run()["attempted"], 0)
        self.advance(1799)
        self.assertEqual(gnews.run()["attempted"], 0)
        self.advance(1)
        self.assertEqual(gnews.run()["inserted"], 0)
        self.assertEqual(len(self.net), 2)

    def test_optional_terms_and_unsafe_articles(self):
        self.activate(terms=["India","New Zealand","Oval"])
        good = self.article["title"]+" at the Oval"
        base = dict(self.article, title=good)
        self.payload = self.articles(self.article, dict(base, title=good.replace("India","Indianapolis")),
            dict(base,title=good.replace("Cricket","Football")), dict(base,url="https://localhost/abc"),
            dict(base,publishedAt=(self.now+timedelta(minutes=1)).isoformat()),
            dict(base,publishedAt=(self.now-timedelta(days=3)).isoformat()),
            dict(base,publishedAt="2026-12-15"), dict(base,url="https://example.org/article?key=x"),
            dict(base,url="http://example.org"), base)
        self.assertEqual(gnews.run()["inserted"], 1)
        self.assertEqual(evidence.read(self.root,self.name)[0]["title"], good)

    def test_echo_error_and_reservation_on_failure(self):
        self.activate()
        self.payload = self.articles(dict(self.article, title=self.article["title"]+" "+self.token),
                                      dict(self.article, url="https://example.org/%256F"+self.token[1:]))
        self.assertEqual(gnews.run()["inserted"], 0)
        self.assertFalse((self.root/"evidence.db").exists())
        self.advance(1800)
        with patch.object(worker, "checked_get", side_effect=ValueError(self.token)):
            result = gnews.run()
        self.assertEqual(result["status"], "Blocked")
        self.assertNotIn(self.token, json.dumps(result))
        self.assertEqual(gnews.run()["attempted"], 0)
        self.advance(1800)
        self.payload = json.dumps({"errors":[self.token],"articles":[self.article]}).encode()
        self.assertEqual(gnews.run()["status"], "Blocked")
        self.assertEqual(len(self.spent()), 3)
        self.assertFalse((self.root/"evidence.db").exists())

    def test_offline_daily_cap_and_restore(self):
        self.activate()
        self.limit(0)
        self.assertEqual(gnews.run()["status"], "Off")
        self.limit(1)
        with patch.dict(os.environ, CREASE_OFFLINE="1"):
            self.assertEqual(gnews.run()["status"], "Off")
        marker = self.root/"restore-review.pending"
        marker.touch()
        self.assertEqual(gnews.run()["status"], "Off")
        marker.unlink()
        self.assertFalse(self.tls.called)
        worker.reserve("example.org")
        self.assertEqual(gnews.run()["status"], "Blocked")
        self.limit(10)
        self.assertEqual(gnews.run()["attempted"], 1)
        self.advance(1800)
        with patch.object(gnews,"DAY_CAP",1):
            self.assertEqual(gnews.run()["status"], "Blocked")
        self.assertEqual(len(self.net), 1)

    def test_removed_or_rotated_key_and_corrupt_policy(self):
        self.activate()
        vault.write(self.key,self.token)
        self.assertFalse(gnews.status(self.root)["enabled"])
        self.assertEqual(gnews.run()["status"], "Blocked")
        self.activate()
        self.key.unlink()
        self.assertEqual(gnews.run()["status"], "Blocked")
        (self.root/gnews.POLICY).write_bytes(b"damaged")
        self.assertEqual(gnews.run()["status"], "Blocked")
        self.assertFalse(gnews.save(self.root, {"enabled":False})["enabled"])
        self.assertEqual(self.spent(), [])

    def test_fixture_changes_staleness_and_expiry(self):
        self.activate()
        self.now += timedelta(seconds=100)
        self.assertEqual(gnews.run()["eligible"], 0)
        self.advance(0)
        with core.db() as c:
            c.execute("update matches set meta=? where id=?", (json.dumps(dict(self.meta,venue="Other Oval")),self.name))
        self.assertEqual(gnews.run()["eligible"], 0)
        self.advance(5*3600)
        self.assertFalse(gnews.status(self.root)["enabled"])
        self.assertEqual(gnews.run()["status"], "Blocked")
        self.assertEqual(self.spent(), [])

    def test_multiple_fixtures_fairness_and_removal(self):
        for i in range(16):
            name = "live-game-%02d" % i
            self.register(name)
            self.assertEqual(self.activate(id=name), i+1)
        with self.assertRaises(ValueError):
            self.activate()
        self.assertEqual(gnews.run()["eligible"],16)
        self.assertEqual(gnews.run()["attempted"],0)
        self.advance(60)
        self.assertEqual(gnews.run()["inserted"],1)
        for n in ("live-game-00","live-game-01"):
            self.assertEqual(len(evidence.read(self.root,n)),1)
        self.assertEqual(gnews.save(self.root, dict(enabled=False,id="live-game-01"))["count"],15)
        self.assertEqual(gnews.save(self.root,dict(enabled=False))["count"],0)

    def test_revoked_between_dns_and_request(self):
        self.activate()
        def change(*args):
            gnews.save(self.root, {"enabled":False})
            return ["8.8.8.8"]
        with patch.object(worker,"addresses",side_effect=change):
            self.assertEqual(gnews.run()["status"],"Blocked")
        self.assertEqual(len(self.spent()),1)
        self.assertEqual(self.net,[])

    def test_revoked_after_request_before_storage(self):
        self.activate()
        def change():
            vault.write(self.key, "replacementDummy")
            return Reply(self.payload)
        with patch.object(self,"getresponse",side_effect=change):
            self.assertEqual(gnews.run()["status"],"Blocked")
        self.assertEqual(len(self.net),1)
        self.assertFalse((self.root/"evidence.db").exists())

    def test_reapproval_cannot_revive_previous_attempt(self):
        self.activate()
        def change():
            gnews.save(self.root, {"enabled":False})
            self.activate()
            return Reply(self.payload)
        with patch.object(self,"getresponse",side_effect=change):
            self.assertEqual(gnews.run()["status"],"Blocked")
        self.assertTrue(gnews.status(self.root)["enabled"])
        self.assertFalse((self.root/"evidence.db").exists())

    def test_expiry_before_dispatch_and_after_parse(self):
        self.activate(expires=(self.now+timedelta(seconds=10)).isoformat())
        def change(*args):
            self.now += timedelta(seconds=10)
            return ["8.8.8.8"]
        with patch.object(worker,"addresses",side_effect=change):
            self.assertEqual(gnews.run()["status"],"Blocked")
        self.assertEqual(self.net,[])
        self.advance(1800)
        self.activate(expires=(self.now+timedelta(seconds=10)).isoformat())
        def expire():
            self.now += timedelta(seconds=10)
            return Reply(self.payload)
        with patch.object(self,"getresponse",side_effect=expire):
            self.assertEqual(gnews.run()["status"],"Blocked")
        self.assertFalse((self.root/"evidence.db").exists())
