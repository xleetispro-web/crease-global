"""Temporary profiles, local archive and explicit synthetic cutoff controls only."""
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
import core,world
import quality_venues as v


# Existing reviewed Sportmonks tuples are used for compatibility, not new API requests.
MUMBAI=dict(venue_id=46,venue='Wankhede Stadium',city='Mumbai',country_id=153732,
            country='India',date='2026-12-16',format='T20',gender='male',source='Sportmonks')
DOMINICA=dict(MUMBAI,venue_id=116,venue='Windsor Park',city='Roseau',country_id=380155,
              country='Dominica',gender='female',format='ODI')
LONDON=dict(MUMBAI,venue_id=34,venue="Lord's",city='London',country_id=462,country='England',format='Hundred')


def row(f):
    return dict(id=f['venue_id'],name=f['venue'],city=f['city'],country_id=f['country_id'],country=f['country'])


class VenueEvidence(unittest.TestCase):
    def setUp(self):
        d=self.enterContext(tempfile.TemporaryDirectory())
        self.path=Path(d)
        self.enterContext(patch.object(core,'DATA',self.path))
        self.enterContext(patch('socket.getaddrinfo',side_effect=AssertionError('Offline tests')))
        self.addCleanup(v._read.cache_clear)
        self.addCleanup(v._frozen.cache_clear)
        self.rows=list(map(row,(MUMBAI,DOMINICA,LONDON)))

    def test_retain_prior_reviews_and_install_once(self):
        old=v.resolve(MUMBAI)
        self.assertEqual(old['vid'],'9e236baa')
        report=v.install(self.rows,self.path)
        self.assertEqual(report['matched'],3)
        self.assertEqual(v.resolve(MUMBAI),old)
        self.assertEqual(v.install(self.rows,self.path),report)
        item=self.path/v.FILENAME
        original=item.read_bytes()
        self.assertNotIn(b'country_id',original)
        self.assertNotIn(b'country_id',str(v.summary(MUMBAI)).encode())
        self.assertNotIn(b'153732',original)
        with self.assertRaises(ValueError):v.install(self.rows[:1],self.path)
        self.assertEqual(original,item.read_bytes())
        with self.assertRaises(ValueError):v.install([],self.path)
        self.assertEqual(v.resolve(LONDON)['country'],'United Kingdom')

    def test_no_name_only_or_country_city_id_only(self):
        v.install(self.rows,self.path)
        for modification in (dict(source='Other'),dict(venue_id=True),dict(country_id=True),dict(city=''),
                             dict(city='Pune'),dict(venue='Wankhede Stadium No 2'),dict(venue_id=92),
                             dict(venue=''),dict(country_id=462),dict(country='Other'),dict(city=None)):
            r=v.summary(dict(MUMBAI,**modification))
            self.assertEqual(r['status'],'unresolved',modification)
            self.assertIsNone(r['summary'])
        self.assertEqual(v.resolve(dict(MUMBAI,venue=' WANKHEDE  STADIUM '))['status'],'matched')

    def test_fail_closed_corrupted_or_ambiguous_registry(self):
        v.install(self.rows,self.path)
        path=self.path/v.FILENAME
        self.assertEqual(v.resolve(MUMBAI)['status'],'matched')
        path.write_text('{}',encoding='utf-8')
        self.assertEqual(v.resolve(MUMBAI)['status'],'unresolved')
        path.write_text('invalid json',encoding='utf-8')
        self.assertIsNone(v.summary(MUMBAI)['summary'])
        synthetic=row(MUMBAI)
        ref=('1234abcd','Wankhede Stadium, Mumbai','Mumbai','India')
        other=('1234abce',*ref[1:])
        self.assertFalse(v._candidates([synthetic],[ref,other]))
        self.assertFalse(v._candidates([synthetic,dict(synthetic,id=99)],[ref]))
        self.assertFalse(v._candidates([synthetic,dict(synthetic,city='Pune')],[ref]))
        self.assertFalse(v._candidates([synthetic,dict(synthetic,id=99,country='Other')],[ref]))
        self.assertFalse(v._candidates([synthetic],[('1234abcd','Wankhede Stadium, Field 2, Mumbai','Mumbai','India')]))
        self.assertFalse(v._candidates([synthetic],[('1234abcd','Wankhede Stadium','Sydney','Australia')]))

    def test_no_history_never_borrows_across_format_or_division(self):
        y=v.summary(DOMINICA)
        self.assertEqual(y['status'],'matched')
        self.assertEqual(y['n'],0)
        self.assertIsNone(y['summary'])
        self.assertIsNone(y['first_total'])
        self.assertIn('No qualifying',y['reason'])
        men=v.summary(dict(DOMINICA,gender='male',format='T20'))
        self.assertEqual(men['n'],2)
        self.assertTrue(men['sparse'])
        self.assertIn('sparse',men['summary'])
        self.assertIsNone(men['first_total']['q25'])
        self.assertEqual(v.summary(dict(MUMBAI,gender='female'))['n'],5)
        self.assertEqual(v.summary(dict(MUMBAI,format='ODI',gender='female'))['n'],6)

    def test_frozen_reference_score_and_pace_units(self):
        t=v.summary(MUMBAI)
        self.assertEqual((t['n'],t['chases'],t['unit']),(190,109,6))
        self.assertFalse(t['sparse'])
        self.assertEqual(t['first_total']['median'],173.5)
        self.assertAlmostEqual(t['first_pace']['median'],8.70)
        self.assertEqual([a['pace'] for a in t['phases'].values()],[8.08,8.35,10.61])
        h=v.summary(LONDON)
        self.assertEqual(h['unit'],5)
        self.assertIn('per 5 legal balls',h['summary'])
        t['first_total']['median']=0
        self.assertEqual(v.summary(MUMBAI)['first_total']['median'],173.5)
        multi=v.summary(dict(MUMBAI,format='Test'))
        self.assertGreater(multi['n'],0)
        self.assertIsNone(multi['chases'])
        self.assertFalse(multi['phases'])
        self.assertIn('declarations',multi['summary'])

    def test_bad_dates_unknown_groups_and_empty_inputs_abstain(self):
        for change in (dict(format='T-20'),dict(format=''),dict(gender='Unknown'),dict(gender=None),
                       dict(date='2026-02-30'),dict(date='20261216'),dict(date=2026),dict(start=1.0),
                       dict(start=float('inf')),dict(start=None)):
            result=v.summary(dict(MUMBAI,**change))
            self.assertIsNone(result['summary'])
            self.assertEqual(result['n'],0)
        for inp in (None,[],{},dict(venue='Windsor Park')):
            self.assertEqual(v.resolve(inp)['status'],'unresolved')

    def test_no_current_day_future_or_irregular_match(self):
        with world.database() as db:
            seed=dict(db.execute("select * from games where vid=? and format='T20' and gender='male' and reason='' order by end desc limit 1",('9e236baa',)).fetchone())
            schema=db.execute("select sql from sqlite_master where type='table' and name='games'").fetchone()[0]
        mem=sqlite3.connect(':memory:')
        self.addCleanup(mem.close)
        mem.row_factory=sqlite3.Row
        mem.execute(schema)
        def insert(seq,**mods):
            game=dict(seed,id=str(seq),**mods)
            mem.execute('insert into games values('+','.join(['?']*len(game))+')',tuple(game.values()))
        def read():
            return v._aggregate(mem,'9e236baa','India','T20','male','2026-12-16')
        insert(1)
        baseline=read()
        self.assertEqual(baseline['n'],1)
        for i,mods in enumerate((dict(end='2026-12-16'),dict(end='2026-12-17'),
                      dict(end='2026-12-16',date='2026-12-16'),dict(end='2027-01-01',date='2027-01-01'),
                      dict(gender='female'),dict(format='ODI'),dict(country='Other'),
                      dict(vid='different'),dict(reason='No result'),dict(reason='Revised target')),2):
            insert(i,**mods)
        self.assertEqual(baseline,read())
        insert(20,phases='[0,0,0,0,0,0]')
        insert(21,innings='bad data')
        insert(22,date='2026-01-50')
        res=read()
        self.assertEqual(res['n'],1)
        self.assertEqual(res['invalid'],3)
        self.assertEqual(res['first_total'],baseline['first_total'])

    def test_real_end_date_excludes_today(self):
        old=v.summary(dict(MUMBAI,date='2026-11-26'))
        new=v.summary(dict(MUMBAI,date='2026-11-27'))
        self.assertLess(old['latest'],'2026-11-26')
        self.assertLess(old['n'],new['n'])
        self.assertEqual(new['latest'],'2026-11-26')
        self.assertEqual(new['n']-old['n'],2)
        self.assertEqual(new['last_five'][:2],[149,157])
