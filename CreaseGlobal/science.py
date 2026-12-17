"""Retrospective, first-innings opening forecasts. Run from this directory with embedded Python.

The training pipeline only passes Opening objects to predictors. Outcomes, including the
match's end date, are confined to eligibility, training, historical settlement and scoring.
"""
from bisect import bisect_left
from collections import Counter, defaultdict, deque
from dataclasses import dataclass, asdict
from datetime import date
from hashlib import sha256
from itertools import groupby
from math import ceil, log
from pathlib import Path
from random import Random
from statistics import fmean
from zipfile import ZipFile
import csv
import gzip
import heapq
import json


# Fixed milestones. One binary event per match. They are also fixed training centers.
MILESTONE = {'T20': 160, 'T20I': 160, 'ODI': 250, 'List A': 250,
             'Test': 300, 'First-class': 300, 'Hundred': 130, 'T10': 100}
TRAIN_END = '2023-01-01'
TEST = '2024-01-01'
LAG = 2  # use completed scores at least two calendar dates old
VERSION = 'Opening ridge v1'


@dataclass(frozen=True)
class Opening:
    id: str
    date: str
    format: str
    gender: str
    circuit: str
    competition: str
    venue: str
    batting: str
    fielding: str


@dataclass(frozen=True)
class Label:
    start: Opening
    last_day: str
    score: int


def ordinal(day):
    return date.fromisoformat(day).toordinal()


def category(info):
    kind = info['match_type']
    quota = info.get('overs'), info.get('balls_per_over')
    if kind == 'T20' and quota == (20, 5) and 'hundred' in info.get('event', {}).get('name', '').lower():
        return 'Hundred', 100
    if kind in ('T20', 'IT20') and quota == (20, 6):
        return ('T20I' if info['team_type'] == 'international' else 'T20'), 120
    if kind in ('ODI', 'ODM') and quota == (50, 6):
        return ('ODI' if kind == 'ODI' else 'List A'), 300
    if kind in ('Test', 'MDM') and quota == (None, 6):
        return ('Test' if kind == 'Test' else 'First-class'), None
    if kind == 'T10' and quota == (10, 6):
        return 'T10', 60
    raise ValueError('Unsupported allocation')


def first_innings(game, key, code):
    info = game['info']
    fmt, limit = category(info)
    dates = info['dates']
    if (len(dates) != 1 and limit) or info.get('outcome', {}).get('method'):
        raise ValueError('Exceptional conditions or multi-day limited match')
    if not dates or dates != sorted(dates) or not game.get('innings'):
        raise ValueError('Missing dates or innings')
    innings = game['innings'][0]
    if any(innings.get(k) for k in ('forfeited', 'super_over', 'miscounted_overs', 'penalty_runs', 'target')):
        raise ValueError('Unsupported first-innings adjustment')
    if limit and innings.get('declared'):
        raise ValueError('Declaration in limited match')
    bat = innings['team']
    teams = info['teams']
    if len(set(teams)) != 2 or bat not in teams or info['gender'] not in ('male', 'female'):
        raise ValueError('Invalid identity')
    field = next(t for t in teams if t != bat)
    total = legal = lost = 0
    for i, over in enumerate(innings['overs']):
        if over['over'] != i or legal != i*info['balls_per_over']:
            raise ValueError('Over gap')
        for d in over['deliveries']:
            if lost >= 10 or (limit and legal >= limit):
                raise ValueError('Delivery after completion')
            r, extras = d['runs'], d.get('extras', {})
            if (not all(type(v) is int and v >= 0 for v in
                        [r['batter'], r['total'], r['extras'], *extras.values()])
                    or sum(extras.values()) != r['extras'] or r['batter'] + r['extras'] != r['total']
                    or (extras.get('wides') and extras.get('noballs'))):
                raise ValueError('Run accounting')
            legal += not (extras.get('wides') or extras.get('noballs'))
            total += r['total']
            lost += sum(w['kind'] != 'retired hurt' for w in d.get('wickets', []))
    if not legal or lost > 10 or not (legal == limit or lost == 10 or innings.get('declared')):
        raise ValueError('Incomplete or unsupported first innings')
    tour = info.get('event', {}).get('name') or code
    start = Opening(key, dates[0], fmt, info['gender'], code, tour, info.get('venue') or '', bat, field)
    return Label(start, dates[-1], total)


