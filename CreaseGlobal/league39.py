"""Worker 14. Keep only derived summaries under the immutable scorebook revision.
Cricsheet attribution and source proofs are in books. The competition key is (g, league),
the season key adds the source season. Never infer a season from the calendar year.
"""
from contextlib import contextmanager,nullcontext
from contextvars import ContextVar
from collections import Counter,defaultdict
import datetime as dt
import json,math,re,statistics as st,time
import make_data,world,memory37 as mem

REV='league39/1'
RULE_REV=REV+'.spans2'
_PAIR=ContextVar('sources39',default=None)

@contextmanager
def sources():
    """Reuse two read-only connections for a batch, independent of the web process."""
    with world.database() as extra,make_data.database() as pin:
        token=_PAIR.set((extra,pin))
        try:yield
        finally:_PAIR.reset(token)

def _source(b):
    if _PAIR.get() is None:
        with sources():return _source(b)
    extra,pin=_PAIR.get()
    r=pin.execute('select sha,body from records where id=?',(b['game'],)).fetchone()
    if not r:r=extra.execute('select sha,body from additions where id=?',(b['game'],)).fetchone()
    mem.check(r and r[0]==b['sha'],'League source revision')
    # Preserve Cricsheet delivery notation such as 5.10, the tenth attempt of an over.
    return json.loads(make_data.decode(*r),parse_float=str)

def init(c):
    _daily_tables(c)
    c.execute("""create table if not exists league39(
        id integer primary key,league text,season text,site text,g text,end text,eligible integer,
        rules text,reason text,winner text,target integer,chased integer,revision text,stamp real)""")
    c.execute('create index if not exists explore39 on league39(league,g,end,season,site)')
    c.execute('create index if not exists history39 on league39(g,end,eligible)')
    c.execute("""create table if not exists phases39(
        id integer,inning integer,phase text,attempts integer,legal integer,runs integer,
        wickets integer,boundaries integer,dots integer,finished integer,
        primary key(id,inning,phase)) without rowid""")

def rules(c,i):
    r=c.execute('select rules from league39 where id=?',(i,)).fetchone()
    return json.loads(r[0]) if r else None

def _spans(frame):
    counts={};n=0
    for ov in frame.get('overs',()):
        length=len(ov['deliveries'])
        counts[ov['over']]=n,length
        n+=length
    def index(coordinate,endpoint=False):
        o,_,a=str(coordinate).partition('.')
        base,n=counts.get(int(o),(-1,0))
        attempt=int(a or 0)
        # Some upstream JSON has already normalised x.10 to x.1. For an end
        # marker in a ten-attempt over, the two readings cannot be distinguished.
        if endpoint and attempt==1 and n>=10:return None
        if 1<=attempt<=n:return base+attempt
    spans=[]
    for item in frame.get('powerplays',()):
        x=index(item['from']);y=index(item['to'],True)
        spans.append([x,y] if x and y and x<=y else None)
    return spans

def _meta(b,decoded,obj):
    frames=obj['innings'];info=obj['info'];out=info['outcome']
    mem.check(len(frames)==len(decoded) and info['dates'][0]==b['day'] and
              info['dates'][-1]==b['end'] and info['gender']==b['g'].split('/')[1],'League metadata')
    overs=info.get('overs');unit=info['balls_per_over']
    limit=overs*unit if overs else None
    targets=[f.get('target',{}) for f in frames]
    revised=bool(out.get('method') or limit and len(frames)>=2 and
        (targets[1].get('runs',decoded[0][1]+1)!=decoded[0][1]+1 or str(targets[1].get('overs',overs))!=str(overs)))
    finished=[];reason=''
    for i,(frame,vals) in enumerate(zip(frames,decoded)):
        team,total,n,w,balls=vals[:5]
        mem.check(team==frame['team'] and sum(len(o['deliveries'])for o in frame.get('overs',()))==len(balls),'League innings')
        if frame.get('super_over') or frame.get('penalty_runs') or frame.get('forfeited'):reason='Special innings'
        if limit:
            if n>limit:reason='Irregular length'
            done=n==limit or w==10 or i==1 and total>decoded[0][1]
        else:
            done=(w==10 or bool(frame.get('declared')) or i==len(frames)-1 and out.get('winner')==team)
        finished.append(int(done))
    if not out.get('winner') and out.get('result') not in ('draw','tie'):reason='Unresolved'
    if limit and (len(frames)!=2 or not all(finished)):reason='Incomplete'
    if revised:reason='Revised conditions'
    if not info.get('event',{}).get('name'):reason='No named event'
    subs=Counter()
    for f in frames:
        for o in f.get('overs',()):
            for d in o['deliveries']:
                for r in d.get('replacements',{}).get('match',()):
                    subs[r.get('reason','unspecified')]+=1
    policy=dict(unit=unit,limit=limit,powerplays=[f.get('powerplays',[]) for f in frames],
        spans=[_spans(f) for f in frames],targets=targets,revised=revised,finished=finished,
        result=out.get('result'),method=out.get('method'),supersubs=len(info.get('supersubs',{})),
        substitutions=subs,fieldRestrictions=None,bowlerLimit=None,substitutionRule=None,
        targetRule=None,ruleSource='Cricsheet observations only',unreported=info.get('missing',[]))
    return policy,reason

