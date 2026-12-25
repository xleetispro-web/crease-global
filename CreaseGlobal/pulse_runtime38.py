"""Observations precede shadow comparisons. Neither writes to the champion or polls a provider."""
import json,math,re,time,threading,hashlib
from functools import lru_cache
import core,pulse38,pulse_profiles38 as pf,pulse_learning38 as learn,pulse_model38 as model
from pulse_archive38 import digest,RULE
from version44 import VERSION
FEATURES=['striker outs','bowler wickets','partner outs','pair dismissals','team wins','opponent wins','verified XI depth']
PATTERNS=['pace lead','previous deficit','swings','run concentration','partnership','recent pace','wicket burst']+['P%02d'%i for i in range(1,25)]
LATEST={};LOCK=threading.Lock()
def read(kind):
    root=core.DATA/'pulse38'
    f=root/(kind+'.current')
    if not f.exists():return
    if root.is_symlink() or root.is_junction() or f.is_symlink() or f.stat().st_size>160:raise ValueError('Asset')
    name=f.read_text().strip()
    if not re.fullmatch(kind+'-[0-9a-f]{64}\\.json',name):raise ValueError('Unexpected name')
    return _load(root/name,kind)
@lru_cache(4)
def _load(path,kind):
    if path.is_symlink() or path.stat().st_size>24000000:raise ValueError('Asset size')
    v=json.loads(path.read_bytes())
    if path.name!=kind+'-'+digest(v)+'.json':raise ValueError('Artifact digest')
    if kind=='model':
        if v.get('productionWeight')!=0 or v['signatures']['protocol']!=json.loads(json.dumps(learn.PROTOCOL)):raise ValueError('Protocol')
        v['bank']={tuple(k):items for k,items in v['bank']}
    return v

def lineup(f,roster):
    if not f.get('xi_confirmed'):return []
    players=[p for p in f.get('lineup',[]) if p.get('team')==f.get('batting_team') and p.get('substitute') is False]
    if len(players)!=11:return []
    result=[]
    for p in players:
        r=roster.get(str(p.get('player_id')))
        if not r or r[0]!=p.get('player') or not re.fullmatch('[a-f0-9]{8}',r[1]):return []
        result.append(r[1])
    return result if len(set(result))==11 else []

