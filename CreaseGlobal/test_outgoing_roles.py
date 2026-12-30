"""A dismissed player's ID can survive in the roles of the very next push."""
import unittest
import test_hooks72, rz_live66 as live, rz_collector66 as col, rz_push72 as hooks, roanuz66 as r

class Roles(unittest.TestCase):
    setUp=test_hooks72.Hooks.setUp
    sample_pull=test_hooks72.Hooks.sample_pull
    send=test_hooks72.Hooks.send
    subscribe=test_hooks72.Hooks.subscribe

    def accept(self,out='A',striker='A'):
        self.d['players']['D']=dict(player=dict(key='D',name='D'))
        play=self.d['play']
        play['live']['striker_key']=striker
        play['innings']['a_1']['wickets']=1
        play['overs_per_innings']=[20,0]
        b=play['related_balls']['e11']
        b['team_score']['is_wicket']=True
        b['wicket']=dict(player_key=out,wicket_type='run_out')
        self.assertEqual(self.send(),200)
        self.assertTrue(hooks.apply_one(self.c,self.s,self.t+1))
        self.ident=col.ev.ident('abc')
        return self.card()

    def card(self):
        return live.detail(self.c,self.s,self.ident,self.t+2)['match']

    def test_striker_before_and_after_inference(self):
        first=self.accept()
        self.assertIsNotNone(r.get(self.c,'complete:abc'))
        live.infer(self.c,'abc')
        self.assertEqual(r.get(self.c,'view:'+self.ident)['withheldRoles'],['striker'])
        for x in (first,self.card()):
            self.assertTrue(x['last52']['wicket'])
            self.assertEqual(x['last52']['batter'],'A')
            self.assertEqual(x['currentRoles66'],dict(non_striker='B',bowler='C'))
            for key in ('crease64','duel64','direct71','comparison74'):self.assertNotIn(key,x)
            self.assertNotIn('striker',x.get('active69',{}))
            self.assertEqual(x['periods'][0]['wickets'],1)

    def test_partner_run_out(self):
        self.assertEqual(self.accept('B')['currentRoles66'],dict(striker='A',bowler='C'))

    def test_replacement(self):
        self.assertEqual(self.accept('A','D')['currentRoles66'],dict(striker='D',non_striker='B',bowler='C'))

    def test_unknown_dismissal(self):
        self.assertEqual(self.accept(None)['currentRoles66'],dict(bowler='C'))

    def test_correction_does_not_poison_striker(self):
        m=dict(last='x',striker='A',partner='B')
        ball=dict(id='x',wicket=True,dismissed='A',batter='A',partner='B')
        self.assertEqual(live.unconfirmed_roles(m,[ball]),['striker'])
        self.assertEqual(live.unconfirmed_roles(m,[dict(ball,wicket=False)]),[])
        self.assertEqual(live.unconfirmed_roles(dict(m,last='y'),[ball]),[])
