"""Owner diagnostics. No network calls, publication, training, configuration changes or study credit."""
from collections import OrderedDict
import json, time, threading
import core,world,activation,engine_global as eg,intelligence,ai_checks,oversight,major_research as sm
import match_forecast as mf,major_live as live
KEY='1535465'
POS=32
_CACHE=OrderedDict()
_LAST=OrderedDict()
GUARD=threading.RLock()
INPUTS={
 'Match':'Observed attempts, runs, legal flags and dismissals',
 'History':'Competition matches ending before match day',
 'Batting':'Earlier appearances of the batter on the last attempt',
 'Bowling':'Earlier appearances of the bowler on the last attempt',
 'Matchup':'Prior meetings of the two registry IDs',
 'Ground':'Venue identity and earlier completed chases',
 'Pitch':'Dated and authorized pitch reports',
 'Weather':'Dated observations or authorized weather report',
 'News':'Authorized injury and team evidence',
 'Experts':'Attributed expert and former-player reports',
 'Teams':'Legal balls by bowler or earlier results',
 'Toss':'Recorded toss and venue record',
 'Tournament':'Earlier games in the same event in 14 days',
 'Phase':'Active delivery forecast and legal balls',
 'Score checks':'Attempt totals, bat, extras and identities',
 'Source checks':'Source identity, disputes and provenance',
 'Prediction checks':'Distribution mass and score arithmetic',
 'Accuracy':'Settled next-attempt wicket probabilities'}
class Modules:
    def __init__(self):
        self.rows=[]
        self.errors=[]
    def __call__(self,name,fn,s,e):
        start=time.perf_counter_ns()
        error=''
        try:
            result=fn(s,e)
        except Exception as exc:
            error=type(exc).__name__
            result=None
        elapsed=(time.perf_counter_ns()-start)/1000
        if result in ('Distribution error','Score inconsistency'):error=result
        if name=='Match' and not s.get('balls'):result=None
        state='FAIL' if error else 'PASS' if result else 'PARTIAL'
        i=s.get('intel',{})
        count={'History':i.get('competition'),'Ground':i.get('n'),'Matchup':(i.get('pair') or {}).get('events'),
               'Accuracy':s.get('metrics',{}).get('n'),'Match':len(s.get('balls',[])),'Score checks':len(s.get('balls',[]))}.get(name)
        source=INPUTS[name]+(' · n='+str(count) if count is not None else '')
        self.rows.append(dict(name=name,status=state,at=time.time(),us=elapsed,inputs=source,
                              output=str(result)[:470] if result else None,error=error or ('' if result else 'No qualifying input')))
        return result
    def merge(self,items):
        actual=dict(items)
        for row in self.rows:
            msg=actual.get(row['name'])
            if msg and msg!='No qualifying observations' and msg!=row['output']:
                row['context']=str(msg)[:470]
            if row['name']=='Source checks' and row['status']=='PASS':
                row['status']='PARTIAL'
                row['error']='No independent live verification'
        return self.rows

def metrics(m,balls):
    # Predict using progressively longer prefixes, then score the next known attempt.
    values=[]
    opts={k:m[k] for k in ('gender','date','competition','venue','team')}
    for j in range(8,len(balls)):
        call=eg.prepare(balls[:j],m['format'],m['target'],None,**opts)
        if isinstance(call,tuple) and call[0]['verified']:
            values.append((call[0]['probs']['wicket'],int(balls[j]['wicket'])))
    return sm._binary(values) if values else {'n':0}

def describe(m,b):
    return dict(match=m['name'],date=m['date'],team=m['team'],venue=m['venue'],competition=m['competition'],
                format=m['format'],gender=m['gender'],attempts=len(b),clock=oversight.clock(b),target=m['target'],
                batter=b[-1].get('batter'),bowler=b[-1].get('bowler'),
                digest=sm._digest(b),inning=m['number'])
def engine_rows(trace):
    d=trace.get('decision')
    rows=[]
    for i,name in enumerate(eg.NAMES):
        calls=trace.get('engines',[])
        row=dict(name=name,status='NOT TESTED',error='No captured invocation')
        if i<len(calls):
            item=calls[i]
            row.update(item,status='FAIL' if item.get('error') else 'PASS')
            support=item.get('inputs',{}).get('support')
            if not item.get('error') and support and not any(support.values()):
                row.update(status='PARTIAL',last=row['at'],error='Computed using fallback rates. No matching history for these keys')
            if d:row.update(weight=d['effective'][i],blend=d['blend'][i])
        rows.append(row)
    return rows
