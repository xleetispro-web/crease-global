"""Offline T20-only study of same-player history from other competitions and exact grounds.

Runs in one isolated laptop process against the frozen development samples. The destination
contains aggregate counts and statistical comparisons. No player identities or portable weights.
"""
from pathlib import Path
import sys
if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from collections import Counter, defaultdict
from unittest.mock import patch
import json
import math
import re
import time

import matrix53_researchB as p

BLOCKS = ('otherCompetition', 'otherScope', 'duelOtherCompetition', 'duelOtherScope', 'exactVenue')
FRANCHISES = {
    'Big Bash League', "Women's Big Bash League", 'Indian Premier League', "Women's Premier League",
    'Bangladesh Premier League', 'International League T20', 'Pakistan Super League',
    'Caribbean Premier League', "Women's Caribbean Premier League", 'SA20', 'Nepal Premier League',
    'Major League Cricket', 'Lanka Premier League', 'European T20 Premier League',
}
POLICY = dict(version='53B-cross-T20-v1', base=p.digest(p.PROTOCOL), customerWeight=0,
              blocks=list(BLOCKS), scope='Same gender, T20 only, exact player ID. No target pooling.',
              history='Prior 24 months available strictly before target date. Exclude game itself, unknown local IDs and holds.',
              otherCompetition='Another named competition in same scope. International tours count as competition labels.',
              otherScope='Domestic targets receive external T20I history; T20I targets receive source franchise history only.',
              franchiseLabels=sorted(FRANCHISES),
              exactVenue='Same canonical venue ID, any permitted previous competition or T20 scope. Excludes home/city inference.',
              duel='Same striker and bowler, all phases plus a phase component. 24-attempt shrinkage.',
              regularization='As in 53B. Fit only if exposures >=80 prefixes from >=8 games and calibration >=12 from >=3.',
              cuts=p.PROTOCOL['cuts'], hold='No live contribution or promotion. Preserve reserve and champion.')


def identified(uid):
    return bool(isinstance(uid, str) and re.fullmatch('[a-f0-9]{8}', uid))


def pools(g, previous, lo):
    if (previous['id'] == g['id'] or previous['hold'] or previous['fmt'] != 'T20'
            or previous['gender'] != g['gender'] or not lo <= previous['day'] < g['day']
            or not previous['available'] < g['day']):
        return ()
    names = []
    if previous['scope'] == g['scope']:
        if g['league'] and previous['league'] and previous['league'] != g['league']:
            names.append('otherCompetition')
    elif ((previous['scope'] == 'International' and g['scope'] == 'Domestic')
          or (previous['scope'] == 'Domestic' and g['scope'] == 'International'
              and previous['league'] in FRANCHISES)):
        names.append('otherScope')
    if identified(g['venue']) and previous['venue'] == g['venue']:
        names.append('exactVenue')
    return names


def tag(g):
    if g['scope'] == 'International':
        return 'T20I'
    return {'Big Bash League': 'BBL', "Women's Big Bash League": 'WBBL',
            'Indian Premier League': 'IPL', "Women's Premier League": 'WPL'}.get(g['league'], 'otherDomestic')


def prior_rates(hist, r):
    v = hist.spots['all', r['phase'], r['i']]
    if not v['attempts']:
        raise ValueError('Historical phase reference missing')
    return (v['runs'] / v['attempts'], v['lost'] / v['attempts'],
            v['credit'] / v['attempts'], v['dots'] / v['attempts'])


def role_vector(stats, bat, phase, ref):
    runs, lost, credit, dots = ref
    n, strike, risk, rate, stage_n, stage_r = (
        ('balls', 'runs', 'outs', lost, 'Balls', 'Runs') if bat else
        ('attempts', 'cost', 'wickets', credit, 'Legal', 'Cost'))
    count = stats[n]
    count_phase = stats[phase + stage_n]
    return [(stats[strike] - count*runs)/(count+60), 10*(stats[risk]-count*rate)/(count+60),
            (stats[phase+stage_r] - count_phase*runs)/(count_phase+40), math.log1p(count)/7]


