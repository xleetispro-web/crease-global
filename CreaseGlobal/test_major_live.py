"""Synthetic contract checks. In-memory HTTP mocks only, no customer data or real network."""
import json,os,time,unittest
from unittest.mock import patch
import core,worker,activation,major_live as a,major_http as h,major_cache as cache
import test_activation as auth,test_major_match as mm
from test_gemini_live import Response
K='synthetic_Major_fixture_for_testing'
class Check(unittest.TestCase):
    send=auth.OwnerSetup.send
    sign=auth.OwnerSetup.sign
    setup_request=auth.OwnerSetup.setup_request
    def setUp(self):
        auth.OwnerSetup.setUp(self)
        self.enterContext(patch.dict(os.environ,CREASE_OFFLINE='0'))
        self.enterContext(patch.object(h,'STOP',time.time()+7200))
        self.enterContext(patch.dict(worker.NEXT_REQUEST,{},clear=True))
        self.enterContext(patch.object(worker,'addresses',return_value=['8.8.8.8']))
        self.mock=self.enterContext(patch.object(worker,'DirectTLS')).return_value
        activation.credential(core.DATA,'sportmonks',K)
        self.cfg=dict(action='major',page=1,filter='All',fixture=0)
        self.cmd=dict(action='majorControl',enabled=True,confirm=True)
    def start(self):
        self.assertTrue(self.setup_request(self.cmd)['major']['enabled'])
        return h.pin(core.DATA)
    def test_owner_and_credential_redaction(self):
        self.send(self.cfg,401)
        self.setup_request(self.cfg|{'fixture':True},400)
        self.setup_request(self.cfg|{'filter':'not permitted'},400)
        self.setup_request(self.cmd|{'confirm':False},400)
        self.start()
        status=self.setup_request(self.cfg)['major']
        self.assertNotIn(K,json.dumps(status))
        self.assertNotIn(h.pin(core.DATA),json.dumps(status))
        self.assertEqual(status['study']['verified'],0)
        self.assertEqual(status['study']['target'],75)
        self.assertFalse(self.setup_request(self.cmd|dict(enabled=False))['major']['enabled'])
        a.tick()
        self.mock.request.assert_not_called()
    def test_not_authorized_on_key_change_or_expiry(self):
        p=self.start()
        with patch.object(h,'STOP',time.time()-1):
            with self.assertRaises(ValueError):h.fetch('livescores',expected=p)
            self.assertFalse(self.setup_request(self.cfg)['major']['enabled'])
        activation.credential(core.DATA,'sportmonks','replacement-placeholder')
        with self.assertRaises(ValueError):h.fetch('livescores',expected=p)
        self.assertFalse(self.setup_request(self.cfg)['major']['enabled'])
        self.mock.request.assert_not_called()
    def test_wait_on_rate_limit_and_no_redirect(self):
        p=self.start()
        self.mock.getresponse.return_value=Response(b'{}',429,**{'Retry-After':'300','X-RateLimit-Remaining':'0'})
        items,r=h.fetch('livescores',h.FULL,expected=p)
        self.assertIsNone(items)
        self.assertGreater(r['retry'],time.time()+290)
        with self.assertRaises(ValueError):h.fetch('leagues',expected=p)
        self.mock.request.assert_called_once()
    def test_reject_redirect_and_no_leak(self):
        p=self.start()
        self.mock.getresponse.return_value=Response(b'{}',302,Location='https://unapproved.invalid')
        data,r=h.fetch('fixtures/33',expected=p)
        self.assertIsNone(data)
        self.mock.request.assert_called_once()
        self.assertNotIn(K,json.dumps(r))
        with core.db() as c:
            self.assertNotIn(K,str(list(map(tuple,c.execute('select * from major_calls')))))
            self.assertEqual(worker.setting(c),0)
            self.assertEqual(worker.usage(c)['calls'],1)
    def test_no_trial_burst_in_shared_or_paid_services(self):
        p=self.start()
        with core.db() as c:
            c.execute("update settings set value=1 where key='daily_requests'")
        h.reserve('livescores','test',p,False)
        worker.reserve(worker.WEATHER)
        with self.assertRaisesRegex(ValueError,'Daily limit reached'):worker.reserve(worker.WEATHER)
        h.reserve('livescores','test',p,False)
        with core.db() as c:
            self.assertEqual(worker.general_calls(c),1)
            self.assertEqual(worker.usage(c)['calls'],3)
            self.assertEqual(worker.setting(c),1)
    def test_invalid_paths_and_pages(self):
        for route in ['../venues','leagues?api_token=xx','fixtures/0','https://example.com','fixtures/1#','fixtures/-3']:
            with self.assertRaises(ValueError):h.path_for(route)
        self.assertNotIn('secret',h.path_for('players/5','career,teams'))
        with self.assertRaises(ValueError):h.path_for('livescores','api_token=hello')
        with self.assertRaises(ValueError):h.pagination({'meta':{'current_page':5}},2)
        with self.assertRaises(ValueError):h.parse_response(Response(json.dumps({'data':[K]}).encode()),K)
    def test_live_sync_holds_stale_skips_duplicate_and_tracks_source(self):
        self.start()
        f=mm.fixture()
        f['starting_at']=mm.iso(time.time()-1000)
        for i,b in enumerate(f['balls']):b['updated_at']=mm.iso(time.time()-25+10*i)
        self.mock.getresponse.return_value=Response(json.dumps({'data':[f]}).encode(),**{'X-RateLimit-Remaining':'1999'})
        self.assertTrue(a.tick())
        response=self.setup_request(self.cfg|{'fixture':321})['major']
        self.assertEqual(response['remaining'],1999)
        self.assertEqual(response['counts']['Live'],1)
        self.assertFalse(response['detail']['verified'])
        self.assertFalse(response['detail']['research']['independent'])
        with core.db() as c:
            self.assertIn('Single source',a.telegram_status(c))
            self.assertEqual(c.execute('select count(*) from live_receipts').fetchone()[0],0)
            for n in range(3):
                cache.store(c,f,time.time(),True)
            self.assertLessEqual(c.execute('select count(*) from sm_publication').fetchone()[0],1)
            # Two sequences, an unissued attempt and a second fixture.
            before=a.status(c,fixture=321)['detail']['published']
            for fid,episode,issued in [(321,21,True),(321,22,True),(321,22,False),(322,10,True)]:
                seq=c.execute('insert into sm_shadow(fixture,episode,inning,pos,received,built,valid_until,body,proof) values (?,?,1,40,1,2,3,?,?)',
                    (fid,episode,'{}',str((fid,episode,issued)))).lastrowid
                if issued:c.execute("insert into sm_publication values (?,2,'synthetic')",(seq,))
            detail=a.status(c,fixture=321)['detail']
            self.assertEqual(detail['published'],before+2)
            self.assertEqual(detail['publication_sequences'],before+2)
            with patch.object(time,'time',return_value=time.time()+92):
                self.assertFalse(a.status(c,fixture=321)['detail']['research']['forecast'])
        self.mock.request.assert_called_once()
    def test_list_pagination_budget_and_league_dedup(self):
        self.start()
        with core.db() as c:
            cache.catalogue(c,[{'name':'Indian Premier League','id':1}],time.time())
            f=mm.fixture()|dict(status='NS',live=False)
            for k in range(18):
                cache.store(c,f|{'id':k+1},time.time())
            self.assertEqual(len(a.status(c)['rows']),16)
            self.assertEqual(len(a.status(c,page=2)['rows']),2)
            self.assertNotIn('IPL',a.status(c)['missing'])
            c.execute("update live_controls set cap=0")
        self.assertFalse(a.tick())
        self.mock.request.assert_not_called()
    def test_error_and_recover(self):
        self.start()
        self.mock.getresponse.return_value=Response(b'',503)
        self.assertFalse(a.tick())
        with core.db() as c:
            self.assertTrue(a.status(c)['last_error'])
            c.execute('update major_ctl set next_live=0')
        worker.NEXT_REQUEST.clear()
        self.mock.getresponse.return_value=Response(b'{"data":[]}')
        self.assertTrue(a.tick())
        self.assertEqual(self.setup_request(self.cfg)['major']['status'],'Connected')
    def test_monthly_spend_remains(self):
        self.start()
        with core.db() as c:
            self.assertEqual(tuple(c.execute('select cap,alert from live_controls').fetchone()),(9000,80))
        self.assertEqual(self.setup_request(self.cfg)['major']['trial_end'],'2026-12-30')
if __name__=='__main__':unittest.main()
