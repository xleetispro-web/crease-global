import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch
import github44 as updater


class ReleaseReader(unittest.TestCase):
    def test_version_gate(self):
        for tag, expected in [('v20.23',False),('v20.24',False),('v20.25',True)]:
            release=dict(tag_name=tag,draft=False,prerelease=False,assets=[
                dict(name=updater.ASSET,id=1,size=10,digest='sha256:'+'1'*64)])
            with patch.object(updater,'fetch',return_value=json.dumps(release)):
                self.assertEqual(updater.latest('dummy')['compatible'],expected)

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
            self.assertEqual([x.args[0] for x in fetch.call_args_list],['first','second'])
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
