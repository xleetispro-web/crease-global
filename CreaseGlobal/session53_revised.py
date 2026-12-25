"""Read-only historical revised-term arithmetic checks. No statistical inference or fitting."""
from collections import Counter
from contextlib import closing
import json
import math
import sqlite3

import chase48
import engine_rules
import history
import make_data
import session53
import session53_fit as fit


def legal_count(text):
    """Independent six-ball cricket-notation parser for the historical control."""
    over, _, ball = str(text).partition('.')
    if over.isascii() and over.isdigit() and (not ball or ball in '012345' and len(ball)==1):
        return int(over)*6+int(ball or 0)


def convert(innings):
    if any(innings.get(k) for k in ('penalty_runs','miscounted_overs','super_over','forfeited','declared')):
        raise ValueError('Unsupported innings flags')
    events = []
    legal = lost = 0
    for over in innings['overs']:
        if over['over']*6 != legal:
            raise ValueError('Nonstandard over')
        for delivery in over['deliveries']:
            runs = delivery['runs']
            x = delivery.get('extras',{})
            wicket = [w for w in delivery.get('wickets',[]) if w['kind'] != 'retired hurt']
            if len(wicket)>1 or lost>=10 or sum(x.values())!=runs['extras']:
                raise ValueError('Unsettled historical event')
            b = dict(runs=runs['total'], bat=runs['batter'], extras=runs['extras'],
                     legal=not (x.get('wides') or x.get('noballs')), wicket=bool(wicket),
                     wide=x.get('wides',0), noball=x.get('noballs',0))
            session53.event(b)
            legal += int(b['legal'])
            lost += int(b['wicket'])
            events.append(b)
    return events


def assertions(game, fmt, target, events):
    """Use final recorded terms to exercise the arithmetic only. Never backdate a forecast."""
    maximum = legal_count(target['overs'])
    need = target['runs']
    if not maximum or maximum>engine_rules.LIMITS[fmt][0] or type(need)!=int or not 0<need<2000:
        raise ValueError('Missing or conflicting terms')
    n = sum(b['legal'] for b in events)
    if not n or n>maximum or sum(b['runs'] for b in events[:-1])>=need:
        raise ValueError('Delivery clock conflicts with final terms')
    run = used = lost = 0
    sample = None
    at = {max(1,n//2),maximum-6,n}
    tested = boundary = 0
    for index,b in enumerate(events,1):
        run += b['runs']
        used += b['legal']
        lost += b['wicket']
        if (not b['legal'] or used not in at) and index != len(events):
            continue
        finished = index == len(events)
        left = maximum-used
        over = f'{used//6}.{used%6}'
        f = dict(id=game, innings=2, format=fmt, revised=True,
                 rpc_target=need, rpc_overs=target['overs'], events=events[:index],
                 status='Completed' if finished else 'Live',
                 provider_status='Recorded' if finished else '2nd innings',
                 periods=[dict(innings=2,runs=run,wickets=lost,overs=over)])
        observed = chase48.read(f)
        if (observed.get('remaining')!=left or observed.get('required')!=max(0,need-run) or
                observed.get('limit')!=maximum or observed.get('target')!=need):
            raise AssertionError('Revised score arithmetic mismatch')
        if finished:
            if 'rate' in observed or 'windows' in observed:
                raise AssertionError('Post-match horizon')
            continue
        if left==0 or lost>=10:
            raise ValueError('Truncated legal clock')
        if not math.isclose(observed['rate'],(need-run)*6/left):
            raise AssertionError('Wrong required rate')
        next_fits = used//6*6+12 <= maximum
        if ('next' in observed['windows'])!=next_fits or any(v>left for v in observed['windows'].values()):
            raise AssertionError('Horizon past official end')
        m = dict(format=fmt,number=2,target=need,rpc_target=need,rpc_overs=target['overs'])
        p = dict(verified=True,clock=dict(legal=used,score=run,lost=lost))
        if session53.review(m,f['events'],p,{})['status']!='Withheld':
            raise AssertionError('Revised state reached regulation path')
        for status in ('Rain Delay','Innings break','Abandoned'):
            if 'rate' in chase48.read(dict(f,provider_status=status)):
                raise AssertionError('Interrupted chase estimated')
        tested += 1
        boundary += left==6 and used%6==0
        if sample is None:
            sample = dict(attempt=index,over=over,runs=run,wickets=lost,required=need-run,
                          remaining=left,rate=observed['rate'])
    if not tested:
        raise ValueError('No pre-end test prefix')
    return tested,boundary,sample


def inspect(cat,rec):
    reasons = Counter()
    fmt_counts = Counter()
    test_prefixes = boundary_cases = 0
    examples = {}
    guards = Counter()
    # Exclude the current period and anything created after the development years.
    rows = cat.execute("""SELECT id,date,format,reason FROM games
             WHERE reason in ('Revised target','Modified conditions') AND date<'2026'
             ORDER BY date desc,id""")
    for game,day,fmt,reason in rows:
        raw = json.loads(make_data.decode(*rec.execute('SELECT sha,body FROM records WHERE id=?',(game,)).fetchone()))
        if raw['meta']['created'] >= '2026':
            reasons['Outside creation cutoff'] += 1
            continue
        if fmt not in ('T20','ODI','List A') or raw['info'].get('balls_per_over')!=6:
            reasons['Unsupported format'] += 1
            continue
        if len(raw['innings'])!=2:
            reasons['Unsupported innings count'] += 1
            continue
        target = raw['innings'][1].get('target',{})
        if not target.get('runs') or not target.get('overs'):
            reasons['No explicit target and limit'] += 1
            continue
        method = raw['info']['outcome'].get('method')
        if reason!='Revised target' and method not in ('D/L','VJD'):
            reasons['Other modification'] += 1
            continue
        try:
            history.parse(raw,game)
        except ValueError:
            guards['regulation_import_refused'] += 1
        else:
            raise AssertionError('Modified archive case accepted by historical fit')
        try:
            events = convert(raw['innings'][1])
            tests,boundary,sample = assertions(game,fmt,target,events)
        except ValueError as exc:
            reasons[str(exc)] += 1
            continue
        guards['arithmetic_verified_games'] += 1
        fmt_counts[fmt] += 1
        test_prefixes += tests
        boundary_cases += boundary
        label = fmt+' '+(method or reason)
        examples.setdefault(label,dict(date=day,id=game,recorded_terms=target,prefix=sample))
    return dict(source='Cricsheet through development year 2025, explicit recorded final terms only.',
                scope='Retrospective arithmetic stress tests with recorded deliveries. Time of revision unknown. '
                      'No prediction, fitted model, verified live timestamp, independent settlement or promotion.',
                guards=guards,formats=fmt_counts,skips=reasons,arithmetic_prefixes=test_prefixes,
                last_over_boundary_checks=boundary_cases,examples=examples)


def execute(archive,out):
    if archive==out or archive in out.parents or (out/'Revised.json').exists():
        raise ValueError('Select a fresh private output')
    with closing(sqlite3.connect((archive/'world.db').as_uri()+'?mode=ro&immutable=1',uri=True)) as cat, \
         closing(sqlite3.connect((archive/'deliveries.sqlite').as_uri()+'?mode=ro&immutable=1',uri=True)) as rec:
        data = inspect(cat,rec)
    fit.save(out/'Revised.json',data)
    print(json.dumps(data,indent=2))
