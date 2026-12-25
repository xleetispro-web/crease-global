"""Read-only presentation for the authenticated match site. No owner control dispatch.

The private feed is owner-only unless separate public rights are enabled. Never send an entire
cache row, model receipt, configuration object or source record to this UI.
"""
import time

WINDOWS = frozenset('ball current current_total next 2 3 5 6 10 12 15 20 innings chase match'.split())
BINS = '0 1 2 3 4 6 other'
CARDS = 'id title score format gender league venue start status result received provider_status stamp scorer_batter scorer_bowler'
MODULES = frozenset('Match History Batting Bowling Matchup Ground Pitch Weather News Experts Teams Toss Tournament Phase'.split())


def fields(obj, keys):
    """Allow only named scalar fields. Unexpected nested values vanish."""
    if not isinstance(obj, dict):
        return {}
    return {k:obj[k] for k in keys.split() if k in obj and type(obj[k]) in (str, int, float, bool, type(None))}


def seq(obj):
    return obj if type(obj) in (list, tuple) else ()


def lines(obj):
    return [v for v in seq(obj) if type(v) is str]


def rows(obj, keys):
    return [fields(v, keys) for v in seq(obj) if isinstance(v, dict)]


def numeric(obj):
    return [n for n in seq(obj) if type(n) in (int,float)]


def short(v):
    return v[:16] if type(v) is str else None


def weather(items):
    return [dict(fields(w,'kind valid issued received model'),grid=numeric(w.get('grid')),
                 values=fields(w.get('values'),'air_c humidity dew_c spread_c wind_kmh liquid_rain_mm rain_mm'))
            for w in seq(items) if isinstance(w,dict)]


def sample(g):
    return dict(fields(g,'matches rpo dot boundary wicket first last attempts'),
                rpo_ci95=numeric((g or {}).get('rpo_ci95')) or None)


def pitch(p):
    if not p or p.get('error'):
        return {'error':'Ground and surface evidence unavailable'}
    h=p.get('history') or {}
    hist=fields(h,'venue region country gender format reason fallback cutoff_exclusive competition_name')
    hist['chasing']=fields(h.get('chasing'),'won first_won ties')
    hist['seasons']=[dict(sample(v),**fields(v,'season')) for v in seq(h.get('seasons')) if type(v) is dict]
    for k in ('ground','regional','national','competition','recent','older'):
        if h.get(k):
            hist[k]=sample(h[k])
    hist['phases']={k:sample(v) for k,v in (h.get('phases') or {}).items() if k in ('opening','middle','death')}
    hist['innings']={k:fields(v,'matches mean median p10 p90') for k,v in (h.get('innings') or {}).items()
                     if k in ('1','2','3','4')}
    alt=[dict(fields(x,'gender'),ground=sample(x.get('ground'))) for x in seq(p.get('alternatives'))]
    m=p.get('model') or {}
    model=fields(m,'status reason')
    if m.get('forecasts') and m.get('ground'):
        model['forecasts']={k:fields(v,'before after') for k,v in m['forecasts'].items() if k in WINDOWS}
        model['ground']=fields(m['ground'],'matches first last')
    # A valid report must still be in time at display. Do not forward source
    # references, publication notes, hashes, edits or owner-supplied excerpts.
    return dict(fields(p,'asof expires explanation outlook'),history=hist,alternatives=alt,model=model,
                reports=rows(p.get('reports'),'received expires'),
                conditions=fields(p.get('conditions'),'pace bounce turn grip cracks grass moisture hardness wet_ball dew wet_outfield rain'),
                observed=rows(p.get('observed'),'attempts runs dots wickets'),
                weather=weather(p.get('weather')),conflicts=lines(p.get('conflicts')))


def behaviour(x):
    if not x:
        return None
    obs=x.get('observed') or {}
    seen=fields(obs,'runs faced dots singles boundaries remaining required phase stand_runs stand_balls required_rate')
    seen['identified']=bool(obs.get('striker'))
    return dict(fields(x,'status reason explain uncertainty'),observed=seen,
                support=fields(x.get('support'),'bat bowl pair ground'),
                forecasts={k:fields(v,BINS) for k,v in (x.get('forecasts') or {}).items()
                           if k in ('baseline','pitch','behaviour','combined')})