def _summaries(i,inning,vals,policy):
    seq=vals[4];limit=policy['limit'];idx=inning-1
    opening=next((span for p,span in zip(policy['powerplays'][idx],policy['spans'][idx])
                 if p['type']=='mandatory' and span and span[0]==1),None)
    # 'death' = descriptive final fifth of the scheduled legal balls, not a field rule.
    # Preserve later restrictions and floating powerplays independently in the rules ledger.
    rows=defaultdict(lambda:[0,0,0,0,0,0])
    used=0
    for j,b in enumerate(seq,1):
        if not limit:phase='new' if used<120 else 'set' if used<480 else 'long'
        elif opening and j<=opening[1]:phase='powerplay'
        elif 5*used>=4*limit:phase='death'
        else:phase='middle' if opening else 'other'
        t=rows[phase];t[0]+=1;t[1]+=b[3];t[2]+=b[5];t[3]+=bool(b[8]);t[4]+=b[10];t[5]+=b[5]==0
        used+=b[3]
    full=[sum(v[k] for v in rows.values()) for k in range(6)]
    mem.check((full[2],full[1],full[3])==tuple(vals[1:4]),'League totals')
    rows['all']=full
    for phase,t in rows.items():
        yield (i,inning,phase,*t,policy['finished'][idx])

def ingest(c,book,decoded):
    """Caller owns the transaction. Idempotent by immutable books.id, corrections get new IDs."""
    i=book['id']
    if book['provider']!='Cricsheet':return 0
    if c.execute('select 1 from league39 where id=?',(i,)).fetchone():return 0
    obj=_source(book);info=obj['info'];winner=info['outcome'].get('winner')
    season=info.get('season');season=str(season).strip() if season is not None else None
    policy,reason=_meta(book,decoded,obj)
    target=chased=None
    if policy['limit'] and not reason:
        # No DLS, penalties or uncompleted innings. Ties are separate from losses.
        target=decoded[0][1]+1
        if winner:chased=int(winner==decoded[1][0])
    detail=[v for j,vals in enumerate(decoded,1) for v in _summaries(i,j,vals,policy)]
    c.execute('insert into league39 values(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
        (i,book['comp'],season or None,book['site'],book['g'],book['end'],int(not reason),
         json.dumps(policy,separators=(',',':')),reason,winner,target,chased,RULE_REV,time.time()))
    c.executemany('insert into phases39 values(?,?,?,?,?,?,?,?,?,?)',detail)
    return len(detail)

def _daily_tables(c):
    c.execute("""create table if not exists league_trends39(
      g text,league text,season text,day text,latest text,games integer,summary text,stamp real,
      primary key(g,league)) without rowid""")

def _repair(c):
    """Repair pre-release phase projections in the same transaction as their dependents.
    No scorebook, canonical ID, full innings model input or worker counter changes here.
    """
    status=mem.state(c,'spans39') or {}
    if status.get('revision')==RULE_REV:return
    has_signals=c.execute("select 1 from sqlite_master where name='signals39'").fetchone()
    n=affected=signals=0
    pattern=re.compile(r'"to":"[0-9]+\.1"')
    candidates=[i for i,s in c.execute('select id,rules from league39 where revision=?',(REV,)) if pattern.search(s)]
    with sources() if candidates else nullcontext():
        for i in candidates:
            b=c.execute('select * from books where id=?',(i,)).fetchone()
            policy=rules(c,i)
            spans=[_spans(f) for f in _source(b)['innings']]
            if spans==policy['spans']:continue
            n+=sum(v!=w for aa,bb in zip(policy['spans'],spans,strict=True)
                   for v,w in zip(aa,bb,strict=True))
            affected+=1
            policy['spans']=spans
            frames=mem.decoded(b)
            detail=[v for j,vals in enumerate(frames,1) for v in _summaries(i,j,vals,policy) if v[2]!='all']
            c.execute('update league39 set rules=?,revision=?,stamp=? where id=?',
                      (json.dumps(policy,separators=(',',':')),RULE_REV,time.time(),i))
            c.execute("delete from phases39 where id=? and phase<>'all'",(i,))
            c.executemany('insert into phases39 values(?,?,?,?,?,?,?,?,?,?)',detail)
            if has_signals and c.execute("select 1 from signals39 where id=?",(i,)).fetchone():
                import signals39
                c.execute("update signals39 set rev='recheck' where id=?",(i,))
                signals39.ingest(c,b,frames)
                signals+=1
    mem.store(c,'spans39',dict(revision=RULE_REV,at=time.time(),ambiguous=n,books=affected,signals=signals))