def duel_vector(totals, phase_counts, ref):
    runs, _, credit, dots = ref
    n, r, d, _, w, _ = totals
    m, z, *_ = phase_counts
    return [(r - n*runs)/(n+24), (w - n*credit)*10/(n+24), (d - n*dots)/(n+24),
            math.log1p(n)/5, (z-m*runs)/(m+24)]


class Observer:
    def __init__(self, book, external):
        if (book.group[0] != 'T20' or book.group[:2] != external.group[:2]
                or {book.group[2], external.group[2]} != {'Domestic', 'International'}):
            raise ValueError('Require same-gender T20 scoped archive')
        self.books = (book, external)

    def __call__(self, hist, g, r, prefix):
        cut = g['day']
        lo = p.months24(cut)
        phase = r['phase']
        a, _, b = p.engine_rules.next_pair(prefix[-1], r['n'], p.engine_rules.rules('T20'))
        if prefix[-1]['wicket']:
            a = None
        ref = prior_rates(hist, r)
        x = {k: [] for k in BLOCKS}
        evidence = defaultdict(set)
        for batting, who in ((True, a), (False, b)):
            stats = defaultdict(Counter)
            if identified(who):
                for index in self.books:
                    for when, available, _, _, key, _, scores in index.people(who):
                        if when < lo:
                            break
                        if available >= cut or not scores.get('balls' if batting else 'attempts'):
                            continue
                        previous = index.all[key]
                        names = pools(g, previous, lo)
                        for name in names:
                            stats[name].update(scores)
                            evidence[name].add(who)
                        if names:
                            evidence['source'+tag(previous)].add(who)
            for name in ('otherCompetition', 'otherScope', 'exactVenue'):
                x[name].extend(role_vector(stats[name], batting, phase, ref))
        meetings = defaultdict(lambda: [0]*6)
        if identified(a) and identified(b):
            for index in self.books:
                for key, stage, *z in index.pairs(a, b):
                    previous = index.all[key]
                    for name in pools(g, previous, lo):
                        if name == 'exactVenue':
                            continue
                        key_name = 'duelOtherScope' if name == 'otherScope' else 'duelOtherCompetition'
                        for group in (key_name, (key_name, stage)):
                            meetings[group] = [x+y for x, y in zip(meetings[group], z, strict=True)]
                        evidence[key_name].add((a, b))
        for name in ('duelOtherCompetition', 'duelOtherScope'):
            x[name] = duel_vector(meetings[name], meetings[name, phase], ref)
        combined = sum(meetings[k][5] for k in ('duelOtherCompetition', 'duelOtherScope'))
        levels = dict(competition=g['league'], phase=phase,
                      crossDuel=p.support(combined) if identified(a) and identified(b) else 'unknown',
                      venueRoles=str(len(evidence.get('exactVenue', ()))))
        return x, levels, evidence


def exposures(rows):
    keys = set(BLOCKS) | {k for row in rows for k in row['features']}
    output = {}
    for key in sorted(keys):
        hits = [row for row in rows if row['features'].get(key)]
        output[key] = [len(hits), len({row['game'] for row in hits}),
                       len({entity for row in hits for entity in row['features'][key]})]
    return output


def sufficient(coverage, block):
    return all(coverage.get(k, {}).get(block, [0, 0])[0] >= n
               and coverage.get(k, {}).get(block, [0, 0])[1] >= m
               for k, n, m in [('fit', 80, 8), ('calibration', 12, 3)])


