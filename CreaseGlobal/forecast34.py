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
        held_row=rows.get(model)
        if (key=='win' and model=='chase' and isinstance(held_row,dict)
                and held_row.get('status')=='Withheld' and held_row.get('reason')=='Large model disagreement'):
            reasons[key]='The chase models disagree. The estimate will refresh when they agree.'
        elif 'chase' in why or 'few runs' in why:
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

def local_pair54(f,frame,saved,doc,pulse):
    """Link an issued pair to the local open archive without a transferred XI packet.

    Only use the exact roles frozen on that issuance. Never remap by name, query
    live history or derive a new vote in the customer request.
    """
    import quality_players as qp,engine_rules,player54,re
    try:
        if (saved.get('resolver')!=qp.VERSION or not frame['complete'] or not frame['xi'] or
            not f.get('toss') or f.get('changed') or not f.get('consistent') or
            frame.get('terminal') or frame.get('super_over') or frame['rules'].get('revised') or
            f['format'] not in ('T20','ODI') or pulse['source']!='Sportmonks' or
            pulse['id']!=doc['forecast_id'] or frame['id']!=saved['state_id'] or
            frame['id']!=doc['state']['id'] or frame['fixture']!=f['id']):return
        players=qp.lineup(f)
        prev=f['events'][-1]
        ids=f['last_roles']
        if (prev['wicket'] or len(ids)!=3 or not all(qp.positive(pid) for pid in ids)
                or len(set(ids))!=3):return
        a,z,b=ids
        batting=f['team_ids'][f['teams'].index(f['batting_team'])]
        names=[players[i][0] for i in ids]
        if (players[a][1]!=batting or players[z][1]!=batting or players[b][1]==batting or
            names[0]!=prev['batter'] or names[2]!=prev['bowler']):return
        roles=saved['roles']
        display_only=not roles and saved.get('roster')==qp.digest({}) and bool(saved.get('display_roles54'))
        if display_only:roles=saved['display_roles54']
        if roles.get('non_striker') not in (None,names[1]):return
        canonical=[roles.get(k) for k in ('batter_id','non_striker_id','bowler_id')]
        if canonical[1] is not None and roles.get('non_striker')!=names[1]:return
        known=[q for q in canonical if q is not None]
        if len(set(known))!=len(known) or not all(re.fullmatch('[0-9a-f]{8}',q) for q in known):return
        line=dict(prev,batter_id=canonical[0],non_striker_id=canonical[1],bowler_id=canonical[2])
        expected=engine_rules.next_pair(line,frame['legal'],engine_rules.rules(f['format']))
        state=doc['pulse38']['observation']
        # A non-striker without archive history cannot supply a striker profile after rotation.
        if not expected[0] or not expected[2]:return
        if display_only:
            # Even a single conflicting ID invalidates the whole descriptive comparison.
            if len(state['pair'])!=3 or any(a and a!=b for a,b in zip(state['pair'],expected)):return
        elif tuple(state['pair'])!=expected:return
        named=engine_rules.next_pair(dict(prev,batter_id=names[0],non_striker_id=names[1],bowler_id=names[2]),
                                     frame['legal'],engine_rules.rules(f['format']))
        for role,name in zip(('striker','non_striker','bowler'),named):
            if frame[role]!=name or pulse['roles'][role]!=frame[role]:return
        scope=pulse['division']
        if state['reference']['group']!='/'.join((f['format'],f['gender'],scope)):return
        if f.get('scope') and f['scope']!=scope:return
        ground=saved.get('display_ground54')
        links=player54.links(expected[0],expected[2],f['date'],f['format'],f['gender'],scope,ground,partner=expected[1])
        if links:return dict(status='Descriptive',weight=0,people54=links,source='Local open archive')
    except (ValueError,KeyError,AttributeError,TypeError,IndexError):
        return

def attach_pair54(f,frame,saved,doc,pulse):
    """A missing full XI packet need not mask independently checked open profiles.
    A denied, stale, conflicting or unreadable packet must still fail closed.
    """
    if not pulse or pulse.get('matrix53'):return
    import matrix53
    matrix=(doc.get('pulse38') or {}).get('matrix53')
    if matrix is not None:
        if matrix!=matrix53.missing(matrix53.PARTIAL_XI):return
    elif pulse.get('matrixHold'):return
    link=local_pair54(f,frame,saved,doc,pulse)
    if link:pulse['localPair54']=link

def warm_published54(f,saved):
    """Post-commit cache hint only. No supplier calls or edits to issued evidence."""
    import player54,matrix53
    raw=saved.get('execution',{}).get('pulse38') or {}
    if (raw.get('source')!='Sportmonks' or raw.get('state')!=saved.get('state_id')
            or raw.get('matrix53')!=matrix53.missing(matrix53.PARTIAL_XI)
            or not raw.get('id') or raw['id']!=saved.get('forecast',{}).get('review_id')):return
    frame=situation_state.capture(f)
    scope=raw['observation']['reference']['group'].split('/')[-1]
    pulse=dict(id=raw['id'],roles=raw['roles'],source=raw['source'],division=scope)
    doc=dict(forecast_id=raw['id'],pulse38=raw,state=frame)
    if not local_pair54(f,frame,saved,doc,pulse):return
    roles=saved.get('roles') or saved['display_roles54']
    batting=f['batting_team']
    other=next(team for team in f['teams'] if team!=batting)
    a,z,b=(roles.get(k) for k in ('batter_id','non_striker_id','bowler_id'))
    striker=z if frame['striker']==roles.get('non_striker') else a
    player54.stage_pairs(f,{batting:[v for v in (a,z) if v],other:[b]},scope,saved.get('display_ground54'),'current',(striker,b))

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
        pulse=out.get('pulse')
        if history:attach_pair54(f,frame,saved,doc,pulse)
        import hashlib
        out['trace']=hashlib.sha256(repr((f['id'],frame['id'],row[10])).encode()).hexdigest()[:24]
        out['expires']=min(out['expires'],until,row[7])
        return out
    except major_research.INPUT_ERRORS+(sqlite3.Error,):
        return None