def _years(day,n):
    d=dt.date.fromisoformat(day)
    try:return d.replace(year=d.year-n).isoformat()
    except ValueError:return d.replace(year=d.year-n,day=28).isoformat()

def _div(x,y):return x/y if y else None

def _trends(now,then):
    """Independent game-level samples. Discovery intervals, never a model promotion test."""
    out=[]
    for name in ('First innings','Wickets per attempt','Runs per legal ball','Boundaries per attempt','Dots per attempt'):
        def metric(r):
            if name=='First innings':return r['runs']
            if name=='Runs per legal ball':return _div(r['runs'],r['legal'])
            return _div(r[name.split()[0].lower()],r['attempts'])
        def values(x):return [v for r in x if r['finished'] and (v:=metric(r)) is not None]
        a,b=values(now),values(then)
        delta=st.fmean(a)-st.fmean(b) if a and b else None
        low=high=None;state='Sparse'
        if min(len(a),len(b))>=10:
            se=math.sqrt(st.variance(a)/len(a)+st.variance(b)/len(b))
            if se:
                low=delta-1.96*se;high=delta+1.96*se
                state='Increase' if low>0 else 'Decline' if high<0 else 'Unclear'
        out.append(dict(metric=name,state=state,delta=delta,low=low,high=high,current=len(a),prior=len(b)))
    return out

def refresh(c):
    """Recompute the daily league screen after changes. Prior seasons only in the comparison.
    The ledger retains inputs. The cache is rebuildable and never serves as backtest features.
    """
    _daily_tables(c)
    _repair(c)
    stamp=time.time();day=dt.datetime.fromtimestamp(stamp,dt.timezone.utc).date().isoformat()
    sig=mem.ident([REV,day,list(c.execute('select count(*),max(stamp) from league39').fetchone()),
                   c.execute('select max(id) from revisions').fetchone()[0]])
    if mem.state(c,'league_day39')==sig:return 0
    groups=defaultdict(list)
    for r in c.execute("""select l.g,l.league,l.season,l.end,b.day,p.* from league39 l
        join current37 v on v.id=l.id join books b on b.id=l.id join phases39 p on p.id=l.id
        where p.inning=1 and p.phase='all' and l.eligible and l.season is not null and l.end<=?
        order by l.end,l.id""",(day,)):
        groups[r['g'],r['league']].append(r)
    fresh=[]
    for (g,league),rows in groups.items():
        latest=rows[-1]['end'];season=rows[-1]['season']
        now=[r for r in rows if r['season']==season]
        start=min(v['day'] for v in now);cut=_years(start,2)
        prior=[r for r in rows if cut<=r['end']<start]
        summary=dict(start=start,fromDay=cut,signals=_trends(now,prior))
        fresh.append((g,league,season,day,latest,len(now),json.dumps(summary,separators=(',',':')),stamp))
    c.execute('delete from league_trends39')
    c.executemany('insert into league_trends39 values(?,?,?,?,?,?,?,?)',fresh)
    mem.store(c,'league_day39',sig)
    return len(fresh)

def _distribution(nums):
    values=sorted(nums);n=len(values)
    if not n:return dict(n=0,mean=None,median=None,min=None,max=None,p10=None,p90=None)
    return dict(n=n,mean=st.fmean(values),median=st.median(values),min=values[0],max=values[-1],
                p10=values[math.ceil(n*.1)-1],p90=values[math.ceil(n*.9)-1])

