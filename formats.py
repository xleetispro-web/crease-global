"""Long-form match and innings estimates at observed checkpoints. No current outcome access."""
import gzip
import json
import sqlite3
from collections import Counter
from contextlib import closing
from datetime import date as Date
from functools import lru_cache
from math import exp, floor, ceil
from pathlib import Path

from engine_global import event


ROOT = Path(__file__).resolve().parent
VERSION = 'long-form-1'
TEST = '2024-01-01'
GROUPS = ('Test', 'First-class')


def require(ok, message):
    if not ok:
        raise ValueError(message)


def integer(value, start=0, finish=10000):
    return type(value) is int and start <= value <= finish


def t10_state(balls, target=None, *, powerplay_overs=None):
    """Standard six-ball, ten-over exercise only. Powerplay depends on competition."""
    require(target is None or integer(target, 1), 'Invalid target')
    require(powerplay_overs is None or integer(powerplay_overs, 1, 10), 'Invalid powerplay')
    score = legal = outs = 0
    free = done = False
    order, assigned = {}, Counter()
    for b in balls:
        require(not done, 'Delivery after innings end')
        r, bat, valid, wicket, extras = event(b)
        wide, nb = b.get('wide',0), b.get('noball',0)
        require(valid or wide or nb, 'Classify illegal delivery before continuing')
        bowler = b.get('bowler_id') or b.get('bowler')
        require(isinstance(bowler,str) and bowler.strip(), 'Missing bowler')
        over = legal//6
        if over not in order:
            require(order.get(over-1) != bowler, 'Consecutive overs')
            assigned[bowler] += 1
            require(assigned[bowler]<=2, 'Two-over bowling maximum exceeded')
            order[over] = bowler
        require(order[over]==bowler, 'Mid-over replacements require review')
        if wicket and (free or nb):
            require(b.get('dismissal') in ('run out','obstructing the field','hit the ball twice'),
                    'Restricted dismissal')
        if wicket and wide:
            require(b.get('dismissal') in ('run out','obstructing the field','hit wicket','stumped'),
                    'Dismissal on wide requires review')
        legal += valid
        score += r
        outs += wicket
        free = bool(nb or (free and not valid))
        done = legal==60 or outs==10 or (target is not None and score>=target)
    return dict(legal=legal,score=score,wickets=outs,complete=done,
                remaining=0 if done else 60-legal,free_hit=free and not done,
                powerplay=None if powerplay_overs is None else not done and legal<6*powerplay_overs,
                required=None if target is None else max(target-score,0),
                abstained=True,reason='No supported T10 training and calibration sample.')


def state(format, gender, date, teamA, teamB, batting, prior, legal, score, wickets):
    """Construct a checkpoint from closed-innings observations and the current prefix."""
    require(format in GROUPS and gender in ('male','female'), 'Unknown group')
    require(Date.fromisoformat(date).isoformat()==date, 'Use ISO dates')
    require(all(isinstance(t,str) and t.strip() for t in (teamA,teamB))
            and teamA != teamB, 'Team identity')
    require(len(prior)<=3 and legal in (0,180) and integer(legal) and integer(score)
            and integer(wickets,0,9), 'Unsupported checkpoint')
    require(legal or not (score or wickets), 'Opening precedes the first attempt')
    teams = [x['batting'] for x in prior] + [batting]
    require(any(teams==seq[:len(teams)] for seq in (
        [teamA,teamB,teamA,teamB], [teamA,teamB,teamB,teamA])), 'Out of order')
    totals = Counter()
    elapsed = declared = 0
    for p in prior:
        require(integer(p['score']) and integer(p['legal'],1) and integer(p['wickets'],0,10)
                and type(p['declared']) is bool and p.get('closed') is True, 'Prior innings unconfirmed')
        totals[p['batting']] += p['score']
        elapsed += p['legal']
        declared += int(p['declared'])
    follow = len(teams)>=3 and teams[2]==teamB
    if follow:
        require(prior[0]['score']>prior[1]['score'], 'No deficit for follow-on')
    lead = totals[teamA] - totals[teamB]
    side = 1 if batting==teamA else -1
    target = 1-side*lead if len(teams)==4 else None
    require(target is None or target>score,'Chase finished or invalid')
    return dict(format=format, gender=gender, date=date, teamA=teamA, teamB=teamB, batting=batting,
                innings=len(teams), score=score, wickets=wickets, legal=legal, lead=lead+side*score,
                elapsed=elapsed+legal, declarations=declared, followOn=follow, target=target)


def group(s):
    return '/'.join((s['format'],s['gender'],str(s['innings']),str(s['legal'])))


def features(s, ratings):
    """No innings-end dates, current-match outcomes, or lengths in this interface."""
    a, b = s['teamA'],s['teamB']
    def strength(name):
        return (ratings.get(name,1500)-1500)/200
    edge = strength(a)-strength(b)
    side = 1 if s['batting']==a else -1
    balls = s['elapsed']/1000
    lead = s['lead']/150
    lost = s['wickets']/3
    return [1.,edge,abs(edge),lead,abs(lead),balls,s['score']/100,lost,side*lost,
            s['declarations'],float(s['followOn']),side*lead,side*edge]


