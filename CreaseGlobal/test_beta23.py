import unittest,time,concurrent.futures,secrets,os
from unittest.mock import patch
import beta23,server,core,test_activation
class TestBeta(unittest.TestCase):
    sign=test_activation.OwnerSetup.sign
    send=test_activation.OwnerSetup.send
    def setUp(self):
        test_activation.OwnerSetup.setUp(self)
        beta23.attempts.clear()
        self.email='beta-test@example.invalid'
        self.password=secrets.token_urlsafe(24)
        self.signup=dict(op='signup',email=self.email,name='Beta Test',password=self.password,code='')
        self.login=dict(op='login',email=self.email,password=self.password)
    def beta(self,q,status=200,user=''):
        return self.send(q,status,user,path='/api/beta')
    def ownerop(self,op,**kw):return self.beta(dict(op=op,**kw),user=self.owner)
    def signin(self):
        self.beta(self.login)
        return self.headers['Set-Cookie'].split(';')[0]
    def test_lifecycle(self):
        self.beta(self.signup|dict(role='owner'),400)
        self.beta(self.signup|dict(password='weak'),400)
        self.send(self.signup,403,path='/api/beta',HTTP_ORIGIN='https://example.invalid')
        self.beta(self.signup)
        self.beta(self.login,400)
        r=self.ownerop('users')['users'][0]
        self.assertEqual(r['state'],'Pending')
        self.ownerop('approve',id=r['id'])
        u=self.signin()
        self.assertNotIn('owner',self.send(dict(op='home'),200,u,'/api'))
        self.beta(dict(op='users'),403,u)
        self.beta(dict(op='profile',id=3),200,u)
        for path in ['/api/activation','/api','/api/matches']:
            self.send(dict(action='matchCentre'),403,u,path)
        replay=dict(action='reviewCase',sample='early')
        self.send(replay,403,u,'/api/matches')
        self.ownerop('suspend',id=r['id'])
        self.send(replay,401,u,'/api/matches')
        self.beta(self.login,400)
        self.ownerop('restore',id=r['id'])
        self.send(replay,401,u,'/api/matches')
        u=self.signin()
        self.ownerop('revoke',id=r['id'])
        self.send(replay,401,u,'/api/matches')
        u=self.signin()
        new=secrets.token_urlsafe(32)
        self.beta(dict(op='change',current='incorrect',password=new),400,u)
        self.beta(dict(op='change',current=self.password,password=new),200,u)
        self.send(replay,401,u,'/api/matches')
        self.beta(self.login,400)
        self.login.update(password=new)
        u=self.signin()
        code=self.ownerop('recover',id=r['id'])['token']
        reset=dict(op='reset',email=self.email,password=self.password,code=code)
        self.beta(reset)
        self.beta(reset,400)
        self.send(replay,401,u,'/api/matches')
        self.login.update(password=self.password)
        u=self.signin()
        self.beta(dict(op='delete',current=self.password),200,u)
        self.ownerop('erase',id=r['id'])
        self.assertFalse(self.ownerop('users')['users'])
        self.send(replay,401,u,'/api/matches')
    def test_invite(self):
        self.ownerop('policy',capacity=1,auto=True,live=False,weather=False,experimental=False,confirm=True)
        code=self.ownerop('invite',email=self.email)['token']
        self.beta(self.signup|dict(code=code,email='other@example.invalid'),400)
        self.beta(self.signup|dict(code=code))
        self.signin()
        self.beta(self.signup|dict(code=code),400)
        other='other@example.invalid'
        self.beta(self.signup|dict(email=other))
        self.beta(dict(op='approve',id=2),400,self.owner)
        self.assertEqual(len(self.ownerop('users')['users']),2)
        with core.db() as c:
            self.assertNotIn(self.password,str(list(map(tuple,c.execute('select * from beta_accounts')))))
        self.beta(dict(op='components'),403)
        self.beta(dict(op='pitch'),403)
    def test_external(self):
        site={'capacity':8,'registration':False}
        self.enterContext(patch('hosting44.access',return_value=site))
        import tls_settings as tls,beta_edge
        g=tls.Gateway({'beta':{'host':'beta.example.invalid'}})
        with self.assertRaises(ValueError):beta_edge.host('unsafe.example/path')
        with patch.object(server,'gateway',g),patch('launch43.profile',return_value=dict(limit=8,mode='beta',contact='test@example.invalid')):
            config=dict(HTTP_HOST=g.beta_host,HTTP_ORIGIN='https://'+g.beta_host,REMOTE_ADDR='127.0.0.1',HTTP_X_CREASE_PEER='192.0.2.9')
            self.send(dict(op='users'),403,path='/api/beta',**config)
            config['HTTP_X_CREASE_GATEWAY']=g._proof
            self.send(self.signup,403,path='/api/beta',**config)
            site['registration']=True
            self.send(self.signup,200,path='/api/beta',**config)
            self.send(dict(op='home'),403,path='/api/owner-password',**config)
            secured=self.owner.replace('crease_control=','__Host-crease=')
            self.send(dict(op='users'),403,secured,path='/api/beta',**config)
            self.send(dict(op='home'),403,secured,path='/api',**config)
            self.send(dict(op='home'),403,path='/api',**(config|{'HTTP_ORIGIN':'https://wrong.example'}))
            self.send(dict(op='login'),403,path='/api',**(config|{'HTTP_AUTHORIZATION':'Bearer denied'}))
    def test_limit(self):
        with patch.object(beta23,'right',return_value=False):
            for _ in range(3):self.beta(self.login,400)
            self.beta(self.login,429)