def read_archive(path, inspect=None):
    rows, rejected, seen = [], Counter(), set()
    with ZipFile(path) as z:
        manifest = [line.split(' - ') for line in z.read('README.txt').decode().splitlines()]
        codes = {r[4]: r[2] for r in manifest if len(r) >= 6 and r[1] in ('club', 'international')}
        for f in z.infolist():
            if not f.filename.endswith('.json'):
                continue
            key = f.filename[:-5]
            if key not in codes or key in seen or f.file_size > 5_000_000:
                raise ValueError('Archive identity or file size failure')
            seen.add(key)
            try:
                game = json.loads(z.read(f))
                row = first_innings(game, key, codes[key])
            except (KeyError, ValueError, IndexError) as e:
                rejected[str(e)] += 1
                continue
            rows.append(row)
            if inspect is not None:
                inspect(row, game)
    if seen != set(codes):
        raise ValueError('Manifest mismatch')
    return sorted(rows, key=lambda r: (r.start.date, r.start.id)), rejected


def pool(values, prior, weight):
    return (sum(values) + weight * prior) / (len(values) + weight)


class History:
    """Separate instance for every gender and form, including separate domestic and T20I."""
    def __init__(self, fmt, gender):
        self.group = fmt, gender
        self.center = MILESTONE[fmt]
        self.data = defaultdict(lambda: deque(maxlen=150))
        self.latest = 0

    def keys(self, x):
        assert self.group == (x.format, x.gender)
        return [('all',), ('circuit', x.circuit), ('venue', x.venue),
                ('batting', x.batting), ('fielding', x.fielding)]

    def add(self, row):
        self.latest = max(self.latest, ordinal(row.last_day))
        for k in self.keys(row.start):
            if k[-1]:
                self.data[k].append(row.score)

    def features(self, x):
        if self.latest and self.latest + LAG > ordinal(x.date):
            raise ValueError('Unavailable historical information')
        all_scores, circ, venue, bat, field = [list(self.data[k]) for k in self.keys(x)]
        base = pool(all_scores, self.center, 10)
        typical = pool(circ[-60:], base, 8)
        # Scale deviations to keep a common penalty sensible across formats.
        scale = self.center/5
        features = (1., (base-self.center)/scale, (typical-base)/scale,
                    (pool(circ[-15:], typical, 10)-typical)/scale,
                    (pool(venue[-30:], typical, 8)-typical)/scale,
                    (pool(bat[-20:], typical, 5)-typical)/scale,
                    (pool(field[-20:], typical, 5)-typical)/scale)
        return features, typical


def fit(samples, indices):
    """Ridge with an unpenalized intercept and a fixed penalty of five."""
    a = [[sum(x[i]*x[j] for x, y in samples) + 5*int(i == j and i != 0) for j in indices]
         + [sum(x[i]*y for x, y in samples)] for i in indices]
    for i in range(len(a)):
        pivot = max(range(i, len(a)), key=lambda j: abs(a[j][i]))
        a[i], a[pivot] = a[pivot], a[i]
        if abs(a[i][i]) < 1e-9:
            raise ArithmeticError('Singular training data')
        a[i] = [v / a[i][i] for v in a[i]]
        for j in range(len(a)):
            if i != j:
                a[j] = [u - a[j][i] * v for u, v in zip(a[j], a[i])]
    return {i: r[-1] for i, r in zip(indices, a)}


def point(x, center, weights):
    return max(0., center + sum(x[i] * w for i, w in weights.items()))


def interval(estimate, residuals, milestone):
    if len(residuals) < 20:
        raise ValueError('Insufficient calibration matches')
    n = len(residuals)
    width = sorted(map(abs, residuals))[ceil(.8*(n+1))-1]
    # Jeffreys pseudo-count on exceedances from held-back residuals.
    prob = (n - bisect_left(sorted(residuals), milestone-estimate) + .5)/(n+1)
    return max(0., estimate-width), estimate+width, prob


