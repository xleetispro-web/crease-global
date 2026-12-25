"""Companion fit-only reference for the frozen 53B paired study. Does not fit a challenger."""
import sys
from pathlib import Path
if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import math
import json
from collections import Counter
import matrix53_researchB as paired


def constant_law(rows):
    """One pseudocount per run class, including five in 'other'. Uniform Beta prior on wicket."""
    if not rows:
        raise ValueError('No fit rows')
    counts = Counter(range(7))
    counts.update(row['runs'] for row in rows)
    wicket = (1 + sum(row['y'] for row in rows)) / (2 + len(rows))
    return [(runs, w, n * p / (len(rows) + 7))
            for runs, n in sorted(counts.items()) for w, p in enumerate([1 - wicket, wicket])]


def reference(rows, game_input):
    law = constant_law(rows)
    test = [dict(row, law=law) for row in game_input]
    summary = paired.evaluate(test, {}, {})
    summary['scores'] = {k: (v[0] if isinstance(v, tuple) else v)
                         for k, v in summary['scores']['champion'].items()}
    summary['fitRates'] = paired.values(law)
    return summary


def compare(group, book, cache, frozen, data):
    rows = {'fit': [], 'test': []}
    # Do not even request a packet outside the two fixed periods.
    for g in sorted(book.all.values(), key=lambda game: (game['day'], game['id'])):
        if not paired.eligible(g) or g['hold']:
            continue
        fold = paired.prior.split(g)
        if fold not in rows:
            continue
        packet = cache.execute("""select packet from snapshots join active using (id,sha)
                                   where id=? and sha=? and ver=?""", (g['id'], g['sha'], frozen)).fetchone()
        if not packet:
            continue
        for r in paired.archive29.unpack(packet[0])['rows']:
            if r['game'] != g['id'] or r['day'] != g['day']:
                raise ValueError('Game mismatch')
            rows[fold].append(dict(game=r['game'], prefix=r['prefix'], runs=r['labels']['runs'],
                                   y=r['labels']['wicket']))
    if data['testOrigins'] != paired.digest([(r['game'], r['prefix']) for r in rows['test']]):
        raise ValueError('Unpaired origins ' + group)
    for k, part in rows.items():
        if data['splits'][k] != [len(part), len({row['game'] for row in part})]:
            raise ValueError('Inconsistent support ' + group)
    summary = reference(rows['fit'], rows['test'])
    for key in ['n', 'games', 'runCounts', 'wicketRate']:
        if data['test'][key] != summary[key]:
            raise ValueError('Labels changed ' + group)
    if (not math.isclose(sum(summary['fitRates'][:-1]), 1)
            or not 0 < summary['fitRates'][-1] < 1):
        raise ValueError('Invalid reference distribution')
    return summary


def run(index, pulse, dest):
    dest = Path(dest)
    paired_file = dest / 'paired.json'
    scores = json.loads(paired_file.read_bytes())
    if scores['protocol'] != paired.digest(paired.PROTOCOL):
        raise ValueError('Different protocol')
    output = dict(archive=scores['archive'], pairedSHA256=paired.filehash(paired_file),
                  reference='Constant within cohort. Fit period only. One pseudocount per run class and wicket label.',
                  groups={})
    with paired.read(Path(index)) as d, paired.read(Path(pulse)) as s:
        d.execute('begin')
        s.execute('begin')
        for group, data in scores['groups'].items():
            book = paired.Book(d, *group.split('/'))
            output['groups'][group] = compare(group, book, s, scores['archive'], data)
            print(group, *(round(output['groups'][group]['scores'][key], 8)
                           for key in ('wicket', 'wicketLoss', 'runsBrier', 'runsLoss', 'mae', 'coverage')))
    (dest / 'reference.json').write_text(json.dumps(output, indent=2, allow_nan=False), encoding='utf8')


if __name__ == '__main__':
    run(*sys.argv[1:])
