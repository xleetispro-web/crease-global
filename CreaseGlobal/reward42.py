"""Supervisor-only worker rewards. Never import this module in an evaluated worker.

The independent collector verifies matched signed live studies, then calls record once per
finished match. It attests complete forecast coverage and no leakage. The input holds matched
summary errors, never delivery text or worker-supplied points. Lower error is better.
No worker, model, budget or API access is modified by this evaluator.
"""
from collections import defaultdict
import hashlib,json,math
DAY=86400
PERIOD=3*DAY
COOLDOWN=7*DAY
MIN_MATCHES=24
MIN_ROWS={'wicket':240,'next-ball':240,'match':24,'over':80,'session':80,'innings':24}
THRESHOLDS=(0,60,80,90,95)
WEIGHTS=dict(accuracy=50,calibration=20,speed=15,intelligence=10,reliability=5)
VERSION=1
def check(ok):
    if not ok:raise ValueError('Invalid or ineligible independent study receipt')
def number(v,limit=1e12):
    check(type(v)in(int,float) and 0<=v<=limit and math.isfinite(v))
    return v
def encode(x):return json.dumps(x,sort_keys=True,allow_nan=False,separators=(',',':'))
def sha(s):return hashlib.sha256(s.encode()).hexdigest()
def init(c):
    for stmt in (
        '''create table if not exists r42_evidence(id text primary key,stream text,verified real,
             body text not null) without rowid''',
        'create index if not exists r42_time on r42_evidence(verified,stream)',
        '''create table if not exists r42_match(worker integer,game text,id text,primary key(worker,game)) without rowid''',
        '''create table if not exists r42_used(id text primary key,review integer) without rowid''',
        '''create table if not exists r42_reviews(seq integer primary key autoincrement,at real,body text)''',
        '''create table if not exists r42_current(worker integer primary key,body text)''',
        '''create table if not exists r42_history(worker integer,seq integer,body text,primary key(worker,seq)) without rowid''',
    ):c.execute(stmt)
    for name in ('r42_evidence','r42_match','r42_used','r42_history','r42_reviews'):
        for op in ('update','delete'):
            c.execute(f"""create trigger if not exists {name}_{op} before {op} on {name}
                      begin select raise(abort,'Independent reward audit is immutable'); end""")
def ready(c):
    return c is not None and bool(c.execute("select 1 from sqlite_master where type='table' and name='r42_current'").fetchone())
def validate(r):
    check(type(r)is dict)
    keys=set('workers match task version strategy source independent authorized integrity stable paired complete issued outcome verified n base test useful examined successful attempts'.split())
    check(keys<=r.keys()<=keys|{'alone'})
    check(r['source']=='live' and all(r[k]is True for k in ('independent','authorized','integrity','paired','complete')))
    check(type(r['stable'])is bool)
    check(0<number(r['issued'])<number(r['outcome'])<=number(r['verified']))
    for key in ('match','strategy','version'):
        x=r[key]
        check(type(x)is str and 0<len(x)<=140 and x.strip()==x and x.isprintable())
    w=r['workers']
    check(type(w)is list and 1<=len(w)<=18 and all(type(i)is int and 1<=i<=18 for i in w) and len(w)==len(set(w)))
    check(type(r['task'])is str and r['task'] in MIN_ROWS)
    for k in ('useful','examined','successful','attempts','n'):
        check(type(r[k])is int and 0<=r[k]<=100000)
    check(0<r['n'] and r['useful']<=r['examined'] and 0<r['attempts'] and r['successful']<=r['attempts'])
    alone=r.get('alone',{})
    check(type(alone)is dict and set(alone)==({str(i)for i in w} if len(w)>1 else set()))
    prob=r['task']in ('wicket','match','next-ball')
    required={'ms','calibration'}|({'brier','loss'} if prob else {'mae'})
    for data in (r['base'],r['test'],*alone.values()):
        check(type(data)is dict and set(data)==required)
        check(number(data['ms'],3600000)>0)
        number(data['calibration'],1)
        if prob:
            number(data['brier'],2 if r['task']=='next-ball'else 1)
            number(data['loss'],10000)
        else:number(data['mae'],100000)