def _stats(rows):
    # Score distributions exclude unfinished innings. Rates use all actually recorded attempts.
    closed=[r for r in rows if r['finished']]
    t={k:sum(r[k] for r in rows) for k in ('runs','attempts','legal','wickets','boundaries','dots')}
    result=_distribution(r['runs'] for r in closed)
    result.update(t,runsPerBall=_div(t['runs'],t['legal']),wicketRate=_div(t['wickets'],t['attempts']),
        boundaryRate=_div(t['boundaries'],t['attempts']),dotRate=_div(t['dots'],t['attempts']),
        wicketsPerInnings=_distribution(r['wickets'] for r in closed),
        boundariesPerInnings=_distribution(r['boundaries'] for r in closed))
    return result

def _chases(rows):
    decisive=[r['chased'] for r in rows if r['chased'] is not None]
    return dict(chaseRate=_div(sum(decisive),len(decisive)),decided=len(decisive),won=sum(decisive))

def _window(label,rows,innings):
    def parts(i):return [v for r in rows if (v:=innings.get((r['id'],i))) is not None]
    first=parts(1);second=parts(2)
    winners=[innings[r['id'],1+r['chased']]['runs'] for r in rows if r['chased'] is not None]
    return dict(label=label,games=len(rows),first=_stats(first),second=_stats(second),
                winning=_distribution(winners),**_chases(rows))