def review(d):
    if not d.get('state') or d.get('review_status') not in ('CHECKS PASSED','WARNING'):
        return dict(review_status='BLOCKED',hold=d.get('hold') or 'No current checked estimate.')
    s=d['state']
    obj=fields(d,'review_status method trials generated_at published expires')
    obj.update(forecast_id=short(d.get('forecast_id')),replay=bool(d.get('replay')),
               state=fields(s,'fixture competition format category date batting venue score wickets legal unit innings remaining required target current limit'),
               summary=lines(d.get('summary')),limitations=lines(d.get('limitations')),
               joint=fields(d.get('joint'),'wicket extras legal wide noball wicket_and_runs boundary'),
               slots=rows(d.get('slots'),'legal reach runs'),match=fields(d.get('match'),'team1 team2 status win1 win2 tie warning reason'),
               evidence_refs=fields(d.get('evidence_refs'),'E1 E2 E3 E4'),
               withheld=fields(d.get('withheld'),' '.join(WINDOWS)))
    # ID joins happen in full on the host before shortening for presentation.
    obj['state']['id']=short(s.get('id'))
    import study30
    results=study30.customer(s)
    if results:obj['results30']=results
    if d.get('six29') and d['six29'].get('state')==s.get('id'):
        import six29
        obj['six29']=six29.compact(d['six29'])
    o=d['outlook']
    obj['outlook']=dict(fields(o,'striker non_striker bowler observed_attempts observed_bat_runs hand known_style individual bowling'),
                        possible=rows(o.get('possible'),'name left'),
                        five_dismissals=numeric(o.get('five_dismissals')) or None)
    lang=d.get('language') or {}
    if lines(lang.get('summary')):
        obj['language']=dict(fields(lang,'method'),summary=lines(lang.get('summary')))
    proof=d['proof']
    obj['engines']=rows(proof.get('engines'),'name wicket weight')
    obj['selection']=fields(proof.get('selected'),'method wicket spread')
    obj['history_summary']=fields(proof,'summary').get('summary','')
    obj['pair_attempts']=fields(proof['engines'][1].get('support',{}).get('pair'),'attempts').get('attempts')
    obj['rows']={k:fields(v,'value low high warning') for k,v in d['rows'].items() if k in WINDOWS}
    if 'ball' in obj['rows']:
        obj['rows']['ball']['value']=fields(d['rows']['ball']['value'],BINS)
    obj['checkpoints']={}
    for k,v in d['checkpoints'].items():
        if str(k) not in ('6','10','12','15','20','50'):
            continue
        point=fields(v,'value kind reason low high anchor')
        if v.get('simulation'):
            point['simulation']=fields(v['simulation'],'mean low high')
        obj['checkpoints'][k]=point
    if d.get('replay'):
        obj.update(behaviour=behaviour(d.get('behaviour')),pitch=pitch(d.get('pitch')))
    return obj


def fixture(f):
    import situation_state
    periods=rows(f.get('periods'),'innings team runs wickets overs')
    eq=fields(f.get('equation'),'required remaining lead target')
    if periods and f.get('status')=='Live':
        # Match the scoreboard even if only a trailing window of deliveries was read.
        frame=situation_state.capture(dict(f,events=[],lineup=[]))
        eq=fields(frame,'required remaining lead target current_rate required_rate unit')
    return dict(fields(f,CARDS+' batting_team season innings'),roles=fields(f.get('roles'),'striker non_striker bowler') or None,
                teams=lines(f.get('teams'))[:2],periods=periods,equation=eq,
                worker=fields(f.get('worker'),'state stale eligible reason'),
                outlook=fields(f.get('outlook'),'matchup wicket expires review'))


def delivery_lines(f):
    # Rebuild from each canonical innings, never append to a corrected sequence.
    # No provider prose, IDs, raw records or model inputs leave this projection.
    if (f.get('status') not in ('Live','Completed') or f.get('consistent') is not True
        or f.get('changed') or f.get('format') not in ('T20','ODI','List A','T10')
        or f.get('innings') not in (1,2)):return []
    # major_live.status supplies a suffix of at most twelve events, along with
    # the complete checked legal-ball and attempt counts. Anchor to the suffix.
    events=seq(f.get('events'))
    count=f.get('delivery_count',len(events))
    if type(count)!=int or count<len(events) or type(f.get('legal'))!=int:return []
    if any(not isinstance(e,dict) or type(e.get('legal'))!=bool for e in events):return []
    legal=f['legal']-sum(e['legal'] for e in events)
    if not 0<=legal<=count-len(events):return []
    entries=[]
    for i,e in enumerate(events,count-len(events)+1):
        if not isinstance(e,dict) or e.get('seq')!=i or e.get('legal') not in (True,False):return []
        if any(type(e.get(k))!=str or not e[k] for k in ('bowler','batter')):return []
        if type(e.get('runs'))!=int or e['runs']<0:return []
        desc=[]
        if e.get('wicket'):desc.append('Wicket')
        if e.get('wide'):desc.append('Wide')
        elif e.get('noball'):desc.append('No-ball')
        elif e.get('extras'):desc.append('Extras')
        if e['runs']:desc.append(f"{e['runs']} run"+('s' if e['runs']!=1 else ''))
        entries.append(dict(slot=f'{legal//6}.{legal%6+1}',batter=e['batter'],bowler=e['bowler'],
                            result=' · '.join(desc) or 'Dot ball',wicket=bool(e.get('wicket')),
                            runs=e['runs'],wide=bool(e.get('wide')),noball=bool(e.get('noball')),
                            boundary=e.get('bat') in (4,6) and not e.get('non_boundary'),legal=e['legal']))
        legal+=int(e['legal'])
    if legal!=f.get('legal'):return []
    return entries[-12:]

