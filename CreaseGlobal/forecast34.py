"""Read-only guest forecasts from the checked, post-commit publication for this prefix."""
import math,sqlite3
import major_research,public20,review17,situation_state

def number(x,upper=2000):
    return type(x) in (float,int) and math.isfinite(x) and 0<=x<=upper

def distribution(obj,keys):
    if not isinstance(obj,dict) or not all(number(obj.get(k),1) for k in keys):return None
    if abs(sum(obj[k] for k in keys)-1)>1e-6:return None
    return {k:obj[k] for k in keys}

def estimate(rows,key,subtract=0):
    row=rows.get(key) or {}
    value=row.get('value')
    if row.get('status')!='Enabled' or not number(value) or value<subtract:return None
    out=dict(runs=value-subtract)
    lo,hi=row.get('low'),row.get('high')
    if number(lo) and number(hi) and subtract<=lo<=value<=hi:out.update(low=lo-subtract,high=hi-subtract)
    if row.get('warning'):out['caution']=True
    return out

def targets(doc,attempts,history=False):
    """Keep each model's own support. The result model and chase target have different labels."""
    s=doc['state']
    score,legal,left,unit,banked=s['score'],s['legal'],s['remaining'],s['unit'],s['current']
    rows=doc['rows']
    reasons={}
    out=dict(generated=doc['generated_at'],published=doc['published'],expires=doc['expires'],
             attempt=attempts+1,legal=legal,unit=unit,innings=s['innings'],remaining=left,reasons=reasons)
    def held(key,model):
        why=str((doc.get('withheld') or {}).get(model,'')).lower()
        if 'chase' in why or 'few runs' in why:
            reasons[key]='The chase can end before this estimate is reliable.'
        elif 'coverage' in why or 'support' in why or 'screen' in why:
            reasons[key]='Too few reliable comparisons in similar innings.'
        else:reasons[key]='No validated estimate for this stage of the match.'

    # Team-run bins and wicket risk are separate marginals. A wicket can coincide with runs.
    ball=rows.get('ball') or {}
    runs=distribution(ball.get('value'),public20.BINS.split()) if ball.get('status')=='Enabled' else None
    w=doc['joint'].get('wicket')
    if runs and set(ball['value'])==set(runs):out['runs']=runs
    else:held('ball','ball')
    if number(w,1):out['wicket']=w
    else:reasons['wicket']='Wicket probability is unavailable for this delivery.'

    current=estimate(rows,'current')
    total=estimate(rows,'current_total')
    if current and (not total or math.isclose(total['runs'],banked+current['runs'],abs_tol=1e-6)):
        out['over']=dict(current,balls=min(left,unit-legal%unit),banked=banked,total=banked+current['runs'])
    else:held('over','current')

    innings=estimate(rows,'innings')
    if innings and innings['runs']>=score:out['inningsTotal']=innings
    else:held('innings','innings')

    # A five-ball set in The Hundred needs the six-set model to cover 30 legal deliveries.
    # With a shorter remaining innings the exact end point is the final-total model.
    key=str(30//unit)
    window=estimate(rows,key) if left>=30 else estimate(rows,'innings',score)
    if window:out['window']=dict(window,balls=min(30,left))
    else:held('window',key if left>=30 else 'innings')

    if s.get('target') is not None:
        chase=rows.get('chase') or {}
        if chase.get('status')=='Enabled' and number(chase.get('value'),1):
            out['win']=dict(chaser=s['batting'],reach=chase['value'])
        else:held('win','chase')
    else:
        m=doc.get('match') or {}
        probs=distribution(m,('win1','win2','tie'))
        if m.get('status')=='Enabled' and probs and {m.get('team1'),m.get('team2')}==set(s['teams']):
            out['win']=dict(probs,team1=m['team1'],team2=m['team2'])
        else:held('win','match')
    if s.get('format') in ('T20','ODI','List A'):
        out['id']=doc.get('forecast_id')
        out['marks']={}
        for k,r in (doc.get('checkpoints') or {}).items():
            if k not in ('6','10','12','15','20','50'):continue
            kind=r.get('kind')
            if kind in ('actual','reviewed') and number(r.get('value')):
                out['marks'][k]=dict(kind=kind,value=r['value'])
                if kind=='reviewed' and number(r.get('low')) and number(r.get('high')) and r['low']<=r['value']<=r['high']:
                    out['marks'][k].update(low=r['low'],high=r['high'])
            else:out['marks'][k]=dict(kind='held')
        out['windows']={}
        for key in ('next','2','3','5','6','10','12','15','20'):
            if key=='20' and s['format'] not in ('ODI','List A'):continue
            valid=left>=unit+unit-legal%unit if key=='next' else left>=int(key)*unit
            row=estimate(rows,key) if valid else None
            if row:
                out['windows'][key]=dict(row,balls=unit if key=='next' else int(key)*unit)
                if key!='next':out['windows'][key]['score']=score+row['runs']
            else:held(key,key)
        pulse=doc.get('pulse38')
        if pulse and pulse.get('seal'):
            import pulse_runtime38
            if pulse_runtime38.valid(pulse,doc,doc['published']):
                out['pulse']=pulse_runtime38.visitor(pulse,history)
    proof=doc.get('proof') or {}
    model=proof.get('model') or {}
    selection=proof.get('selected') or {}
    out['id']=doc.get('forecast_id')
    out['basis']=dict(snapshot=s.get('id'),cutoff=doc.get('cutoff'),model=model.get('version'),
        review=doc.get('version'),method=selection.get('method'),score=score,wickets=s.get('wickets'),
        trainingThrough=model.get('through'),reviewed=doc.get('review_status')=='CHECKS PASSED')
    if number(s.get('required')):out['basis']['required']=s['required']
    import style50
    try:
        review=style50.evidence(doc)
        if review:out['insight50']=review
    except (ValueError,KeyError,TypeError,IndexError):pass
    return out

def current_attempts(events,legal,unit):
    # Recover the legal remainder plus every illegal attempt after the preceding over.
    if type(legal)!=int or legal<0 or unit not in (5,6):return
    if any(type(e.get('legal')) is not bool or type(e.get('runs'))!=int or e['runs']<0 for e in events):return
    if sum(e['legal'] for e in events)!=legal:return
    tail=[];count=legal%unit
    for e in reversed(events):
        if e['legal']:
            if not count:break
            count-=1
        tail.append(dict(runs=e['runs'],legal=e['legal'],wicket=bool(e.get('wicket')),
                         wide=bool(e.get('wide')),noball=bool(e.get('noball'))))
    if count or len(tail)>40:return
    return dict(unit=unit,banked=sum(t['runs'] for t in tail),legal=legal%unit,attempts=tail[::-1])

def publication(c,f,now,history=False):
    """Use the same identity, freshness, and issue witnesses as the engine, excluding optional context."""
    try:
        if f.get('changed') or f.get('status')!='Live':return
        row=major_research._row(c,f['id'])
        if not row or not row[12] or row[10] is None or not max(row[10],row[15])<=now<row[7]:return
        if row[3]!=f['innings'] or row[4]!=len(f['events']):return
        saved=major_research._valid(row)
        _,current,until=major_research._state(f,now)
        if current['terminal'] or not saved['forecast'].get('checked'):return
        if any(current[k]!=saved[k] for k in ('prefix','revision','identity','team','target')):return
        frame=situation_state.capture(f)
        if not frame['complete'] or frame['terminal'] or frame['rules']['revised'] or frame['super_over']:return
        doc=review17.deliver(saved,row[10],now,f['id'],frame['id'])
        if doc.get('review_status') not in ('WARNING','CHECKS PASSED') or doc.get('replay'):return
        out=targets(doc,row[4],history)
        import hashlib
        out['trace']=hashlib.sha256(repr((f['id'],frame['id'],row[10])).encode()).hexdigest()[:24]
        out['expires']=min(out['expires'],until,row[7])
        return out
    except major_research.INPUT_ERRORS+(sqlite3.Error,):
        return None