def update(ratings, a, b, winner):
    if winner not in (a,b,'draw'):
        return
    ra,rb = ratings.get(a,1500.),ratings.get(b,1500.)
    expected = 1/(1+10**((rb-ra)/400))
    actual = .5 if winner=='draw' else float(winner==a)
    delta = 28*(actual-expected)
    ratings[a],ratings[b] = ra+delta,rb-delta


def dot(w,x):
    return sum(a*b for a,b in zip(w,x,strict=True))


def logistic(w,x):
    return 1/(1+exp(-max(-20,min(20,dot(w,x)))))


def probabilities(model,x,weight):
    d = logistic(model['draw'],x)
    a = logistic(model['decisive'],x)
    pred = [(1-d)*a,d,(1-d)*(1-a)]
    return [weight*p+(1-weight)*b for p,b in zip(pred,model['base'])]


def runs(model,x,s,weight,match_weight):
    raw = [max(0., dot(w,x)*100) for w in model['runs']]
    offsets = [weight*p+(1-weight)*b for p,b in zip(raw,model['mean'])]
    final = offsets[2]
    if s['target'] is not None:
        # A winning side needs at least the target. With an ordinary final
        # boundary the maximum is target+5. A non-winner scores at most target-1.
        q=probabilities(model,x,match_weight)[0 if s['batting']==s['teamA'] else 2]
        need=s['target']-s['score']
        final=max(q*need,min(final,need-1+6*q))
    return min(offsets[0],offsets[1],final),min(offsets[1],final),final


def frame(s, x, model):
    a,d,b = probabilities(model,x,model['weight'])
    first, second, added = runs(model,x,s,model['runsWeight'],model['weight'])
    total = s['score']+added
    lo = max(s['score'],floor(total-model['radius']))
    hi = ceil(total+model['radius'])
    if s['target'] is not None:
        hi = min(hi,s['target']+5)
    return dict(legal=s['legal'],score=s['score'],wickets=s['wickets'],batting=s['batting'],
                winA=a, draw=d, winB=b, tie=None, next30=first, next90=second, final=total,
                low=lo, high=hi, support=model['training'],method='Guarded logistic' if model['weight'] else 'Training frequencies',
                followOn=s['followOn'],target=s['target'],calibration=model['calibration'])


@lru_cache(maxsize=2)
def _data(name):
    path=ROOT/('formats_'+name+'.json.gz')
    if not path.is_file():
        return {}
    with gzip.open(path,'rt',encoding='utf8') as f:
        data=json.load(f)
    require(data.get('version')==VERSION,'Version mismatch')
    return data


def _card(key):
    path=ROOT/'formats_replay.sqlite'
    if not path.is_file():
        return _data('replay').get('games',{}).get(key)
    with closing(sqlite3.connect(path.as_uri()+'?immutable=1&mode=ro',uri=True)) as db:
        db.execute('PRAGMA trusted_schema=OFF')
        db.execute('PRAGMA query_only=ON')
        row=db.execute('SELECT payload FROM cards WHERE id=? AND version=?',(key,VERSION)).fetchone()
    return json.loads(row[0]) if row else None


def study(game_id, innings=1):
    """Look up checkpoint forecasts for one historical scorecard innings."""
    require(integer(innings,1,4), 'Invalid innings')
    item=_card(str(game_id))
    if not item:
        return None
    frames=item['frames'].get(str(innings),[])
    return dict(available=bool(frames),reason='' if frames else item['reason'],
                teamA=item['teamA'], teamB=item['teamB'],frames=[dict(f) for f in frames])


def forecast(*, session_balls=None, day_balls=None, **kwargs):
    """Private inference API. Only accepts the explicit state() fields and confirmed budgets."""
    s=state(**kwargs)
    bundle=_data('models')
    model=bundle.get('models',{}).get(group(s))
    if s['date']<TEST or not model:
        return dict(available=False,reason='Pre-evaluation date or insufficient independent support.')
    ratings={}
    cutoff=Date.fromisoformat(s['date']).toordinal()-2
    for end,a,b,winner in bundle['settled'].get(s['format']+'/'+s['gender'],[]):
        if end>cutoff:
            break
        update(ratings,a,b,winner)
    p=frame(s,features(s,ratings),model)
    for name,budget in [('session',session_balls),('day',day_balls)]:
        require(budget is None or integer(budget,0,1200),'Invalid scheduled window')
        key={180:'next30',540:'next90'}.get(budget)
        p[name]=None if not key else dict(legal_budget=budget,additional=p[key],
                                          scope='Current innings or scheduled window, whichever ends first')
    return dict(available=True,teamA=s['teamA'],teamB=s['teamB'],forecast=p,
                warning='Retrospective research. Ties omitted. No weather or clock model.')
