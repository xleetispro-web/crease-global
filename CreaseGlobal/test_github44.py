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