def study(parts, baseline):
    origins = p.digest([(v['game'], v['origin']) for v in parts['test']])
    if origins != baseline['testOrigins']:
        raise ValueError('Unpaired origins')
    coverage = {k: exposures(rows) for k, rows in parts.items()}
    out = dict(origins=origins, support=coverage, competitionSupport={}, productionWeight=0)
    by_league = defaultdict(list)
    for row in parts['test']:
        by_league[row['level']['competition']].append(row)
    for key, batch in by_league.items():
        out['competitionSupport'][key] = dict(n=len(batch), games=len({r['game'] for r in batch}),
                                               exposure=exposures(batch))
    if not p.ready(parts):
        return dict(out, hold='Cohort fails frozen 53B split minimum')
    eligible = tuple(key for key in BLOCKS if sufficient(coverage, key))
    out['held'] = [k for k in BLOCKS if k not in eligible]
    if not eligible:
        return dict(out, hold='No supported block')
    arms = {'champion': (), **{key: (key,) for key in eligible}}
    if len(eligible) > 1:
        arms['joint'] = eligible
    if len(eligible) > 2:
        arms.update({'drop-'+k: tuple(x for x in eligible if x != k) for k in eligible})
    # Only the local research module in this one-process command is scoped. No production code is changed.
    with patch.object(p, 'BLOCKS', eligible), patch.object(p, 'ARMS', arms):
        fit = p.train(parts['fit'])
        weights = {k: p.calibrate(parts['calibration'], k, beta) for k, beta in fit.items()}
        selection = p.evaluate(parts['selection'], fit, weights)
        winner = p.choose(selection)
        test = p.evaluate(parts['test'], fit, weights, winner)
        for metric in ('wicket', 'wicketLoss', 'runsBrier', 'runsLoss', 'mae', 'coverage'):
            if abs(test['scores']['champion'][metric][0] - baseline['test']['scores']['champion'][metric][0]) > 1e-12:
                raise ValueError('Different comparator')
        out.update(selected=winner, calibration=weights, test=test, selection=selection, digest=p.digest(fit))
    return out


def run(root, index, pulse, dest):
    root, index, dest = map(Path, [root, index, dest])
    if ((root/'private/server35.flag').exists() or dest.resolve().is_relative_to(root.resolve())
            or dest.resolve().is_relative_to(index.parent.resolve())):
        raise ValueError('Use separate laptop research output')
    old = json.loads((dest/'paired.json').read_bytes())
    if old['protocol'] != POLICY['base']:
        raise ValueError('Study protocol changed')
    protocol = dest/'transfer-protocol.json'
    if protocol.exists() and json.loads(protocol.read_bytes()) != POLICY:
        raise ValueError('Keep protocol immutable')
    if not protocol.exists():
        protocol.write_text(json.dumps(POLICY, indent=2), encoding='utf8')
    output = dict(protocol=p.digest(POLICY), archive=old['archive'], method=old['method'], groups={},
                  counts=['origins', 'target matches', 'distinct players or distinct ordered pairs'],
                  scope='Historical diagnostics. All additions have zero customer weight.')
    start = time.perf_counter()
    with p.read(index) as d, p.read(pulse) as s, p.read(root/'private/library.db') as db, p.read(root/'deliveries.sqlite') as raw:
        for c in (d, s, db):
            c.execute('begin')
        meta = json.loads(s.execute("select info from checkpoints where step='protocol'").fetchone()[0])
        if meta['revision'] != old['archive'] or meta['engine'] != old['method']:
            raise ValueError('Incompatible evidence')
        with p.installed(root, meta):
            for gender in ('male', 'female'):
                domestic, international = (p.Book(d, 'T20', gender, v) for v in ('Domestic', 'International'))
                for book, external in ((domestic, international), (international, domestic)):
                    group = '/'.join(book.group)
                    baseline = old['groups'][group]
                    parts, stats = p.extract(book, s, db, raw, old['archive'], observer=Observer(book, external))
                    if stats != baseline['counts']:
                        raise ValueError('Prefix coverage changed')
                    summary = study(parts, baseline)
                    output['groups'][group] = summary
                    print(group, summary['support']['test'], summary.get('held'), summary.get('selected'), flush=True)
                for j in (domestic, international):
                    j.people.cache_clear()
                    j.pairs.cache_clear()
    output['seconds'] = time.perf_counter() - start
    (dest/'transfer.json').write_text(json.dumps(output, allow_nan=False, indent=1), encoding='utf8')


if __name__ == '__main__':
    run(*sys.argv[1:])
