import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch
import github44 as updater
import test_activation

def next_tag():
    major,minor=map(int,updater.VERSION.split('.'))
    return f'v{major}.{minor+1}'


class OwnerAccess(unittest.TestCase):
    setUp = test_activation.OwnerSetup.setUp
    sign = test_activation.OwnerSetup.sign
    send = test_activation.OwnerSetup.send

    def test_owner_projection(self):
        with patch.object(updater,'CONFIG',self.root/'test-reader.dpapi'):
            updater.save(dict(app={'pem':self.sample},auto=False,schedule=None,events=[]))
            for query in [dict(op='github44',action='status'),dict(op='channels44'),dict(op='gating44')]:
                self.send(query,403,path='/api/beta')
                result=self.send(query,200,self.owner,'/api/beta')
                self.assertNotIn('app',result)
            self.send(dict(op='hold44',channel='weather',hold=True,current='invalid'),
                      400,self.owner,'/api/beta')
            self.send(dict(op='github44',action='install',current='invalid'),
                      400,self.owner,'/api/beta')
            self.assertFalse(updater.BUSY)


class ReleaseReader(unittest.TestCase):
    def test_signed_release_notes(self):
        import prepare44
        digest='1'*64
        route='CreaseBase '+digest+' CreaseGlobal-update.zip'
        notes=prepare44.release_notes('New version',digest)
        self.assertEqual(notes,'New version\n\n'+route+'\n')
        self.assertEqual(prepare44.release_notes(notes,digest),notes)
        for bad in (notes+'\n'+route,notes.replace(digest,'2'*64),notes.replace('update.zip','review.zip')):
            with self.assertRaises(ValueError):prepare44.release_notes(bad,digest)

    def test_owner_check_uses_server_clock(self):
        data=dict(latest='v'+updater.VERSION,checked=900,lastCheckRequest=990,asset=None)
        with patch.object(updater,'config',return_value=data),patch.object(updater.time,'time',return_value=1000):
            self.assertFalse(updater.report()['checkReady'])
            data.update(lastCheckRequest=970)
            self.assertTrue(updater.report()['checkReady'])
            data.update(checked=995)
            self.assertFalse(updater.report()['checkReady'])

    def test_version_gate(self):
        for tag, expected in [('v20.23',False),('v20.24',False),('v20.25',False),('v20.26',False),('v20.27',False),('v20.28',False),('v20.29',False),('v'+updater.VERSION,False),(next_tag(),True)]:
            release=dict(tag_name=tag,draft=False,prerelease=False,assets=[
                dict(name=updater.ASSET,id=1,size=10,digest='sha256:'+'1'*64)])
            with patch.object(updater,'fetch',return_value=json.dumps(release)):
                self.assertEqual(updater.latest('dummy')['compatible'],expected)

    def test_target_selection(self):
        sha='d'*64
        name='CreaseGlobal-update-from-v20.29.zip'
        release=dict(tag_name=next_tag(),draft=False,prerelease=False,
                     body='CreaseBase '+sha+' '+name,
                     assets=[dict(name=name,id=10,size=20,digest='sha256:'+'2'*64)])
        with patch.object(updater,'fetch',return_value=json.dumps(release)),patch.object(updater.rel,'current',return_value=sha):
            self.assertTrue(updater.latest(None)['compatible'])
        with patch.object(updater,'fetch',return_value=json.dumps(release)),patch.object(updater.rel,'current',return_value='f'*64):
            self.assertFalse(updater.latest(None)['compatible'])

    def test_bad_packages(self):
        for name in ('../escape.py','version44.py'):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as d:
                buf=io.BytesIO()
                with zipfile.ZipFile(buf,'w') as archive:
                    archive.writestr(name,"VERSION = '20.25'")
                    archive.writestr('SIGNED40.json',json.dumps(dict(tree='a'*40,key='00'*32)))
                with self.assertRaises(ValueError):
                    updater.stage(Path(d),buf.getvalue(),'v20.25')
                self.assertEqual(list(Path(d).iterdir()),[])

    def test_approval_is_bound_to_digest(self):
        data=dict(latest='v20.25',compatible=True,asset=[1,10,'a'*64],schedule=None)
        with patch.object(updater,'config',return_value=data),self.assertRaises(ValueError):
            updater.command(dict(action='install',tag='v20.25',digest='b'*64))

    def test_expired_download_renews_once(self):
        import hashlib
        import urllib.error
        data=dict(app={},events=[])
        asset=[1,3,hashlib.sha256(b'zip').hexdigest()]
        info=dict(latest='v20.25',compatible=True,asset=asset)
        expired=urllib.error.HTTPError('https://api.github.com',401,'Expired',{},None)
        with patch.object(updater,'config',return_value=data),patch.object(updater,'save'), \
                patch.object(updater,'installation_token',side_effect=['first','second']), \
                patch.object(updater,'latest',return_value=info), \
                patch.object(updater,'fetch',side_effect=[expired,b'zip']) as fetch, \
                patch.object(updater.rel,'state',return_value={}), \
                patch.object(updater,'stage',side_effect=ValueError) as stage, \
                patch.object(updater.rel,'request') as request:
            updater.run(['v20.25',asset])
            self.assertEqual([x.args[0] for x in fetch.call_args_list],[None,'first'])
            stage.assert_called_once()
            request.assert_not_called()

    def test_persistent_holds(self):
        import channels44 as channels
        with tempfile.TemporaryDirectory() as folder,patch.object(channels.core,'DATA',Path(folder)):
            self.assertTrue(channels.paused('gating44'))
            for value in (True,False):
                channels.control(dict(op='hold44',channel='weather',hold=value))
                self.assertEqual(channels.paused('weather'),value)
            self.assertEqual(len(channels.settings()['history']),2)
            with self.assertRaises(ValueError):
                channels.control(dict(op='hold44',channel='service',hold=True))

    def test_shadow_cohort_isolation(self):
        import gating44
        context=dict(cohort=['ODI','female','middle'],names=['a','b'],features={'dot':0.25})
        prior=[(dict(context,votes=[0.1,0.8]),i%2) for i in range(9)]
        result=gating44.estimate(context,[0.1,0.8],prior)
        self.assertAlmostEqual(sum(result['weights']),1)
        self.assertAlmostEqual(sum(result['contributions']),result['probability'])
        context['cohort']=['T20','female','middle']
        self.assertNotIn('weights',gating44.estimate(context,[0.1,0.8],prior))