def group_predictions(rows, train_end, test, walk=True):
    hist = History(rows[0].start.format, rows[0].start.gender)
    queue, training, outputs = [], [], {}
    errors, forecasts = defaultdict(list), []
    stats = Counter()
    for day, block in groupby(rows, key=lambda r: r.start.date):
        # Freeze all pre-test results at the agreed boundary for the frozen comparison.
        cutoff = min(ordinal(day), ordinal(test)) if not walk else ordinal(day)
        while queue and queue[0][0] <= cutoff:
            _, _, prior = heapq.heappop(queue)
            hist.add(prior)
        if day >= train_end and not outputs and len(training) >= 25:
            for name, fields in [('estimate', range(7)), ('no_teams', range(5)),
                                 ('no_venue', (0,1,2,3,5,6))]:
                outputs[name] = fit(training, fields)
        today = list(block)
        for row in today:
            x = row.start
            features, typical = hist.features(x)
            if day < train_end:
                if ordinal(row.last_day)+LAG <= ordinal(train_end):
                    training.append((features, row.score - hist.center))
                    stats['training'] += 1
                else:
                    stats['embargo'] += 1
                continue
            if not outputs:
                stats['insufficient_training'] += 1
                continue
            estimates = {k: point(features, hist.center, w) for k, w in outputs.items()}
            if day < test:
                if ordinal(row.last_day)+LAG <= ordinal(test):
                    for k in ('all', x.circuit):
                        errors[k].append(row.score - estimates['estimate'])
                    stats['calibration'] += 1
                else:
                    stats['embargo'] += 1
                continue
            if len(errors['all']) < 20:
                stats['insufficient_calibration'] += 1
                continue
            calibration = x.circuit if len(errors[x.circuit]) >= 40 else 'all'
            low, high, prob = interval(estimates['estimate'], errors[calibration], hist.center)
            prediction = dict(**asdict(x), **estimates, baseline=typical, low=low, high=high,
                              probability=prob, threshold=hist.center, calibration=calibration,
                              history_through=date.fromordinal(hist.latest).isoformat())
            # Maintain predictions separately from labels until the scoring pass.
            forecasts.append(prediction)
            stats['test'] += 1
        for row in today:
            heapq.heappush(queue, (ordinal(row.last_day) + LAG, row.start.id, row))
    return forecasts, dict(stats)


def evaluate(rows, train_end=TRAIN_END, test=TEST, walk=True):
    if not train_end < test:
        raise ValueError('Split order')
    by, predictions, counts = defaultdict(list), [], {}
    for r in rows:
        by[r.start.format, r.start.gender].append(r)
    for group, sample in sorted(by.items()):
        sample.sort(key=lambda r: (r.start.date, r.start.id))
        fc, stats = group_predictions(sample, train_end, test, walk)
        counts[' '.join(group)] = stats
        predictions.extend(fc)
    predictions.sort(key=lambda r: (r['date'], r['id']))
    return predictions, counts


def canonical(obj):
    return json.dumps(obj, sort_keys=True, allow_nan=False, separators=(',',':'))


def save_forecasts(path, forecasts):
    previous = '0'*64
    with gzip.open(path, 'wt', encoding='utf8', newline='\n') as f:
        for fc in forecasts:
            previous = sha256((previous+canonical(fc)).encode('utf8')).hexdigest()
            f.write(canonical(dict(fc, digest=previous))+'\n')
    return previous


def score(rows, forecasts):
    labels = {r.start.id: r.score for r in rows}
    results = []
    for r in forecasts:
        y, p = labels[r['id']], r['probability']
        event = int(y >= r['threshold'])
        results.append(dict(r, actual=y, event=event, mae=abs(r['estimate']-y),
                     base_error=abs(r['baseline']-y), bias=r['estimate']-y,
                     width=r['high']-r['low'], coverage=int(r['low'] <= y <= r['high']),
                     brier=(p-event)**2, logloss=-log(p if event else 1-p)))
    return results


def summary(s):
    out = {'n': len(s)}
    for k in ['mae', 'bias', 'width', 'coverage', 'base_error', 'brier', 'logloss']:
        out['baseline' if k == 'base_error' else k] = round(fmean(x[k] for x in s), 6)
    for key in ('no_venue', 'no_teams'):
        out[key] = round(fmean(abs(x[key]-x['actual']) for x in s), 6)
    return out


def bootstrap(s):
    # Paired, by match start calendar date. Retain within-day correlations.
    groups = defaultdict(list)
    for r in s:
        groups[r['date']].append(r['mae']-r['base_error'])
    days = [(len(g), sum(g)) for g in groups.values()]
    rng = Random(59)
    deltas = []
    for _ in range(1000):
        counts, errors = zip(*rng.choices(days, k=len(days)))
        deltas.append(sum(errors)/sum(counts))
    deltas.sort()
    return [round(deltas[i], 3) for i in (24,974)]


