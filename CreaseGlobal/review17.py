"""Read-only forecast review. No review verdict is a label, statistic or vote."""
from collections import Counter
from functools import lru_cache
from pathlib import Path
import hashlib,json,math,time
import ai_checks,core,engine_global as eg,engine_rules as rules,horizons as hz,over_forecast,oversight
import proof17,situation_state

VERSION='review-17.1'
WINDOWS=(2,3,5,6,10,12,15)
def digest(o):
    return hashlib.sha256(json.dumps(o,sort_keys=True,allow_nan=False,separators=(',',':'),ensure_ascii=True).encode()).hexdigest()

def need(ok,why):
    if not ok:raise ValueError(why)

def same(x,y):
    return math.isfinite(x) and math.isfinite(y) and abs(x-y)<1e-9

def run(m,balls,prospective,trace):
    samples={}
    token=eg.path_probe.set(samples)
    try:result=ai_checks.run(m,balls,prospective,trace)
    finally:eg.path_probe.reset(token)
    if result:
        primary,extra=result
        guard_chase(m,primary,extra,samples,trace)
    return result,samples

def guard_chase(m,p,extra,probe,trace):
    """An overshoot on a winning shot is legal. A fixed-length model that needs
    an overshoot for its *mean* needs a separate stopping-time evaluation."""
    if not m.get('target'):return
    left=m['target']-p['clock']['score']
    for group in (p['expanded'],extra):
        for k,row in group['horizons'].items():
            if row.get('status')!='Enabled' or k in ('ball','chase'):continue
            offset=p['clock']['score'] if k=='innings' else probe['banked'] if k=='current_total' else 0
            if row['value']-offset>left+1e-9:
                row.update(status='Withheld',value=None,low=None,high=None,candidates=[],
                    reason='Estimate exceeds the '+str(left)+' runs needed. The chase can end early.')
                trace['mix'].pop(k,None)

def coherent(m,balls,p,extra,trace,probe,frame,live,at):
    clock=oversight.clock(balls)
    cfg=rules.rules(m['format'])
    status=eg.state(balls,cfg,m['target'])
    need(status and p['clock']==clock and p.get('verified') and not p.get('abstained'),'State or terminal mismatch')
    if frame:
        need(frame['id']==trace.get('state_id')==m['state_id'] and frame['fixture'] and
             frame['format']==m['format'] and frame['category']==m['gender'] and
             frame['target']==m['target'] and frame['innings']==m['number'] and
             frame['complete'] and not frame['rules']['revised'] and not frame['terminal'] and
             (frame['score'],frame['legal'],frame['wickets'])==status[:3] and
             frame['remaining']==cfg[0]-status[1] and frame['unit']==cfg[1], 'Fixture, rules or innings mismatch')
        if live:
            need(all(-2<=at-frame[k]<90 for k in ('received','stamp')) and
                 frame['received']<=trace['at']<=at,'Clock stale or input received after inference')
    need(live is False or frame,'Missing live identity')
    ai_checks.decision(p,m)
    support=probe['joint']
    import situation
    joint=situation.joint(support)
    need(all(0<=v<=1+1e-9 and same(v,joint['marginals'][k]) for k,v in p['probs'].items()),'Joint event arithmetic failed')
    need(same(sum(p['probs'][k] for k in hz.BINS),1),'Run distribution failed')
    # Recheck the candidate equations without mutating the selected forecasts.
    from copy import deepcopy
    a=deepcopy(p['expanded'])
    checks=ai_checks.verify_mixes(m,balls,dict(expanded=a),deepcopy(extra))
    need(all(checks.values()),'Unreconciled horizon blend')
    point=clock['score']
    for group in (p['expanded'],extra):
        if group['horizons']:
            need(group['group']==hz.group(m) and group['scope']==a['scope'],'Wrong model group or review window')
        for k,r in group['horizons'].items():
            if r['status']!='Enabled':continue
            need(checks.get(k) and trace['mix'].get(k),'Missing weight check')
            if k.isdigit():need(int(k)*cfg[1]<=cfg[0]-status[1],'Rolling forecast beyond innings')
            if k=='ball':need(oversight.mass(list(r['value'].values())),'Bad run bins')
            else:
                v=r['value']
                need(math.isfinite(v) and v>=(point if k=='innings' else 0),'Invalid point estimate')
                if r.get('low') is not None:need(r['low']<=v<=r['high'],'Invalid interval')
    total=extra['horizons'].get('current_total',{})
    if total.get('status')=='Enabled':
        need(same(total['value'],status[4]+a['horizons']['current']['value']),'Over total disagrees')
    match=p.get('match') or {}
    if match.get('status')=='Enabled':
        need(not m.get('target') and set(m['teams'])=={match['team1'],match['team2']} and
             oversight.mass([match[k] for k in ('win1','win2','tie')]),'Regulation outcome mismatch')
    return joint['marginals']

