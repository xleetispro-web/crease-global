import unittest,tempfile,sqlite3,hashlib
from pathlib import Path
from unittest.mock import patch
import core,integrity,upgrade05,backup,tls_settings

class Migration(unittest.TestCase):
    def test_profile_copy_and_review_lock(self):
        import json
        root=Path(self.enterContext(tempfile.TemporaryDirectory()))
        old=root/'original';new=root/'fresh';new.mkdir()
        with patch.object(core,'DATA',old/'private'):
            core.init()
            with core.db() as c:
                core.action(c,dict(role='owner',name='Owner'),dict(panel='Forecasts'))
                c.execute("update settings set value=12 where key='daily_requests'")
                c.execute('drop table condition_journal')
                c.execute('drop table ground_observations')
                head=integrity.verify(c)
            f=core.DATA/'crease.db'
            pin=hashlib.sha256(f.read_bytes()).hexdigest()
            self.assertEqual(upgrade05.duplicate(old,new),head)
            self.assertEqual(hashlib.sha256(f.read_bytes()).hexdigest(),pin)
            self.assertEqual(backup.validate(new/'private'),head)
            self.assertTrue((new/'private'/tls_settings.REVIEW).is_file())
            with self.assertRaises(ValueError):upgrade05.duplicate(old,new)
        with patch.object(core,'DATA',new/'private'):
            with core.db() as c:
                self.assertEqual(c.execute('select count(*) from ground_observations').fetchone()[0],0)
                self.assertEqual(c.execute("select value from settings where key='daily_requests'").fetchone()[0],0)
                self.assertEqual(c.execute('select count(*) from predictions').fetchone()[0],1)
