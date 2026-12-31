"""Public query isolation and private first-publication scoring."""
import sqlite3,time,unittest
from unittest.mock import patch
import guest44,match71 as cx,roanuz66 as r,ledger80

class Trial(unittest.TestCase):
    def test_team_or_confirmed_player_search(self):
        item=dict(gender='female',teams=['India Women','South Africa Women'],_xi80=('Smriti Mandhana',),status='Live',start=10)
        cards={'1':dict(item,id='1'),'2':dict(item,id='2',gender='male',teams=['India','Australia'],_xi80=())}
        for term,expected in [('IND-W','1'),('INDW','1'),("India+Women%27s",'1'),('rsa','1'),('IND+Men','2'),('MANDHANA','1'),('India','12'),('Indore','')]:
            results=guest44._select(cards,'team='+term,True,100)
            self.assertNotIn('_xi80',str(results))
            self.assertEqual(''.join(z['id'] for z in results['sections']['Live']['items']),expected,term)
        self.assertIn('_xi80',cards['1'])
    def test_linked_revisions(self):
        c=sqlite3.connect(':memory:');self.addCleanup(c.close);r.init(c)
        t=time.time();m=dict(mid='x',current='a',periods=[dict(done=False)],status='Live')
        seed=dict(wicket=False,entry=t-1,runs=4);bb=[seed]
        def account(rev,p=None):
            cx.account(c,m,dict(a=bb),t,dict(rolling68=True),rev,
                       None if p is None else dict(wicket=p,published=t,reference52=rev),None)
            return r.get(c,'coverage71:x')
        account('old',.15)
        bb[0]=dict(seed,runs=2)
        account('first',.2);account('extra',.8)
        v=dict(mid='x',attempt=2,innings='a',entry=t+3,received=t+4,revision='first',published=t)
        bb.append(dict(entry=t+3,wicket=True,runs=0))
        self.assertEqual(account('s')['n'],0)
        cx.link80(c,dict(v,hash=r.digest(bb[1])),t+4)
        snap=account('s')
        self.assertEqual((snap['n'],snap['revisions80'],snap['issued'],snap['descriptive']),(1,2,1,.64))
        bb[1]['runs']=1
        self.assertEqual(account('s')['excluded80'],{'a:2':'Revised outcome'})
        cx.link80(c,dict(v,hash=r.digest(bb[1])),t+5)
        self.assertEqual(account('s')['n'],0)
    def test_no_short_window_fiction(self):
        b=[dict(runs=1,legal=False),dict(runs=1,legal=True)]
        self.assertIsNone(ledger80.window(b,0,2))
        self.assertEqual(ledger80.window(b,0,1),(2,2))
    def test_no_stale_audit_overlay(self):
        c=sqlite3.connect(':memory:');self.addCleanup(c.close);r.init(c)
        t=time.time();m=dict(mid='x',id='13',status='Completed')
        r.put(c,'summary:x',dict(revision=r.digest(m)),t+60)
        r.put(c,'coverage71:x',dict(n=1,attempts=3),t+60)
        g=dict(slots=3,attempts=3,id='13',revision=r.digest(m),n=2,by={'Ensemble':dict(n=2,brier=.03)})
        for rev,until,n in [('other',t+10,1),(r.digest(m),t-1,1),(r.digest(m),t+10,2)]:
            r.put(c,'receipt',dict(scores80=[dict(g,revision=rev,until=until)]),t+20)
            doc={};cx.performance(c,m,doc,t)
            self.assertEqual(doc['coverage71']['n'],n)
            self.assertNotIn('Ensemble',str(doc))