def player_profiles(f,commentary):
    """Join earlier archive aggregates for named participants on the last checked delivery.

    Use only the independently resolved one-to-one roster, never a name guess or
    list position. Omit private registry identifiers, years outside the cutoff,
    annotations and text-derived features.
    """
    h=(f.get('pitch') or {}).get('history') or {}
    if (not commentary or h.get('status')!='available' or h.get('source')!='Cricsheet'
        or not f.get('date') or f['date']!=h.get('cutoff_exclusive')
        or h.get('gender')!=f.get('gender') or h.get('format')!=f.get('format')):return []
    mapped=rows((f.get('audit19') or {}).get('mapped'),'name registry')
    out=[]
    for role in ('batter','bowler'):
        name=commentary[-1][role]
        ids=[x.get('registry') for x in mapped if x.get('name')==name]
        if len(ids)!=1 or not ids[0] or sum(x.get('registry')==ids[0] for x in mapped)!=1:continue
        people=[x for x in seq(h.get('players')) if type(x) is dict and x.get('id')==ids[0]]
        if len(people)!=1:continue
        item=people[0]
        def summary(x):
            s=fields(x,'matches last runs faced strike_rate wkts legal economy_per_six year')
            if type(s.get('last'))==str and s['last']<f['date'] and type(s.get('matches'))==int and s['matches']>0:
                return s
        full=summary(item.get('all'))
        if full:
            years=[v for x in seq(item.get('years')) if (v:=summary(x))]
            out.append(dict(name=name,role=role,overall=full,venue=summary(item.get('venue')),years=years[-2:]))
    return out