def _targets(rows):
    # Report equal-width descriptive groups in runs alongside exact scorebook targets.
    band=defaultdict(list)
    for r in rows:
        if r['target'] is not None:band[20*(r['target']//20)].append(r)
    return [{'from':lo,'to':lo+19,'games':len(seq),**_chases(seq)} for lo,seq in sorted(band.items())]

def _regulations(rows):
    lengths=Counter();openings=Counter();substitutions=Counter()
    optional=supersubs=0
    for row in rows:
        r=json.loads(row['rules'])
        lengths[r['unit'],r['limit']]+=1
        supersubs+=r['supersubs']
        substitutions.update(r['substitutions'])
        for innings,spans in zip(r['powerplays'],r['spans']):
            if not r['limit']:continue
            entry=next((v['to'] for v,a in zip(innings,spans) if v['type']=='mandatory' and a and a[0]==1),None)
            # Preserve notation. 5.7 can occur after wides in a six-over restriction.
            openings[entry or 'unreported']+=1
            optional+=sum(v['type']!='mandatory' for v in innings)
    return dict(lengths=[[a,b,n] for (a,b),n in lengths.items()],openings=dict(openings),
          optional=optional,supersubs=supersubs,observedSubstitutions=dict(substitutions),
          unconfirmed=['fielders outside circle','bowling allowance','substitution rules','target method'])

def _styles(c,ids):
    """Measured outcomes for specifically labelled balls. Never assign style to other deliveries."""
    groups=defaultdict(set)
    for row in c.execute("""select b.id,f.inning,f.j,f.features,r.rights from facts f
        join permits r on r.id=f.permit join books b on b.version=f.version
        where f.kind='commentary' and (r.until is null or r.until>?)""",(time.time(),)):
        i,n,j,features,rights=row
        if i not in ids:continue
        permit=json.loads(rights);tags=json.loads(features)
        if tags.get('conflicts') or not permit.get('retain') or not (permit.get('extract') or permit.get('train')):continue
        labels=set(tags.get('literal',[]));styles=groups[i,n,j]
        if labels & {'style/pace','style/medium pace'}:styles.add('pace')
        if labels & {'style/off spin','style/leg spin'}:styles.add('spin')
    totals={k:Counter() for k in ('pace','spin')}
    last=None
    for (i,n,j),labels in sorted(groups.items()):
        if len(labels)!=1:continue
        if i!=last:
            frames=mem.decoded(c.execute('select * from books where id=?',(i,)).fetchone())
            last=i
        ball=frames[n-1][4][j-1]
        v=totals[next(iter(labels))]
        v['attempts']+=1;v['wickets']+=ball[8] in mem.CREDIT;v['runs']+=ball[4]+ball[6]+ball[7]
        v['legal']+=ball[3]
    return {k:dict(observed=v['attempts'],wickets=v['wickets'],legal=v['legal'],
        runsPerBall=_div(v['runs'],v['legal']),wicketRate=_div(v['wickets'],v['attempts'])) for k,v in totals.items()}

def _facets(c,q):
    # All selectors consist of scorebook values. Never use input as SQL identifiers.
    combos=Counter();seasons=set();sites=set();profiles=set();games=eligible=0
    for league,g,season,site,ok in c.execute("""select l.league,l.g,l.season,l.site,l.eligible
           from league39 l join current37 v on v.id=+l.id"""):
        games+=1;eligible+=ok
        if not ok:continue
        combos[g,league]+=1
        if season:seasons.add((g,league,season))
        if site:sites.add(site)
        if season and site:profiles.add((g,league,season,site))
    formats=sorted({g for g,_ in combos})
    counts=dict(games=games,eligible=eligible,leagues=len(combos),seasons=len(seasons),sites=len(sites),profiles=len(profiles))
    if not combos:return counts,[],[],None,None
    fmt=q.get('format');league=q.get('league')
    if fmt not in formats:
        choices=[g for g in formats if (g,league) in combos]
        fmt=max(choices,key=lambda g:combos[g,league]) if choices else combos.most_common(1)[0][0][0]
    leagues=sorted(label for g,label in combos if g==fmt)
    if league not in leagues:league=max(leagues,key=lambda label:combos[fmt,label])
    return counts,formats,leagues,fmt,league

def report(c,q):
    """Retrospective owner analysis. With a season selected, exclude all later seasons."""
    counts,formats,leagues,fmt,league=_facets(c,q)
    selected=dict(league=league,format=fmt,season=None,site='')
    out=dict(counts=counts,formats=formats,leagues=leagues,selected=selected,sites=[],seasons=[],
             windows=[],trends=[],phases=[],targets=[],rules={},notes=[])
    if not league:return out
    rows=list(c.execute("""select l.*,b.ground,b.day from league39 l
          join current37 v on v.id=+l.id join books b on b.id=l.id
          where l.league=? and l.g=? and l.eligible order by l.end,l.id""",(league,fmt)))
    sites={r['site']:r['ground'] for r in rows if r['site']}
    out['sites']=sorted([list(t) for t in sites.items()],key=lambda t:t[1])
    seasons=list(dict.fromkeys(r['season'] for r in reversed(rows) if r['season']))
    out['seasons']=seasons
    season=q.get('season');site=q.get('site')
    if season not in seasons:season=seasons[0] if seasons else None
    if site not in sites:site=''
    selected.update(season=season,site=site)
    current=[r for r in rows if r['season']==season]
    begin=min(r['day'] for r in current);end=max(r['end'] for r in current)
    out.update(start=begin,end=end)
    previous=next((r['season'] for r in reversed(rows) if r['season'] and r['end']<begin),None)
    out['previousSeason']=previous
    past=[r for r in rows if r['end']<begin and (not site or r['site']==site)]
    current=[r for r in current if not site or r['site']==site]
    sequence=past+current
    active={r['id'] for r in current}
    innings={};phases=defaultdict(list)
    for r in c.execute("""select p.* from league39 l join current37 v on v.id=+l.id
          join phases39 p on p.id=l.id where l.league=? and l.g=? and l.eligible and l.end<=?""",
          (league,fmt,end)):
        if r['phase']=='all':innings[r['id'],r['inning']]=r
        if r['id'] in active:phases[r['inning'],r['phase']].append(r)
    two=[r for r in past if r['end']>=_years(begin,2)]
    three=[r for r in past if r['end']>=_years(begin,3)]
    sets=[('Selected season',current),('Previous season',[r for r in past if previous and r['season']==previous]),
          ('Previous 2 years',two),('Previous 3 years',three),('History through season',sequence),
          ('Recent 10',sequence[-10:])]
    out['windows']=[_window(label,seq,innings) for label,seq in sets]
    out['trends']=_trends([innings[r['id'],1] for r in current],[innings[r['id'],1] for r in two])
    out['phases']=[dict(inning=i,phase=p,**_stats(seq)) for (i,p),seq in sorted(phases.items())]
    out['targets']=_targets(current)
    out['rules']=_regulations(current)
    out['styles']=_styles(c,active)
    out['acceleration']=[]
    for i in (1,2):
        early={v['id']:v for v in phases[i,'middle'] if v['legal']}
        changes=[v['runs']/v['legal']-early[v['id']]['runs']/early[v['id']]['legal']
                for v in phases[i,'death'] if v['legal'] and v['id'] in early]
        out['acceleration'].append(dict(inning=i,**_distribution(changes)))
    out['notes']=['Audited named events only. All rates are per attempt except runs per legal ball.',
        'The opening restriction comes from the scorebook. Death means the final scheduled fifth.',
        'Score distributions exclude unfinished innings. Winning scores and chase rates use decisive limited-overs games.',
        'Changes compare first innings with the preceding two years. Approximate 95% screening intervals are exploratory.',
        'This view uses corrected historical observations. Unknown fielding and bowling restrictions remain unset.']
    return out
