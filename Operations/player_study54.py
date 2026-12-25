"""Laptop-only paired player study. Explicit inputs, read-only data, no provider or deployment code."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'CreaseGlobal'))
import argparse
import itertools
import json
import math
import time
import hashlib
import re
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from unittest.mock import patch
import matrix53_researchB as paired
from matrix53_research_reference import constant_law
from matrix53 import Book, digest, months24
from matrix53_archive import read
import engine_rules
import paired_votes53

# All effects are nested with the existing champion. No isolated use as production forecasts.
BLOCKS = ('role', 'rolling12', 'rolling24', 'recent', 'direct', 'opponent', 'venue',
          'league', 'phase', 'pairVenue', 'livePrefix')
ARMS = {'champion': (), 'B': BLOCKS[:1], 'C': BLOCKS[:4], 'D': BLOCKS[:6], 'E': BLOCKS[:10],
        'joint': BLOCKS,
        **{k: (k,) for k in BLOCKS[1:]},
        **{'drop-' + k: tuple(a for a in BLOCKS if a != k) for k in BLOCKS}}
MIN_PAIR = 6
MIN_VENUE = 24
MIN_ROLE = 12
SPECS = {
    'study': 'Player intelligence 54.1, fixed historical development',
    'blocks': BLOCKS, 'arms': ARMS,
    'hold': {'F': 'Physical pitch and forecast weather require eligible source, location and publication time',
             'G': 'No eligible dated rank, style, XI, injury, toss clock or authorized news joins in this packet'},
    'minimum': {'roleAttempts': MIN_ROLE, 'priorLegalMeetings': MIN_PAIR, 'priorVenueOrLeagueAttempts': MIN_VENUE},
    'asOf': 'Same gender, format and scope. Strictly earlier match day and known archive availability. Local IDs excluded.',
    'prior': paired.PROTOCOL, 'calibration': 'joint law tilt, L2=16, mixture strength on July/August only',
    'selection': 'Minimum sum of wicket and run Briers among nested A/B/C/D/E/H arms, champion wins ties',
    'test': 'Previously inspected development only, 15 Oct through 14 Dec 2026. No fresh reserve, no promotion.',
    'pairVenue': 'Same ordered player pair at exact ground ID and phase. No ground-to-pitch inference.',
    'prefix': 'Known deliveries under the incumbent phase rules. No physical pitch, speed, dew or forecast-weather proxy.',
    'context': 'Smoothed empirical frequencies in the same innings and phase from fit data only.',
    'uncertainty': 'Paired normal intervals clustered by match when >=30 matches. Descriptive, not multiplicity adjusted.',
    'weight': 0,
}


def yearly(cut, years):
    dt = date.fromisoformat(cut)
    try:
        return dt.replace(year=dt.year - years).isoformat()
    except ValueError:
        return dt.replace(year=dt.year - years, day=28).isoformat()


def before(book, player, game, key):
    if not re.fullmatch('[0-9a-f]{8}', player or ''):
        return []
    history = book.before(player, game['day'], game['id'])
    return [row for row in history if row[0] < game['day'] and row[1] < game['day']
            and row[4] != game['id'] and row[-1].get(key)]


def legal_counts(book, a, b, game, phase):
    total, at = [0] * 6, [0] * 6
    if not all(re.fullmatch('[0-9a-f]{8}', pid or '') for pid in (a, b)) or a == b:
        return total, at
    for key, period, *vals in book.pairs(a, b):
        g = book.all.get(key)
        if (not g or g.get('hold') or key == game['id'] or g['day'] >= game['day']
                or g['available'] >= game['day'] or period != phase):
            continue
        total = [x + y for x, y in zip(total, vals, strict=True)]
        if game['venue'] and g['venue'] == game['venue']:
            at = [x + y for x, y in zip(at, vals, strict=True)]
    return total, at


def encounter(tally, risk, base):
    tries, runs, _, _, wickets, legal = tally
    if legal < MIN_PAIR:
        return [0., 0.]
    return [(wickets - tries * risk) * 10 / (tries + 24), (runs - tries * base) / (tries + 24)]


def margin(rows, n, w, score, risk, base):
    balls = sum(v[-1].get(n, 0) for v in rows)
    if balls < MIN_ROLE:
        return [0., 0.]
    runs = sum(v[-1].get(score, 0) for v in rows)
    wickets = sum(v[-1].get(w, 0) for v in rows)
    return [(wickets - risk * balls) * 10 / (balls + 40), (runs - base * balls) / (balls + 40)]


def observe(history, game, r, prefix):
    """No access to target labels or the remainder of the innings."""
    book = history.book
    cut, skip, phase, innings = game['day'], game['id'], r['phase'], r['i']
    if cut != history.day or not prefix:
        raise ValueError('As-of prefix mismatch')
    a, _, b = engine_rules.next_pair(prefix[-1], r['n'], engine_rules.rules(game['fmt']))
    if prefix[-1]['wicket']:
        a = None
    ref = history.spots['all', phase, innings]
    if not ref['attempts']:
        raise ValueError('Missing reference exposure')
    rate = ref['lost'] / ref['attempts']
    bowling_rate = ref['credit'] / ref['attempts']
    base = ref['runs'] / ref['attempts']
    x = {k: [] for k in BLOCKS}
    flags = Counter()
    # Only the two playing teams and the batting side are used. No archived result or later XI.
    bat = game['detail'][innings - 1]['team']
    other = next(team for team in (game['team1'], game['team2']) if team != bat)
    for pid, key, w, runs, risk, opp, label in (
            (a, 'balls', 'outs', 'runs', rate, other, 'bat'),
            (b, 'attempts', 'wickets', 'cost', bowling_rate, bat, 'bowl')):
        rows = before(book, pid, game, key)
        y12 = [u for u in rows if u[0] >= yearly(cut, 1)]
        y24 = [u for u in rows if u[0] >= months24(cut)]
        opposing = [u for u in rows if opp != u[5] and
                    opp in (book.all[u[4]]['team1'], book.all[u[4]]['team2'])]
        # Fractions shrink to zero for no observed role. No invented imputed player strength.
        role = 'opener' if label == 'bat' else 'earlyLegal'
        total = sum(u[-1].get(role, 0) for u in rows)
        exposure = len(rows) if label == 'bat' else sum(u[-1].get('legal', 0) for u in rows)
        x['role'] += [math.log1p(len(rows)) / 5, total / (exposure + (3 if label == 'bat' else 40))]
        for name, window in (('rolling12', y12), ('rolling24', y24), ('opponent', opposing)):
            x[name] += margin(window, key, w, runs, risk, base)
            flags[label + name] = int(sum(u[-1][key] for u in window) >= MIN_ROLE)
        for n in (3, 5, 10, 20):
            x['recent'] += margin(rows[:n], key, w, runs, risk, base)
            flags[label + 'Last' + str(n)] = int(len(rows) >= n)
        # Position-specific usage in the current phase, distinct from career rates.
        nkey, skey = (phase + 'Balls', phase + 'Runs') if label == 'bat' else (phase + 'Legal', phase + 'Cost')
        phase_n = sum(v[-1].get(nkey, 0) for v in rows)
        phase_runs = sum(v[-1].get(skey, 0) for v in rows)
        x['phase'].append((phase_runs - base * phase_n) / (phase_n + 40) if phase_n >= MIN_ROLE else 0.)
    any_pair, at = legal_counts(book, a, b, game, phase)
    for name, counts in (('direct', any_pair), ('pairVenue', at)):
        x[name] = encounter(counts, bowling_rate, base)
        flags[name + 'Known'] = int(counts[0] > 0)
        flags[name + 'Supported'] = int(counts[5] >= MIN_PAIR)
    for name in ('venue', 'league'):
        spot = history.spots[(name, game[name]), phase, innings] if game[name] else Counter()
        n = spot['attempts']
        flags[name] = int(n >= MIN_VENUE)
        x[name] = ([(spot['lost'] - rate * n) * 10 / (n + 100),
                    (spot['runs'] - base * n) / (n + 100)] if n >= MIN_VENUE else [0., 0.])
    p = prefix[-12:]
    x['livePrefix'] = [(sum(v['bat'] for v in p) - base * len(p)) / (len(p) + 12),
                       (sum(int(v['wicket']) for v in p) - rate * len(p)) * 10 / (len(p) + 12)]
    lev = dict(phase=phase, innings=innings, competition=game['league'], season=game['season'])
    return x, lev, dict(flags)


def observer(history, game, r, prefix):
    x, levels, flags = observe(history, game, {k: r[k] for k in ('phase', 'i', 'n')}, prefix)
    return x, levels, dict(exposure=flags, votes=r['votes'] + [r['sense'], r['q']],
                           weights=r['weights'] + [0.], estimates=r.get('est', {}),
                           labels=r['labels'], id=[game['id'], r['i'], r['attempt']])


def write(path, value):
    with path.open('x', encoding='utf8') as dst:
        json.dump(value, dst, ensure_ascii=False, allow_nan=False, indent=1)


def mean(rows, key):
    return sum(r[key] for r in rows) / len(rows)


def references(fit, test):
    laws = {'frequency': constant_law(fit)}
    grouped = defaultdict(list)
    for row in fit:
        grouped[(row['level']['phase'], row['level']['innings'])].append(row)
    contexts = {key: constant_law(rows) for key, rows in grouped.items() if len(rows) >= 80}
    scores = {}
    for arm in ('frequency', 'context'):
        samples = []
        for row in test:
            key = (row['level']['phase'], row['level']['innings'])
            law = contexts.get(key, laws['frequency']) if arm == 'context' else laws['frequency']
            samples.append(dict(paired.rawscore(row, law), game=row['game'],
                                against=paired.rawscore(row, row['law'])))
        scores[arm] = dict(paired.bands(samples, 'against'), wicketCalibration=paired.calibration(samples, 'wicket'),
                           topRunCalibration=paired.calibration(samples, 'run'))
    return scores


def horizon(rows):
    estimates = defaultdict(list)
    for row in rows:
        v = row['features']
        for name, estimate in v['estimates'].items():
            target = v['labels'].get(name)
            if estimate is None or target is None:
                continue
            center, low, high = estimate
            if not all(math.isfinite(n) for n in (center, low, high, target[0])) or high < low:
                raise ValueError('Bad horizon')
            estimates[name].append((row['game'], abs(center - target[0]), low <= target[0] <= high, high - low))
    return {k: dict(n=len(a), matches=len(set(v[0] for v in a)), mae=sum(v[1] for v in a) / len(a),
                    coverage=sum(v[2] for v in a) / len(a), width=sum(v[3] for v in a) / len(a))
            for k, a in estimates.items()}


def verify(parts, prior):
    ids = [{row['game'] for row in rows} for rows in parts.values()]
    if any(a & b for a, b in itertools.combinations(ids, 2)):
        raise ValueError('Shared match in fit and evaluation')
    if len({tuple(v['features']['id']) for rows in parts.values() for v in rows}) != sum(map(len, parts.values())):
        raise ValueError('Duplicate origin')
    test = parts['test']
    if digest([(v['game'], v['origin']) for v in test]) != prior['testOrigins']:
        raise ValueError('Changed 53B origins')
    if {k: [len(rows), len({v['game'] for v in rows})] for k, rows in parts.items()} != prior['splits']:
        raise ValueError('Changed archive eligibility')


def scores(test, model, weights, selected):
    result = paired.evaluate(test, model, weights)
    by = defaultdict(list)
    for row in test:
        by[(row['level']['competition'], row['level']['season'])].append(row)
    result['leagues'] = []
    for (league, season), rows in by.items():
        n = len(rows)
        m = len({r['game'] for r in rows})
        entry = dict(season=season, competition=league, n=n, games=m)
        if m >= 30:
            entry['exploratory'] = paired.evaluate(rows, {k: model[k] for k in ('joint', selected) if k in model}, weights)
        result['leagues'].append(entry)
    return result


def evaluate(parts, base, group, dest):
    verify(parts, base)
    fit, test = parts['fit'], parts['test']
    count = {fold: dict(sum((Counter(row['features']['exposure']) for row in rows), Counter()))
             for fold, rows in parts.items()}
    # Counter addition drops zero; report actual zeros as such.
    for fold, rows in parts.items():
        for k in rows[0]['features']['exposure']:
            count[fold].setdefault(k, 0)
    summary = dict(testOrigins=base['testOrigins'], splits=base['splits'], coverage=count, weight=0)
    fitted = {}
    weights = {}
    selected = 'champion'
    if paired.ready(parts):
        fitted = paired.train(fit)
        weights = {k: paired.calibrate(parts['calibration'], k, beta) for k, beta in fitted.items()}
        selection = paired.evaluate(parts['selection'], {a: fitted[a] for a in ('B', 'C', 'D', 'E', 'joint')}, weights)
        selected = paired.choose(selection)
        # Freeze before test scoring. Never imported by a viewer or the installed champion.
        artifact = dict(study=digest(SPECS), group=group, weights=weights, models=fitted, selected=selected,
                        testAfter='2026-10-14', servingWeight=0)
        write(dest / ('candidate-' + group.replace('/', '-') + '.json'), artifact)
        summary.update(selected=selected, selection=selection, artifact=digest(artifact), calibrationScale=weights)
    else:
        summary['hold'] = 'Existing fit/calibration/selection/test thresholds not met.'
    summary.update(test=scores(test, fitted, weights, selected), references=references(fit, test), horizon=horizon(test))
    records = []
    for x in test:
        packet = x['features']
        v, w = packet['votes'], packet['weights']
        if len(v) != 7 or len(w) != 6 or not all(math.isfinite(t) and 0 <= t <= 1 for t in v + w):
            raise ValueError('Invalid frozen votes')
        records.append((x['game'], x['y'], v, w))
    summary['components'] = {name: paired_votes53.score(records, i) for i, name in enumerate(paired_votes53.NAMES)}
    before = base['test']['scores']['champion']
    for k in ('wicket', 'wicketLoss', 'runsBrier', 'runsLoss'):
        if not math.isclose(summary['test']['scores']['champion'][k][0], before[k][0], abs_tol=1e-12):
            raise ValueError('Baseline drift ' + k)
    return summary


def run(training, index, cache, previous, dest):
    if any(dest.resolve().is_relative_to(p.resolve()) for p in (training, index.parent, previous.parent)):
        raise ValueError('Isolated output required')
    if (training / 'private/server35.flag').exists():
        raise ValueError('Laptop only')
    dest.mkdir(parents=True, exist_ok=True)
    start = time.perf_counter()
    prior = json.loads(previous.read_bytes())
    manifest = dict(protocol=SPECS, code=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                    priorFileSHA256=hashlib.sha256(previous.read_bytes()).hexdigest())
    path = dest / 'protocol.json'
    if not path.exists():
        write(path, manifest)
    if digest(json.loads(path.read_bytes())) != digest(manifest):
        raise ValueError('Different study')
    with read(index) as data, read(cache) as frozen, read(training / 'private/library.db') as db, \
            read(training / 'deliveries.sqlite') as raw:
        for con in data, frozen, db, raw:
            con.execute('begin')
        meta = json.loads(frozen.execute("select info from checkpoints where step='protocol'").fetchone()[0])
        if meta['revision'] != prior['archive'] or meta['engine'] != prior['method']:
            raise ValueError('Different snapshot or champion')
        result = dict(study=digest(manifest), revision=meta['revision'], engines=meta['engine'],
                      sixth=meta['six'], startedUTC=datetime.now(timezone.utc).isoformat(), groups={})
        with paired.installed(training, meta), patch.object(paired, 'ARMS', ARMS), patch.object(paired, 'BLOCKS', BLOCKS):
            for group, base in prior['groups'].items():
                book = Book(data, *group.split('/'))
                parts, checked = paired.extract(book, frozen, db, raw, meta['revision'], observer)
                summary = evaluate(parts, base, group, dest)
                result['groups'][group] = dict(summary, checked=checked)
                print(group, checked, summary.get('selected', 'held'), round(time.perf_counter() - start, 1), flush=True)
                book.people.cache_clear()
                book.pairs.cache_clear()
        result['elapsed'] = time.perf_counter() - start
        result['cpu'] = time.process_time()
        result['endUTC'] = datetime.now(timezone.utc).isoformat()
        write(dest / 'matrix.json', result)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    for name in ('training', 'index', 'cache', 'previous', 'dest'):
        parser.add_argument(name, type=Path)
    run(**vars(parser.parse_args()))
