"""An optional owner-approved, free customer cohort for one verified viewer.
Never a commercial launch ticket, a data grant or an email-verification waiver.
"""
from functools import lru_cache
import time,json,threading,hashlib
import core

READ='/account /customer41.js /customer41.css /publicmatch41.js /probability41.js /match40.css /stadium.jpg /site.json /logo.png /banner.png /privacy'.split()
WRITE='/api/beta /api /api/matches /api/visit'.split()
OPS={'policy35','signup','login','profile','rename','change','reset','delete','mail35','unlock40'}
CAP=500
LOCK=threading.Lock()

def grant(p):
    a=p.get('domains',{}).get(p.get('primary'),{}).get('viewer34') or {}
    b=a.get('members44') or {}
    if (b.get('host')==p.get('primary') and b.get('scope')==a.get('digest') and a.get('digest')
        and b.get('version')==1 and b.get('until')==p['until'] and 0<b.get('at',0)<=time.time()<p['until']
        and b.get('mode') in ('review','mail','instant') and type(b.get('registration')) is bool):
        return b
    return {}

def update(g,p,q):
    import hosting44 as h,viewer_edge34 as v,public35,beta23,accounts40
    a=p['domains'][p['primary']]['viewer34']
    h.check(q.get('host')==p['primary'] and q.get('scope')==a['digest'])
    h.check(q.get('revision')==(a.get('members44') or {}).get('at',0))
    if q.get('enabled') is False:
        a.pop('members44',None)
    else:
        h.check(v.ticket(g,p) and h.ownership(p,p['primary']) and not p['maintenance'] and g.ready())
        h.check(q.get('enabled') is True and q.get('reviewed') is True and type(q.get('registration'))is bool)
        mail=public35.settings(g)
        h.check(mail or not (core.DATA/'mail35.dpapi').exists())
        with core.db() as c:
            h.check(accounts40.configured(c) and beta23.policy(c))
        previous=grant(p)
        instant=q.get('instant',False)
        h.check(type(instant) is bool and not (instant and mail))
        entry=dict(version=1,at=time.time(),until=p['until'],scope=a['digest'],host=p['primary'],
                   mode='mail' if mail else 'instant' if instant else 'review',registration=q['registration'])
        if instant and previous:
            # Only registrations from this viewer window. No blanket state migration.
            if previous['mode']=='review':entry['pending_since']=previous.get('pending_since',previous['at'])
            elif previous['mode']=='instant' and 'pending_since' in previous:entry['pending_since']=previous['pending_since']
        if not instant and not mail and previous.get('mode')=='review':
            entry['pending_since']=previous.get('pending_since',previous['at'])
        a['members44']=entry
        h.check(grant(p))
    h.preflight(g,p)

def route(p,env):
    b=grant(p)
    if env.get('PATH_INFO')=='/api/matches':
        env['crease.match54']=('members44','route' if b else 'grant')
    if not b or env.get('HTTP_AUTHORIZATION') or not env.get('HTTP_HOST')==p['primary']:return False
    if env.get('QUERY_STRING') and env.get('PATH_INFO') not in ('/banner.png','/logo.png'):return False
    if env.get('PATH_INFO') not in {'GET':READ,'POST':WRITE}.get(env.get('REQUEST_METHOD'),()):return False
    env['crease.members44']=b
    return True

def valid(p):
    import hosting44 as h,viewer_edge34 as v
    live=h.read()['policy']
    return (live==p or all(live.get(k)==p.get(k) for k in ('primary','domains','online','maintenance','until','fixtures','scores','history','forecasts'))) and bool(
        grant(live) and live['online'] and not live['maintenance'] and h.verified(live) and h.key(live)==h.RUNNING and
        live['domains'][live['primary']]['viewer34']['digest']==v.scope(live))

def seats(gateway):
    import hosting44 as h,viewer_edge34
    if gateway and getattr(gateway,'managed44',False):
        p=h.read()['policy']
        if grant(p) and valid(p) and viewer_edge34.ticket(gateway,p):return CAP

STAGES=(3,6,10,15)

def replay(p,overs=6):
    import open_results40
    if type(overs) is not int or overs not in STAGES or not open_results40.permit(p):return
    with LOCK:
        return sample(*open_results40.files(),overs)