def record(c,receipt):
    """Only verified summaries on the same eligible matches may enter. No upsert of prior results."""
    validate(receipt)
    r=dict(receipt,workers=sorted(receipt['workers']))
    if not r.get('alone'):r.pop('alone',None)
    body=encode(r);identity=sha(body)
    stream=sha(encode([r[k]for k in ('workers','task','strategy','version')]))
    if not ready(c):init(c)
    if not c.in_transaction:c.execute('begin immediate')
    if c.execute('select 1 from r42_evidence where id=?',(identity,)).fetchone():return False
    game=sha(r['match'])
    # One reward-bearing comparison per worker and canonical match, across jobs and horizons.
    for i in r['workers']:
        check(not c.execute('select 1 from r42_match where worker=? and game=?',(i,game)).fetchone())
    c.execute('insert into r42_evidence values(?,?,?,?)',(identity,stream,r['verified'],body))
    c.executemany('insert into r42_match values(?,?,?)',[(i,game,identity)for i in r['workers']])
    return True

def sign(a,b):
    # A 0.1% dead band suppresses apparent wins due to tiny precision differences.
    return 0 if abs(a-b)<=max(1e-9,.001*max(a,b)) else (1 if a>b else -1)
def tail(wins,n):
    """One-sided exact paired sign test. One vote per independent match, ties excluded."""
    if not n or wins<=n//2:return 1.
    # Start at the observed count, sum the remaining upper probability mass by recurrence.
    p=math.exp(math.lgamma(n+1)-math.lgamma(wins+1)-math.lgamma(n-wins+1)-n*math.log(2))
    total=p
    for i in range(wins,n):
        p*=(n-i)/(i+1)
        total+=p
        if p<=total*1e-14:break
    return min(1.,total)
def interval(wins,n):
    """Descriptive 95% Wilson interval for the share of non-tied paired match wins.
    The repeated-test gate uses the multiplicity-adjusted exact test instead.
    """
    if not n:return None
    p=wins/n;z=1.959963984540054
    a=p+z*z/(2*n);d=1+z*z/n;w=z*math.sqrt((p*(1-p)+z*z/(4*n))/n)
    return [max(0.,(a-w)/d),min(1.,(a+w)/d)]
def assess(rows,index):
    prob='brier'in rows[0]['test']
    primary='brier' if prob else 'mae'
    fields=[primary,'calibration','ms']+(['loss'] if prob else [])
    totals={k:[0.,0.]for k in fields}
    wg=defaultdict(float)
    n=good=attempts=useful=examined=0
    wins=losses=base_wins=base_losses=0
    for r in rows:
        test=r['test'];size=r['n'];n+=size
        # A collaboration must beat the champion and the strongest solo alternative on each match.
        # This is intentionally conservative and never treats component effects as additive.
        refs=[r['base'],*r.get('alone',{}).values()]
        votes={}
        for k in fields:
            ref=min(d[k]for d in refs);x=test[k]
            totals[k][0]+=size*ref;totals[k][1]+=size*x
            votes[k]=sign(ref,x)
            wg[k]+=50*(1+votes[k])
        wins+=votes[primary]>0;losses+=votes[primary]<0
        base=sign(r['base'][primary],test[primary])
        base_wins+=base>0;base_losses+=base<0
        good+=r['successful'];attempts+=r['attempts']
        useful+=r['useful'];examined+=r['examined']
    size=len(rows)
    # Win rates are paired, not percentages of correctly guessed balls. Brier and log loss
    # share the probability-accuracy term equally. Cost and call count receive no points.
    parts=dict(accuracy=(wg[primary]+wg['loss'])/(2*size) if prob else wg[primary]/size,
        calibration=wg['calibration']/size,speed=wg['ms']/size,
        intelligence=100*useful/examined if examined else 0.,reliability=100*good/attempts)
    score=math.fsum(parts[k]*weight for k,weight in WEIGHTS.items())/100
    # Alpha spending across every evaluated strategy, direction and repeat. Sum <= .05.
    alpha=.05/(2*index*(index+1))
    up=tail(wins,wins+losses);down=tail(base_losses,base_wins+base_losses)
    means={k:[a/n,b/n]for k,(a,b) in totals.items()}
    stable=all(v['stable'] for v in rows)and good>=.99*attempts
    p0,p1=means[primary]
    safety=all(means[k][1]<=means[k][0]+1e-12 for k in ('calibration','loss')if k in means)
    # No advantage from a loss to the baseline, a slower process, or unreliable delivery.
    eligible=stable and safety and means['ms'][1]<=means['ms'][0] and up<=alpha and p0-p1>=max(1e-9,.01*p0)
    # Demonstrate harm against the actual baseline, not just the better of two collaborators.
    baseline=sum(v['n']*v['base'][primary]for v in rows)/n
    harm=down<=alpha and p1-baseline>=max(1e-9,.01*baseline)
    evidence=rows[0]
    reason=('Verified joint gain'if len(evidence['workers'])>1 else 'Verified gain')if eligible else (
       'Persistent-loss candidate'if harm else 'Operational error or instability'if not stable else
       'Calibration or log loss deteriorated'if not safety else 'Slower processing'if means['ms'][1]>means['ms'][0]
       else 'Independent gain below evidence threshold')
    return dict(score=round(score,6),parts=parts,n=n,matches=size,errors=means,primary=primary,
        baseline=baseline,wins=wins,losses=losses,paired_win_ci95=interval(wins,wins+losses),p=up,p_decline=down,alpha=alpha,
        eligible=eligible,harm=harm,reason=reason,stable=stable,task=evidence['task'],version=evidence['version'],
        workers=evidence['workers'],strategy=evidence['strategy'],first=min(v['issued']for v in rows),
        last=max(v['outcome']for v in rows),verified=max(v['verified']for v in rows),formula=VERSION)