def forecast_rows(p,supp,trace):
    items=[]
    for part,group in ((p['expanded'],'horizons'),(supp,'rolling')):
        for key,r in part['horizons'].items():
            if key not in sm.WINDOWS|{'ball'}:continue
            ok=r['status']=='Enabled' and trace['mix'].get(key)==True
            reason=r.get('reason') or ''
            fail=trace['mix'].get(key) is False or reason=='Independent check failed'
            items.append(dict(name=key,status='PASS' if ok else 'FAIL' if fail else 'PARTIAL',
                value=r['value'] if ok else None,version=part['version'],warning=r.get('warning','') if ok else reason,
                weights=r.get('weights'),prior=r.get('prior_weight'),spread=r.get('spread'),low=r.get('low'),high=r.get('high'),
                candidates=r.get('candidates') if ok else None,group=group))
    r=p.get('match',{})
    if r:
        ok=r.get('status')=='Enabled'
        items.append(dict(name='match',status='PASS' if ok else 'PARTIAL',version=mf.VERSION,
                          value={k:r[k] for k in ('win1','win2','tie')} if ok else None,
                          warning=r.get('reason'),method=r.get('method'),group='match'))
    return items

def sixth_replay(m,balls):
    import six29
    start=time.perf_counter()
    try:
        if not (core.DATA/'six29.db').exists():return dict(status='Unavailable',reason='No local trained artifact',weight=0)
        model=six29.forecast(m,balls,'replay-'+str(KEY),False)
        if not model or model.get('held'):
            return dict(status='Unavailable',reason=model.get('held') or 'No eligible verified artifact for this replay date',weight=0)
        return dict(status='Historical shadow',value=model['probabilities'][5],version=model['version'],
                    through=model['through'],weight=0,us=round((time.perf_counter()-start)*1e6,1))
    except Exception as exc:return dict(status='Unavailable',reason='Artifact or replay check failed ('+type(exc).__name__+')',weight=0)

def replay():
    trace={};audit=Modules()
    out=dict(kind='Historical replay',id=KEY,at=time.time(),independent=False,trace=trace,modules=audit.rows)
    try:
        m=world.replay(KEY,1)
        m['indexed']=True
        balls=m.pop('balls')[:POS]
        if len(balls)!=POS or m['date']!='2026-05-31' or m['format']!='T20':raise ValueError('Archive mismatch')
        out['input']=describe(m,balls)
        out['sixth']=sixth_replay(m,balls)
        import review17
        result,probe=review17.run(m,balls,False,trace)
        if not result:raise ValueError('Forecast withheld')
        p,extra=result
        out['review']=review17.build(m,balls,p,extra,trace,probe)
        out['horizons']=forecast_rows(p,extra,trace)
        out['metrics']=metrics(m,balls)
        intel=world.insights(m,balls)
        s=dict(meta=m,balls=balls,pos=len(balls),intel=intel,evidence=[],forecast=p,
               metrics=out['metrics'],newsBoard={'current':{}})
        items=intelligence.status(s,audit)
        audit.merge(items)
        out['input'].update(pair=[balls[-1]['batter_id'],balls[-1]['bowler_id']])
    except Exception as exc:
        out['error']=trace.get('error') or type(exc).__name__
    out['engines']=engine_rows(trace)
    return out

