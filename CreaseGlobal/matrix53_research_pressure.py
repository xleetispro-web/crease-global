"""Offline pressure study. Scope-exclusive challenger inputs and a separate incumbent comparator."""
import sys
from pathlib import Path
if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from collections import Counter, defaultdict
from unittest.mock import patch
import json
import math
import re
import time

import matrix53_researchB as p
from pulse_archive38 import RULE, phase

BLOCKS = ('role', 'venuePlayer', 'otherCompetitionDuel', 'pressure', 'pressureResponse')
POLICY = dict(version='53B-pressure-1', base=p.digest(p.PROTOCOL), customerWeight=0,
              blocks=list(BLOCKS), cuts=p.PROTOCOL['cuts'],
              separation='One strict (format, gender, Domestic OR International) cohort per fit, prior, observation and target.',
              reference='Installed model is a comparison only. Its predictions, weights and latent features never enter fitting.',
              prior='Expanding within-fit attempt frequencies by innings/phase with 40 cohort pseudo-attempts. Frozen after fit.',
              pressure='Signed target pace deficit, phase, wickets, innings. First innings has no target. No subjective inference.',
              pressureResponse='Prior batter outcomes behind opening pace, interacted with current positive pace deficit.',
              role='Same ID and role in 24 months before match; available strictly sooner. No local identity.',
              venuePlayer='Prior roles at exact venue ID, no location or city proxy. Strictly inside cohort.',
              otherCompetitionDuel='Same ordered pair in different named competition labels, always within cohort.',
              thresholds='Same split minimum. Each block requires 80 origins in 8 games for fit and 12 in 3 for calibration.',
              decision='Research only. Reserve untouched. Replaces cross-scope experiments for decisions.')


def identity(x):
    return bool(isinstance(x, str) and re.fullmatch('[0-9a-f]{8}', x))


def scope(g):
    key = g['fmt'], g['gender'], g['scope']
    if key[0] not in RULE or key[1] not in ('male', 'female') or key[2] not in ('Domestic', 'International'):
        raise ValueError('Unknown scope')
    return key


def permitted(g, prior, lo):
    return (scope(prior) == scope(g) and prior['id'] != g['id'] and not prior['hold']
            and lo <= prior['day'] <= prior['available'] < g['day'])


def pressure(fmt, r):
    n, runs, wickets, innings = r['n'], r['r'], r['w'], r['i']
    length = RULE[fmt][0]
    if (not 0 < n < length or not 0 <= wickets < 10 or runs < 0 or innings not in (1, 2)
            or phase(fmt, n) != r['phase']):
        raise ValueError('Inconsistent match state')
    chase = (innings == 2)
    target = r['target']
    if chase:
        if type(target) is not int or target <= runs:
            raise ValueError('Invalid or completed chase')
        required = (target-runs)/(length-n)
        opening = target/length
        behind = target*n > runs*length
        gap = required-opening
        status = 'behind' if behind else 'levelOrAhead'
    else:
        if target is not None:
            raise ValueError('First innings must not use the eventual target')
        required = opening = gap = 0.
        status = 'first'
    q = n/length
    loss = wickets/10
    late = float(r['phase'] == 'late')
    deficit = math.tanh(gap)
    state = [float(chase), q, loss, loss*q, float(r['phase'] == 'early'), late, loss*late,
             math.tanh(opening), math.tanh(required), deficit, deficit*loss, deficit*late,
             float(status == 'behind')]
    return status, state, max(0., deficit)


def player(stats, batting, stage, ref):
    mean, wicket, credit = ref
    events, runs, outs, risk, b, z = (
        ('balls', 'runs', 'outs', wicket, 'Balls', 'Runs') if batting else
        ('attempts', 'cost', 'wickets', credit, 'Legal', 'Cost'))
    n, m = stats[events], stats[stage+b]
    return [(stats[runs]-mean*n)/(n+60), (stats[outs]-risk*n)*10/(n+60),
            (stats[stage+z]-mean*m)/(m+40), math.log1p(n)/7]


