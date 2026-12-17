"""Research-only transfer reconciliation. No fuzzy matching, no override of an existing ID."""
from collections import defaultdict,Counter
from pathlib import Path
import json,time,os,hashlib
import quality_players as qp
ALIASES={'Auckland Aces':'Auckland','Otago Volts':'Otago','Northern Brave':'Northern Districts',
 'Wellington Firebirds':'Wellington','Canterbury Kings':'Canterbury','Central Stags':'Central Districts'}
def signed(gender,pid,name):
    return qp.digest([gender,pid,qp.label(name)])
def extract(f,raw):
    """Validate a complete scoring fingerprint before saving only derived evidence."""
    players=qp.lineup(f)
    source=f
    if all(k in ALIASES for k in f['teams']):
        qp.require(f.get('gender')=='male' and f.get('format')=='T20' and 'super smash' in f.get('league','').lower())
        source=dict(f,teams=[ALIASES[k] for k in f['teams']],lineup=[dict(p,team=ALIASES[p['team']]) for p in f['lineup']])
    game=qp.extract(source,qp.raw_attempts(raw))
    people={qp.key(f['gender'],pid):(pid,name,team) for pid,(name,team) in players.items()}
    addition={}
    for k,ticket,person,ref,day,count in game['rows']:
        pid,name,team=people[k]
        qp.require(ref==game['game'] and day==game['days'])
        addition[k]=[signed(f['gender'],pid,name),team]
    return dict(game,signatures=addition)

def resolve(f,study,history):
    players=qp.lineup(f)
    for k,rec in study.items():
        if k in history:
            other=history[k]
            qp.require(not other.get('conflict') and rec['game']==other.get('game') and
                {(r[0],r[2]) for r in rec['rows']}=={(r[0],r[2]) for r in other['rows']})
    forward=defaultdict(set);inverse=defaultdict(set);dates=defaultdict(set);totals=Counter()
    for key,rec in (history|study).items():
        if rec.get('conflict') or rec['fixture']==f['id'] or rec['days']>=f['date']:continue
        for k,ticket,person,match,end,n in rec['rows']:
            if end>=f['date']:continue
            forward[k].add(person);inverse[person].add(k)
            sig=rec.get('signatures',{}).get(k)
            if not sig:continue
            name,team=sig
            dates[k,name].add(end);totals[k,name]+=n
    accepted=qp.lookup(f,history=history|study);fixed=qp.lookup(f,history=history)
    for pid,v in fixed.items():qp.require(accepted.get(pid)==v)
    for pid,(name,team) in players.items():
        k=qp.key(f['gender'],pid);sig=signed(f['gender'],pid,name)
        if str(pid) in accepted or len(forward[k])!=1 or len(dates[k,sig])<3 or totals[k,sig]<12:continue
        person=next(iter(forward[k]))
        if len(inverse[person])!=1:continue
        accepted[str(pid)]=[name,person,team]
    qp.require(len({p[1] for p in accepted.values()})==len(accepted))
    return accepted
def stamp(data):
    return json.loads((data/'roles30.json').read_bytes())['at']
def load(data,cut):
    p=data/'roles30.json'
    if not p.is_file() or p.is_symlink() or p.stat().st_nlink!=1 or p.stat().st_size>qp.MAX:return {}
    obj=json.loads(p.read_bytes())
    if obj['at']>cut:return {}
    qp.require(qp.digest([obj['at'],obj['games']])==obj['digest'])
    return obj['games']

def _incoming(data):
    p=data/'roles30-incoming.json'
    if not os.path.lexists(p):return {}
    qp.require(not p.is_symlink() and p.is_file() and p.stat().st_nlink==1 and p.stat().st_size<=qp.MAX)
    x=json.loads(p.read_bytes())
    qp.require(x['digest']==qp.digest(x['observations']))
    return x['observations']

def remember(f,body,data):
    # Reuse the authorized completed card, without making a request or retaining the payload.
    from tempfile import NamedTemporaryFile
    if not (data/'roles30.json').is_file():return
    with qp.MUTEX:
        prior=load(data,time.time())
        if not prior:return
        item=extract(f,body)
        k=str(item['fixture'])
        obs=_incoming(data)
        old=obs[k][1] if k in obs else prior.get(k)
        if old==item or (old and old.get('conflict')):return
        if old:item={'conflict':True,'fixture':item['fixture'],'rows':[]}
        obs[k]=[time.time(),item]
        raw=json.dumps(dict(observations=obs,digest=qp.digest(obs)),separators=(',',':')).encode()
        qp.require(len(raw)<=qp.MAX)
        with NamedTemporaryFile(delete=False,dir=data,suffix='.pending') as f:
            tmp=Path(f.name);f.write(raw);f.flush();os.fsync(f.fileno())
        try:os.replace(tmp,data/'roles30-incoming.json')
        finally:tmp.unlink(missing_ok=True)

def snapshot(data,cut):
    with qp.MUTEX:
        games=load(data,cut)
        if not games:return {},0
        at=stamp(data)
        for k,(clock,rec) in _incoming(data).items():
            if not 0<clock<=cut:continue
            games[k]=rec
            at=max(clock,at)
        qp.require(at<=cut)
        return games,at