def _history(m,balls,model):
    s=hz.State(m)
    for b in balls:s.add((b['runs'],int(b['legal']),int(b['wicket']),int(bool(b.get('noball')))))
    x,phase,b,q,c=s.features()
    table=model['table']
    def hit(*keys):return next((key for key in keys if key in table),'')
    return dict(partition=hz.group(m),vector=x,phase=phase,lookup={
        'Bayesian':hit(b,phase),'Sequence':hit(q,q[:-2]+q[-1],phase),
        'State cohorts':hit(c,c.rsplit('/',1)[0],phase),
        'Context':[dict(requested=k,used=hit(k)) for k in hz.context(m)]},
        fallback='An empty key selects the frozen population prior. Features use only the observed prefix.',
        training=model.get('through'),scope=model.get('version'))

def _vote_rows(p,extra,m,balls):
    rows={};trace={}
    for g in (p['expanded'],extra):
        used=[]
        for k,r in g['horizons'].items():
            if r['status']!='Enabled' or (k=='20' and rules.canonical(m['format']) not in ('ODI','List A')):continue
            prior=r.get('prior_weight',0.)
            used.append(k)
            rows[k]=dict(source=g['version'],review=r.get('reason'),matches=r.get('n'),prior=prior,
                         effective=[(1-prior)*w for w in r['weights']],values=r['candidates'],names=g['names'],
                         spread=r['spread'],checked=True,benchmark=r.get('baseline'),loss=r.get('loss'),baseline_loss=r.get('baseline_loss'))
        if used:
            model=hz.load(hz.group(m)) if g is p['expanded'] else over_forecast.load(hz.group(m))[0]
            trace[g['version']]=dict(horizons=used,**_history(m,balls,model))
    return rows,trace