def build(m,b,doc,six,frame=None,get=pf.warm,xi=()):
    start=time.perf_counter()
    if m['format'] not in RULE:return {}
    if frame and (not frame.get('complete') or frame.get('super_over') or frame.get('terminal') or
        frame['rules'].get('revised') or frame.get('id')!=doc['state']['id']):return {'held':'Incomplete or revised state'}
    ref=pulse38.population(m)
    if not ref:return {'held':'No prior format and competition baseline'}
    scope=ref['group'].split('/')[-1]
    if scope not in ('Domestic','International'):return {'held':'Unverified competition scope'}
    if get in (pf.warm,pf.fetch):
        m=dict(m,_profile_scope=scope)
    s=pulse38.prefix(m,b,ref);state=doc['state']
    if any(s[k]!=state[t] for k,t in [('n','legal'),('score','score'),('w','wickets'),('target','target'),('team','batting')]):
        raise ValueError('Prefix mismatch')
    profiles=pf.profiles(m,s,get,xi)
    if s['target']:
        pre=pf.prior(m,get(pf.subject(m,s['team'],'team')))[:40]
        chase=[v for v in pre if v['teams'][1]==s['team']]
        if len(chase)>=20 and sum(v['regulation']=='chase' for v in chase)<.35*len(chase):
            s=pulse38.prefix(m,b,ref,True)
    q=doc['joint']['wicket']
    valid=six and six.get('state')==state['id'] and six.get('weight')==0 and len(six.get('probabilities',[]))==6
    sense=six['probabilities'][5] if valid else None
    row=learn.features(s,profiles,q,sense)
    stage=dict(id=doc['forecast_id'],state=state['id'],cutoff=doc['cutoff'],version=pulse38.VERSION,app=VERSION,
        mode='feed-timed' if frame else 'historical replay',source='Sportmonks' if frame else 'Cricsheet',
        receipt=(frame or {}).get('received'),publication=(frame or {}).get('stamp'),occurrence=(frame or {}).get('occurred'),
        revision=(frame or {}).get('provider_revision'),prefix=(frame or {}).get('prefix') or digest(b),
        observation=s,profiles=profiles,features=row,weight=0,independent=False,
        conditions='Pitch, humidity and dew unverified for this estimate',reason='No local validated challenger. Champion retained.',
        roles={k:(frame or {}).get(k) for k in ['striker','non_striker','bowler']})
    try:
        import matrix53
        stage['matrix53']=matrix53.live(m,s,frame,xi,b)
    except Exception as exc:
        stage['matrix53']=dict(status='Withheld',weight=0,reason=type(exc).__name__)
    if not frame:
        stage['roles']=dict(zip(('striker','non_striker','bowler'),core_roles(b,s)))
    try:
        import evolution38
        if get in (pf.warm,pf.fetch):
            stage['evolution']=evolution38.snapshot(m,s,get)
        if frame:
            import intel38
            stage['dossier']=intel38.evidence(doc,stage.get('evolution'))
    except Exception as exc:stage['contextHold']=type(exc).__name__
    for c in profiles['cards']:
        refs=c['sources'];c['sourceDigest']=digest(refs)
        if refs:c['from']=refs[-1]['date'];c['through']=refs[0]['date']
        c['sources']=[[r['game'],r['revision'],r['available']] for r in refs]
    # The same optional private artifact can be used in a shadow deployment. Never fit inside a request.
    try:asset=read('model')
    except (OSError,ValueError,KeyError,TypeError):
        asset=None
        stage['reason']='Private artifact failed checks. Champion retained.'
    if asset and asset['through']<m['date'] and asset['model'].get(m['format']) and s['share'] is not None and s['n']>=s['window']:
        if valid and six['version']!=asset['signatures']['six'].get(six.get('group')):
            row['sense']=None
        stage['candidate']=asset['version']
        stage['shadow']=model.predict(row,asset['model'][m['format']])
        stage['reason']='Matched research candidate. No promotion.'
        group=m['format']+'/'+m['gender']
        scenario=model.joint(dict(row,game=str(m.get('match_id','')),day=m['date'],group=group,fmt=m['format'],
                 scope=ref['group'].split('/')[-1],i=m['number'],n=s['n'],r=s['score'],w=s['w'],target=s['target'],ref=ref),asset['bank'])
        if scenario:stage['scenario']=scenario
    if not frame and core.DATA==core.ROOT/'private' and not (core.DATA/'server35.flag').exists():
        folder=core.ROOT.parent/'MatchPulse'
        if (folder/'Studies-20.39').is_dir() and (folder/'cache'/'pulse38.sqlite').is_file():
            try:
                import context_study39
                stage['calendar39']=context_study39.evaluate_prefix(folder/'cache',folder/'Studies-20.39',m,s,q)
            except Exception as exc:stage['calendarHold']=type(exc).__name__
    stage['built']=time.time()
    stage['ms']=round(1000*(time.perf_counter()-start),3)
    stage['seal']=digest(stage)
    return stage

def core_roles(b,s):
    lookup={}
    for x in b:
        for key in ('batter','non_striker','bowler'):
            if x.get(key+'_id') and x.get(key):lookup[x[key+'_id']]=x[key]
    return [lookup.get(a) for a in s['pair']]

def safe_build(m,b,doc,six,frame=None,xi=(),get=pf.warm):
    try:v=build(m,b,doc,six,frame,get,xi)
    except Exception as exc:v={'held':'Pattern inputs unavailable · '+type(exc).__name__}
    if frame and v:
        with LOCK:
            LATEST.clear()
            LATEST.update({k:v.get(k) for k in ('id','built','held','state','revision','ms','features','shadow','reason','candidate','mode','dossier','contextHold')})
    return v
def valid(v,doc,issued):
    if not v or not v.get('seal') or not isinstance(issued,(int,float)) or not math.isfinite(issued):return False
    return (v.get('id')==doc['forecast_id'] and v.get('state')==doc['state']['id'] and v.get('weight')==0
       and v.get('built',math.inf)<=issued and v.get('cutoff')==doc['cutoff']
       and v['seal']==digest({k:a for k,a in v.items() if k!='seal'}))

def situational(c,phase):
    x=c['stats']; role=c['role']; lines=[]
    if role in ('batter','partner'):
        for key,label in [(phase,phase+' phase'),('pressure','chase behind pace'),('rescue','after early wickets')]:
            n=x.get(key+'Balls',0)
            if n>=12:lines.append(f"{label} · {n} balls, {x.get(key+'Runs',0)} runs")
        pair=c.get('matchup')
        if pair and pair['den']:lines.append(f"Against this bowler · {pair['den']} attempts, {pair['num']} dismissals")
    elif role=='bowler':
        n=x.get(phase+'Legal',0)
        if n>=12:lines.append(f"{phase} phase · {n} legal balls, {x.get(phase+'Cost',0)} conceded, {x.get(phase+'Wickets',0)} wickets")
        if x.get('defendLegal',0)>=12:lines.append(f"Late defence · {x['defendLegal']} legal balls, {x['defendCost']} conceded")
    else:
        if x['earlyDamage']:lines.append(f"2+ early wickets in {x['earlyDamage']} innings, reached reference median in {x['recoveredToPar']}")
        if x['total']:lines.append(f"Across reviewed games · top three made {x['topThreeRuns']} of {x['total']} runs")
    return lines[:3]

