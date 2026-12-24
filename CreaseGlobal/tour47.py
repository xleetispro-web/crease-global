"""Small, authenticated Cricsheet replay catalogue. Nothing enters the live ledger."""
from functools import lru_cache
import time,threading,sqlite3
import open_results40 as archive,forecast34,review17,world,public20

# Bounded input domain, never arbitrary public inference or historical scans.
GAMES=('1545498','1564610','1565673','1557472')
POINTS=(18,33,57,90)
_lock=threading.Lock()

def replay(p,q):
    if not archive.permit(p) or set(q)!={'action','game','balls'}:return
    k=q['game'];n=q['balls']
    if type(k)!=str or k not in GAMES or type(n)!=int or n not in POINTS:return
    with _lock:
        try:
            import core,style50
            data=sample(*archive.files(),k,n)
            with core.db() as c:
                if data and not style50.policy(c)['reviewer']:
                    card=data['match']
                    return dict(data,match=dict(card,forecast=dict(card['forecast'],insight50=None)))
            return data
        except (LookupError,OSError,ValueError,TypeError,ArithmeticError,sqlite3.Error):return

@lru_cache(16)
def sample(index,balls,k,n):
    # Both immutable files have been verified. Do not consult a provider or later match result.
    m=world.replay(k,1);m['indexed']=True
    events=m.pop('balls');prefix=[];count=0
    for event in events:
        prefix.append(dict(event,seq=len(prefix)+1))
        count+=event['legal']
        if count==n:break
    if count!=n or len(prefix)>=len(events):return
    trace={}
    result,paths=review17.run(m,prefix,False,trace)
    if not result:return
    doc=review17.build(m,prefix,*result,trace,paths)
    if doc['review_status'] not in ('WARNING','CHECKS PASSED'):return
    state=doc['state']
    if state['legal']!=n or state['innings']!=1 or str(state['fixture'])!=k:return
    forecast=forecast34.targets(doc,len(prefix))
    # Explanatory features use only the sealed prefix. No licensed live context in replay.
    import pulse_runtime38 as pulse
    x=pulse.safe_build(m,prefix,doc,None,get=pulse.pf.warm)
    if x and pulse.valid(x,doc,time.time()):
        forecast['pulse']=pulse.visitor(x,True)
    team=state['batting']
    attempts=forecast34.current_attempts(prefix,n,6)
    f=dict(id='c'+k,title=' vs '.join(m['teams']),teams=m['teams'],format=m['format'],gender=m['gender'],
           venue=m['venue'],league=m['competition'],batting_team=team,innings=1,dateOnly=m['date'],
           origin='cricsheet',status='Replay',lastOver=attempts,forecast=forecast,
           periods=[dict(team=team,innings=1,runs=state['score'],wickets=state['wickets'],overs='%d.%d'%divmod(n,6))])
    if m['format']=='T20':
        f['ground']=archive.ground43(index,m['venue'],m['date'],m['gender'])
    f['deliveries']=public20.delivery_lines(dict(f,events=prefix,status='Live',legal=n,consistent=True))
    # Reveal only after the forecast has been assembled.
    after=events[len(prefix)]
    return dict(kind='historical',match=f,actual=dict(runs=after['runs'],wicket=bool(after['wicket']),
                innings=sum(x['runs'] for x in events)),point=n)