def observe(hist, g, r, prefix):
    book = hist.book
    if scope(g) != book.group or g['scope'] != r['scope'] or g['day'] != hist.day:
        raise ValueError('Mixed target scope or clock')
    stage = r['phase']
    ref = hist.spots['all', stage, r['i']]
    if not ref['attempts']:
        raise ValueError('Missing scoped reference')
    mean, wicket, credit = (ref[k]/ref['attempts'] for k in ('runs', 'lost', 'credit'))
    status, state, positive_gap = pressure(g['fmt'], r)
    lo = p.months24(g['day'])
    a, _, b = p.engine_rules.next_pair(prefix[-1], r['n'], p.engine_rules.rules(g['fmt']))
    if prefix[-1]['wicket']:
        a = None
    x = dict(role=[], venuePlayer=[], pressure=state, pressureResponse=[0., 0., 0.])
    hits = {'pressure': True, 'role': False, 'venuePlayer': False, 'pressureResponse': False}
    for who, batting in ((a, True), (b, False)):
        role, venue = Counter(), Counter()
        if identity(who):
            for when, available, vid, _, key, _, stats in book.people(who):
                if when < lo:
                    break
                prev = book.all[key]
                if not permitted(g, prev, lo) or not stats.get('balls' if batting else 'attempts'):
                    continue
                if available != prev['available'] or vid != prev['venue']:
                    raise ValueError('Stale historical join')
                role.update(stats)
                hits['role'] = True
                if identity(g['venue']) and vid == g['venue']:
                    venue.update(stats)
                    hits['venuePlayer'] = True
        baseline = (mean, wicket, credit)
        x['role'].extend(player(role, batting, stage, baseline))
        x['venuePlayer'].extend(player(venue, batting, stage, baseline))
        if batting and positive_gap and role['behindBalls']:
            hits['pressureResponse'] = True
            z = role['behindBalls']
            chase = (role['chaseRuns']+mean*40)/(role['chaseBalls']+40)
            x['pressureResponse'] = [positive_gap*(role['behindRuns']-z*chase)/(z+40),
                                     positive_gap*(chase-mean), positive_gap*math.log1p(z)/7]
    totals = [0]*6
    prior_phase = [0]*6
    if identity(a) and identity(b):
        for game, st, *v in book.pairs(a, b):
            prev = book.all[game]
            if (not permitted(g, prev, lo) or not g['league'] or not prev['league']
                    or prev['league'] == g['league']):
                continue
            totals = [t+u for t, u in zip(totals, v, strict=True)]
            if st == stage:
                prior_phase = [t+u for t, u in zip(prior_phase, v, strict=True)]
    n, runs, _, _, out, legal = totals
    m, z = prior_phase[:2]
    x['otherCompetitionDuel'] = [(runs-mean*n)/(n+24), 10*(out-credit*n)/(n+24),
                                 math.log1p(n)/5, (z-mean*m)/(m+24)]
    hits['otherCompetitionDuel'] = bool(n)
    levels = dict(innings='first' if r['i'] == 1 else 'chase', pace=status, phase=stage,
                  wickets='0-2' if r['w'] < 3 else '3-5' if r['w'] < 6 else '6+',
                  duel=p.support(legal) if identity(a) and identity(b) else 'unknown', competition=g['league'])
    return x, levels, dict(hits=hits, day=g['day'], available=g['available'], scope=scope(g))


