"""Offline recovery against recorded IPL prefixes and deliberately damaged responses."""
import copy,json,time,unittest
import test_major_schedule as harness
import core,major_cache as cache,major_live as live,major_research as research,recovery21 as recovery

class Recovery(unittest.TestCase):
    setUp=harness.Scheduler.setUp
    poll=harness.Scheduler.poll
    read=harness.Scheduler.read
    def card(self,n=39,idx=0):
        return harness.recorded(harness.GAMES[idx],n,self.start)
    def gap(self,d):
        v=copy.deepcopy(d)
        del v['balls'][8]
        return v
    def test_gap_detail_and_unaffected(self):
        a,b=self.card(),self.card(38,1)
        key=a['id']
        self.poll([a,b])
        full=self.card(40)
        self.poll([self.gap(full),self.card(39,1)])
        with core.db() as c:
            r=recovery.view(c,key,time.time())
            self.assertEqual(r['reason'],'Delivery gap')
            self.assertIn('(',r['good_score'])
            self.assertEqual(cache.overview(c,time.time())['eligible'],1)
            self.assertFalse(research.latest(c,key,time.time())['forecast'])
            self.assertEqual(json.loads(recovery.load(c,key)['evidence'])[0]['expected'],9)
            self.assertFalse(self.read(key)['events'])
            self.fetch.return_value=full,dict(ms=70)
            live.task_run(c,live._ctl(c),'detail',key)
            r=recovery.view(c,key,time.time())
            self.assertTrue(r['restored'] and r['attempted'])
            self.assertEqual(r['result'],'Reconciled')
            self.assertFalse(r['since'])
        self.poll([full,self.card(40,1)])
        with core.db()as c:
            v=research.latest(c,key,time.time())
            self.assertTrue(v['forecast'],v['reason'])
            self.assertEqual(cache.overview(c,time.time())['eligible'],2)
            self.assertEqual(c.execute("select count(*) from sm_shadow join sm_publication using(seq) where fixture=?",(key,)).fetchone()[0],2)
            self.assertEqual(c.execute("select count(*) from live_receipts").fetchone()[0],0)
            print('Recorded IPL shifted clocks',key,'recovery',r['result'],'forecast position',v['position'],'independent',v['credit'])
    def test_correction_across_gap_requires_confirmation(self):
        a=self.card()
        key=a['id']
        self.poll([a])
        self.poll([self.gap(a)])
        fix=copy.deepcopy(a)
        fix['balls'][0]['score']['runs']+=1
        fix['runs'][0]['score']+=1
        self.poll([fix])
        self.assertTrue(self.read(key)['changed'])
        self.assertFalse(self.read(key)['eligible'])
        self.poll([fix])
        self.assertTrue(self.read(key)['eligible'])
        with core.db()as c:
            self.assertTrue(research.latest(c,key,time.time())['forecast'])
            self.assertEqual(c.execute('select count(distinct episode) from sm_shadow').fetchone()[0],2)
            ev=json.loads(recovery.load(c,key)['evidence'])
            self.assertEqual(ev[0]['expected'],9)
            self.assertEqual(ev[-1]['changed_at'],1)
    def test_restore_identical_no_reissue(self):
        a=self.card()
        k=a['id']
        self.poll([a])
        with core.db()as c: initial=research.latest(c,k,time.time())
        self.poll([self.gap(a)])
        self.poll([a])
        with core.db()as c:
            v=research.latest(c,k,time.time())
            self.assertTrue(v['forecast'],v['reason'])
            self.assertEqual((v['issued'],v['expires']),(initial['issued'],initial['expires']))
            self.assertFalse(research.latest(c,k,initial['expires'])['forecast'])
            self.assertEqual(c.execute('select count(*) from sm_publication').fetchone()[0],1)
    def test_seen_later_never_rewind(self):
        a=self.card()
        self.poll([a])
        self.poll([self.gap(self.card(42))])
        self.poll([self.card(40)])
        k=a['id']
        self.assertIn('Delivery behind observed score',self.read(k)['diagnostics'])
        with core.db()as c:
            self.assertFalse(research.latest(c,k,time.time())['forecast'])
            self.assertEqual(c.execute("select count(*) from sm_publication").fetchone()[0],1)
        self.poll([self.card(42)])
        with core.db()as c:self.assertTrue(research.latest(c,k,time.time())['forecast'])
    def test_quota_and_retry_windows(self):
        a=self.card()
        self.poll([self.gap(a)])
        key=a['id']
        now=time.time()
        with core.db()as c:
            for offset in (0,30,60,90):
                self.assertTrue(recovery.reserve(c,key,now+offset))
                self.assertFalse(recovery.reserve(c,key,now+offset+1))
            self.assertFalse(recovery.reserve(c,key,now+899))
            for offset in (900,930,960,990):self.assertTrue(recovery.reserve(c,key,now+offset))
            self.assertFalse(recovery.reserve(c,key,now+1801))
            self.assertTrue(recovery.reserve(c,key,now+3601))
            c.executemany('insert into major_backfill values(?,?)',[(100+i,now+3602)for i in range(24)])
            self.assertFalse(recovery.reserve(c,key,now+3660))
            self.assertEqual(self.fetch.call_count,1)
    def displaced(self):
        # Reproduce the three relocated blocks seen in the women's ODI fixture,
        # using a local IPL prefix. IDs change, slot outcomes stay identical.
        d=self.card(40)
        balls=d['balls']
        for b in balls[6:12]+balls[18:24]:b['id']+=10000
        d['balls']=balls[:6]+balls[12:18]+balls[8:12]+balls[24:36]+balls[18:24]+balls[6:8]+balls[36:]
        return d
    def test_replacement_rebuild_requires_card_and_confirmation(self):
        good=self.card(39)
        key=good['id']
        self.poll([good])
        saved=self.read(key)
        self.poll([good])
        broken=self.card(40)
        del broken['balls'][34]
        self.poll([broken])
        correct=self.displaced()
        wrong=copy.deepcopy(correct)
        wrong['runs'][0]['overs']='6.3'
        self.poll([wrong])
        self.assertIn('Delivery count disagrees with scoreboard',self.read(key)['diagnostics'])
        self.assertFalse(self.read(key)['eligible'])
        with core.db()as c:
            view=recovery.view(c,key,time.time())
            self.assertEqual((view['good_at'],view['good_score']),(saved['received'],saved['score']))
            self.assertFalse(research.latest(c,key,time.time())['forecast'])
        self.poll([correct])
        first=self.read(key)
        self.assertTrue(first['changed'])
        self.assertFalse(first['eligible'])
        self.assertEqual(set(first['replacement_slots']),set(range(7,13))|set(range(19,25)))
        self.poll([correct])
        valid=self.read(key)
        self.assertTrue(valid['eligible'],valid['diagnostics'])
        self.assertEqual(self.read(key)['events'],first['events'])
        self.assertEqual(valid['events'][:39],saved['events'])
        self.assertNotEqual(valid['delivery_ids'][:39],saved['delivery_ids'])
        self.assertTrue(valid['resumed_card'])
        with core.db() as c:
            self.assertTrue(research.latest(c,key,time.time())['forecast'])
            self.assertEqual(c.execute('select count(*) from sm_publication').fetchone()[0],2)
    def test_exact_finished_recheck(self):
        key=self.card()['id']
        self.poll([self.card()])
        gap=self.card(40)
        del gap['balls'][34]
        self.poll([gap])
        d=self.displaced()
        self.poll([d])
        self.poll([d])
        good=self.read(key)
        done=dict(d,live=False,status='Finished')
        with core.db()as c:
            count=c.execute('select count(*) from sm_publication').fetchone()[0]
            wrong=copy.deepcopy(done)
            wrong['balls'][-1]['id']+=3333
            self.assertFalse(cache.store(c,wrong,time.time(),True)['consistent'])
            repaired=cache.store(c,done,time.time(),True)
            self.assertTrue(repaired['consistent'],repaired['diagnostics'])
            self.assertFalse(repaired['eligible'])
            self.assertEqual(repaired['delivery_ids'],good['delivery_ids'])
            self.assertEqual(repaired['events'],good['events'])
            self.assertEqual(count,c.execute('select count(*) from sm_publication').fetchone()[0])
    def test_replacement_refuses_no_trace_old_ids_and_unproven_changes(self):
        a=self.card(39)
        self.poll([a])
        d=self.displaced()
        self.poll([d])
        self.assertIn('Repeated or out-of-order delivery',self.read(a['id'])['diagnostics'])
        old=copy.deepcopy(d)
        for b in old['balls']:
            if b['id']>10000:b['id']-=10000
        self.poll([old])
        self.assertFalse(self.read(a['id'])['eligible'])
        self.assertFalse(self.read(a['id']).get('replacement_slots'))
        d['balls'][12]['score']['runs']-=1
        d['runs'][0]['score']-=1
        self.poll([d])
        self.assertIn('Repeated or out-of-order delivery',self.read(a['id'])['diagnostics'])
    def test_conflicting_card_does_not_count_as_first_confirmation(self):
        accepted=self.card()
        self.poll([accepted])
        candidate=self.card()
        candidate['balls'][0]['id']+=500
        bad=copy.deepcopy(candidate)
        b=bad['balls'][0]
        bad['batting']=[dict(fixture_id=bad['id'],scoreboard='S1',team_id=b['team_id'],
                             player_id=b['batsman_id'],score=999)]
        self.poll([bad])
        self.assertIn('Batter total disagrees with deliveries',self.read(bad['id'])['diagnostics'])
        self.poll([candidate])
        self.assertFalse(self.read(candidate['id'])['eligible'])
        self.poll([candidate])
        self.assertTrue(self.read(candidate['id'])['eligible'])
