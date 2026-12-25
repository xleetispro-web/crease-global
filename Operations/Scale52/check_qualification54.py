"""Offline-only acceptance and rejection contracts, no client traffic."""
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parent))
from qualify54 import audit, STAGES
from preflight54 import held

def example():
    rows=[dict(scope='offline-test',authenticatedMix=True,sameBuild=True,sameAdmission=True,
               monitored=True,clockSync=True,https=True,approved=True)]
    for stage in STAGES:
        for tick in range(180 if stage==500 else 1):
            rows.append(dict(target=stage,utcSecond=10*len(rows),members=stage//2,guests=stage-stage//2,
                    reads=100,errors=0,switches=2,profileOpens=1,providerCalls=0,bytes=2000,
                    homeReads=20,matchReads=50,insightOpens=3,insightCloses=3,streamUpdates=1,
                    streamReconnects=0,cacheWaitMs=2,tlsMs=15,
                    disconnects=0,connections=stage,hostCpuPct=50,processMiB=300,dbWaitMs=10,
                    queued=0,freeMiB=1024,memoryGrowth=False,saturated=False,backlogGrowth=False,
                    oom=False,crashed=False,customerErrors=False,readMs=[100]*100,lagMs=[140]))
    return rows+[dict(kind='recovery',recovered=True,reconnected=True,accessRevoked=True,staleSuppressed=True)]

class Checks(unittest.TestCase):
    def test_scope(self):
        v=audit(example())
        self.assertEqual((v['scope'],v['stages'][-1]['duration']),('offline-test',1800))
    def test_no_partial(self):
        for i in (0,1,5,-2,-1):
            rows=example()
            rows.pop(i)
            with self.assertRaises(ValueError):audit(rows)
    def test_guards(self):
        for case in [dict(guests=0),dict(freeMiB=1023),dict(oom=True),dict(lagMs=[2001]),
                     dict(readMs=[1001]*100),dict(errors=1,readMs=[100]*99),dict(customerErrors=True),
                     dict(queued=-1),dict(hostCpuPct=float('nan')),dict(profileOpens=0),dict(insightOpens=0),dict(insightCloses=0),dict(streamUpdates=0),dict(connections=0),dict(cacheWaitMs=-1),dict(readMs=[])]:
            rows=example()
            rows[1].update(case)
            with self.assertRaises(ValueError):audit(rows)
    def test_recovery_required(self):
        rows=example()
        rows[-1]['reconnected']=False
        with self.assertRaises(ValueError):audit(rows)
    def test_serial_guard(self):
        a=dict(http=200,ttfb=322,body=1300,total=1924)
        self.assertTrue(held([a]))
        b=dict(http=200,ttfb=250,body=100,total=1100)
        self.assertIsNone(held([b]))
        self.assertTrue(held([b]*3))
        self.assertTrue(held([dict(b,http=429)]))

if __name__=='__main__':unittest.main()