def strict_prior(parts, group):
    """Learn priors exclusively from earlier fit games. Never pass champion probabilities to fitting."""
    eligible = sorted(parts['fit'], key=lambda row: row['features']['available'], reverse=True)
    overall = Counter({(r, 0): 1 for r in range(7)})
    overall[0, 1] = 1
    slices = defaultdict(Counter)
    def cell(t):
        return t['level']['innings'], t['level']['phase']
    prev_day = ''
    for fold in p.PROTOCOL['minimum']:
        for row in parts.get(fold, ()):
            meta = row['features']
            when = meta['day']
            if meta['scope'] != group or when < prev_day or when > meta['available']:
                raise ValueError('Scope or time mismatch')
            prev_day = when
            while eligible and eligible[-1]['features']['available'] < when:
                source = eligible.pop()
                if source['features']['scope'] != group:
                    raise ValueError('Cross-scope source')
                key = source['runs'], source['y']
                overall[key] += 1
                slices[cell(source)][key] += 1
            scale = 40/overall.total()
            counts = slices[cell(row)]
            row['law'] = [(r, w, (counts[r, w]+scale*v)/(counts.total()+40))
                          for (r, w), v in sorted(overall.items())]
            # Remove the cached champion probability too. All training sees is this scoped prior.
            row.pop('q', None)


def exposure(rows):
    def count(rr):
        return [len(rr), len({r['game'] for r in rr})]
    result = {k: count([r for r in rows if r['features']['hits'][k]]) for k in BLOCKS}
    for key in ('first', 'chase', 'behind', 'levelOrAhead'):
        result[key] = count([r for r in rows if key in (r['level']['innings'], r['level']['pace'])])
    return result


def independent_scores(rows, model, shrink, comparator):
    arms = ('champion', *model)
    measurements = {}
    for arm in arms:
        label = 'scopePrior' if arm == 'champion' else arm
        measurements[label] = [dict(p.rawscore(t, p.predict(t, arm, model, shrink)), game=t['game'])
                               for t in rows]
    measurements['installed'] = comparator
    # Summaries use paired deltas against the independent scoped prior and against the installed model.
    def analyze(ids, selected, full):
        result = {}
        for arm in selected:
            values = [dict(measurements[arm][i], prior=measurements['scopePrior'][i],
                           incumbent=comparator[i], full=measurements.get('joint', measurements['scopePrior'])[i])
                      for i in ids]
            out = dict(vsScope=p.bands(values, 'prior'), vsInstalled=p.bands(values, 'incumbent'))
            if full:
                out.update(wicketCalibration=p.calibration(values, 'wicket'),
                           runCalibration=p.calibration(values, 'run'),
                           unsupported=sum(r['unsupported'] for r in values))
            if arm.startswith('drop-'):
                out['dropMinusJoint'] = p.bands(values, 'full')
            result[arm] = out
        return dict(n=len(ids), games=len({rows[i]['game'] for i in ids}),
                    prevalence=sum(rows[i]['y'] for i in ids)/len(ids), scores=result)
    detail = analyze(range(len(rows)), measurements, True)
    partition = defaultdict(list)
    for i, r in enumerate(rows):
        for key, item in r['level'].items():
            partition[key, item].append(i)
    for (key, item), ids in partition.items():
        selected = ('installed', 'scopePrior', 'pressure', 'pressureResponse', 'joint', 'drop-pressure')
        detail.setdefault('by', {}).setdefault(key, {})[item] = analyze(ids, [k for k in selected if k in measurements], False)
    return detail


