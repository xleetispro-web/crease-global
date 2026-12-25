"""Retrospective evaluation of frozen, already inspected checkpoint origins. No fitting."""
from collections import Counter, defaultdict
from contextlib import closing
import csv
import hashlib
import json
import math
from pathlib import Path
import random
import sqlite3

import engine_rules as rules
import history
import horizons as hz
import make_data
import session53 as cp
import session53_compare as comp
import session53_fit as fit

KEY = ('T20/male/Domestic', 'first', 20)


class Pair:
    def __init__(self):
        self.error = fit.Score()
        self.shadow = fit.Score()
        self.state = fit.Score()
        self.residual = Counter()
        self.overshoot = Counter()

    def add(self, game, y, old, new, state):
        self.error.add(game, y, old['value'], old.get('low'), old.get('high'), new['value'])
        self.shadow.add(game, y, new['value'], new['low'], new['high'])
        if state:
            self.state.add(game, y, *state, candidate=new['value'])
        for label, row in (('old', old), ('shadow', new)):
            self.residual[label] += row['value'] - y
            self.overshoot[label] += row['value'] > y

    def result(self):
        d = self.error.summary(True)
        if not d['n']:
            return dict(n=0)
        arm = self.shadow.summary()
        ablation = self.state.summary(True)
        return dict(n=d['n'], matches=d['games'], incumbent=d['mae'], direct=arm['mae'],
                    difference=d['delta'], lower=d.get('cluster95', [None])[0],
                    upper=d.get('cluster95', [None])[-1], old_coverage=d['coverage'],
                    direct_coverage=arm['coverage'], old_width=d['mean_width'], direct_width=arm['mean_width'],
                    old_bias=self.residual['old']/d['n'], direct_bias=self.residual['shadow']/d['n'],
                    old_high=self.overshoot['old']/d['n'], direct_high=self.overshoot['shadow']/d['n'],
                    ablated_n=ablation['n'], state=ablation.get('mae'), direct_triplet=ablation.get('paired_direct_mae'),
                    context_delta=ablation.get('delta'))


def bootstrap(score, repeats=5000):
    """Repeat whole matches, not overlapping checkpoints. Preserve original prefix weighting."""
    sample = list(score.by_game.values())
    if len(sample) < 30:
        return {}
    generator = random.Random(53052)
    delta, fraction = [], []
    for _ in range(repeats):
        old = new = n = 0
        for a, b, m in generator.choices(sample, k=len(sample)):
            old += a
            new += b
            n += m
        delta.append((new-old)/n)
        if old:
            fraction.append((old-new)/old)
    def limits(values):
        values.sort()
        return [values[int(p*(len(values)-1))] for p in (.025, .975)] if values else None
    return dict(replicates=repeats, delta95=limits(delta), relative_gain95=limits(fraction))


def source_digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def compare(old, measured):
    """Refuse to interpret disaggregated estimates that diverge from the frozen paired audit."""
    if old['n'] != measured['n']:
        raise ValueError('Different paired samples')
    if old['n']:
        for a,b in (('mae','incumbent'), ('paired_direct_mae','direct'), ('delta','difference'), ('games','matches')):
            if not math.isclose(old[a], measured[b], abs_tol=1e-8, rel_tol=0):
                raise ValueError('Frozen comparison failed: '+a)