def table(s, dim):
    by = defaultdict(list)
    for row in s:
        label = row['date'][:4] if dim == 'year' else row[dim]
        by[row['format'], row['gender'], label].append(row)
    for (fmt, gender, label), data in sorted(by.items()):
        yield dict(format=fmt, gender=gender, dimension=dim, label=label, **summary(data),
                   status='Sparse' if len(data)<50 else 'Review')


def groups(s):
    by = defaultdict(list)
    for r in s:
        by[r['format'],r['gender']].append(r)
    for (fmt, gender), data in sorted(by.items()):
        bins = defaultdict(list)
        for r in data:
            bins[int(r['probability'] * 10)].append(r)
        curve = [dict(bin=i, n=len(v), expected=round(fmean(r['probability'] for r in v),6),
                      observed=round(fmean(r['event'] for r in v),6)) for i,v in sorted(bins.items())]
        years = sorted({r['date'][:4] for r in data})
        first, last = [summary([r for r in data if r['date'].startswith(y)]) for y in [years[0], years[-1]]]
        delta = last['mae']-first['mae']
        drift = ('sparse' if min(first['n'],last['n']) < 50 else
                 'review' if abs(delta) > .15*first['mae'] else 'below threshold')
        yield dict(format=fmt, gender=gender, threshold=MILESTONE[fmt], **summary(data),
                   calibration=curve, drift=drift, mae_change=round(delta,4), delta_ci=bootstrap(data))


def write_csv(data, path):
    with open(path, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(data[0]))
        w.writeheader()
        for row in data:
            # Protect spreadsheet users from archive-supplied formula text.
            w.writerow({k: ("'"+v if isinstance(v,str) and v.lstrip().startswith(('=', '+', '-', '@')) else v)
                        for k,v in row.items()})


def main():
    path = Path('all_json.zip')
    rows, excluded = read_archive(path)
    forecasts, split = evaluate(rows)
    frozen, _ = evaluate(rows, walk=False)
    assert [x['id'] for x in forecasts] == [x['id'] for x in frozen]
    # Lock model outputs without labels before computing the evaluation data.
    head = save_forecasts('science_walk.jsonl.gz', forecasts)
    frozen_head = save_forecasts('science_frozen.jsonl.gz', frozen)
    results, static = score(rows, forecasts), score(rows, frozen)
    write_csv([r for dim in ('competition','circuit','venue','year') for r in table(results, dim)],
              'science_segments.csv')
    write_csv([dict(id=r['id'], actual=r['actual']) for r in results], 'science_outcomes.csv')
    # Legacy support from a separate, audited historical selection. Exact same matches.
    cohort = json.loads(Path('science_cohort.json').read_text(encoding='utf8'))
    ids = set(cohort['ids'])
    ipl = [r for r in rows if r.start.id in ids]
    if len(ipl) != len(ids) or any(r.start.circuit!='IPL' for r in ipl):
        raise ValueError('IPL cohort mismatch')
    fc, sizes = evaluate(ipl, '2022-01-01', '2023-05-18')
    if [r['id'] for r in fc] != cohort['test']:
        raise ValueError('Held-out IDs differ from reference')
    ipl_head = save_forecasts('science_ipl_openings.jsonl.gz', fc)
    same = score(ipl, fc)
    older = json.loads(Path('science_reproduction.json').read_text(encoding='utf8'))
    legacy = older['Indian Premier League/T20']['opening_first_innings']['holdout']
    report = dict(model=VERSION, testStart=TEST, trainEnd=TRAIN_END, legacy=legacy,
                  overall=dict(**summary(results), delta_ci=bootstrap(results)), groups=list(groups(results)),
                  frozen=summary(static), frozenGroups=list(groups(static)),
                  ipl=dict(**summary(same), delta_ci=bootstrap(same)), iplSplit=sizes,
                  archive=sha256(path.read_bytes()).hexdigest(), eligible=len(rows), excluded=excluded,
                  splits=split, walkDigest=head, frozenDigest=frozen_head, iplDigest=ipl_head)
    Path('science.json').write_text(json.dumps(report, indent=2), encoding='utf8')
    for k in ('legacy','overall','frozen','ipl','splits','excluded'):
        print(k, report[k])


if __name__ == '__main__':
    main()