@lru_cache(len(STAGES))
def sample(index,data,overs=6):
    """One pinned archive example. No live credentials, customer input, writes or online learning."""
    import history,make_data,inference42,integrity
    k='1565673'
    with make_data.database(data[0]) as db:
        raw=make_data.decode(*db.execute('select sha,body from records where id=?',(k,)).fetchone())
    game=json.loads(raw)
    m=history.parse(game,k)[0]
    balls=m['balls']
    n=0;prefix=[]
    for row in balls:
        prefix.append(row)
        n+=int(row['legal'])
        if n==overs*6:break
    if n!=overs*6 or len(prefix)>=len(balls):return
    result=inference42.forecast(prefix,m['format'],m['target'],trials=1000,prospective=True,
        **{name:m[name] for name in ('date','gender','competition','venue','team')})
    if not result.get('verified') or not integrity.valid(result,m,prefix) or not result.get('training_events'):return
    # Compare only after inference. Count wides and no-balls without advancing the over.
    rest=balls[len(prefix):]
    next_ball=rest[0]
    actual={}
    runs=legal=0
    for delivery in rest:
        runs+=delivery['runs']
        legal+=int(delivery['legal'])
        if delivery['legal'] and not legal%6:actual[legal//6]=runs
    windows=[]
    for length in (1,2,3,5):
        estimate=result['over'] if length==1 else result['increments'].get(str(length))
        if estimate and length in actual:
            windows.append(dict(overs=length,mean=estimate['mean'],actual=actual[length]))
    return dict(kind='historical',fixture='c'+k,date=m['date'],teams=game['info']['teams'],batting=m['team'],
        overs=overs,windows=windows,attempts=len(prefix),legal=n,runs=sum(x['runs']for x in prefix),lost=sum(x['wicket']for x in prefix),
        method=result['wicket_method'],prob=result['probs']['wicket'],projection=result['innings']['mean'],
        actualWicket=bool(next_ball['wicket']),actualRuns=next_ball['runs'],total=sum(x['runs'] for x in balls),
        prefix=hashlib.sha256(core.dump(prefix).encode()).hexdigest(),source='Cricsheet',computed=time.time())

def answer(c,person,q,p,trace=None):
    import accounts40,guest44
    if q.get('action') in ('find54','profile54'):
        import player54
        return player54.answer(q,p)
    if q.get('action')=='tour47':
        import tour47
        result=tour47.replay(p,q,reader=c)
        # Include just the authenticated pair for the exact replay revision.
        # Never write this into the cached replay or the public match list.
        if result:
            card=result['match']
            a=card.get('forecast') or {}
            pulse=a.get('pulse') or {}
            matrix=pulse.get('matrix53') or {}
            pair=matrix.get('people54') or {}
            if (a.get('id') and pulse.get('id')==a['id'] and matrix.get('weight')==0
                    and matrix.get('status')=='Descriptive' and
                    all(pair.get(k) for k in ('cohort','before','batter','bowler'))):
                import player54
                from contextlib import suppress
                with suppress(LookupError,TypeError,ValueError,OSError):
                    req=dict(action='profile54',player=pair['batter'],other=pair['bowler'],role='B',
                             cohort=pair['cohort'],before=pair['before'],ground=pair.get('ground') or '',
                             currentLeague=card.get('league') or '')
                    found=player54.answer(req,p)
                    if found and found.get('cross54'):
                        return dict(result,duel54=dict(forecast=a['id'],cross54=found['cross54']))
        return result
    if q.get('action')=='replay44' and set(q)<={'action','overs'}:
        example=replay(p,q.get('overs',6))
        return dict(sample=example) if example else None
    if q.get('action')!='matchCentre' or set(q)!={'action','fixture'}:return
    fid=q['fixture']
    if trace is not None:trace['crease.match54']=('members44','fixture')
    if type(fid)is not int or not 0<fid<2**53:return
    import connections62
    if connections62.ticket(p):
        # The account router applies the member registration setting to a
        # copy of the site. Check coverage on the original signed ticket.
        import hosting44
        signed=hosting44.read()['policy']
        if not connections62.same(p,signed) or signed['primary']!=p['primary']:return
        p=connections62.effective(signed,c)
    else:p=connections62.effective(p,c)
    rz_possible=guest44.rz_id71(fid)
    if not p.get('fixtures') and not rz_possible:
        if trace is not None:trace['crease.match54']=('members44','fixtures_off')
        return
    result=guest44.read(p,str(fid),'',time.time())
    if not result or not result.get('match'):
        if trace is not None:trace['crease.match54']=('guest44','no_projection')
        return
    card=dict(result['match'])
    is_rz=guest44.rz_card71(card) and str(card['id'])==str(fid)
    if not is_rz and (card.get('source66')=='Roanuz' or not p.get('fixtures')):return
    free=guest44.roanuz_public71(c,p,time.time()) if is_rz else connections62.public_forecasts(p)
    plan=accounts40.access(c,person,fid)
    if is_rz:
        covered=free or (plan['allowed'] and guest44.roanuz_public71(c,p,time.time(),member=True))
        if not covered:
            card.pop('forecast',None);card.pop('outlook69',None)
            card['locked']=True
    else:covered=p.get('forecasts') and p.get('scores')
    plan['checkout']=False
    if free:
        # This delivery is public. Do not create an account unlock, debit a
        # credit or promote the user to any other membership tier.
        plan=dict(plan,allowed=True,public65=True)
    if not plan['allowed'] and card.pop('forecast',None):
        card['locked']=True
        if trace is not None:trace['crease.match54']=('accounts40','forecast_locked')
    # Apply the same final delivery rules as the guest reader, even on a warm
    # projection after a policy change. Never alter another member's cache.
    if card.get('forecast'):
        import style50
        fc=card['forecast']
        now=time.time()
        if not covered or not now<min(fc.get('expires') or 0,p.get('until') or 0,card.get('freshUntil') or 0):
            del card['forecast']
            card.pop('outlook69',None)
            card['reason']='Forecast expired or unavailable. Waiting for the next checked update.'
        elif fc.get('insight50') and not style50.policy(c)['reviewer']:
            card['forecast']=dict(fc,insight50=None)
    if connections62.ticket(p):
        import hosting44
        if not connections62.same(p,connections62.effective(hosting44.read()['policy'])):return
    return dict(match=card,access=plan)
