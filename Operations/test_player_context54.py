"""No network, archives or training runs. Synthetic equal-score and time boundaries."""
import sys,unittest
from collections import Counter
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
import player_context54 as code
from unittest.mock import patch

class Supplement(unittest.TestCase):
    def test_tied_minimum(self):
        stats={k:Counter(balls=b,runs=r)for k,b,r in [('a',29,120),('b',31,80),('c',30,80),('d',35,71)]}
        values=code.ladder(stats,'runs','balls',30)
        self.assertEqual(values,{'b':[1,3,80,31],'c':[1,3,80,30],'d':[3,3,71,35]})
    def test_same_fixture_different_order(self):
        a=code.fixture('2025-11-01','a','b','The Gabba','BBL')
        b=code.fixture('2025-11-01','b','a','Brisbane Cricket Ground','BBL')
        self.assertEqual(a,b)
        self.assertNotEqual(a,code.fixture('2025-11-02','b','a','Brisbane Cricket Ground','BBL'))
    def test_ground_excludes_same_day_delayed_and_other_league(self):
        rows={};stats=[]
        for i in range(35):
            day='2026-01-01' if i==34 else '2025-12-02'
            seen='2026-01-01' if i in (32,34) else '2025-12-03'
            label='B' if i==33 else 'A'
            rows[str(i)]=[day,seen,'T20','male','Domestic',label,'25','venue' if i<6 or i>=32 else 'other','v','code',day]
            stats.append((str(i),dict(innings=[dict(legal=120,score=100 if i<32 else 999)])))
        class Memory:
            def execute(self,_):return stats
        with patch.object(code.archive29,'unpack',lambda x:x):
            result=code.context(rows,Memory())
        self.assertEqual(result,{'34':[32,5,6,5]})
