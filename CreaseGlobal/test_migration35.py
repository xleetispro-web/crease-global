"""Exercise the schema fingerprint checked by the v20.33 supervisor after worker startup."""
import json,sqlite3,tempfile,unittest
from pathlib import Path
from contextlib import closing
import major_schedule,major_live,release31

class Contract(unittest.TestCase):
    def test_receiver_and_scheduler(self):
        tables=release31.migration(json.loads(Path(__file__).with_name('release40.json').read_bytes()))
        for older in [False,True]:
            with self.subTest(previous_rollback=older),tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp)
                (root/'private').mkdir()
                db=root/'private/crease.db'
                with closing(sqlite3.connect(db)) as c,c:
                    c.execute('create table users(role text)')
                    c.execute("insert into users values('owner')")
                    major_live.setup(c)
                    major_schedule.init(c)
                    c.execute("drop table cg_ext_collection35")
                    c.execute("drop table cg_ext_removed35")
                    if older:
                        c.execute('create table pacing34(id integer primary key,pages int)')
                        c.execute('insert into pacing34 values(1,3)')
                        c.execute('create table removed34(pin text primary key, binding text not null)')
                        c.execute("insert into removed34 values('example','test')")
                before=release31.tablecheck(root)
                release31.migrate(root,tables,True)
                self.assertEqual(before,release31.tablecheck(root))
                release31.migrate(root,tables)
                expected=release31.tablecheck(root)
                with closing(sqlite3.connect(db)) as c,c:
                    major_schedule.init(c)
                    self.assertEqual(c.execute('select v_pages from cg_ext_collection35').fetchone()[0],3 if older else 1)
                    self.assertEqual(c.execute('select count(*) from cg_ext_removed35').fetchone()[0],int(older))
                    c.execute('delete from cg_ext_removed35')
                    major_schedule.init(c)
                    self.assertFalse(c.execute('select * from cg_ext_removed35').fetchall())
                self.assertEqual(expected,release31.tablecheck(root))
                release31.migrate(root,tables)
                self.assertEqual(expected,release31.tablecheck(root))
