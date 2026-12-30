"""Scheduling and filtering are independent of commercial fixture grants."""
import unittest,contextlib,time
from unittest.mock import patch
import guest44 as g,rz_live66 as live,roanuz66 as r,test_hooks72 as hooks

class Calendar(unittest.TestCase):
    setUp=hooks.Hooks.setUp
    subscribe=hooks.Hooks.subscribe
    sample_pull=hooks.Hooks.sample_pull
    def test_near_starts_reach_home_across_tiers(self):
        for tier in [1,2,3,4]:
            cards={str(i):dict(priority78=0,id=str(i),status='Upcoming',start=self.t+86400+i,teams=['City','Regional']) for i in range(50)}
            cards['5'].update(start=self.t+3300,priority78=tier)
            cards['45'].update(start=self.t+600,priority78=tier)
            data=g._select(cards,'',True,self.t)
            self.assertEqual([v['id'] for v in data['sections']['Upcoming']['items'][:2]],['45','5'])
            self.assertEqual(data['sections']['Upcoming']['count'],50)
    def test_signed_policy_list_filters_and_separate_archive(self):
        d=dict(self.d,status='not_started',start_at=self.t+1200,play_status='scheduled')
        d['play']=None
        m=live.ev.summary(d)
        m.update(status='Upcoming',received=self.t,teams=['City Women','District Women'],gender='female')
        s=dict(self.s,forecast=False,host='viewer.example.org',display=True,saved=self.t)
        with self.c:r.put(self.c,'fixture:'+m['id'],m,self.t+1800)
        policy=dict(guests=True,primary=s['host'],until=self.t+3600,maintenance=False,online=True,fixtures=False)
        old=dict(openData=True)
        with patch.object(g,'_reader',side_effect=lambda:contextlib.nullcontext(self.c)),patch.object(r,'scope',return_value=s),patch.object(g,'_existing66',return_value=old):
            for q in ['team=City','division=female','Upcoming=1','days=today&zone='+str(int(self.t)-1800)+':'+str(int(self.t)+84600)]:
                a=g.read(policy,None,q,self.t)
                self.assertEqual([x['id']for x in a['sections']['Upcoming']['items']],[m['id']])
            self.assertEqual(g.read(policy,None,'team=unknown',self.t)['sections']['Upcoming']['count'],0)
            self.assertIs(g.read(policy,None,'archive=1&team=City',self.t),old)
            for changes in [dict(guests=False),dict(maintenance=True),dict(primary='example.org'),dict(online=False),dict(until=self.t-1)]:
                self.assertIs(g.read(dict(policy,**changes),None,'team=City',self.t),old)