def score_group(cat, rec, path, scope, stats, prior):
    fmt, gender, division = scope.split('/')
    tag = scope.replace('/','_').replace(' ','')
    frozen = path/(tag+'.private.json')
    bundles = comp.snapshot(frozen, stats['sha256'])
    frozen_bytes = frozen.read_bytes()
    if hashlib.sha256(frozen_bytes).hexdigest() != stats['sha256']:
        raise ValueError('Changed artifact')
    models = json.loads(frozen_bytes)['models']
    cfg = cp.rules(fmt)
    totals = defaultdict(Pair)
    strata = defaultdict(Pair)
    offered = Counter()
    games = cat.execute("""select id from games where format=? and gender=? and scope=? and reason=''
                           and date between ? and ? order by date,id""",
                        (fmt,gender,division,hz.START,hz.THROUGH))
    seen = 0
    for game, in games:
        raw = json.loads(make_data.decode(*rec.execute('select sha,body from records where id=?',(game,)).fetchone()))
        if raw['meta']['created']>hz.THROUGH:
            continue
        seen += 1
        for ix,m in enumerate(history.parse(raw,game)):
            m.update(number=ix+1,scope=division)
            events = m.pop('balls')
            innings = ('first','chase')[ix]
            bundle = bundles[ix]
            _, profiles, pools = bundle
            ablated = models[2*ix+1]
            if (ablated.get('arm') != 'state_only' or ablated.get('group') != cp.group(m)
                    or ablated.get('through') != fit.CUT or ablated.get('role') != 'shadow'):
                raise ValueError('Unexpected ablation')
            for s,prefix,labels,marks in fit.origins(m,events):
                rows,info = comp.run(s,prefix,m,bundle)
                x = cp.vector(m,prefix,s,profiles,pools.get(m['team'],(None,()))[1])
                for k,y in labels.items():
                    group = (scope,innings,k)
                    offered[group] += 1
                    old = info.get('rows',{}).get(str(k),{})
                    new = info.get('shadow',{}).get(str(k))
                    if old.get('kind') != 'reviewed' or not new:
                        continue
                    model = ablated['rows'].get(str(k))
                    state = cp.predict(s,k,x,model) if model and model.get('q') is not None else None
                    totals[group].add(game,y,old,new,state)
                    features = zip(cp.STATE + cp.EXTRA,x,strict=True)
                    f = dict(features)
                    for dimension, label in (('legal',s.n), ('phase',rules.phase(s.n,cfg)),
                        ('competition',m['competition']), ('outcome','reached' if k in marks else 'early end'),
                        ('prior pair', 'seen' if f['pair_seen'] else 'unknown'),
                        ('archive revision', 'revised' if raw['meta'].get('revision',1)>1 else 'original')):
                        strata[group,dimension,label].add(game,y,old,new,state)
    if seen != stats['matches']['holdout'] or seen != prior['games']:
        raise ValueError('Archive changed')
    detail = []
    for key in offered:
        _,inning,k = key
        d = totals[key].result()
        frozen_score = prior[inning]['scores']['paired/'+str(k)]
        compare(frozen_score,d)
        if frozen_score['scheduled'] != offered[key]:
            raise ValueError('Different scheduled origins')
        detail.append(dict(cohort=scope,innings=inning,endpoint=k,scheduled=offered[key],**d))
    breakdown = [dict(cohort=g[0],innings=g[1],endpoint=g[2],dimension=dim,bucket=k,**v.result())
                 for (g,dim,k),v in strata.items()]
    return dict(groups=detail,breakdown=breakdown,bootstrap=bootstrap(totals[KEY].error) if KEY in totals else None)


def extract(archive, private, old, out):
    import engine_global as eg
    if Path(eg.__file__).resolve().parent != archive or out == archive or archive in out.parents:
        raise ValueError('Require read-only installed baseline and separate private report')
    hz.ROOT = archive
    new = out/'Disaggregated.json'
    if new.exists():
        raise ValueError('Use a fresh private audit folder')
    x,y = old/'Checkpoint53.json',old/'Audit53.json'
    fitted = json.loads(x.read_bytes())
    prior = json.loads(y.read_bytes())
    if not fitted['complete'] or not prior['complete'] or not (fitted['version'] == prior['version'] == cp.VERSION):
        raise ValueError('Unverified comparison')
    body = dict(start=fit.utc(),input_hashes={p.name:source_digest(p) for p in (x,y)},
                stages={},new_training=0,live=False,promoted=False)
    with closing(sqlite3.connect((archive/'world.db').as_uri()+'?mode=ro&immutable=1',uri=True)) as cat, \
            closing(sqlite3.connect((archive/'deliveries.sqlite').as_uri()+'?mode=ro&immutable=1',uri=True)) as rec:
        for scope,stats in fitted['groups'].items():
            if not stats['matches'].get('holdout'):
                continue
            body['stages'][scope] = score_group(cat,rec,private,scope,stats,prior['groups'][scope])
            print(scope,fit.utc(),flush=True)
    body['end'] = fit.utc()
    fit.save(new,body)



