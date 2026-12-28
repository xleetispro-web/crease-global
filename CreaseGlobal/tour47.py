"""Small, authenticated Cricsheet replay catalogue. Nothing enters the live ledger."""
from functools import lru_cache
import time,threading,sqlite3
import open_results40 as archive,forecast34,review17,world,public20

# Bounded input domain, never arbitrary public inference or historical scans.
GAMES=('1545498','1564610','1565673','1557472')
POINTS=(18,33,57,62,64,67,90)
_lock=threading.Lock()

def replay(p,q,*,reader=None):
    if not archive.permit(p) or set(q)-{'innings'}!={'action','game','balls'}:return
    inn=q.get('innings',1)
    if type(inn)!=int or inn not in (1,2):return
    k=q['game'];n=q['balls']
    if type(k)!=str or k not in GAMES or type(n)!=int or n not in POINTS:return
    if inn==2 and n not in (33,57,64,67):return
    with _lock:
        try:
            import core,style50
            data=sample(*archive.files(),k,n,inn)
            if reader is None:
                with core.db() as c:reviewer=style50.policy(c)['reviewer']
            else:reviewer=style50.policy(reader)['reviewer']
            if data and not reviewer:
                card=data['match']
                return dict(data,match=dict(card,forecast=dict(card['forecast'],insight50=None)))
            return data
        except (LookupError,OSError,ValueError,TypeError,ArithmeticError,sqlite3.Error):return

@lru_cache(len(GAMES)*(len(POINTS)+4))
def sample(index,balls,k,n,inn=1):
    # Both immutable files have been verified. Do not consult a provider or later match result.
    m=world.replay(k,inn);m['indexed']=True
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
    if state['legal']!=n or state['innings']!=inn or str(state['fixture'])!=k:return
    forecast=forecast34.targets(doc,len(prefix))
    # Explanatory features use only the sealed prefix. No licensed live context in replay.
    import pulse_runtime38 as pulse
    # No future XI or next-delivery participant is passed to the evidence builder.
    import duel53
    x=pulse.safe_build(m,prefix,doc,None,get=duel53.reader(m))
    if x and pulse.valid(x,doc,time.time()):
        forecast['pulse']=pulse.visitor(x,True)
        try:
            card=duel53.replay(m,prefix,x['observation'])
            if card:forecast['pulse']['matrix53']=card
        except (LookupError,OSError,ValueError,TypeError,ArithmeticError,sqlite3.Error):
            forecast['pulse']['matrixHold']='Historical profiles unavailable'
    team=state['batting']
    attempts=forecast34.current_attempts(prefix,n,6)
    f=dict(id='c'+k,title=' vs '.join(m['teams']),teams=m['teams'],format=m['format'],gender=m['gender'],
           venue=m['venue'],league=m['competition'],batting_team=team,innings=inn,dateOnly=m['date'],
           origin='cricsheet',status='Replay',lastOver=attempts,forecast=forecast,
           periods=[dict(team=team,innings=inn,runs=state['score'],wickets=state['wickets'],overs='%d.%d'%divmod(n,6))])
    if inn==2:
        first=m['first']
        target=state.get('target')
        if m['format']!='T20' or not target or target!=first[1]+1 or target<=state['score'] or n>=120:return
        f['periods'].insert(0,dict(team=first[0],innings=1,runs=first[1],wickets=first[2],
                                    overs='%d.%d'%divmod(first[3],6)))
        f['equation']=dict(target=target,required=target-state['score'],remaining=120-n)
    if m['format']=='T20':
        f['ground']=archive.ground43(index,m['venue'],m['date'],m['gender'])
    f['deliveries']=public20.delivery_lines(dict(f,events=prefix,status='Live',legal=n,consistent=True))
    # Reveal only after the forecast has been assembled.
    after=events[len(prefix)]
    return dict(kind='historical',match=f,actual=dict(runs=after['runs'],wicket=bool(after['wicket']),
                innings=sum(x['runs'] for x in events)),point=n)
