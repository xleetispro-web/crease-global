"""All checks here use invented records. No real accuracy or permission claims."""
from datetime import datetime,timezone
import unittest
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import feature_proof54 as study

class Future(unittest.TestCase):
    def setUp(self):
        self.book={'firstSeen':'2026-12-25T12:00:00Z','players':{'b':dict(style='Q7440678',lastRevision='2025-01-01')}}
        self.grants={}
        self.rows=dict(sources=self.grants,players={},matches={'m':[]})
    def add(self,kind,**values):
        self.grants[kind]={'from':'2025-01-01T00:00Z','until':'2028-01-01T00:00Z','reference':'unit test','kind':kind,
            'retain':True,'training':True,'display':False}
        return dict(type=kind,source=kind,confirmed=True,receipt='a'*64,published='2026-01-15T00:00Z',seen='2026-01-16T00:00Z',
            **values)
    def sample(self):
        return study.data_features({'authorized':self.rows},self.book,['T20','female','International'],'m','v',
            '2026-04-01','a','b',datetime(2026,12,25,tzinfo=timezone.utc))
    def test_asof(self):
        self.assertFalse(any(self.sample().values()))
        self.assertIsNone(study.classify(self.book,'b','2026-12-25'))
        self.assertEqual(study.classify(self.book,'b','2026-12-26'),'pace')
        for k,p in [('Batting','a'),('Bowling','b')]:
            self.rows['players'][p]=[self.add('ICC',category=k,player=p,format='T20',gender='female',scope='International',rating=650,rank=15)]
        self.assertEqual(self.sample()['iccRanks'],(.65,.65))
        self.grants['ICC']['training']=False
        self.assertIsNone(self.sample()['iccRanks'])
        self.grants['ICC']['training']=True
        self.rows['players']['a'][0].update(seen='2026-04-01T00:00Z')
        self.assertIsNone(self.sample()['iccRanks'])
    def test_conditions(self):
        r=self.add('Weather',match='m',venue='v',matchDay='2026-04-01',forecast=True,
            validFrom='2026-04-01T11:00Z',validTo='2026-04-01T12:00Z',scheduledStart='2026-04-01T11:02Z',
            humidity=91,temperature=22,dewPoint=21,rain=80)
        rows=self.rows['matches']['m']
        rows.extend([r,self.add('Light',match='m',venue='v',value='Night'),self.add('Pitch',match='m',venue='v',value='Dry')])
        self.assertEqual(self.sample()['weather'],(.1,.05,.91,.8))
        self.assertTrue(self.sample()['pitch']);self.assertTrue(self.sample()['light'])
        rows.append(r|dict(rain=20))
        self.assertIsNone(self.sample()['weather'])
        rows.pop();r.update(venue='wrong')
        self.assertIsNone(self.sample()['weather'])
        r.update(venue='v',forecast=False)
        self.assertIsNone(self.sample()['weather'])
    def test_aligned_paired_fit(self):
        parts={f:[(i,.1,(float(i%2),),int(i%4==0)) for i in range(n)] for f,(n,m) in study.protocol.PROTOCOL['minimum'].items()}
        full=study.experiment(parts)
        self.assertEqual(full['test']['events'],len(parts['test']))
        self.assertEqual(full['weight'],0)
        parts['calibration'].pop()
        self.assertEqual(study.experiment(parts)['shortFolds'],['calibration'])
if __name__=='__main__':unittest.main()
