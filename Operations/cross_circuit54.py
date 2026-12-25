"""Offline, closed development folds only. No refitting or change to serving predictions.
Compare transfers across competitions against circuit-only and stratified alternatives.
Dates and scores come from the existing pinned packet and sparse pair index.
"""
from collections import defaultdict
from contextlib import ExitStack, closing
from datetime import date
from functools import lru_cache
from pathlib import Path
import json
import re
import sqlite3
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import feature_proof54 as proof
from matrix53 import digest

ARMS=('circuit','league','otherLeagues','same12','same24','venue','allCircuits','stratified')
MIN_LEGAL=6


def window(day, years):
    d=date.fromisoformat(day)
    try:return d.replace(year=d.year-years).isoformat()
    except ValueError:return d.replace(year=d.year-years,day=28).isoformat()


def signals(game,rows):
    """Use only the two reconciled historical actors. No following ball or outcome consulted."""
    day=game['day']
    cuts=[window(day,n) for n in (1,2)]
    groups=defaultdict(list)
    for r in rows:
        if (r['id']==game['id'] or r['hold'] or not r['available'] or
            max(r['day'],r['available'])>=day or r['gender']!=game['gender'] or
            r['fmt']!=game['fmt'] or r['scope'] not in ('International','Domestic')):continue
        groups['allCircuits'].append(r)
        if game['scope']!=r['scope']:
            groups['transfer'].append(r)
            continue
        groups['circuit'].append(r)
        if game['league'] and r['league']:
            groups['league' if game['league']==r['league'] else 'otherLeagues'].append(r)
        if game['venue'] and game['venue']==r['venue']:groups['venue'].append(r)
        for name,cut in zip(('same12','same24'),cuts):
            if r['day']>=cut:groups[name].append(r)
    def block(items):
        if sum(x['legal'] for x in items)<MIN_LEGAL:return None
        n=sum(x['attempts'] for x in items)
        # Uncentred empirical rates with exposure, ridge regularized on fit only.
        return [10*sum(x['outs'] for x in items)/n,sum(x['runs'] for x in items)/n,
                sum(x['bounds'] for x in items)/n,1.]
    d={name:block(groups[name]) for name in ARMS}
    other=block(groups['transfer'])
    if d['circuit'] or other:d['stratified']=(d['circuit'] or [0.]*4)+(other or [0.]*4)
    return d


def run(index,cache,training,matrix):
    if (training/'private/server35.flag').exists():raise ValueError('Laptop only')
    prior=json.loads(matrix.read_bytes())
    m=proof.protocol
    if m.prior.digest_engine(training)!=prior['engines']:raise ValueError('Different champion')
    result={}
    with ExitStack() as stack:
        def ro(path):
            c=stack.enter_context(closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)))
            c.execute('begin')
            return c
        db=ro(index);db.row_factory=sqlite3.Row
        catalog=ro(training/'private/library.db');raw=ro(training/'deliveries.sqlite')
        ledger=ro(cache)
        @lru_cache(8192)
        def meetings(a,b):
            return db.execute("""select g.id,g.day,g.available,g.fmt,g.gender,g.scope,g.league,g.venue,g.hold,
                p.attempts,p.legal,p.outs,p.bounds,p.runs from pair p join game g using(id)
                where p.bat=? and p.bowl=?""",(a,b)).fetchall()
        for cohort,base in prior['groups'].items():
            folds={k:defaultdict(list) for k in ARMS}
            origins=[]
            for g in db.execute("""select id,day,available,fmt,gender,league,scope,venue,sha from game
              where fmt=? and gender=? and scope=? and day>=? and day<? and available<? and hold=''
              order by day,id""",(*cohort.split('/'),m.PROTOCOL['start'],m.prior.CUTS[-1],m.prior.CUTS[-1])):
                k=g['id'];split=m.prior.split(g)
                if split not in m.PROTOCOL['minimum']:continue
                data=ledger.execute('select packet from snapshots join active using(id,sha) where id=? and ver=? and sha=?',
                                    (k,prior['revision'],g['sha'])).fetchone()
                if not data:continue
                sha,doc=proof.archive29.source(catalog,raw,k)
                if sha!=g['sha']:raise ValueError('Revision mismatch')
                inn=proof.history.parse(doc,k)
                for r in proof.archive29.unpack(data[0])['rows']:
                    pre=inn[r['i']-1]['balls'][:r['attempt']]
                    if not pre or g['day']!=r['day'] or k!=r['game'] or digest(pre)!=r['prefix']:
                        raise ValueError('Prefix mismatch')
                    a,_,b=proof.engine_rules.next_pair(pre[-1],r['n'],proof.engine_rules.rules(g['fmt']))
                    valid=not pre[-1]['wicket'] and a!=b and all(re.fullmatch('[0-9a-f]{8}',x or '') for x in (a,b))
                    xs=signals(g,meetings(a,b) if valid else [])
                    if split=='test':origins.append((k,r['prefix']))
                    for name,x in xs.items():folds[name][split].append((k,r['q'],x,r['labels']['wicket']))
            part=folds['circuit']
            counts={k:[len(v),len({q[0] for q in v})] for k,v in part.items()}
            if digest(origins)!=base['testOrigins'] or counts!=base['splits']:raise ValueError('Different cohorts')
            result[cohort]=dict(origins=digest(origins),splits=counts,
                                arms={name:proof.experiment(d) for name,d in folds.items()})
    return result