def live_read(c):
    now=time.time()
    cfg=live._ctl(c)
    out=dict(kind='Sportmonks',at=now,independent=False,modules=[],engines=[],source=live._view(c,now)[0])
    if not live.enabled(cfg,now):
        out.update(hold='Trial inactive or credential changed')
        return out
    row=c.execute("""select id,detail from major_fixtures where status='Live' and detail is not null
        order by received desc,id limit 1""").fetchone()
    if not row:
        out['hold']='No live delivery record in cache'
        return out
    fid=row[0];f=json.loads(row[1])
    import quality_players,quality_venues
    people=quality_players.roster(f)
    place=quality_venues.summary(f)
    out['linkage']=dict(assigned=len(people),regular=sum(x.get('substitute') is False for x in f.get('lineup',[])),
                        venue=place.get('venue'),n=place['n'],reason=place.get('reason',''))
    out.update(id=fid,received=f.get('received'),stamp=f.get('stamp'),match=f.get('title'))
    if f.get('events') and f.get('innings'):
        try:out['input']=describe(sm._frame(f),f['events'])
        except sm.INPUT_ERRORS:pass
    audit=Modules()
    summary=live.status(c,fixture=fid,observe=audit)
    d=summary.get('detail') or {}
    out['situation']=d.get('situation')
    out['evidence']=d.get('evidence')
    out['worker']=d.get('worker')
    r=d.get('research') or {}
    out['modules']=audit.merge(r.get('intelligence',[]))
    if audit.errors:out['error']=' · '.join(audit.errors)
    out['issues']=f.get('diagnostics',[])[:5]
    out['metrics']=r.get('metrics',{})
    rec=sm._row(c,fid)
    if rec:
        record=sm._valid(rec)
        out['linkage']['active']=record.get('resolver')==quality_players.VERSION
        if record.get('context'):
            out['context']={k:record['context'].get(k) for k in ('status','reason','present','scored','cut')}
        trace=record.get('execution') or {}
        out.update(observed_pos=rec[4],issued=rec[10],calculation_ms=record.get('calculation_ms'),
                   labels=record.get('archive_labels',{}))
        if trace.get('error'):out['error']=trace['error']
        current=bool(r.get('forecast') and rec[10] and time.time()<rec[7] and out['source']=='Connected')
        if current and trace:
            out['review']=r.get('forecast',{}).get('review')
            out.update(trace=trace,engines=engine_rows(trace),expires=rec[7],horizons=list(r['forecast']['horizons']))
        else:
            out['hold']='Observation predates instrumentation' if current else r.get('reason','Awaiting fresh data')
            if trace:
                for item in engine_rows(trace):
                    # Preserve timing and failures. Never expose expired forecasts via the diagnostics route.
                    item.pop('value',None)
                    item.pop('inputs',None)
                    if item['status'] in ('PASS','PARTIAL'):
                        item.update(status='PARTIAL',last=item['at'],error='Previous execution. Current output withheld. '+item.get('error',''))
                    out['engines'].append(item)
    else:out['hold']=r.get('reason') or 'No eligible publication yet'
    return out
def remember(out):
    """Retain bounded last successes for this process, mode, profile and fixture only."""
    for kind in ('engines','modules'):
        for row in out.get(kind,[]):
            k=(str(core.DATA),out['kind'],out.get('id'),kind,row['name'])
            if row['status']=='PASS':
                _LAST[k]=row['at'];_LAST.move_to_end(k)
            row['last']=row.get('last') or _LAST.get(k)
    while len(_LAST)>320:_LAST.popitem(last=False)
    return out

def report():
    with GUARD:
        now=time.time()
        key=str(core.DATA)
        if key not in _CACHE or not 0<=now-_CACHE[key]['at']<60:
            _CACHE[key]=remember(replay())
            while len(_CACHE)>3:_CACHE.popitem(last=False)
        import live_validation as lv
        with core.db() as c:
            c.execute('begin')
            try:current=remember(live_read(c))
            except Exception as exc:current=dict(kind='Sportmonks',source='Unavailable',error=type(exc).__name__,at=now)
            counts=dict(published=c.execute('select count(*) from sm_publication').fetchone()[0],
                        paired=c.execute('select count(*) from live_receipts').fetchone()[0],
                        authorized=bool(lv.journal._policy(core.DATA,now)),
                        verified=live.verified(c,now),
                        target=c.execute('select target from live_controls').fetchone()[0])
            summary=live.status(c,observe=True)
            operations={k:summary.get(k) for k in ('activity','trial_end','renewal','cost','requests_today','last_ok')}
            if c.execute("select 1 from sqlite_master where name='situation_issue'").fetchone():
                operations['shadow_records']=c.execute('select count(*) from situation_issue').fetchone()[0]
        import quality_learning
        import commentary32
        return dict(replay=_CACHE[key],live=current,words32=commentary32.short(core.DATA),study=counts,operations=operations,learning=quality_learning.status(core.DATA),now=time.time(),module_names=list(INPUTS),names=list(eg.NAMES))
