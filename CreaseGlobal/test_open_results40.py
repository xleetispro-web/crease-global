import time,json,unittest,copy
from unittest.mock import patch
import test_viewer_edge34 as fixtures,guest44,viewer_edge34 as edge,hosting44 as host,open_results40 as archive,capacity40

class Public(unittest.TestCase):
    setUp=fixtures.Viewer.setUp
    def site(self):
        p=host.manage(self.g,self.q)['policy']
        host.attach(self.g,p)
        self.assertEqual(guest44.read(p,None,'',time.time()),dict(unavailable=True))
        self.assertTrue(edge.ticket(self.g,p))
        with patch.object(archive,'preflight',return_value=1):
            result=host.manage(self.g,dict(action='publishOpen40',confirm=True))
        self.assertTrue(result['open40'])
        self.assertTrue(edge.ticket(self.g,result['policy']))
        return dict(result['policy'],sources34=[])
    def test_policy(self):
        p=self.site()
        self.assertFalse(any(p[k] for k in ('fixtures','scores','history','forecasts','registration')))
        for key in ['until','primary','maintenance']:
            bad=copy.deepcopy(p);bad[key]=dict(until=time.time()-1,primary='',maintenance=True)[key]
            self.assertFalse(archive.permit(bad))
        self.assertFalse(host.manage(self.g,dict(action='holdOpen40',confirm=True))['open40'])
        env={'crease.site':p,'PATH_INFO':'/guest/feed'}
        self.assertIn('503',guest44.page(env,lambda status,data:status))
    def test_calendar(self):
        from datetime import datetime
        now=datetime.fromisoformat('2026-12-24T00:01+00:00').timestamp()
        rows=archive.diary(now)
        key=next(iter(rows))
        self.assertTrue(edge.allowed(dict(REQUEST_METHOD='GET',PATH_INFO='/guest/match/'+key)))
        start=rows[key]['start']
        self.assertEqual(archive.diary(start)[key]['status'],'Scheduled')
        detail=archive.read(key,'',start)['match']
        self.assertTrue(detail['scheduleOnly'])
        self.assertFalse({'forecast','score','periods'} & detail.keys())
        self.assertIsNone(archive.read(key,'',start+5*3600))
        self.assertTrue(all(r['status']=='Upcoming' and 'forecast' not in r for r in rows.values()))
        with self.assertRaises(ValueError):archive.read(None,'Completed=-1',now)
    def test_archive(self):
        if not archive.preflight():self.skipTest('Signed base archive required')
        p=self.site()
        def page(path,q=''):
            env={'crease.site':p,'PATH_INFO':path,'QUERY_STRING':q,'REQUEST_METHOD':'GET'}
            self.assertTrue(edge.allowed(env))
            return guest44.page(env,lambda code,obj:(code,obj))
        # Exercise the explicit archive route. Unprefixed filters select the live calendar since v20.87.
        with patch.object(guest44,'_reader',side_effect=AssertionError('Private connection')):
            code,data=page('/guest/feed','archive=1&team=India&format=T20')
            self.assertEqual(code,'200 OK')
            self.assertEqual(data['sections']['Live']['count'],0)
            first=data['sections']['Completed']['items'][0]
            self.assertEqual(first['format'],'T20')
            code,doc=page('/guest/feed/'+first['id'])
            self.assertEqual(code,'200 OK')
            self.assertEqual(doc['match']['periods'],first['periods'])
            self.assertTrue(doc['match']['batting'] and doc['match']['bowling'])
            for field in ('forecast','training','admin','credentials','owner','sources34','scope','samples40'):
                self.assertNotIn('"'+field+'"',json.dumps([data,doc]))
            self.assertEqual(page('/guest/feed/cwi_201706')[0],'200 OK')
            self.assertIn('404',page('/guest/feed/123')[0])
            self.assertIn('400',page('/guest/feed','archive=1&format=ODI&format=T20')[0])
            with patch.object(archive,'files',side_effect=ValueError()):
                self.assertTrue(page('/guest/feed','archive=1')[1]['archiveHeld'])
    def test_innings(self):
        g=dict(id='123',date='x',end='x',format='Test',gender='male',team1='A',team2='B',competition='',venue='',result='A',
               innings='[["A",350,4,600,false,true],["B",7,1,6,true,false]]')
        self.assertEqual(len(archive.card(g)['periods']),1)
        self.assertTrue(archive.card(g)['periods'][0]['declared'])
    def test_snapshot(self):
        a=(1,10,40,2000000000,20000000000,3,4,3)
        b=(3,70,120,2000000000,20000000000,3.2,4,3)
        self.assertEqual(capacity40.report([a,b])['cpu'],25)