def empty():
    return dict(score=None,previous=None,points=0.,level=None,trend=None,promoted=None,allocation=1,expires=None,
        reason='Waiting for independent live matches',history=[],last=None,changed=None,stream=None,through=None,
        streak=0,prior_band=None,diagnostic=None,requirement='At least 24 independent matches and enough verified forecasts')
def load(c):
    states={i:empty() for i in range(1,19)}
    if ready(c):
        for i,body in c.execute('select worker,body from r42_current'):
            states[i].update(json.loads(body))
    return states
def write(c,i,d):
    body={k:v for k,v in d.items()if k!='history'}
    c.execute('insert or replace into r42_current values(?,?)',(i,encode(body)))
def apply(c,i,d,seq,stream,rep,now,adaptive):
    score=rep['score'];prior=d['score'];band=sum(score>=v for v in THRESHOLDS)
    old=d['level'];level=old or 1
    # Sustained means disjoint prospective windows of the same strategy with new outcomes.
    continued=d['stream']==stream and d['through'] is not None and rep['first']>d['through']
    chain=d['streak'] if continued else 0
    fresh=now-rep['last']<=2*PERIOD
    if rep['eligible'] and band>level and fresh:
        chain=max(0,chain)+1
    elif rep['stable'] and rep['harm'] and band<level and fresh:
        chain=min(0,chain)-1
    else:chain=0
    cooldown=d['changed']is None or now-d['changed']>=COOLDOWN
    direction=1 if chain>=2 else -1 if chain<=-2 else 0
    reason=rep['reason']
    if not fresh:reason='Verified study archived. New live evidence needed.'
    if direction and cooldown:
        level+=direction;d['changed']=now;chain=0
        if direction>0:d['promoted']=now;reason+=' · promoted'
        else:reason+=' · demoted for recurring deterioration'
    elif direction:reason+=' · cooldown'
    elif chain:reason+=' · awaiting sustained evidence'
    earned=round(score/len(rep['workers']),6)if rep['eligible']and fresh else 0.
    allocation=1
    if adaptive and fresh and earned and score>=60:
        allocation=3 if level>=4 else 2
    if (adaptive and fresh and rep['stable'] and rep['harm'] and level==1
          and (d.get('diagnostic') is None or now>=d['diagnostic']+COOLDOWN)):
        # A single bounded diagnostic opportunity, never a production privilege.
        allocation=2;d['diagnostic']=now;reason+=' · diagnostic opportunity'
    d.update(score=score,previous=prior,level=level,last=now,stream=stream,through=max(d['through'] or 0,rep['last']),streak=chain,
        prior_band=band,points=round(d['points']+earned,6),allocation=allocation,
        expires=now+PERIOD if allocation>1 else None,reason=reason,
        trend=None if prior is None else 'up'if score>prior else 'down'if score<prior else 'steady')
    d['requirement']=('Sustain Champion performance'if level==5 else
        f'Score at least {THRESHOLDS[level]} in two independent windows, maintain reliability and satisfy cooldown')
    entry=dict(at=now,seq=seq,score=score,level=level,points=earned,workers=rep['workers'],reason=reason,
       promoted=bool(old and level>old),demoted=bool(old and level<old),task=rep['task'],n=rep['n'],
       matches=rep['matches'],allocation=allocation,expires=d['expires'],p=rep['p'],alpha=rep['alpha'],
       parts=rep['parts'],primary=rep['primary'],errors=rep['errors'],strategy=rep['strategy'],
       eligible=rep['eligible'],stable=rep['stable'],paired_win_ci95=rep['paired_win_ci95'],
       wins=rep['wins'],losses=rep['losses'],p_decline=rep['p_decline'],baseline=rep['baseline'],
       version=rep['version'],score_band=band,first=rep['first'],last=rep['last'],verified=rep['verified'])
    c.execute('insert into r42_history values(?,?,?)',(i,seq,encode(entry)))
    write(c,i,d)
