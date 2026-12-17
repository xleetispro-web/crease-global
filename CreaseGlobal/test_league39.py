"""Independent, local Worker 14 checks with no network or private data dependency."""
import json
from contextlib import closing
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import core,archive29 as ar,memory37 as m,league39 as l


class League(unittest.TestCase):
    def setUp(self):
        root=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(core,'DATA',root))
        self.c=self.enterContext(closing(m.open_db()))
        l.init(self.c)
        self.day='2023-11-12'

    def add(self,game='g1',day=None,season='2023/24',site='Park',league='Cup',version=None,
            gender='male',format='T20',bat=2,revision=False,missing=False,partial=False,declared=False):
        # Two fully synthetic innings, including a wide before the opening restriction ends.
        day=day or self.day
        unit=5 if format=='Hundred' else 6
        sets=20 if format in ('Hundred','T20') else 50
        info=dict(balls_per_over=unit,gender=gender,season=season,dates=[day],
                  event=dict(name=league),outcome=dict(winner='Home'))
        long=format=='Test'
        if long:info['outcome']=dict(result='draw')
        else:info['overs']=sets
        raw=[];summary=[]
        def ball(r):return ['a','p','z',1,r,r,0,0,'',None,int(r in (4,6))]
        for index,side in enumerate(('Home','Away')):
            n=sets-1 if partial else sets
            balls=[['a','p','z',0,0,1,1,0,'',None,0]]+[ball(bat if index==0 else 1)]*(n*unit)
            overs=[dict(over=i,deliveries=[{}]*(unit+int(i==0))) for i in range(n)]
            frame=dict(team=side,overs=overs)
            if not long and not missing:
                # A deliberately non-standard opening to catch hardcoded six-over assumptions.
                frame['powerplays']=[{'type':'mandatory','from':'0.1','to':f'3.{unit}'}]
                if index==1:frame['target']=dict(overs=sets,runs=summary[0][1]+1-int(revision))
            if index==0 and declared:frame['declared']=True
            raw.append(frame)
            summary.append([side,sum(b[5] for b in balls),n*unit,0,balls])
        row=dict(game=game,sha='b'*64,day=day,end=day,cohort=format+'/'+gender,
                 ground=site,competition=league,attempts=sum(len(x[4]) for x in summary))
        c=self.c
        with c,patch.object(l,'_source',return_value=dict(innings=raw,info=info)):
            m.incoming(c,row,ar.pack(summary),{},'fixture',version or game)
            book=c.execute('select * from books where version=?',(version or game,)).fetchone()
            l.ingest(c,book,m.decoded(book))
            self.assertEqual(l.ingest(c,book,m.decoded(book)),0)
            return book['id']

    def test_attempt_spans(self):
        i=self.add(format='Hundred')
        spans=l.rules(self.c,i)
        self.assertEqual((spans['unit'],spans['limit'],spans['spans'][0]),(5,100,[[1,21]]))
        phases={r['phase']:r for r in l.report(self.c,{})['phases'] if r['inning']==1}
        self.assertEqual((phases['powerplay']['attempts'],phases['powerplay']['legal']),(21,20))
        self.assertEqual(phases['death']['legal'],20)
        self.assertEqual(sum(r['runs'] for k,r in phases.items() if k!='all'),phases['all']['runs'])
        self.assertEqual(l._spans(dict(overs=[dict(over=4,deliveries=[{}]*10)],
             powerplays=[{'from':'4.1','to':'4.10'}])),[[1,10]])
        self.assertEqual(l._spans(dict(overs=[dict(over=4,deliveries=[{}]*10)],
             powerplays=[{'from':'4.1','to':'4.1'}])),[None])

    def test_ambiguous_repair_rollback(self):
        import signals39
        c=self.c;i=self.add()
        signals39.init(c)
        book=c.execute('select * from books where id=?',(i,)).fetchone()
        data=l.rules(c,i)
        data['powerplays'][0][0]['to']='3.1'
        with c:
            c.execute('update league39 set rules=?,revision=? where id=?',
                      (json.dumps(data,separators=(',',':')),l.REV,i))
            signals39.ingest(c,book,m.decoded(book))
        def get():
            return [tuple(r) for r in c.execute("select * from phases39 where phase='all'")]
        before=get()
        self.enterContext(patch.object(l,'sources',l.nullcontext))
        self.enterContext(patch.object(l,'_source',return_value={'innings':[{},{}]}))
        self.enterContext(patch.object(l,'_spans',return_value=[None]))
        with self.assertRaises(ValueError),patch.object(signals39,'ingest',side_effect=ValueError('interrupted')),c:
            l.refresh(c)
        self.assertEqual(l.rules(c,i),data)
        self.assertIsNone(m.state(c,'spans39'))
        with c:l.refresh(c)
        self.assertEqual(m.state(c,'spans39')['signals'],1)
        self.assertEqual(before,get())
        self.assertEqual(l.rules(c,i)['spans'],[[None],[None]])
        self.assertEqual(l.refresh(c),0)

    def test_revised_and_incomplete(self):
        i=self.add(revision=True)
        self.assertTrue(l.rules(self.c,i)['revised'])
        self.add('g2',partial=True)
        self.assertEqual(l.report(self.c,{})['counts']['eligible'],0)
        self.assertEqual([tuple(v) for v in self.c.execute('select target,chased from league39')],[(None,None)]*2)

    def test_missing_fields(self):
        i=self.add(missing=True,season=None)
        self.assertEqual(l.rules(self.c,i)['powerplays'],[[],[]])
        self.assertEqual(l.report(self.c,{})['seasons'],[])
        self.assertEqual(self.c.execute("select count(*) from phases39 where phase='powerplay'").fetchone()[0],0)
        self.assertEqual(self.c.execute('select target from league39').fetchone()[0],242)

    def test_test_innings(self):
        self.add(format='Test',declared=True)
        r=l.report(self.c,{})
        self.assertTrue(all(p['phase'] in ('new','set','long','all') for p in r['phases']))
        self.assertEqual(r['windows'][0]['first']['n'],1)
        self.assertEqual(r['windows'][0]['second']['n'],0)
        self.assertIsNone(r['windows'][0]['chaseRate'])

    def test_corrections_filters_and_calendar(self):
        self.add('old','2021-11-12','2021/22',bat=3)
        self.add('too-old','2021-11-11','2021/22',bat=4)
        self.add('yesterday','2022-11-12','2022/23')
        self.add('x')
        self.add('x',version='revised',bat=4)
        self.add('other-ground',site='Away')
        self.add('other-cup',league='Shield')
        self.add('other-format',gender='female')
        self.add('future','2024-11-19','2024/25',bat=6)
        r=l.report(self.c,dict(format='T20/male',league='Cup',site=m.ground('Park'),season='2023/24'))
        self.assertEqual(r['windows'][0]['first']['mean'],481)
        self.assertEqual([v['games']for v in r['windows']],[1,1,2,3,4,4])
        self.assertEqual(r['windows'][0]['chaseRate'],0)
        self.assertEqual(r['targets'][0]['games'],1)
        self.assertEqual(r['trends'][0]['state'],'Sparse')
        self.assertEqual(r['rules']['unconfirmed'][1],'bowling allowance')
        self.assertEqual(l._years('2024-02-29',2),'2022-02-28')
        self.assertEqual(len(r['sites']),2)
        self.assertEqual(r['styles']['pace']['observed'],0)
        # 9 immutable revisions, 8 active games.
        self.assertEqual(l.report(self.c,dict(league="' or 1=1;--"))['counts']['eligible'],8)

    def test_observation_scope(self):
        self.add()
        c=self.c
        def add(n,t,good):
            permit=m.grant(c,'test','local',dict(retain=True,train=good),None if good else 1)
            c.execute("""insert into facts(proof,version,inning,j,kind,permit,features)
                    values(?,'g1',1,?,'commentary',?,?)""",(f'{n}/{t}',n,permit,json.dumps(dict(literal=[t]))))
        with c:
            add(1,'style/pace',True)
            add(2,'style/pace',True)
            add(2,'style/medium pace',True)
            add(3,'style/leg spin',False)
            add(4,'style/leg spin',True)
            add(4,'style/pace',True)
        r=l.report(c,{})['styles']
        self.assertEqual(r['pace']['observed'],2)
        self.assertEqual(r['pace']['runsPerBall'],3)
        self.assertEqual(r['spin']['observed'],0)

    def test_daily_refresh(self):
        self.add()
        with self.c:
            self.assertEqual(l.refresh(self.c),1)
            self.assertEqual(l.refresh(self.c),0)
        self.add('x')
        with self.c:
            self.assertEqual(l.refresh(self.c),1)
            self.assertEqual(self.c.execute('select games from league_trends39').fetchone()[0],2)
            self.c.execute("delete from current37 where game='x'")
            self.c.execute("insert into revisions(stamp,game,before,reason) values(0,'x',2,'withdrawal')")
            l.refresh(self.c)
            self.assertEqual(self.c.execute('select games from league_trends39').fetchone()[0],1)

    def test_trend(self):
        def build(n):return [dict(runs=n+i,attempts=100,legal=100,wickets=2,dots=9,boundaries=10,finished=1)
                             for i in range(12)]
        self.assertEqual(l._trends(build(130),build(100))[0]['state'],'Increase')
        self.assertEqual(l._trends(build(100),build(100))[0]['state'],'Unclear')
