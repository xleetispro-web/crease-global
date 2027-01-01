"""Pure guest projection and presentation tests. No provider, private assets or accounts."""
import json, unittest, sqlite3
from unittest.mock import patch
import guest44,style50,rz_live66 as live,rz_match69 as mx

class Projection(unittest.TestCase):
    def setUp(self):
        self.m=dict(mid='fixture',current='a',last='6',periods=[dict(innings='a',team='North',legal=7,runs=11,wickets=1)])
        balls=[dict(id=str(i),entry=i,legal=True,runs=n,wicket=i==6) for i,n in enumerate([0,4,1,0,6,0,0])]
        self.pages={'over:fixture:a_1':dict(innings='a',over=1,balls=balls[:6]),
                    'over:fixture:a_2':dict(innings='a',over=2,balls=balls[6:])}
    def read(self):
        with patch.object(live,'get',side_effect=lambda _,k:self.pages.get(k)):
            seq={p['innings']:[b for v in self.pages.values() if v['innings']==p['innings'] for b in v['balls']] for p in self.m['periods']}
            return live.trajectory87(None,self.m,live.digest([mx.identity(self.m),seq]))
    def test_wrong_publication(self):
        with patch.object(live,'get',side_effect=lambda _,k:self.pages.get(k)):
            self.assertIn('hold87',live.trajectory87(None,self.m,'old'))
    def test_partial_over(self):
        v=self.read()
        self.assertEqual(v['curve87'][0]['points'],[[6,11,0,11],[7,11,1,0]])
        self.assertEqual(v['revision87'],mx.identity(self.m))
    def test_duplicate(self):
        self.pages['over:fixture:a_1']['balls'][3]['id']='1'
        self.assertIn('hold87',self.read())
    def test_gap(self):
        del self.pages['over:fixture:a_1']
        self.assertIn('hold87',self.read())
    def test_mismatched_last(self):
        self.m['last']='other'
        self.assertIn('hold87',self.read())
    def test_corrected_score(self):
        v=self.read()
        self.pages['over:fixture:a_1']['balls'][1]['runs']=2
        self.assertIn('hold87',self.read())
        self.m['periods'][0]['runs']=9
        corrected=self.read()
        self.assertNotEqual(v['revision87'],corrected['revision87'])
        self.assertEqual(corrected['curve87'][0]['points'][-1][1],9)
    def test_innings(self):
        self.m.update(current='b',last='7')
        self.m['periods'].append(dict(innings='b',team='Coast',legal=1,runs=2,wickets=0))
        self.pages['over:fixture:b_1']=dict(innings='b',over=1,balls=[dict(id='7',entry=7,legal=True,runs=2,wicket=False)])
        self.assertEqual(self.read()['curve87'][1]['points'],[[1,2,0,2]])
    def test_commentary_required(self):
        with patch.object(guest44,'_reader',return_value=sqlite3.connect(':memory:')) as db, \
             patch.object(live,'grant',return_value={'display':True,'commentary':False}), \
             patch.object(live,'trajectory87',side_effect=AssertionError):
            self.addCleanup(db.return_value.close)
            self.assertIsNone(live.public({},'800000000000001','curve87=1&at='+mx.identity(self.m),100,None))
    def test_filter(self):
        rows={str(i):dict(id=str(i),league='Metro League',title='Match '+str(i),teams=['A','B'],status='Upcoming',
                          start=1000-i,gender='female',format='T10') for i in range(17)}
        opts='division=female&format=T10&team=Metro&scope=Leagues'
        for phase in ['International','Domestic']:
            self.assertFalse(guest44._select(rows,'scope='+phase,True,100)['sections']['Upcoming']['count'])
        page=guest44._select(rows,opts,True,100)['sections']['Upcoming']
        self.assertEqual((page['count'],len(page['items']),page['items'][0]['id']),(17,12,'16'))
        with self.assertRaises(ValueError):guest44._select(rows,'scope=secret',True,100)
    def test_policy(self):
        config=dict(maintenance='',banner='Announced',version='1.2.0',minimum='1.0.0',featured=['123'],
            hideMatches=[],hideLeagues=[],news=True,graphs=True,upcoming=True,recent=True,alerts=False)
        style50.centre87(config)
        for change in (dict(unknown=1),dict(news=1),dict(hideMatches=['123']),dict(minimum='2.0.0'),
                       dict(maintenance='a\nb'),dict(featured=['one']*14),dict(banner='x'*151)):
            with self.assertRaises(ValueError):style50.centre87(dict(config,**change))
    def test_stored_legacy_policy(self):
        c=sqlite3.connect(':memory:');self.addCleanup(c.close)
        style50.init(c);style50.put(c,'site',style50.SITE)
        self.assertEqual(style50.policy(c),style50.SITE)
    def test_owner_reauth_and_undo(self):
        c=sqlite3.connect(':memory:');self.addCleanup(c.close)
        c.execute('create table audit(stamp real,user text,action text,detail text)')
        c.execute('create table news(number, match, category, subject, published)')
        style50.init(c)
        meta=dict(maintenance='',banner='Schedule change',version='1.1.0',minimum='1.0.0',featured=['321'],
            hideMatches=[],hideLeagues=[],news=True,graphs=True,upcoming=True,recent=True,alerts=False)
        q=dict(op='publish50',confirm=True,revision=0,value=dict(style50.SITE,centre87=meta))
        with self.assertRaises(ValueError):style50.owner(c,q)
        self.assertEqual(style50.policy(c),style50.SITE)
        with patch('accounts40.reauth',return_value=True) as confirm:
            with c:
                info=style50.owner(c,q)
                self.assertEqual(info['site']['centre87'],meta)
            with self.assertRaises(ValueError),c:style50.owner(c,q)
            with c:
                undo=style50.owner(c,dict(op='undo50',confirm=True,revision=1))
                self.assertNotIn('centre87',undo['site'])
                self.assertEqual(len(undo['history']),2)
            self.assertEqual(confirm.call_count,3)

    def test_authorized_curve_revision(self):
        db=sqlite3.connect(':memory:');self.addCleanup(db.close)
        mid='800000000000001'
        self.m.update(received=99,start=50,id=mid)
        rev=mx.identity(self.m)
        seq={'a':sum((v['balls'] for v in self.pages.values()),[])}
        publication=live.digest([rev,seq])
        records=dict(self.pages,**{'fixture:'+mid:self.m,'complete:fixture':publication})
        scope=dict(display=True,commentary=True,saved=1,rolling68=True)
        def read(key):return live.public({'until':120},mid,'curve87=1&at='+key,100,None)
        with patch.object(guest44,'_reader',return_value=db),patch.object(live,'grant',return_value=scope),patch.object(live,'get',side_effect=lambda _,k:records.get(k)):
            self.assertTrue(read('0'*64)['expired69'])
            result=read(rev)
            self.assertEqual(result['publication87'],publication)
            self.assertEqual(result['curveUntil87'],120)
            self.assertEqual(result['curve87'][0]['points'][-1][1],11)
            records['complete:fixture']='changed'
            self.assertIn('hold87',read(rev))
            scope['commentary']=False
            self.assertIsNone(read(rev))