def detail(f, connected):
    obj=fixture(f)
    obj['commentary']=delivery_lines(f)
    obj['advanced']=player_profiles(f,obj['commentary']) if connected else []
    obj.pop('outlook',None)
    if f.get('recovery'):
        obj['recovery']=fields(f.get('recovery'),'good_score good_at since reason attempted result restored next_try')
    obj.update(fields(f,'toss target batting_team extras xi_confirmed consistent eligible'))
    obj.update(diagnostics=lines(f.get('diagnostics')),pitch=pitch(f.get('pitch')),
               periods=rows(f.get('periods'),'innings team runs wickets overs'),
               events=rows(f.get('events'),'seq batter bowler bat extras runs wicket wide noball'),
               batting=rows(f.get('batting'),'innings team player runs balls fours sixes'),
               bowling=rows(f.get('bowling'),'innings team player overs runs wickets'),
               lineup=rows(f.get('lineup'),'team player captain keeper substitute'))
    prep=f.get('preparation') or {}
    if prep:
        obj['preparation']=dict(fields(prep,'at note'),ground=fields(prep.get('ground'),'n summary reason'))
    g=f.get('ground_history')
    if g:
        obj['ground_history']=fields(g,'n summary reason')
    q=f.get('situation') or {}
    s=q.get('state') or {}
    state=fields(s,'lead legal status required remaining terminal unit required_rate free_hit stand stamp received striker bowler hand style')
    if state:
        state.update(id=short(s.get('id')),rules=fields(s.get('rules'),'scope restrictions revised'))
    obj['situation']=dict(state=state or None)
    a=f.get('audit19') or {}
    obj['weather']=weather(a.get('weather'))
    if f.get('status')=='Completed':
        obj['past_forecasts']=rows(a.get('history'),'issued innings attempts wicket five')
    r=f.get('research') or {}
    matches=[]
    for v in seq(r.get('intelligence')):
        if type(v) in (list,tuple) and len(v)==2 and type(v[0]) is str and v[0] in MODULES and type(v[1]) is str:
            if 'RSS permission' not in v[1]:
                matches.append([v[0],v[1]])
    obj['research']=view=dict(fields(r,'status reason issued expires independent credit'),intelligence=matches,forecast={})
    p=r.get('forecast') or {}
    doc=p.get('review') or {}
    now=time.time()
    valid=(connected and f.get('status')=='Live' and f.get('eligible') is True and f.get('consistent') is True and not f.get('changed')
           and not obj['diagnostics'] and r.get('status')=='Single-source research'
           and r.get('independent') is False and r.get('credit')==0
           and p.get('checked') is True and p.get('independent') is False and not doc.get('replay')
           and doc.get('review_status') in ('WARNING','CHECKS PASSED') and s.get('id')
           and doc['state']['id']==s['id'] and doc['state']['fixture']==f['id']
           and doc.get('forecast_id') and doc['forecast_id']==p.get('review_id')
           and all(type(t) in (float,int) and now<t for t in (r.get('expires'),doc.get('expires')))
           and r.get('issued')==doc.get('published')
           and all(type(t) in (float,int) and -2<=now-t<90 for t in (f.get('received'),f.get('stamp'),r.get('issued'))))
    if valid:
        view['forecast']=dict(checked=True,review=review(doc))
        view['expires']=min(r['expires'],doc['expires'],f['received']+90,f['stamp']+90,r['issued']+90)
        x=q.get('result') or {}
        y=x.get('behaviour') or {}
        if (y and now<q.get('expires',0) and y.get('forecast_id')==doc['forecast_id']
            and y.get('state_id')==s['id'] and y.get('evidence') and y['evidence']==x.get('evidence')):
            obj['comparison']=behaviour(y)
            obj['comparison_until']=min(q['expires'],view['expires'])
        if obj['pitch'].get('model',{}).get('forecasts'):
            obj['pitch']['expires']=min(obj['pitch'].get('expires') or view['expires'],view['expires'])
    else:
        if p:
            view['reason']='Awaiting a fresh, matching review for this state.'
        if obj['pitch'].get('model',{}).get('forecasts'):
            obj['pitch']['model']=dict(status='Withheld',reason='A fresh checked publication is required.')
            obj['pitch']['explanation']='Abhi pitch adjustment available nahi hai.'
    return obj


def project(data):
    src=data.get('feed') or {}
    state=data.get('status')
    if state not in ('Connected','Paused','Stale','Awaiting live sync'):
        state='Unavailable'
    if state=='Connected' and src.get('stale'):
        state='Stale'
    active=bool(data.get('enabled') and state=='Connected' and not src.get('stale') and not data.get('last_error'))
    result=dict(fields(data,'last_ok page pages total'),status=state,
                feed=fields(src,'quiet stale in_progress'),
                counts=fields(data.get('counts'),'All Live Upcoming Completed'),
                coverage=rows(data.get('coverage'),'name'),
                rows=[fixture(v) for v in data.get('rows',[])],
                recent=[fixture(v) for v in data.get('recent',[])],
                soon=[fixture(v) for v in data.get('soon',[])])
    result['enabled']=active
    if data.get('last_error'):
        result['last_error']='Feed update unavailable. Forecasts paused.'
    if not active:
        for row in result['rows']+result['soon']:
            row.pop('outlook',None)
            row['worker']=dict(eligible=False,state=state,stale=True)
    if data.get('detail'):
        result['detail']=detail(data['detail'],active)
    return result

def _front(c,data,q):
    """Use the shared fixture cache only, and only inside the active provider window."""
    if not q['fixture'] and q['filter']=='Live' and q['page']==1 and not any((q.get('criteria') or {}).values()):
        for name,status,order in (('soon','Upcoming','asc'),('recent','Completed','desc')):
            if data['counts'].get(status):
                data[name]=[json.loads(r[0]) for r in c.execute(
                    'select summary from major_fixtures where status=? order by start '+order+',id limit 4',(status,))]
    return project(data)

