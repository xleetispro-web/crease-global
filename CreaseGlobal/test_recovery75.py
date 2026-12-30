"""Controlled wire responses for async Match subscription acknowledgements."""
import unittest
from unittest.mock import patch
import test_hooks72,roanuz66 as r,rz_push72 as wh

class Accepted(unittest.TestCase):
    sample_pull=test_hooks72.Hooks.sample_pull
    send=test_hooks72.Hooks.send
    subscribe=test_hooks72.Hooks.subscribe
    def setUp(self):
        test_hooks72.Hooks.setUp(self)
        r.remove(self.c,'websub:abc')
        r.put(self.c,'token',dict(token='offline',pin=self.s['pin'],expires=self.t+1800))
        self.c.commit()
    def queue(self,data=b''):
        with patch.object(r,'http',return_value=(202,{},data,len(data))) as http:
            wh.subscription(self.c,self.s,'subscribe','abc',self.t)
            self.assertEqual(http.call_count,1)
    def test_pending_then_first_full(self):
        self.queue()
        self.assertEqual(r.status(self.c)['pendingHooks75'],1)
        self.assertFalse(wh.owns(self.c,'abc',self.t+1))
        self.assertFalse(wh.delivering(self.c,'abc',self.t+1))
        self.t+=350
        wh.maintain(self.c,self.s,self.t)
        self.assertFalse(any(v['k']=='subscribe' for _,v,*_ in r.listing(self.c,'task:')))
        self.assertEqual(self.send(HTTP_RS_API_KEY='wrong'),403)
        self.assertEqual(self.send(dict(data=dict(self.d,key='another'))),403)
        self.assertEqual(r.status(self.c)['activeHooks74'],0)
        self.assertEqual(self.send(),200)
        self.assertEqual(self.send(),200)
        self.assertFalse(wh.delivering(self.c,'abc',self.t))
        self.assertTrue(wh.apply_one(self.c,self.s,self.t+1))
        self.assertTrue(wh.delivering(self.c,'abc',self.t+1))
        h=r.status(self.c)
        self.assertEqual((h['activeHooks74'],h['pendingHooks75'],h['metrics']['confirmedHooks75']),(1,0,1))
        self.assertEqual(h['metrics']['hookDuplicates'],1)
    def test_decline_and_mismatch(self):
        for body in (b'{"error":"declined"}',b'{"data":{"match_key":"other"}}',b'{"data":false}',b'{"success":false}'):
            r.remove(self.c,'websub:abc');self.c.commit();self.queue(body)
            self.assertEqual(self.send(),403)
            self.assertFalse(wh.owns(self.c,'abc',self.t))
    def test_unsubscribe_closes_pending_immediately(self):
        self.queue(b'{"message":"Accepted"}')
        with patch.object(r,'http',return_value=(202,{},b'Accepted',8)):
            wh.subscription(self.c,self.s,'unsubscribe','abc',self.t+1)
        self.assertEqual(r.status(self.c)['pendingHooks75'],0)
        self.assertEqual(self.send(),403)
    def test_other_endpoint_still_held(self):
        with patch.object(r,'http',return_value=(202,{},b'',0)):
            with self.assertRaisesRegex(r.Hold,'HTTP 202'):r.fetch(self.c,self.s,'match',['abc'],None)
    def test_race(self):
        def arrive(*args):
            self.t+=1
            self.assertEqual(self.send(),200)
            return 202,{},b'{"data":true}',13
        with patch.object(r,'http',side_effect=arrive):wh.subscription(self.c,self.s,'subscribe','abc',self.t)
        self.assertTrue(wh.owns(self.c,'abc',self.t))
        self.assertFalse(wh.state(self.c,'abc')['pending75'])
    def test_no_pending_retry_near_expiry(self):
        self.queue()
        edge=wh.state(self.c,'abc')['until']-90
        with patch.object(r,'fetch') as network:
            wh.maintain(self.c,self.s,edge)
            self.assertFalse(any(v['k']=='subscribe' for _,v,*_ in r.listing(self.c,'task:')))
            wh.subscription(self.c,self.s,'subscribe','abc',edge)
            network.assert_not_called()
    def test_reject_once_per_match_status(self):
        body=b'{"error":"invalid match","detail":"redaction-sentinel"}'
        with patch.object(r,'http',return_value=(400,{},body,len(body))) as http:
            for offset in (0,900,1600):
                wh.subscription(self.c,self.s,'subscribe','abc',self.t+offset)
            self.assertEqual(http.call_count,1)
            self.assertNotIn('redaction-sentinel',str(r.status(self.c)))
            self.assertFalse(wh.owns(self.c,'abc',self.t))
            self.assertEqual(self.send(),403)
            r.put(self.c,'summary:abc',dict(status='Live',start=self.t))
            self.c.commit()
            wh.subscription(self.c,self.s,'subscribe','abc',self.t+1620)
            self.assertEqual(http.call_count,2)
    def test_expiry(self):
        self.queue(b'{"data":{"match_key":"abc"}}')
        self.t=wh.state(self.c,'abc')['until']+1
        self.assertEqual(self.send(),403)
