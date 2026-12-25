"""Validate the exact frozen vote archive and evaluate regulation chases by prefix and match."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_study54 as study
import archive29
import argparse
import hashlib
import json
import math
from collections import defaultdict


def regulation(rows):
    if not rows:
        return dict(n=0)
    totals = defaultdict(list)
    for group, outcome, prob in rows:
        if outcome not in ('chase', 'defense') or not math.isfinite(prob) or not 0 <= prob <= 1:
            raise ValueError('No definitive regulation label')
        if totals[group] and totals[group][0][0] != outcome:
            raise ValueError('Inconsistent chase labels')
        totals[group].append((outcome, prob))
    y = [int(outcome == 'chase') for _, outcome, _ in rows]
    chances = [prob for _, _, prob in rows]
    errors = [(p - event)**2 for p, event in zip(chances, y)]
    loss = [-math.log(max(1e-15, p if event else 1 - p)) for p, event in zip(chances, y)]
    n = len(y)
    groups = len(totals)
    brier = sum(errors) / n
    interval = None
    if groups >= 30:
        v = sum(sum((int(o == 'chase') - p)**2 - brier for o, p in events)**2 for events in totals.values())
        half = 1.96 * math.sqrt(v * groups / (groups - 1)) / n
        interval = [brier - half, brier + half]
    cal = study.paired.calibration([dict(top=p, hit=y0) for p, y0 in zip(chances, y)], 'run')
    return dict(n=n, games=groups, frequency=sum(y)/n, brier=brier, logLoss=sum(loss)/n,
                interval95=interval, calibration5=cal)


def verify(index, cache, old_engines, results, output):
    study_results = json.loads((results / 'matrix.json').read_bytes())
    protocol = json.loads((results / 'protocol.json').read_bytes())
    engines = json.loads(old_engines.read_bytes())
    if (study.digest(protocol) != study_results['study']
            or hashlib.sha256(Path(study.__file__).read_bytes()).hexdigest() != protocol['code']):
        raise ValueError('Study integrity')
    if (engines['engine'] != study_results['engines'] or engines['six'] != study_results['sixth']
            or engines['revision'] != study_results['revision']):
        raise ValueError('Wrong engine bundle')
    doc = dict(weight=0, source='Frozen historical archive. No actual live forecasts.', groups={})
    with study.read(index) as data, study.read(cache) as frozen:
        data.execute('begin')
        frozen.execute('begin')
        for group, v in study_results['groups'].items():
            if v.get('artifact'):
                obj = json.loads((results / ('candidate-' + group.replace('/', '-') + '.json')).read_bytes())
                if study.digest(obj) != v['artifact'] or obj['servingWeight'] != 0:
                    raise ValueError('Wrong model')
            old = engines['groups'][group]
            if not (old['n'] == v['test']['n'] and old['games'] == v['test']['games']):
                raise ValueError('Changed coverage')
            for name, data0 in old['comparison'].items():
                for key in ('brier', 'logLoss', 'calibration2'):
                    if abs(data0[key] - v['components'][name][key]) > 1e-12:
                        raise ValueError('Vote mismatch')
            origins, cases, seen = [], [], set()
            for g in data.execute("""select * from game where fmt=? and gender=? and scope=? and hold=''
                          and day>='2026-10-15' and available<'2026-12-15' order by day,id""", group.split('/')):
                if study.paired.prior.split(g) != 'test':
                    continue
                row = frozen.execute("""select packet from snapshots join active using(id,sha)
                                    where ver=? and id=? and sha=?""",
                                     (study_results['revision'], g['id'], g['sha'])).fetchone()
                if not row:
                    continue
                for r in archive29.unpack(row[0])['rows']:
                    origins.append((g['id'], r['prefix']))
                    if 'chase' not in r['est']:
                        continue
                    key = (r['game'], r['i'], r['attempt'])
                    if key in seen or r['i'] != 2 or not r['target'] or r['game'] != g['id']:
                        raise ValueError('Invalid chase target')
                    seen.add(key)
                    cases.append((g['id'], r['labels']['result'], r['est']['chase'][0]))
            if study.digest(origins) != v['testOrigins']:
                raise ValueError('Changed game set')
            doc['groups'][group] = dict(votes=7, metricsVerified=['brier', 'logLoss', 'calibration2'],
                                        n=len(origins), regulationChase=regulation(cases))
    study.write(output, doc)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    for name in ('index', 'cache', 'old_engines', 'results', 'output'):
        parser.add_argument(name, type=Path)
    verify(**vars(parser.parse_args()))