def handle(q, *, owner):
    """This is only for an authenticated owner session on the normal site."""
    if owner is not True:
        raise PermissionError('Private provider access required')
    if type(q) is not dict:
        raise ValueError('Invalid match request')
    import core
    if q.get('action')=='reviewCase' and set(q)=={'action','sample'} and q['sample'] in ('early','late','pitch','odi'):
        import review17
        with core.db() as c:
            c.execute('pragma query_only=on')
            return {'review':review(review17.replay(c,q['sample']))}
    if q.get('action')!='matchCentre' or set(q)-{'criteria'}!={'action','page','filter','fixture'}:
        raise ValueError('Invalid match request')
    import major_live
    with core.db() as c:
        c.execute('pragma query_only=on')
        # An observer suppresses the lazy queue write for uncached scorecards.
        # The independent sync worker continues processing the schedule.
        def observe(name,fn,state,evidence):
            return fn(state,evidence)
        data=major_live.status(c,q['page'],q['filter'],q['fixture'],observe=observe,criteria=q.get('criteria'))
        return {'major':_front(c,data,q)}


# Restricted presentation for approved beta sessions. The caller must check account
# status on every read. Unlicensed readers can access two archive prefixes only.
import functools, threading, json
_beta_lock=threading.Lock()

def _beta_review(d,experimental):
    if d.get('review_status') not in ('CHECKS PASSED','WARNING') or not d.get('state'):
        return None
    out=fields(d,'forecast_id replay expires published pair_attempts')
    s=d['state']
    out['state']=fields(s,'competition format date batting venue score wickets legal unit innings remaining required target current limit')
    out['joint']=fields(d.get('joint'),'wicket extras legal wide noball boundary')
    out['outlook']=fields(d.get('outlook'),'striker non_striker bowler')
    out['match']=fields(d.get('match'),'team1 team2 status win1 win2 tie')
    out['rows']={}
    for k,row in d['rows'].items():
        if k not in WINDOWS:continue
        if k.isdigit() and int(k)*s['unit']>s['remaining']:continue
        out['rows'][k]=fields(row,'low high value warning')
        if k=='ball':out['rows'][k]['value']=fields(row['value'],BINS)
    out['checkpoints']={}
    for k,p in d['checkpoints'].items():
        point=fields(p,'kind low high value')
        if experimental and p.get('simulation'):point['simulation']=fields(p['simulation'],'mean low high')
        out['checkpoints'][k]=point
    # Customer explanations use the checked forecast. Audit evidence and research
    # votes stay on the owner's routes, including when scenarios are permitted.
    out['outlook'].update(fields(d.get('outlook'),'observed_attempts observed_bat_runs'))
    if experimental:out['slots']=rows(d.get('slots'),'legal reach runs')
    # Reviewer text uses the checked state and rows only, never publisher/Gemini text.
    parts=[f"{s['remaining']} legal balls bachi hain" + (f", aur {s['required']} runs chahiye." if s.get('required')!=None else f", {s['wickets']} wicket gir chuke hain.")]
    if '5' in out['rows']:parts.append(f"Agli {5*s['unit']} legal balls mein lagbhag {out['rows']['5']['value']:.1f} aur runs ka anuman hai.")
    w=out['joint'].get('wicket')
    if type(w) in (int,float) and 0<=w<=1:parts.append(f"Agli delivery par wicket ka estimate {100*w:.1f}% hai.")

    parts.append("Strike aur wickets badalne se estimate badal sakta hai. Pitch aur dew ka alag asar verify nahi hua.")
    out['explanation']=parts
    return out

@functools.lru_cache(maxsize=4)
def _demo23(sample,experimental):
    import core,review17
    with core.db() as c:
        c.execute('pragma query_only=on')
        doc=review(review17.replay(c,sample))
    if doc.get('replay') is not True:raise ValueError('Replay unavailable')
    return json.dumps(_beta_review(doc,experimental),allow_nan=False)

def restrict(out,access):
    """Fail closed even on missing credentials and reapply after the session check."""
    data=out.get('major',{})
    access=fields(access,'unlocked premium remaining used expires price checkout ads')
    f=data.get('detail')
    if not f:return out
    now=time.time()
    doc=f.get('review')
    if doc:
        eligible=bool(data.get('enabled') and not doc.get('replay') and f.get('status')=='Live'
                      and f.get('valid_until',0)>now and doc.get('rows'))
    else:
        eligible=bool(f.get('access',{}).get('eligible') and f.get('available_until',0)>now and data.get('enabled'))
    if eligible and doc:f['available_until']=f['valid_until']
    premium=access.get('premium') is True
    if premium and 'expires' in access and not (type(access['expires']) in (int,float) and access['expires']>now):
        access.update(premium=False,unlocked=False)
    allowed=access.get('unlocked') is True
    f['access']=dict(access,eligible=eligible)
    if not allowed or not eligible:
        f.pop('review',None)
        f.pop('valid_until',None)
    elif doc and premium and access.get('expires'):
        f['valid_until']=min(f['valid_until'],access['expires'])
    if not allowed:
        for k in ('weather','venue_record','prior','advanced'):f.pop(k,None)
    return out