def explanation(d):
    if not d['n']:
        return 'No common approved origins'
    if d['difference'] <= 0:
        return 'Lower reported MAE' if d['difference'] < 0 else 'Equal reported MAE'
    if d['n'] != d['ablated_n']:
        return 'Ablation omitted at least one common origin'
    if d['state'] <= d['incumbent']:
        return 'Context reversed a competitive state model'
    if d['context_delta'] > 0:
        return 'State model lagged and context increased error'
    return 'State model lagged despite partial recovery from context'


def adjust(cells):
    """Descriptive familywise screen over all paired groups. Untestable groups stay in the family."""
    for d in cells:
        d['diagnosis'] = explanation(d)
        d['p'] = d['holm'] = None
        if d.get('lower') is not None and d['upper'] > d['lower']:
            se = (d['upper']-d['lower'])/3.92
            d['p'] = math.erfc(abs(d['difference'])/se/math.sqrt(2))
    paired = [d for d in cells if d['n']]
    last = 0
    for rank,d in enumerate(sorted((d for d in paired if d['p'] is not None),key=lambda d:d['p'])):
        last = min(1,max(last,(len(paired)-rank)*d['p']))
        d['holm'] = last


def table(path, rows):
    with path.open('x',encoding='utf-8-sig',newline='') as f:
        header = list(dict.fromkeys(k for row in rows for k in row))
        writer = csv.DictWriter(f,fieldnames=header)
        writer.writeheader()
        for row in rows:
            safe = {k:("'"+v if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@')) else v)
                    for k,v in row.items()}
            writer.writerow(safe)


def export(out):
    raw = json.loads((out/'Disaggregated.json').read_bytes())
    stages = list(raw['stages'].values())
    rows = [d for g in stages for d in g['groups']]
    adjust(rows)
    detail = [d for g in stages for d in g['breakdown']]
    for row in rows:
        if not row['n']:
            continue
        subset = [d for d in detail if all(row[k]==d[k] for k in ('cohort','endpoint','innings'))]
        for dimension in ('phase','outcome','competition','prior pair','archive revision','legal'):
            s = [d for d in subset if d['dimension']==dimension]
            if (sum(d['n'] for d in s)!=row['n'] or
              not math.isclose(sum(d['n']*d['difference'] for d in s)/row['n'],row['difference'],abs_tol=1e-7)):
                raise ValueError('Stratum could not be reconciled')
        # Explain where aggregate excess absolute error accumulated. Do not select a model here.
        for dimension in ('phase','competition'):
            b = max((d for d in subset if d['dimension']==dimension),key=lambda d:d['n']*d['difference'])
            if b['difference']>0:
                row[dimension+'_largest_excess'] = b['bucket']
                row[dimension+'_matches'] = b['matches']
                row[dimension+'_delta'] = b['difference']
    matched = [d for d in rows if d['n']]
    worse = [d for d in matched if d['difference']>0]
    adjusted = [d for d in matched if d['holm'] is not None and d['holm'] < .05]
    table(out/'AllGroups.csv',rows)
    table(out/'Regressions.csv',worse)
    table(out/'Strata.csv',detail)
    print(dict(paired=len(matched),origins=sum(d['n'] for d in matched),regressed=len(worse),
               reasons=Counter(d['diagnosis'] for d in worse),adjusted_lower=sum(d['difference']<0 for d in adjusted),
               adjusted_higher=sum(d['difference']>0 for d in adjusted),strata=len(detail)))