def visitor(v,history):
    s=v['observation']
    # Explicit allowlist. No private feature vectors, research results or supplier IDs.
    out=dict(id=v['id'],version=v['version'],snapshot=v['seal'][:16],label=s['label'],side=s['side'],team=s['team'],
        roles=v['roles'],tags=[pulse38.LABELS[int(x[1:])-1] for x in s['tags']],facts=s['facts'],timeline=s['history'],
        quota=s['quota'],required=s['required'],source=v['source'],cutoff=v['cutoff'],mode=v['mode'])
    if history:
        if v.get('matrix53'):
            import matrix53
            clean=matrix53.public(v['matrix53'],s)
            if clean:out['matrix53']=clean
            elif v.get('source')=='Sportmonks':
                out['matrixHold']='Waiting for current pair or approved historical profile'
        if (s.get('target') and s.get('left',0)>0 and s['score']<s['target'] and 0<=s['w']<10):
            required=s['target']-s['score'];total=s['left']+s['n']
            out['chase53']=dict(need=required,left=s['left'],lost=s['w'],
                rate=round(required*6/s['left'],3),opening=round(s['target']*6/total,3))
        out['ref']=s['reference']
        out['division']=s['reference'].get('group','').split('/')[-1]
        out['comparables']=v['profiles'].get('analogs')
        out['before']=v['profiles']['cutoff']
        out['profiles']=[]
        evo=v.get('evolution') or {}
        if evo.get('pair') and evo['pair']['recent']['attempts']:
            out['matchup']={k:x for k,x in evo['pair']['recent'].items() if k!='sources'}
        for c in v['profiles']['cards']:
            name=v['roles'].get({'partner':'non_striker','batter':'striker','bowler':'bowler'}.get(c['role'])) or (c['id'] if c['role'] in ('chase','defense') else None)
            if not name:continue
            out['profiles'].append(dict(role=c['role'],name=name,summary=c['summary'],trait=c['trait'],matches=c['matches'],status=c['status'].replace('Insufficient evidence','Insufficient'),
               year39=evo.get('roles',{}).get(c['role'],{}).get('window39',{}).get('year'),
                 windows=evo.get('roles',{}).get(c['role'],{}).get('series',[]),
               split=situational(c,s['phase']),num=c['estimate']['num'],den=c['estimate']['den'],start=c.get('from'),end=c.get('through'),
               games=[i['game'] for i in c['examples']] if 'examples' in c else [x[0] for x in c['sources'][:3]]))
    return out

def paired(v,hit,labels,issued):
    p=v.get('execution',{}).get('pulse38') or {}
    if not p.get('shadow') or hit not in (0,1) or p.get('state')!=v.get('state_id') or p['id']!=v['forecast'].get('review_id'):return
    if not (p['built']<=issued and p['weight']==0 and p['seal']==digest({k:x for k,x in p.items() if k!='seal'})):return
    for arm,q in p['shadow'].items():
        if arm in learn.ARM and 0<q<1:labels['Pulse shadow '+arm].append((q,hit))
def admin():
    with LOCK:v=LATEST.copy()
    out=dict(version=pulse38.VERSION,registry=pulse38.registry(),latest=v,features=FEATURES,patterns=PATTERNS,
       status='Descriptive · numerical shadow only',basis='Verified score prefix and earlier archive days. Unresolved players excluded.',
       hold='Private evaluation artifact unavailable here. No independent timing claim.')
    try:r=read('audit')
    except (OSError,ValueError,KeyError,TypeError):
        r=None
        out['hold']='Private audit failed checks.'
    if r:
        out.update(hold=r['decision'],audit=dict(matches=r['primary']['matches'],n=r['primary']['n'],metrics=r['primary']['metrics'],
            patterns={k:x['n'] for k,x in r['patterns'].items()},windows=r['primary']['runs'],alerts=r['joint'],
            archive=r['archive']['archive'],origins=r['origins'],after=r['afterVeto']['n'],missing=r['abstained']))
    return out
