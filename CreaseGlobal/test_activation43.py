"""Offline rights, expiry, source binding and privacy checks."""
import json,time,unittest
from unittest.mock import patch
import test_viewer_edge34,hosting44 as h,viewer_edge34 as v,open_match43 as cal,gemini_live as g

class Activation(unittest.TestCase):
    setUp=test_viewer_edge34.Viewer.setUp
    def test_existing_host(self):
        p=h.manage(self.g,self.q)['policy']
        h.attach(self.g,p)
        q=dict(action='scope43',host=p['primary'],scope=p['domains'][p['primary']]['viewer34']['digest'],
               fixtures=True,scores=True,forecasts=False,history=False,rights=True,
               reference='isolated test',until=p['until'],confirm=True)
        for delta in (dict(rights=False),dict(until=0),dict(until=p['until']+1),dict(host='invalid'),
                      dict(forecasts=True,scores=False),dict(fixtures=False),dict(scope='old')):
            self.assertRaises(ValueError,h.manage,self.g,dict(q,**delta))
        h.manage(self.g,q)
        current=h.read()['policy']
        self.assertTrue(current['scores'] and current['fixtures'])
        self.assertFalse(current['forecasts'] or current['domains'][p['primary']]['viewer34']['secondary'])
        self.assertRaises(ValueError,h.manage,self.g,q)
    def test_prior_subject_stays_local(self):
        meta=dict(team='Melbourne Renegades',name='Melbourne Renegades vs Hobart Hurricanes',venue='Junction Oval',prior43=True,priorPlayer='Example Batter')
        title=meta['name']+'. Example Batter broke the record for the fastest century in BBL history (100 (32)).'
        local=g._prepare(title,meta)
        self.assertNotIn('Example',json.dumps(local[2]))
        self.assertEqual(local[1][0]['subject'],'Example Batter')
        self.assertFalse(g.eligible(title,dict(meta,priorPlayer='Wrong Player')))
        self.assertFalse(g.eligible(title,dict(meta,prior43=False)))
    def test_open_store_not_a_live_feed(self):
        now=time.time()
        with cal.core.db() as c:
            cal.init(c)
            cards={'w1':dict(start=now+1,scheduleOnly=True,origin='bbl')}
            cal.put(c,'bbl',dict(source='bbl',at=now,cards=cards,revision=now-60),now+2*86400)
        self.assertIn('w1',cal.snapshot(now)[0])
        self.assertNotIn('w1',cal.snapshot(now+1)[0])
        self.assertNotIn('bbl',cal.snapshot(now+86400)[1])
        self.assertNotIn('bbl',cal.snapshot(now-1)[1])
        self.assertRaises(ValueError,cal.parse,'bbl',b'<html>error</html>',now)
