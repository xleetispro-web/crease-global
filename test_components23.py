"""Replay controls cannot edit selected estimates or produce study receipts."""
import copy, unittest, tempfile
from pathlib import Path
from unittest.mock import patch
import components23 as lab, core, ai_health
import test_activation as auth

class ComponentRoute(unittest.TestCase):
    setUp=auth.OwnerSetup.setUp
    send=auth.OwnerSetup.send
    setup_request=auth.OwnerSetup.setup_request
    sign=auth.OwnerSetup.sign
    def test_owner_only(self):
        path='/api/beta'
        q={'op':'components'}
        self.send(q,403,path=path)
        token=self.setup_request(dict(op='add',name='ComponentViewer'),path='/api')['token']
        self.send(q,403,self.sign(token),path=path)
        self.setup_request(q,403,path=path,HTTP_ORIGIN='https://example.org')
        response=self.setup_request(q,path=path)
        self.assertEqual(response['revision'],0)
        self.assertEqual(len(response['names']),5)
        bad=q|dict(revision=0,enabled=[False]*5,weights=[100]*5,review=True)
        self.setup_request(bad,400,path=path)
        updated=self.setup_request(bad|dict(enabled=[True]*5),path=path)
        self.assertEqual(updated['revision'],1)

class Mix(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(core,'DATA',Path(self.enterContext(tempfile.TemporaryDirectory()))))
        self.enterContext(patch("socket.getaddrinfo",side_effect=AssertionError('offline only')))
        core.init()
        self.command=dict(op='components',revision=0,weights=[100,20,40,30,50],
                          enabled=[False,True,True,False,False],review=True)

    def test_revision_and_isolation(self):
        source=ai_health.report()['replay']['review']
        seal=source['seal']
        def snapshot():
            with core.db() as c:
                return [c.execute('select count(*) from '+name).fetchone()[0] for name in
                        ('usage','sm_publication','live_receipts','predictions','sm_shadow')]
        before=snapshot()
        self.assertEqual(lab.report({'op':'components'})['revision'],0)
        response=lab.report(self.command)
        self.assertEqual(response['revision'],1)
        result=response['result']
        self.assertEqual(result['effective'],[0,1/3,2/3,0,0])
        self.assertAlmostEqual(result['estimate'],(result['votes'][1]+2*result['votes'][2])/3)
        self.assertIn('Replay',result['review'])
        self.assertRaises(ValueError,lab.report,self.command)
        other=lab.report(dict(self.command,revision=1,review=False))
        self.assertIsNone(other['result']['review'])
        self.assertEqual(len(other['history']),2)
        self.assertEqual(snapshot(),before)
        self.assertEqual(ai_health.report()['replay']['review']['seal'],seal)
        bad=copy.deepcopy(source)
        bad['proof']['engines'][2]['wicket']=.89
        self.assertRaises(ValueError,lab._compare,bad,self.command)

    def test_invalid_mix(self):
        for extra in [dict(production=True),dict(enabled=[False]*5),dict(weights=[0]*5),dict(weights=[True]*5),
                      dict(review=0),dict(weights=[1001]*5),dict(enabled=[True]*4),dict(revision=-1)]:
            self.assertRaises(ValueError,lab.report,self.command|extra)