def _outlook(m,balls,frame,unit,probe):
    last=balls[-1] if balls else {}
    n=sum(int(x['legal']) for x in balls)
    striker,partner,bowler=rules.next_pair({**last,'batter_id':last.get('batter'),'bowler_id':last.get('bowler'),
          'non_striker_id':last.get('non_striker')},n,rules.rules(m['format'])) if last else (None,None,None)
    if frame:striker,partner,bowler=frame['striker'],frame['non_striker'],frame['bowler']
    recent=[b for b in balls if striker and b['batter']==striker][-12:]
    cap=rules.rules(m['format'])[3]
    used=Counter()
    for b in balls:used[b['bowler']]+=int(b['legal'])
    options=[]
    if frame and frame.get('xi') and frame['rules']['cap']==cap and unit==6:
        roster=frame.get('fielding_xi',[])
        options=[dict(name=k,left=cap-v) for k,v in used.items() if k in roster and
                 k!=last.get('bowler') and 0<v<=cap-unit and frame['quota_remaining'].get(k)==cap-v]
    five=sorted(probe['five'])
    return dict(striker=striker,non_striker=partner,bowler=bowler,
                known_style=(frame or {}).get('style'),hand=(frame or {}).get('hand'),
                observed_attempts=len(recent),observed_bat_runs=sum(b['bat'] for b in recent),
                possible=options[:8],individual='No validated individual run or survival forecast. Strike changes and dismissals matter.',
                bowling='Rotation is a scenario. No confirmed future bowler sequence or validated style interaction.',
                five_dismissals=[five[len(five)//10],five[9*len(five)//10]] if five else None)

def _copy_range(r):
    return {k:r[k] for k in ('mean','low','high','reach','wicket') if k in r}

def _windows(p,extra,balls,unit,limit):
    n=p['clock']['legal']; score=p['clock']['score']; c=0; acc=0; actual={}
    for b in balls:
        acc+=b['runs'];c+=b['legal']
        if b['legal'] and not c%unit:actual[str(c//unit)]=acc
    schedule={}
    for k in (6,10,12,15,20,limit//unit):
        i=k*unit;label=str(k)
        if i>limit:continue
        if i<=n:
            schedule[label]=dict(kind='actual',value=actual.get(label))
            continue
        delta=i-n
        anchor=str(delta//unit) if delta%unit==0 else None
        if i==limit:anchor='innings'
        elif delta==unit-n%unit:anchor='current'
        source=next((block['horizons'].get(anchor) for block in (p['expanded'],extra)
                     if anchor and anchor in block['horizons']),None)
        if source and source['status']=='Enabled':
            offset=0 if anchor=='innings' else score
            schedule[label]=dict(kind='reviewed',anchor=anchor,**{k:source[k]+offset if source.get(k)!=None else None for k in ('value','low','high')})
        else:
            schedule[label]=dict(kind='held',reason=(source or {}).get('reason') or 'No screened window ends exactly at this legal position.')
            # No estimates in place of a rejected horizon. Off-grid paths are separate uncalibrated examples.
            if not source and label in p['checkpoints']:
                schedule[label]['simulation']=_copy_range(p['checkpoints'][label])
    return schedule

def _summary(out):
    ref=out['proof'];choice=ref['selected'];s=out['state'];eng=ref['engines']
    top=max(eng,key=lambda x:x['weight']);lo=min(eng,key=lambda x:x['wicket']);hi=max(eng,key=lambda x:x['wicket'])
    policy=('calibrated blend' if choice['method']=='ensemble' else top['name']+' akela')
    lines=[f"Agli ball par wicket ka estimate {100*choice['wicket']:.2f}% hai. Pichhle test ke hisaab se {policy} chuna gaya. [E1]"]
    five=out['rows'].get('5')
    if five:
        detail=(f"Chase mein {s['remaining']} balls par {s['required']} chahiye." if s['required']!=None else
                'Strike badal sakti hai.')
        window='Paanch overs' if s['unit']==6 else 'Agli 25 legal balls'
        lines.append(f"{window} mein team ke liye {five['value']:.1f} aur runs ka estimate hai. {detail} [E2]")
    elif s['required']!=None:
        lines.append(f"Abhi {s['required']} runs ke liye {s['remaining']} legal balls bachi hain. Yeh chase ka haal hai. [E2]")
    else:lines.append(f"Abhi score {s['score']}/{s['wickets']} hai. Aage ke bowler ki pushti nahin hai. [E2]")
    lines.append(f"Abhi {lo['name']} aur {hi['name']} ke wicket estimates mein {100*choice['spread']:.2f} percentage points ka farq hai. [E3]")
    pair=ref.get('sensitivity',{}).get('tests',{}).get('direct_pair',{})
    if abs(pair.get('delta') or 0)>.00005:
        lines.append(f"Dhyaan rahe, pair ka record hataane par estimate {100*pair['without_final']:.2f}% hota. Pitch ka alag asar verify nahin hua. [E4]")
    else:lines.append('Dhyaan rahe, pitch aur dew ka alag asar verify nahin hua. Yeh guarantee nahin hai. [E4]')
    return lines

def build(m,balls,p,extra,execution,probe,frame=None,live=False):
    started=time.perf_counter()
    at=time.time()
    joint=coherent(m,balls,p,extra,execution,probe,frame,live,at)
    proof=proof17.trace(m,balls,p,execution=execution)
    need(proof['status']!='BLOCKED',proof['summary'])
    need(proof['selected']['verified'],'No verified selection')
    n=p['clock']['legal'];score=p['clock']['score'];lost=p['clock']['lost']
    limit,u,*_=eg.rules(m['format'])
    state_id=frame['id'] if frame else digest([m.get('match_id'),m['number'],m['team'],m.get('target'),balls])
    identity=(frame or {}).get('fixture') or m.get('match_id')
    state=dict(id=state_id,fixture=identity,competition=m['competition'],venue=m['venue'],date=m['date'],innings=m['number'],
           format=m['format'],category=m['gender'],batting=m['team'],teams=m['teams'],legal=n,score=score,wickets=lost,unit=u,
           limit=limit,remaining=limit-n,required=m['target']-score if m['target'] else None,
           target=m['target'],current=probe['banked'],rules=(frame or {}).get('rules',{'scope':'Regulation archive · '+m['format']}),
           depth_known=bool((frame or {}).get('xi')),source=(frame or {}).get('received'),stamp=(frame or {}).get('stamp'))
    votes,history=_vote_rows(p,extra,m,balls)
    rows={}
    for g in [p['expanded'],extra]:
        for k,r in g['horizons'].items():
            # In 50-over matches the next 20 is distinct from the full innings.
            if k=='20' and rules.canonical(m['format']) not in ('ODI','List A'):continue
            rows[k]={a:r.get(a) for a in ('value','low','high','reason','warning','status')}
    withheld={k:(v.get('reason') or 'No eligible model for this cohort.') for k,v in rows.items() if v['status']!='Enabled'}
    rows={k:v for k,v in rows.items() if v['status']=='Enabled'}
    mark=_windows(p,extra,balls,u,limit)
    warning=list(proof['reasons'])
    if execution['decision']['spread']>=.05:warning.append('Engine spread is at least five percentage points.')
    if any(v.get('warning') for v in rows.values()):warning.append('Some horizon intervals or candidate mixes carry warnings.')
    if any('chase can end early' in x for x in withheld.values()):warning.append('Chase stopping rule withheld one or more estimates.')
    if live and not frame.get('occurred'):warning.append('Delivery occurrence time missing. No independent timing claim.')
    severity='WARNING' if warning else 'CHECKS PASSED'
    generated=time.time()
    horizon_hash=digest([rows,mark,p.get('match'),joint,votes])
    calculation=digest([VERSION,state_id,proof['model']['sha256'],horizon_hash,proof['selected']])
    uid=digest([calculation,execution['at']])
    out=dict(version=VERSION,forecast_id=uid,review_status=severity,scope='Live single-source research' if live else 'Historical replay · recalculated',
        state=state,cutoff=execution['at'],generated_at=generated,expires=min(frame['received'],frame['stamp'])+90 if live else None,
        proof=proof,records_used=proof['records_used'],rows=rows,withheld=withheld,checks=execution['mix'],votes=votes,
        horizons_sha256=horizon_hash,calculation_sha256=calculation,historical=history,match=p.get('match'),joint=joint,checkpoints=mark,
        slots=probe['slots'],outlook=_outlook(m,balls,frame,u,probe),trials=p['trials'],
        disagreements=dict(wicket=p['engine_spread']),limitations=warning,
        evidence_refs={'E1':'Wicket selection and calibrated weights · '+proof['model']['version'],
            'E2':('Next five · '+votes['5']['source']+' · ' if '5' in votes else '')+'Observed prefix · '+state_id[:12],
            'E3':'Minimum and maximum of five executed wicket estimates',
            'E4':'Direct pair sensitivity when available. Pitch and wetness excluded from the reviewed baseline.'},
        published=None,method='Local deterministic template',independent=False)
    out['summary']=_summary(out)
    out['review_ms']=round((time.perf_counter()-started)*1000,3)
    out['seal']=digest(out)
    return out


def packed(packet):
    import base64,zlib
    return base64.b64encode(zlib.compress(json.dumps(packet,separators=(',',':'),allow_nan=False).encode(),3)).decode('ascii')

def deliver(saved,issued,now,fid,state_id,*,enqueue=False):
    import base64,zlib
    try:
        stream=zlib.decompressobj()
        raw=stream.decompress(base64.b64decode(saved['review_packet'],validate=True),150000)
        need(stream.eof and not stream.unused_data,'Incomplete review')
        doc=json.loads(raw)
        seal=doc.pop('seal')
        need(digest(doc)==seal and doc['version']==VERSION and doc['state']['fixture']==fid and doc['state']['id']==state_id==saved['state_id'] and
             doc['forecast_id']==saved['forecast']['review_id'] and doc['review_status']==saved['forecast']['review_status'] and
             doc['generated_at']<=issued<=now<doc['expires'] and
             same(doc['proof']['selected']['wicket'],saved['forecast']['wicket']), 'Review no longer matches this forecast')
    except Exception:
        return dict(review_status='BLOCKED',limitations=['Receipt, state, or clock mismatch.'])
    doc.update(seal=seal,published=issued)
    pulse=saved.get('execution',{}).get('pulse38')
    if pulse:
        import pulse_runtime38
        if pulse_runtime38.valid(pulse,doc,issued):doc['pulse38']=pulse
    shadow=saved.get('execution',{}).get('six29') or {}
    if (shadow.get('state')==state_id and shadow.get('weight')==0 and shadow.get('built',math.inf)<=issued):
        doc['six29']=shadow
    try:
        import language17
        doc['language']=language17.explain(doc,doc['summary'],enqueue=enqueue)
    except Exception:
        doc['language']=dict(method='Local template',status='Optional wording unavailable',summary=doc['summary'])
    return doc

def replay(c,sample):
    """Rebuild only an observed prefix. Never track this output in the live study."""
    import world,major_research as sm,major_history,major_live,quality_players as people,quality_venues as venues
    if sample=='odi':
        ctl=major_live._ctl(c)
        if not (ctl and major_live.enabled(ctl,time.time())):return {'hold':'The scoped provider feed is unavailable.'}
        row=c.execute('''select a.detail,s.body,s.proof,s.inning,s.pos,s.received,s.seq,t.issued,t.witness
             from major_fixtures a join sm_shadow s on s.fixture=a.id join sm_publication t on t.seq=s.seq
             where a.id=72522 and s.inning=2 and s.pos=270 and a.status='Completed' order by s.seq desc limit 1''').fetchone()
        if not row or not row[0]:return {'hold':'The original Sportmonks delivery prefix is not available in this profile.'}
        f=json.loads(row[0]);record=json.loads(row[1]);length=row[4]
        values=c.execute('select fixture,episode,inning,pos,received,built,valid_until,body from sm_shadow where seq=?',(row[6],)).fetchone()
        need(sm._digest(list(values))==row[2] and sm._digest([row[6],row[2],row[7]])==row[8],'Unsealed source')
        f['events']=f['events'][:length];f['delivery_ids']=f['delivery_ids'][:length]
        need(record['prefix']==sm._digest([f['delivery_ids'],f['events']]) and record['target']==f['target'] and
             f['innings']==row[3] and record['team']==f['batting_team'],'Provider prefix mismatch')
        for key in ('score','result','extras','batting','bowling','event_times','update_times','last_roles','scorer_batter','scorer_bowler','event_time','periods','stamp','updated'):
            f.pop(key,None)
        f.update(status='Replay',provider_status='Recorded',received=row[5],consistent=True,revision=record['revision'])
        # Do not use post-event batting styles or guessed next participants.
        f['lineup']=[{k:a.get(k) for k in ('team','player','player_id','substitute')} for a in f['lineup']]
        frame=situation_state.capture(f)
        m=situation_state.bind(sm._frame(f),f['events'],frame)
        roster=people.roster(f);links=people.active(f,roster)
        labels=major_history.exact_labels(f)
        if venues.resolve(f)['status']!='matched':labels['venue']='Unverified venue'
        b=people.linked(m,world.mapped(sm._key(f['id'],2),m,f['events']),links)
        m=major_history.model_input(m,labels)
        stamp=dict(proof=row[2],seq=row[6],issued=row[7],wicket=record['forecast'].get('wicket'),prefix=record['prefix'],
                   links=links,linked=len(roster),provider=f['id'],venue_id=f.get('venue_id'),league_id=f.get('league_id'),
                   caution='Earlier recorded prefix. Current mappings are used for this reconstruction. Never counted as a live prediction.')
        return _calculate(m,b,frame,True,stamp,(f,labels))
    need(sample in ('early','late','pitch'),'Unknown replay')
    return json.loads(_archived(sample))

@lru_cache(maxsize=3)
def _archived(sample):
    import world
    match='1512842' if sample=='pitch' else '1535465'
    m=world.replay(match,1)
    m['indexed']=True
    full=m.pop('balls')
    if sample=='pitch':b=full[:8]
    elif sample=='early':b=full[:10]
    else:
        b=[]
        for item in full:
            b.append(item)
            if sum(x['legal'] for x in b)==71:break
    return json.dumps(_calculate(m,b,None,False,dict(match=match,prefix=digest(b),
        caution='Cricsheet replay. The selected 2026 prefix is outside the wicket training period. This is not prospective validation.')),allow_nan=False)

def _calculate(m,b,frame,prospective,source,provider=None):
    trace={'state_id':frame['id']} if frame else {}
    t=time.perf_counter()
    result,samples=run(m,b,prospective,trace)
    if not result:return dict(hold=trace.get('hold','Unsupported state'))
    p,extra=result
    doc=build(m,b,p,extra,trace,samples,frame,False)
    doc['replay']=source
    try:
        import six29
        doc['six29']=six29.forecast(m,b,doc['state']['id'],False,baseline=doc['proof']['selected']['wicket'])
    except Exception as error:doc['six29']=dict(held=type(error).__name__)
    if m['format'] in ('T20','ODI'):
        import pulse_runtime38
        doc['pulse38']=pulse_runtime38.safe_build(m,b,doc,doc.get('six29'),get=pulse_runtime38.pf.fetch)
    import coord19
    doc['behaviour']=coord19.compare(m,b,doc['rows'],doc['proof']['selected']['wicket'],doc['state']['id'],doc['forecast_id'])
    # Context ablations hold the observed prefix and baseline constant. Never
    # insert retrospective evidence into the prospective publication ledger.
    try:
        import situation as lab
        raw=doc['proof']['selected']['wicket']
        if provider:
            f,labels=provider
            _,_,link,features,res=lab.inputs(f,frame,dict(archive_labels=labels,forecast=dict(wicket=raw)))
        else:
            link={'method':'Cricsheet archive IDs'}
            features=lab.model.features(m,b)
            res=lab.model.predict(features,raw)
        if res['status']=='Shadow':
            total=math.fsum(res['effects'].values())
            offset=math.log(raw)-math.log1p(-raw)
            logistic=lambda v:1/(1+math.exp(-v))
            need(same(logistic(offset+total),res['wicket']) and features['legal']==doc['state']['legal']
                and features['score']==doc['state']['score'],'Shadow formula or prefix failed')
            omit={k:logistic(offset+total-change) for k,change in res['effects'].items()}
            doc['experiment']=dict(result=res,without=omit,features=features,coverage=link,
                state_id=doc['state']['id'],hash=lab.FIT,independent=False)
        else:doc['experiment']=dict(hold=res['reason'])
    except Exception as exc:
        doc['experiment']=dict(hold='Experimental comparison unavailable · '+type(exc).__name__)
    try:
        import pitch18
        doc['pitch']=pitch18.replay(m,b,doc,provider)
    except Exception as exc:doc['pitch']=dict(error=type(exc).__name__)
    doc['local_ms']=round((time.perf_counter()-t)*1000,3)
    doc.pop('seal')
    doc['seal']=digest(doc)
    return doc