def snapshot(c,now):
    number(now)
    out=load(c)
    if not ready(c):return out
    for i,d in out.items():
        if d['expires']is None or now>=d['expires']:
            d.update(allocation=1,expires=None)
        if d['last'] is not None:
            d['history']=[json.loads(v[0])for v in c.execute(
                'select body from r42_history where worker=? order by seq desc limit 12',(i,))]
    for i,n in c.execute('''select m.worker,count(*) from r42_match m join r42_evidence e on e.id=m.id
                left join r42_used u on m.id=u.id where u.id is null and e.verified<=? group by m.worker''',(now,)):
        d=out[i];d['pending']=n
        if d['last']is None:d['reason']='Insufficient evidence · awaiting a complete matched study'
    return out
def reset(c,now):
    number(now)
    if not ready(c):init(c)
    if not c.in_transaction:c.execute('begin immediate')
    for i,d in load(c).items():
        if d['allocation']!=1 or d['expires']is not None:
            d.update(allocation=1,expires=None)
            write(c,i,d)
    return snapshot(c,now)
def review(c,now,adaptive=True):
    number(now);check(type(adaptive)is bool)
    if not ready(c):init(c)
    if not c.in_transaction:c.execute('begin immediate')
    if not adaptive:reset(c,now)
    states=load(c)
    groups=defaultdict(list)
    for identity,stream,body in c.execute('''select e.id,e.stream,e.body from r42_evidence e
            left join r42_used u on e.id=u.id where u.id is null and e.verified<=?
            order by e.verified,e.id''',(now,)):
        check(sha(body)==identity)
        r=json.loads(body);validate(r)
        groups[stream].append((identity,r))
    index=c.execute('select coalesce(max(seq),0)from r42_reviews').fetchone()[0]
    for stream,pairs in groups.items():
        rows=[r for _,r in pairs];workers=rows[0]['workers']
        if any(states[i]['last']is not None and now<states[i]['last']+PERIOD for i in workers):continue
        if len(rows)<MIN_MATCHES or sum(v['n']for v in rows)<MIN_ROWS[rows[0]['task']]:continue
        index+=1
        rep=assess(rows,index)
        c.execute('insert into r42_reviews values(?,?,?)',(index,now,encode(rep)))
        c.executemany('insert into r42_used values(?,?)',[(key,index)for key,_ in pairs])
        for i in workers:apply(c,i,states[i],index,stream,rep,now,adaptive)
    return snapshot(c,now)