def study(group, parts, historic):
    origins = p.digest([(r['game'], r['origin']) for r in parts['test']])
    if origins != historic['testOrigins']:
        raise ValueError('Changed evaluation origins')
    coverage = {k: exposure(rows) for k, rows in parts.items()}
    out = dict(origins=origins, support=coverage, splits=historic['splits'], productionWeight=0)
    if not p.ready(parts):
        return dict(out, hold='Below frozen 53B split minimum')
    comparator = [dict(p.rawscore(t, t['law']), game=t['game']) for t in parts['test']]
    strict_prior(parts, group)
    eligible = tuple(k for k in BLOCKS if all(coverage[split][k][0] >= n and coverage[split][k][1] >= m
                     for split, n, m in [('fit', 80, 8), ('calibration', 12, 3)]))
    out['held'] = [k for k in BLOCKS if k not in eligible]
    if len(eligible) < 2 or 'pressure' not in eligible:
        return dict(out, hold='Insufficient pressure or role support')
    arms = {'champion': (), **{k: (k,) for k in eligible}, 'joint': eligible}
    if len(eligible) > 2:
        arms.update({'drop-'+key: tuple(v for v in eligible if v != key) for key in eligible})
    with patch.object(p, 'BLOCKS', eligible), patch.object(p, 'ARMS', arms):
        fit = p.train(parts['fit'])
        shrink = {k: p.calibrate(parts['calibration'], k, beta) for k, beta in fit.items()}
        selection = p.evaluate(parts['selection'], fit, shrink)
        picked = p.choose(selection)
        selection['scores']['scopePrior'] = selection['scores'].pop('champion')
        out.update(selected='scopePrior' if picked == 'champion' else picked, calibration=shrink,
                   selection=selection, fingerprint=p.digest(fit),
                   test=independent_scores(parts['test'], fit, shrink, comparator))
    for key in ('wicket', 'wicketLoss', 'runsBrier', 'runsLoss', 'mae', 'coverage'):
        score = out['test']['scores']['installed']['vsScope'][key][0]
        if abs(score-historic['test']['scores']['champion'][key][0]) > 1e-12:
            raise ValueError('Different historical reference')
    return out


def run(root, index, pulse, dest):
    root, index, dest = map(Path, [root, index, dest])
    if ((root/'private/server35.flag').exists() or dest.resolve().is_relative_to(root.resolve())
            or dest.resolve().is_relative_to(index.parent.resolve())):
        raise ValueError('Laptop-only destination required')
    old = json.loads((dest/'paired.json').read_bytes())
    if old['protocol'] != POLICY['base']:
        raise ValueError('Different study protocol')
    file = dest/'pressure.json'
    if file.exists():
        raise FileExistsError('Preserve the existing study')
    protocol = dest/'pressure-protocol.json'
    if protocol.exists() and json.loads(protocol.read_bytes()) != POLICY:
        raise ValueError('Fixed study protocol')
    if not protocol.exists():
        protocol.write_text(json.dumps(POLICY, indent=2), encoding='utf8')
    out = dict(protocol=p.digest(POLICY), archive=old['archive'], comparisonOnly=old['method'], groups={},
               fields=['mean', 'difference from indicated comparator', 'descriptive paired 95% range when >=30 games'],
               scope='No cross-scope inputs or training. Existing champion as separate historic comparison only.')
    start = time.perf_counter()
    with p.read(index) as d, p.read(pulse) as s, p.read(root/'private/library.db') as db, p.read(root/'deliveries.sqlite') as raw:
        for c in (d, s, db):
            c.execute('begin')
        meta = json.loads(s.execute("select info from checkpoints where step='protocol'").fetchone()[0])
        if meta['revision'] != old['archive'] or meta['engine'] != old['method']:
            raise ValueError('Different archive or incumbent')
        with p.installed(root, meta):
            for name, historic in old['groups'].items():
                group = tuple(name.split('/'))
                book = p.Book(d, *group)
                if any(scope(g) != group for g in book.all.values()):
                    raise ValueError('Mismatched source cohort')
                parts, stats = p.extract(book, s, db, raw, old['archive'], observer=observe)
                counts = {k: [len(v), len({r['game'] for r in v})] for k, v in parts.items()}
                if stats != historic['counts'] or counts != historic['splits']:
                    raise ValueError('Changed support')
                summary = study(group, parts, historic)
                out['groups'][name] = summary
                print(name, summary['support']['test'], summary.get('held'), summary.get('selected'), flush=True)
                book.people.cache_clear()
                book.pairs.cache_clear()
    out['seconds'] = time.perf_counter()-start
    with file.open('x', encoding='utf8') as fp:
        json.dump(out, fp, allow_nan=False, indent=1)


if __name__ == '__main__':
    run(*sys.argv[1:])