def unlockable(fixture,live,experimental=False):
    """A click can spend a credit only for a fresh publishable match, never a replay."""
    q=dict(action='matchCentre',fixture=fixture,page=1,filter='Live')
    if live is not True:return False
    f=beta(q,live=True,experimental=experimental)['major'].get('detail',{})
    return f.get('access',{}).get('eligible') is True and f.get('available_until',0)>time.time()+2

def beta(q,live=False,weather=False,experimental=False,access=None,guest=None):
    if type(q)!=dict:raise ValueError('Invalid match query')
    if q.get('action')=='reviewCase' and set(q)=={'action','sample'} and q['sample'] in ('early','late'):
        with _beta_lock:return {'review':json.loads(_demo23(q['sample'],experimental is True))}
    if live is not True:raise PermissionError('Beta feed unavailable')
    if (set(q)-{'criteria'}!={'action','page','filter','fixture'} or q['action']!='matchCentre' or
        type(q['page'])!=int or not 1<=q['page']<=1000 or q['filter'] not in ('Live','Upcoming','Completed')
        or type(q['fixture'])!=int or not 0<=q['fixture']<2**53):raise ValueError('Invalid match query')
    import core,major_live
    with core.db() as c:
        c.execute('pragma query_only=on')
        data=_front(c,major_live.status(c,q['page'],q['filter'],q['fixture'],criteria=q.get('criteria'),
                    observe=lambda name,fn,state,evidence:fn(state,evidence)),q)
    keys='id title score format gender league venue start status result received stamp innings batting_team season'
    def card(f):
        return dict(fields(f,keys),interrupted=f.get('provider_status') in ('Rain','Interrupted','Delay','Delayed','Tea Break','Lunch','Stumps','Innings Break'),teams=f['teams'],periods=f['periods'],equation=f['equation'])
    out=dict(fields(data,'status enabled page pages total last_ok'),counts=data['counts'],coverage=data['coverage'])
    for k in ('rows','soon','recent'):out[k]=[card(v) for v in data[k]]
    f=data.get('detail')
    if f and f.get('status')==q['filter'] and f.get('id')==q['fixture']:
        view=out['detail']=card(f)
        view.update(fields(f,'toss xi_confirmed'))
        for k in ('batting','bowling'):view[k]=f[k]
        view['commentary']=f.get('commentary',[])
        view['innings']=(f.get('periods') or [{}])[-1].get('innings')
        if f.get('preparation'):
            view['prior']=fields(f['preparation'].get('ground'),'n summary')
        view['roles']=fields(f.get('roles'),'striker bowler non_striker')
        view['roles'].update({k:v for k,v in fields(f['situation']['state'],'striker bowler non_striker').items() if v})
        r=f['research']
        doc=r['forecast'].get('review')
        if doc:
            view['review']=_beta_review(doc,experimental is True)
            view['valid_until']=min(r['expires'],doc['expires'],f['stamp']+90,f['received']+90,r['issued']+90)
            if f['advanced']:view['advanced']=f['advanced']
        if weather is True:
            view['weather']=f['weather']
        history=f.get('pitch',{}).get('history',{})
        view['ground']=sample(history.get('ground'))
        view['venue_record']=history
        view['reason']=('Final score. Forecasting has ended.' if f['status']=='Completed' else
             'Waiting for confirmed play.' if f['status']=='Upcoming' else
             'The feed is delayed or paused.' if not data['enabled'] else
             'Score and delivery checks are pending.' if f.get('diagnostics') else
             'Waiting for a fresh supported forecast for this innings.')
    if guest is not None:
        # A guest never receives a member grant or the authenticated detail payload.
        now=time.time()
        f=out.get('detail') or {}
        review=f.get('review') or {}
        if (all(guest.get(k)is True for k in ('online','guests','fixtures','forecasts')) and
            guest.get('maintenance') is False and guest.get('until',0)>now and experimental is True and
            out.get('enabled') and f.get('status')=='Live' and review.get('rows') and
            not review.get('replay') and f.get('valid_until',0)>now):
            import guest44
            return dict(title=f['title'],projection=guest44.outlook(review))
        return {}
    return restrict({'major':out},access)

