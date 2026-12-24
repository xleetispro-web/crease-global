"""In-process field checks. The existing utilization worker reads only counters.
No provider client, polling, secrets, raw timelines, names, or writes to disk.
"""
import time,threading
from collections import Counter

_LOCK=threading.Lock()
_LAST={}
_CHECK=0
_HELD=Counter()
def save(provider,route,counts,at):
    with _LOCK:
        _LAST[provider,route]=(at,dict(counts))

def primary(rows,action,now):
    try:
        if action not in ('live','detail'):return
        counts=Counter()
        for row in rows:
            if type(row)is not dict:continue
            counts['Fixtures']+=1
            for key,label in [('venue','Venue'),('runs','Scores'),('batting','Batting'),('bowling','Bowling'),
                    ('tosswon','Toss'),('lineup','Lineup'),('scoreboards','Boards')]:
                if row.get(key):counts[label]+=1
            for ball in row.get('balls') or ():
                counts['Ball rows']+=1
                if not isinstance(ball,dict):continue
                if ball.get('score'):counts['Scoring code']+=1
                if ball.get('batsman_id') and ball.get('bowler_id'):counts['Player pairs']+=1
                if ball.get('updated_at'):counts['Update time']+=1
        save('sportmonks',action,counts,now)
    except Exception:
        with _LOCK:_HELD['sportmonks']+=1

def schedule(result,now):
    try:
        s=result['statuses']
        save('sportradar','schedule',{'Fixtures':result['fixtures'],'Tournaments':result['tournaments'],
            'In progress':sum(s.get(k,0)for k in ('started','live')),
            'Advanced':sum(result['levels'].get(k,0) for k in ('fielding','advanced'))},now)
    except Exception:
        with _LOCK:_HELD['sportradar']+=1

def secondary(result,now):
    try:
        counts=result['counts']
        values={'Ball rows':result['delivery_events']}
        for code,label in [('event_time','Event time'),('striker','Striker'),('bowler','Bowler'),('shot_type','Shots'),
                ('connect','Contact'),('delivery_type','Variation'),('pitch_xy','Pitch XY'),('edge','Edges'),
                ('play_miss','Misses'),('commentary','Commentary'),('speed_value','Speed'),('line_code','Line'),('length_code','Length')]:
            values[label]=int(counts.get(code,0))
        values['Condition fields']=sum(bool(x) for x in result['fields'].values())
        save('sportradar','timeline',values,now)
    except Exception:
        with _LOCK:_HELD['sportradar']+=1

def tick():
    global _CHECK
    at=time.time()
    with _LOCK:
        _CHECK=at
        for k,(seen,_) in list(_LAST.items()):
            if not 0<=at-seen<=3600:del _LAST[k]

def report(provider):
    now=time.time()
    with _LOCK:
        rows=[(at,key,dict(c)) for (p,key),(at,c) in _LAST.items() if p==provider and 0<=now-at<=3600]
        checked=_CHECK
        held=_HELD[provider]
    result=[]
    for at,route,c in sorted(rows,reverse=True):
        n=c.get('Ball rows',0)
        if route=='schedule':state='Discovery only · awaiting eligible timeline'
        elif not n:state='No delivery rows in this response' if c.get('Fixtures') or route=='timeline' else 'No live fixtures on this page'
        else:
            required=('Scoring code','Player pairs') if provider=='sportmonks' else ('Event time','Striker','Bowler','Shots','Contact','Variation','Pitch XY')
            gaps=[name for name in required if c.get(name,0)<n]
            state='Partial · '+', '.join(gaps) if gaps else 'Expected fields present'
        result.append(dict(route=route,at=at,counts=c,state=state))
    return dict(checked=checked,active=0<checked<=now<checked+120,held=held,samples=result)
