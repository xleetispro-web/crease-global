"""Owner-side Sportmonks observational research. Not an input to feed.compare or model fitting.

No match, prediction, outcome, provider, news or permission rows are created here. Each
candidate is isolated from the official 75-match study and the virtual simulator.
The reader uses only post-commit issues. A subsequent actual occurrence time, never
an update/arrival time, is required to calculate even a provisional loss.
"""
from collections import defaultdict
from datetime import date, datetime, timezone
import hashlib
import json
import math
import sqlite3
import time
import timing42

import engine_global as engine
import horizons
import integrity
import match_forecast
import over_forecast
import oversight
import world

LIFE = 90
VALID = 'Single-source research'
VERSION = 'major-shadow-1'
WINDOWS = {'current', 'current_total', 'next', '2', '3', '5', '6', '10', '12', '15', '20', 'innings', 'chase'}
FLAGS = ('method', 'super_over', 'interrupted', 'revised', 'declared', 'reason')
INPUT_ERRORS = (ValueError, TypeError, ArithmeticError, KeyError, AttributeError, IndexError, OSError)


def _json(x):
    return json.dumps(x, ensure_ascii=True, allow_nan=False, sort_keys=True, separators=(',', ':'))


def _digest(x):
    return hashlib.sha256(_json(x).encode('ascii')).hexdigest()


def _num(x):
    return type(x) in (float, int) and math.isfinite(x) and x > 0


def _id(value):
    if type(value) is str and value.isascii() and value.isdecimal() and len(value) <= 16:
        value = int(value)
    if type(value) is not int or not 0 < value <= 10**16:
        raise ValueError('Fixture ID required')
    return value


def _key(fid, inning):
    return 'live-major-%d-%d' % (_id(fid), inning)


def init(c):
    """Avoid executescript: the caller owns its transaction."""
    c.execute("""create table if not exists sm_shadow(
        seq integer primary key, fixture integer not null, episode integer not null,
        inning integer not null, pos integer not null, received real not null,
        built real not null, valid_until real not null, body text not null,
        proof text not null unique)""")
    c.execute("create index if not exists sm_shadow_match on sm_shadow(fixture, episode, seq)")
    c.execute("""create table if not exists sm_publication(
        seq integer primary key, issued real not null, witness text not null)""")
    c.execute("""create table if not exists sm_cursor(
        fixture integer primary key, seq integer not null, seen real not null,
        eligible integer not null, reason text not null, metrics text not null)""")
    c.execute("""create table if not exists sm_highwater(
        fixture integer not null, inning integer not null, pos integer not null,
        closed integer not null, primary key(fixture, inning))""")
    for table in ('sm_shadow', 'sm_publication'):
        for op in ('update', 'delete'):
            c.execute(f"""create trigger if not exists {table}_{op} before {op} on {table}
                begin select raise(abort,'append only'); end""")


def _metrics():
    return dict(observations=0, forecasts=0, scored=0, brier=None, log_loss=None,
                unclocked=0, late=0, missed=0, errors={}, candidate_errors={},
                engines={}, calibration=[], ball=None, chase=None, match=None,
                latency_seconds=None, news_ablation=None, weather_ablation=None,
                independent=False, credit=0)


def _held(reason, position=0, stats=None, status='Withheld'):
    return dict(status=status, reason=reason, source='Sportmonks', independent=False,
                credit=0, forecast={}, position=position, issued=None,
                calculation_ms=None, metrics=stats or _metrics())


def _frame(f):
    """Never pass a reported result, scorecard, next participant or next event into forecasting."""
    import major_match
    m = major_match.metadata(f)
    pair = f['teams']
    if (type(pair) is not list or len(pair) != 2 or pair[0].casefold() == pair[1].casefold()
            or m['team'] not in pair or m['gender'] not in ('male', 'female')
            or any(not x or not isinstance(x, str) or not x.strip() or len(x)>120
                   or not x.isprintable() or x.lower() in ('unknown','tbd','unavailable','n/a','unconfirmed')
                   for x in (*pair, m['venue'], m['competition']))):
        raise ValueError('Incomplete identity')
    m['teams'] = pair
    m['number'] = f['innings']
    m['origin'] = 'Live'
    return m


def _state(f, now):
    import major_match
    if f.get('source')!='Sportmonks' or f.get('status') not in ('Live', 'Completed'):
        raise ValueError('Not an active or closing innings')
    if f.get('format') not in ('T20','ODI','Hundred','List A') or any(f.get(k) for k in FLAGS):
        raise ValueError('Unsupported or revised fixture')
    m = _frame(f)
    n, target = m['number'], m['target']
    if type(n) is not int or n != (1 if target is None else 2):
        raise ValueError('Innings and target disagree')
    if target is not None and (type(target) is not int or not 0 < target <= 2000):
        raise ValueError('Invalid target')
    received, stamp = f.get('received'), f.get('stamp')
    if not (_num(received) and _num(stamp) and received <= now < received+LIFE
            and received-LIFE < stamp <= received+2 and now < stamp+LIFE):
        raise ValueError('Stale or incomplete clock')
    day = date.fromisoformat(m['date'])
    started = f.get('start')
    if (not _num(started) or not 0 <= received-started <= 86400
            or datetime.fromtimestamp(started, timezone.utc).date()!=day
            or day <= date.fromisoformat(horizons.THROUGH)):
        raise ValueError('Date outside prospective window')
    balls = f['events']
    ids = f['delivery_ids']
    if (not isinstance(balls,list) or not 1 <= len(balls) <= 420 or len(ids)!=len(balls)
            or not all(i and type(i) in (int,str) for i in ids) or len(set(map(str,ids)))!=len(ids)):
        raise ValueError('Delivery identity incomplete')
    for i,b in enumerate(balls,1):
        if (b.get('seq',i)!=i or not b.get('batter') or not b.get('bowler')
                or engine.event(b)[0]>25 or not (b['legal'] or b.get('wide') or b.get('noball'))):
            raise ValueError('Delivery facts incomplete')
    limit, unit, *_ = cfg = engine.rules(m['format'])
    terminal = engine.state(balls,cfg,target) is None
    if terminal:
        if f.get('consistent') is not True or f.get('gaps'):
            raise ValueError('Unconfirmed terminal state')
    elif not (f.get('status')=='Live' and f.get('eligible') is True and major_match.eligible(f,now)):
        raise ValueError('Not eligible for inference')
    # The API can amend its update time without advancing the number of deliveries.
    # It cannot stand in for a delivery occurrence time.
    clocks = f.get('event_times') or []
    event = clocks[-1] if len(clocks)==len(balls) else f.get('event_time')
    if event is not None and not (_num(event) and started<=event<=received and received-event<LIFE):
        raise ValueError('Stale or inconsistent delivery time')
    group = _digest([f['id'],started,m['teams'],f.get('team_ids'),m['date'],m['format'],m['gender'],
                     m['venue'],f.get('venue_id'),m['competition'],f.get('league_id')])
    banked = 0
    legal = 0
    for b in balls:
        legal += b['legal']
        banked = 0 if b['legal'] and legal%unit==0 else banked+b['runs']
    body = dict(banked=banked,model=VERSION, identity=group, revision=f.get('revision',0),
                prefix=_digest([ids,balls]), target=target, team=m['team'],
                event=event, terminal=terminal, unit=unit, limit=limit,
                clock=oversight.clock(balls), forecast={}, calculation_ms=None)
    return m,body,min(received,stamp)+LIFE


def _predict(fid, m, balls, trace=None, labels=None, links=None, frame=None):
    import ai_checks,major_history,quality_players
    if trace is None:trace={}
    if frame is not None:
        import situation_state
        m=situation_state.bind(m,balls,frame)
        if trace is not None:trace['state_id']=frame['id']
    # Use the exact same approved evidence we seal. No second read at inference.
    mapped = balls if trace.get('mappingVersion')==quality_players.MAPPING else world.mapped(_key(fid,m['number']),m,balls)
    mapped = quality_players.linked(m,mapped,links)
    m=major_history.model_input(m,labels)
    import review17
    with timing42.span('Internal inference'):
        result,probe=review17.run(m,mapped,True,trace)
    timing42.engine_trace(trace)
    if result is None:return {}
    p,supplement=result
    method = p['wicket_method']
    out = dict(wicket=p['probs']['wicket'], engines=p['engines'], method=method,
               ensemble_wicket=p['ensemble_wicket'] if method=='ensemble' else None,
               disagreement=p['engine_spread'], ball={}, horizons={}, withheld={},
               checked=True, source='Sportmonks', independent=False,
               news_used=False, weather_used=False,
               phase=p['analysis'].get('Phase'), training_events=p['training_events'])
    for block in (p['expanded'],supplement):
        for k,row in block['horizons'].items():
            if k not in WINDOWS|{'ball'} or (k=='20' and m['format'] not in ('ODI','List A')):
                continue
            # inspect() already validated the primary rows and can withdraw a
            # subgroup interval while retaining its reviewed point estimate.
            if row.get('status')!='Enabled' or (block is supplement and
                    not oversight.check_row(k,row,p['clock']['score'],m['target'])):
                out['withheld'][k] = row.get('reason') or 'Model review withheld'
                continue
            if k=='ball':
                out['ball'] = row['value']
                out['ball_engines'] = dict(zip(block['names'],row['candidates'],strict=True))
                continue
            z = dict(value=row['value'], low=row.get('low'), high=row.get('high'),
                     unit='probability' if k=='chase' else 'runs', source=block['version'],
                     candidates=dict(zip(block['names'],row['candidates'],strict=True)),
                     spread=row.get('spread'), warning=row.get('warning',''))
            out['horizons'][k] = z
            # No retrospective simulator fallback. A checkpoint must be exactly
            # the same legal-ball endpoint as an accepted rolling forecast.
            score,legal = p['clock']['score'],p['clock']['legal']
            unit = engine.rules(m['format'])[1]
            if k.isdigit() and legal%unit==0 and legal//unit+int(k) in engine.CHECKPOINTS:
                name = 'checkpoint_'+str(legal//unit+int(k))
                out['horizons'][name] = dict(value=score+z['value'], unit='runs',
                    low=None if z['low'] is None else score+z['low'],
                    high=None if z['high'] is None else score+z['high'],
                    source='Score plus approved '+k+'-over estimate')
    try:
        import session53
        trace['session53']=session53.review(m,mapped,p,out['horizons'],frame=frame)
        session53.attach(out['horizons'],trace['session53'])
    except Exception as exc:
        trace['session53']=dict(status='Withheld',reason=type(exc).__name__)
    match = p.get('match') or {}
    if match.get('status')=='Enabled':
        out['horizons']['match'] = dict(value=match['win1'],win2=match['win2'],tie=match['tie'],
            team1=match['team1'],team2=match['team2'],low=None,high=None,unit='probability',
            source='Regulation '+match['method'])
    if frame is not None:
        try:
            packet=review17.build(m,mapped,p,supplement,trace,probe,frame,True)
            trace['packet17']=review17.packed(packet)
            try:
                import phase27,engine_global,engine_rules
                status=engine_global.state(mapped,engine_rules.rules(m['format']),m['target'])
                if status and not status[5] and status[1]==packet['state']['legal']:
                    trace['phase27']=phase27.shadow(packet)
                    try:
                        import watch28
                        trace['learning28']=watch28.shadow(packet,status,mapped)
                    except Exception as err:
                        trace['learning28']=dict(scope='Withheld',reason=type(err).__name__,weight=0)
            except Exception as err:
                trace['phase27']=dict(status='Withheld',reason=type(err).__name__,weight=0)
            try:
                import six29
                research_match=dict(m,venue=trace.get('ground29',m.get('venue')))
                shadow_balls=quality_players.shadow_balls(mapped,trace.get('roles29'))
                t_six=time.perf_counter_ns()
                trace['six29']=six29.forecast(research_match,shadow_balls,packet['state']['id'],True,baseline=out['wicket'])
                if trace['six29'].get('version'):
                    trace['six29us']=(time.perf_counter_ns()-t_six)/1000
                    timing42.elapsed('Sixth Sense shadow bundle',t_six)
            except Exception as err:trace['six29']=dict(held=type(err).__name__)
            if m['format'] in ('T20','ODI'):
                try:
                    import pulse_runtime38
                    trace['pulse38']=pulse_runtime38.safe_build(m,mapped,packet,trace.get('six29'),dict(frame,matrixXi53=trace.pop('matrixXi53',{})) if frame else frame,trace.pop('pulse_xi',()))
                except Exception as err:trace['pulse38']=dict(held=type(err).__name__)
            if 'innings' in out['horizons']:
                import residual30
                t=residual30.estimate(m,mapped,out['horizons']['innings']['value'],packet['state']['id'])
                if t:trace['residual30']=t
            out.update(review_status=packet['review_status'],review_id=packet['forecast_id'])
        except Exception as exc:
            trace['review_error']=str(exc)[:130] if type(exc) is ValueError else type(exc).__name__
            trace['review_status']='BLOCKED'
            return {}
    return out


def _row(c,fid):
    return c.execute("""select s.seq,s.fixture,s.episode,s.inning,s.pos,s.received,s.built,
        s.valid_until,s.body,s.proof,p.issued,p.witness,h.eligible,h.reason,h.metrics,h.seen
        from sm_cursor h join sm_shadow s on s.seq=h.seq left join sm_publication p on p.seq=h.seq
        where h.fixture=?""",(fid,)).fetchone()


def _valid(row):
    if _digest(list(row[1:9]))!=row[9]:
        raise ValueError('Shadow receipt mismatch')
    if row[10] is not None:
        if row[11]!=_digest([row[0],row[9],row[10]]) or not row[6]<=row[10]<row[7]:
            raise ValueError('Issue witness mismatch')
    return json.loads(row[8])


def _view(row,now):
    if not row:
        return _held('Waiting for an eligible live prefix.')
    record = _valid(row)
    metrics = json.loads(row[14])
    if not row[12]:
        return _held(row[13],row[4],metrics,'Closed' if record['terminal'] else 'Withheld')
    if not row[6]<=now<row[7] or now<row[15]:
        return _held('Stale live input.',row[4],metrics)
    if row[10] is None or row[10]>now:
        return _held('Waiting for post-commit publication.',row[4],metrics)
    if not record['forecast']:
        return _held('No accepted model for this prefix.',row[4],metrics)
    return dict(status=VALID, reason='Internally checked. No independent source or official study credit.',
                source='Sportmonks', independent=False, credit=0, forecast=record['forecast'],
                position=row[4], issued=row[10], calculation_ms=record['calculation_ms'],
                expires=row[7], metrics=metrics)


def latest(c, id, now):
    """Read-only. A missing study or broken receipt cannot surface an estimate."""
    try:
        return _view(_row(c,_id(id)),now)
    except INPUT_ERRORS+(sqlite3.Error,):
        return _held('No usable shadow record.')


def publish(c,id):
    """Post-commit read-back witness. Commit this insert before advertising it."""
    if c.in_transaction:
        return False
    fid = _id(id)
    row = _row(c,fid)
    if not row or not row[12] or row[10] is not None:
        return False
    data=_valid(row)
    if not data['forecast']:return False
    now = float(time.time())
    if not max(row[6],row[15])<=now<row[7]:
        return False
    proof = _digest([row[0],row[9],now])
    changed = c.execute("""insert or ignore into sm_publication
        select ?,?,? where exists(select 1 from sm_cursor
            where fixture=? and seq=? and eligible=1)""",
        (row[0],now,proof,fid,row[0])).rowcount
    if changed:
        try:
            import style50,review17
            if data.get('review_packet'):
                doc=review17.deliver(data,now,now,fid,data['state_id'])
                style50.witness(c,doc)
        except Exception:pass
        m = json.loads(row[14])
        m['forecasts'] += 1
        import prospective54
        if m['forecasts']==1 or 'published54' in m:
            prospective54.issued_primary(m,data,now)
        c.execute("update sm_cursor set metrics=? where fixture=? and seq=?",(_json(m),fid,row[0]))
    return bool(changed)


def _binary(values):
    if not values:
        return None
    n = len(values)
    return dict(n=n,brier=sum((p-y)**2 for p,y in values)/n,
                log_loss=-sum(math.log(max(1e-12,p if y else 1-p)) for p,y in values)/n)


def _multiclass(values):
    if not values:
        return None
    n = len(values)
    return dict(n=n,brier=sum(sum((p-int(k==y))**2 for k,p in row.items()) for row,y in values)/n,
                log_loss=-sum(math.log(max(1e-12,row[y])) for row,y in values)/n)


def _summarize(c,fid,episode):
    """Provisional loss only. Stop each run window at any gap, clock loss or late issue."""
    rows = c.execute("""select s.seq,s.fixture,s.episode,s.inning,s.pos,s.received,s.built,
        s.valid_until,s.body,s.proof,p.issued,p.witness from sm_shadow s
        left join sm_publication p on p.seq=s.seq where fixture=? and episode=? order by s.seq""",
        (fid,episode)).fetchall()
    records = [_valid(r) for r in rows]
    out = _metrics()
    out['observations'] = len(rows)
    # Reverse sweep: only consecutive timed observations in the same innings can be linked.
    labels = defaultdict(list)
    scores = defaultdict(list)
    categorical = defaultdict(list)
    ages = []
    from context39 import aligned
    linked39=[]
    errors42=timing42.ErrorBook()
    checkpoints = {}
    final = None
    last = None
    for i in range(len(rows)-1, -1, -1):
        r, v = rows[i], records[i]
        if r[10] is not None:
            out['forecasts'] += 1
            import prospective54
            prospective54.issued_primary(out,v,r[10])
        if i==len(rows)-1 or rows[i+1][3]!=r[3]:
            final = v if v['terminal'] else None
            if v['terminal'] and r[3]==2 and v['event'] and r[5]-LIFE<=v['event']<=r[5]:
                last = v
            checkpoints = {}
            continue
        nxt, t = rows[i+1], records[i+1]
        event = t['event']
        jump = nxt[4]-r[4]
        if jump!=1 or not event or not (r[5]<event<=nxt[5] and nxt[5]-event<=LIFE
                and (not v['event'] or v['event']<event)):
            if jump!=1:
                out['missed'] += max(0,jump-1)
            elif not event:
                out['unclocked'] += 1
            else:
                out['late'] += 1
            checkpoints = {}
            final = None
            continue
        ages.append(nxt[5]-event)
        x,y = v['clock'],t['clock']
        if y['legal']>x['legal']:
            checkpoints[y['legal']] = y['score']
        if r[10] is None:
            continue
        if not r[10]<event<=r[7]:
            out['late'] += 1
            continue
        def reached(k):
            return checkpoints.get(k, final['clock']['score'] if final else None)
        p = v['forecast']
        hit = y['lost']-x['lost']
        errors42.wicket(v,hit)
        try:
            receipt=aligned(v,hit,r[10],event)
            if receipt:linked39.append(receipt)
        except (TypeError,ValueError,KeyError,AttributeError):pass
        labels['selected'].append((p['wicket'],hit))
        if v.get('execution',{}).get('pulse38'):
            import pulse_runtime38
            pulse_runtime38.paired(v,hit,labels,r[10])
        if v.get('execution',{}).get('six29'):
            import six29
            six29.paired(v,hit,labels,r[10])
        if v.get('execution',{}).get('learning28'):
            import watch28
            watch28.evaluate(v,p,hit,labels,r[10])
        shadow=v.get('execution',{}).get('phase27') or {}
        if (shadow.get('status')=='Research only' and shadow.get('state')==v.get('state_id')
                and shadow.get('state') and shadow.get('weight')==0 and hit in (0,1)
                and abs(shadow['reference']-p['wicket'])<1e-9):
            labels['Phase shadow '+shadow['model'][:10]].append((shadow['wicket'],hit))
            labels['Matched incumbent '+shadow['model'][:10]].append((p['wicket'],hit))
        if p['ensemble_wicket'] is not None:
            labels['ensemble'].append((p['ensemble_wicket'],hit))
        for field,name in (('five','Calibrated five before news'),('prior','Frozen prefix reference')):
            value=(v.get('receipt54') or {}).get(field)
            if value is not None:labels[name].append((value,hit))
        for model in p['engines']:
            labels[model['name']].append((model['wicket'],hit))
        if p['ball']:
            runs = str(y['score']-x['score'])
            bucket = runs if runs in horizons.BINS else 'other'
            categorical['ball'].append((p['ball'],bucket))
            for name,probs in p['ball_engines'].items():
                categorical['ball/'+name].append((probs,bucket))
        n,unit = x['legal'],v['unit']
        stop = n+unit-n%unit
        end = reached(stop)
        for k,task in p['horizons'].items():
            expected = task['value']
            if k=='chase' and final:
                won = int(final['clock']['score']>=v['target'])
                errors42.add('horizon',k,expected-won)
                labels['chase'].append((expected,won))
                for name,z in task['candidates'].items():
                    labels['chase/'+name].append((z,won))
            if (k=='match' and final and last and final['event'] and last['event']>final['event']
                    and last.get('target')==final['clock']['score']+1 and last['team']!=v['team']):
                actual = last['clock']['score']
                winner = last['team'] if actual>=last['target'] else v['team']
                winner = 'tie' if actual==last['target']-1 else ('win1' if winner==task['team1'] else 'win2')
                categorical['match'].append((dict(win1=expected,win2=task['win2'],tie=task['tie']),winner))
            if task['unit']!='runs':
                continue
            target = None
            if k=='current' and end is not None:
                target = end-x['score']
            elif k=='current_total' and end is not None:
                target = end-x['score']+v['banked']
            elif k=='next' and end is not None and reached(stop+unit) is not None:
                target = reached(stop+unit)-end
            elif k.isdigit() and reached(n+int(k)*unit) is not None:
                target = reached(n+int(k)*unit)-x['score']
            elif k.startswith('checkpoint_'):
                target = reached(int(k.split('_')[1])*unit)
            elif k=='innings' and final:
                target = final['clock']['score']
            if target is not None:
                errors42.add('horizon',k,expected-target)
                scores[k].append(abs(expected-target))
                if k=='innings':
                    import residual30
                    arm=v.get('execution',{}).get('residual30')
                    if residual30.eligible(arm,expected,v.get('state_id'),r[10]):
                        scores['innings/competition shadow'].append(abs(arm['value']-target))
                        scores['innings/competition matched'].append(abs(expected-target))
                for name,z in task.get('candidates',{}).items():
                    scores[k+'/'+name].append(abs(z-target))
    out['diagnostics42']=errors42.report()
    picked = labels.pop('selected',[])
    if picked:
        result = _binary(picked)
        out.update(scored=len(picked),brier=result['brier'],log_loss=result['log_loss'])
        bins = defaultdict(list)
        for p,y in picked:
            bins[min(9,int(10*p))].append((p,y))
        out['calibration'] = [dict(bin=b,n=len(seq),mean=sum(x for x,_ in seq)/len(seq),
                                   rate=sum(y for _,y in seq)/len(seq)) for b,seq in sorted(bins.items())]
    out.update(engines={k:_binary(v) for k,v in labels.items() if not k.startswith('chase')},
        errors={k:sum(s)/len(s) for k,s in scores.items() if '/' not in k},
        counts={k:len(s) for k,s in scores.items() if '/' not in k},
        candidate_errors={k:sum(s)/len(s) for k,s in scores.items() if '/' in k},
        chase=_binary(labels.get('chase')),match=_multiclass(categorical.get('match')),
        ball=_multiclass(categorical.get('ball')),
        ball_engines={k:_multiclass(s) for k,s in categorical.items() if k.startswith('ball/')},
        chase_engines={k:_binary(s) for k,s in labels.items() if k.startswith('chase/')},
        latency_seconds=sum(ages)/len(ages) if ages else None)
    if linked39:out['context39']=dict(count=len(linked39),latest=linked39[0],independent=False)
    return out


def _ahead(c,fid,fixture):
    """Keep known results out of later observations, even after a failed model call or a rollback."""
    if fixture.get('source')!='Sportmonks':
        return True
    inning = fixture.get('innings')
    if type(inning) is not int or inning not in (1,2):
        inning = 0
    events = fixture.get('events')
    pos = len(events) if isinstance(events,list) else 0
    closed = int(fixture.get('status')=='Completed')
    c.execute("""insert into sm_highwater values(?,?,?,?)
        on conflict(fixture,inning) do update set
        pos=max(pos,excluded.pos), closed=max(closed,excluded.closed)
        where excluded.pos>pos or excluded.closed>closed""",(fid,inning,pos,closed))
    return bool(c.execute("""select 1 from sm_highwater where fixture=? and
        (inning>? or (inning=? and pos>?) or (closed=1 and ?=0)) limit 1""",
        (fid,inning,inning,pos,closed)).fetchone())


def observe(c,fixture,now):
    """Observe one full response. Use publish only after committing this transaction."""
    init(c)
    fid = _id(fixture['id'])
    row = _row(c,fid)
    def suspend(reason,disputed=False):
        if row:
            metrics = _metrics() if disputed else json.loads(row[14])
            c.execute('update sm_cursor set eligible=0,reason=?,metrics=? where fixture=?',
                      (reason,_json(metrics),fid))
            return _held(reason,row[4],metrics)
        return _held(reason)
    if _ahead(c,fid,fixture):
        return suspend(fixture.get('repair_reason') or 'A later delivery or result was already observed.',True)
    if not _num(now) or now>time.time()+2 or abs(time.time()-now)>LIFE:
        return suspend('Observation outside live time.')
    if row and (fixture.get('received') or 0)<row[15]:
        return suspend('Older snapshot or clock regression.')
    try:
        m, record, valid_until = _state(fixture,now)
    except INPUT_ERRORS:
        return suspend('Waiting for a fresh, complete and supported regulation innings.',
                       bool(fixture.get('changed') or not fixture.get('consistent')))
    n = m['number']
    pos = len(fixture['events'])
    received = float(fixture['received'])
    import quality_players,quality_venues
    participants=quality_players.roster(fixture)
    linked=quality_players.active(fixture,participants)
    episode = 1
    if row:
        old = _valid(row)
        # An initially empty roster can qualify on a future prefix only.
        empty=quality_players.digest({})
        if old.get('resolver') and old.get('roster') not in (empty,quality_players.digest(participants)):
            return suspend('Player identity evidence changed. Review the roster.',True)
        episode = row[2]
        same = record['identity']==old['identity'] and record['revision']==old['revision']
        if same and row[3]==n:
            previous = _digest([fixture['delivery_ids'][:row[4]], fixture['events'][:row[4]]])
            same = old['prefix']==previous and (record['team'],record['target'])==(old['team'],old['target'])
            if same and row[4]==pos:
                if old.get('roster')==empty:linked={}
                if old.get('mapping54'):
                    linked,how=quality_players.freeze_roles(_key(fid,n),m,fixture['events'],linked,fixture=fixture)
                    if old['mapping54']!=how:
                        return suspend('Identity evidence changed. Awaiting a fresh prefix.',True)
                if old.get('resolver') and old.get('roles')!=linked:
                    return suspend('Delivery participant conflict.',True)
                if old.get('review_packet'):
                    import situation_state
                    if old.get('state_id')!=situation_state.capture(fixture)['id']:
                        return suspend('Participant, rules or lineup state changed. Awaiting a fresh prefix.')
                import gateway52
                gateway52.count('samePrefix')
                # Never reissue or extend expiry in response to a repeated delivery.
                # Restore visibility only for an identical sealed, still-live publication.
                if (fixture.get('resumed_card') and row[10] is not None and old.get('review_packet')
                        and old.get('forecast') and not old['terminal'] and row[10]<=now<min(row[7],valid_until)):
                    c.execute("update sm_cursor set eligible=1,reason='' where fixture=? and seq=?",(fid,row[0]))
                c.execute('update sm_cursor set seen=? where fixture=?',(received,fid))
                return latest(c,fid,now)
        elif same:
            same = (n==2 and row[3]==1 and old['terminal'] and old['team']!=record['team']
                    and record['target']==old['clock']['score']+1)
        if not same:
            episode += 1
    # A compact prefix witness and no-lookahead baseline for permitted PC comparisons.
    # Never derive the incoming delivery from a later, complete scorecard.
    import version44
    from collections import Counter
    labels34=('0','1','2','3','4','6','other')
    histogram34=Counter(str(x['runs']) if str(x['runs']) in labels34 else 'other' for x in fixture['events'])
    record.update(app34=version44.VERSION,prior34=max(labels34,key=histogram34.__getitem__),
                  scope56=[m['format'],m['gender']],lastId56=fixture['delivery_ids'][-1],
                  prev34=_digest([fixture['delivery_ids'][:-1],fixture['events'][:-1]]))
    # Pin the original label policy across both innings. No mid-match remapping,
    # no rewriting evidence from the version that used provider spellings.
    import major_history
    # A match already underway keeps its original mapping policy.
    record['label_policy']=old.get('label_policy',1) if row else 2
    candidate=major_history.exact_labels(fixture,record['label_policy'])
    use_links=not row or old.get('resolver')==quality_players.VERSION
    ground29=quality_venues.resolve(fixture) if use_links else {}
    if use_links and ground29['status']!='matched':
        candidate['venue']='Unverified venue'
    labels=old.get('archive_labels',{}) if row else candidate
    if (labels or use_links) and labels!=candidate:
        return suspend('Archive identity changed. Review the provider mapping.',True)
    record['archive_labels']=labels
    if use_links:
        linked,how=quality_players.freeze_roles(_key(fid,n),m,fixture['events'],linked,fixture=fixture)
        roster_id=quality_players.digest(participants)
        segment=quality_players.digest([quality_players.MAPPING,roster_id,how.get('ownerDigest')])
        record.update(resolver=quality_players.VERSION,roster=roster_id,roles=linked,
                      mapping54=how,mappingSegment54=segment)
    if not record['terminal']:
        t0 = time.perf_counter()
        record['execution']={'mappingVersion':quality_players.MAPPING} if use_links else {}
        try:
            import situation_state
            frame=situation_state.capture(fixture)
            record['state_version']=frame['version']
            record['state_id']=frame['id']
            if use_links and ground29.get('status')=='matched' and ground29.get('vid'):
                record['display_ground54']=ground29['vid']
            if use_links and frame.get('xi') and m['format'] in ('T20','ODI'):
                try:
                    import pulse_runtime38
                    record['execution']['pulse_xi']=pulse_runtime38.lineup(fixture,participants)
                    import matrix53
                    record['execution']['matrixXi53']=matrix53.lineups(fixture,participants)
                    import transfer53
                    transfer53.request(record['execution']['matrixXi53'])
                except Exception:pass
            # A reviewed venue alias is eligible for the shadow alone. Do not change the fixed champion labels.
            if ground29.get('status')=='matched':record['execution']['ground29']=ground29['venue']
            evidence29=quality_players.experimental_roles(fixture,received) if use_links else {}
            if evidence29:record['execution']['roles29']=evidence29
            record['forecast'] = _predict(fid,m,fixture['events'],record['execution'],labels,record.get('roles'),frame)
            if 'packet17' in record['execution']:
                record['review_packet']=record['execution'].pop('packet17')
        except INPUT_ERRORS as exc:
            record['execution'].setdefault('error',type(exc).__name__)
            record['forecast'] = {}
        if record['execution'].get('review_error'):
            import style50
            style50.failure(c,'ReviewRejected')
        record['calculation_ms'] = round((time.perf_counter()-t0)*1000,3)
        import gateway52
        gateway52.count('computed')
        gateway52.sample('model',record['calculation_ms'])
        if record.get('forecast'):
            record['cache52']=gateway52.digest([fid,n,pos,record['prefix'],record['revision'],
                record.get('state_id'),record.get('roles'),labels,record.get('roster'),record.get('mappingSegment54'),record['app34'],
                record['forecast'].get('model'),record['forecast'].get('review_id')])
            record['segments42']=dict(format=m.get('format'),competition=timing42.group_id(m.get('competition')),
                                      venue=timing42.group_id(m.get('venue')))
            if use_links:record['segments42']['mapping']=record['mappingSegment54']
            import quality_context
            record['context']=quality_context.capture(c,fixture,m,record,received)
    if record['forecast']:
        # Immutable one-source research. Never count toward the paired programme.
        try:
            import prospective54
            ref=prospective54.freeze(fid,m,fixture['events'],record['forecast'],received,
                fixture['stamp'],record['revision'],record.get('roles'),record['prefix'],major=True)
            ref.update(state=record.get('state_id'),evidence=record.get('cache52'),
                       mappingSegment=record.get('mappingSegment54'),
                       innings=n,limit=record['limit'],roleEvidence='roles' if record.get('roles') else None,
                       expires=valid_until,receipt=received,providerEvent=record['event'])
            record['receipt54']=ref
        except Exception as exc:
            record['receipt54Error']=type(exc).__name__
    built = float(time.time())
    if not received<=built<valid_until:
        return suspend('Input expired during calculation.')
    if record['terminal']:
        reason = 'Regulation innings complete.'
    elif not record['forecast']:
        reason = ('Review blocked · '+record['execution']['review_error'] if record.get('execution',{}).get('review_error')
                  else 'Model gates withheld this prefix.')
    else:
        reason = ''
    values = (fid,episode,n,pos,received,built,float(valid_until),_json(record))
    seq = c.execute("""insert into sm_shadow(fixture,episode,inning,pos,received,built,valid_until,body,proof)
                       values(?,?,?,?,?,?,?,?,?)""",(*values,_digest(values))).lastrowid
    with timing42.span('Outcome reconciliation'):
        stats = _summarize(c,fid,episode)
    c.execute("insert or replace into sm_cursor values(?,?,?,?,?,?)",
              (fid,seq,received,int(not reason),reason,_json(stats)))
    return latest(c,fid,built)


def _pair(db,m,bat,bowl):
    """Use reviewed archive IDs only. Same-name provider text is insufficient."""
    if not bat or not bowl or bat==bowl or m.get('scope') not in ('Domestic','International'):
        return None
    matches = db.execute("""select g.id from games g join stats s using(id) join stats t using(id)
        where s.pid=? and t.pid=? and s.b>0 and t.attempts>0 and g.format=? and g.gender=? and g.end<? and g.scope=? and g.reason=''
        order by g.end desc,g.id desc limit 20""",(bat,bowl,m['format'],m['gender'],m['date'],m['scope'])).fetchall()
    events = runs = 0
    for row in matches:
        obj = world.raw(row[0])
        created=obj.get('meta',{}).get('created')
        if not isinstance(created,str) or created>=m['date']:continue
        registry = obj['info']['registry']['people']
        for inn in obj['innings']:
            if inn.get('super_over'):
                continue
            for over in inn.get('overs',()):
                for d in over['deliveries']:
                    if registry.get(d['batter'])==bat and registry.get(d['bowler'])==bowl:
                        events += 1
                        runs += d['runs']['batter']
    return dict(events=events,runs=runs) if events else None


def _history(key,m,balls):
    scope=world.division53(m)
    if not scope:return {}
    m=dict(m,scope=scope)
    data = world.insights(m,balls,key)
    with world.database() as db:
        vids = db.execute("""select distinct vid from games where venue=? and gender=? and format=?
            and end<? and reason='' limit 2""",(m['venue'],m['gender'],m['format'],m['date'])).fetchall()
        if len(vids)==1:
            venues = world.scoped53(db,m,"vid=? and reason=''",(vids[0][0],),500)
            scores = [json.loads(a['innings']) for a in venues]
            data.update(n=len(venues),chases=sum(z[1][1]>z[0][1] for z in scores))
        comp = world.scoped53(db,m,"competition=? and reason=''",(m['competition'],),100)
        if comp:
            data.update(competition=len(comp),compMean=sum(json.loads(a['innings'])[0][1] for a in comp)/len(comp))
        if balls:
            data['pair'] = _pair(db,m,balls[-1].get('batter_id'),balls[-1].get('bowler_id'))
    return data


def _movement(c,row,record):
    """Compare published calls in an uninterrupted evidence chain, never re-run a model."""
    prev = c.execute("""select s.seq,s.fixture,s.episode,s.inning,s.pos,s.received,s.built,
        s.valid_until,s.body,s.proof,p.issued,p.witness
        from sm_shadow s join sm_publication p using(seq)
        where s.fixture=? and s.episode=? and s.inning=? and s.seq<? order by s.seq desc limit 1""",
        (row[1],row[2],row[3],row[0])).fetchone()
    if not prev or not (prev[4]<row[4] and prev[10]<row[5]<=row[10]):
        return None
    prior = _valid(prev)
    if any(prior[k]!=record[k] for k in ('identity','revision','model','target','team','unit','limit')):
        return None
    before,after = prior['forecast'],record['forecast']
    if not before.get('checked') or not after.get('checked'):
        return None
    delta = dict(issued=prev[10],attempts=row[4]-prev[4])
    for name in ('score','lost','legal'):
        change = record['clock'][name]-prior['clock'][name]
        if change<0:return None
        delta[name] = change
    if before.get('method')==after.get('method'):
        delta['wicket_pp'] = 100*(after['wicket']-before['wicket'])
    a,b = (f.get('horizons',{}).get('innings',{}) for f in (before,after))
    if a.get('source') and a['source']==b.get('source') and a['unit']==b['unit']=='runs':
        delta['innings'] = b['value']-a['value']
    return delta


def detail(c,id,fixture,now,observe=None,weather_grid=None):
    """Owner-facing lazy intelligence. Context is never fed back into the prefix forecast."""
    import intelligence, major_match, news_intel, conditions
    fid = _id(id)
    if fixture.get('id')!=fid:
        return _held('Fixture mismatch.')
    view = latest(c,fid,now)
    balls = fixture.get('events') or []
    if view['forecast']:
        valid = False
        try:
            _,body,_ = _state(fixture,now)
            row = _row(c,fid)
            saved = _valid(row)
            valid = (not body['terminal'] and row[3]==fixture['innings']
                     and all(body[k]==saved[k] for k in ('prefix','revision','identity','team','target')))
        except INPUT_ERRORS+(sqlite3.Error,):
            pass
        if not valid:
            view = _held('Research source changed or expired.',len(balls),view['metrics'])
        else:
            _explain_windows(view['forecast'],body)
            if saved.get('review_packet'):
                import situation_state,review17
                packet=review17.deliver(saved,row[10],now,fid,situation_state.capture(fixture)['id'])
                if packet.get('review_status')=='BLOCKED':
                    return _held('The reviewed state changed. Waiting for a new eligible forecast.',len(balls),view['metrics'])
                if not packet.get('six29'):
                    import core
                    shadow=saved.get('execution',{}).get('six29') or {}
                    packet['shadowHold54']=('Shadow receipt did not match this state and publication' if shadow.get('version') else
                        'Shadow execution held' if shadow.get('held') else
                        'No local six29.db at inspection' if not (core.DATA/'six29.db').is_file() else
                        'No eligible frozen six-engine estimate for this cohort, date or phase')
                view['forecast']['review']=packet
            try:
                view['forecast']['movement'] = _movement(c,row,saved)
            except INPUT_ERRORS+(sqlite3.Error,):
                pass
    m = major_match.metadata(fixture)
    key = _key(fid,fixture.get('innings') or 0)
    intel, news, weather, form = {}, {}, {}, {}
    link_check='No eligible lineup evidence for this cohort.'
    if (fixture.get('gender') in ('male','female') and m.get('date') and _num(fixture.get('start'))
            and fixture['start']<=now and fixture.get('teams') and all(fixture['teams'])):
        try:
            m['teams'] = fixture['teams']
            import major_history,quality_players,quality_venues
            if balls:
                people=world.reviewed_people(key,m)
                verified=quality_players.roster(fixture)
                roles,_=quality_players.freeze_roles(key,m,balls,quality_players.active(fixture,verified),people=people,fixture=fixture)
                balls=quality_players.linked(m,world.map_reviewed(people,balls),roles)
                link_check=quality_players.prefix_evidence(fixture,people,verified)
            labels=major_history.exact_labels(fixture)
            profile=quality_venues.summary(fixture)
            intel = _history(key,dict(m,venue=profile.get('venue') or 'Unverified venue'),balls)
            intel['ground_profile']=profile
            if major_match.eligible(fixture,now):
                import major_history
                form = major_history.display(fixture,m,intel)
        except INPUT_ERRORS+(sqlite3.Error,) as exc:
            if hasattr(observe,'errors'):observe.errors.append('History / '+type(exc).__name__)
            intel = {}
        # These readers verify the exact fixture and timestamp. They do not fetch,
        # alter rights, create a live fixture, or infer labels from an RSS string.
        if fixture.get('status')=='Live' and major_match.eligible(fixture,now):
            news = news_intel.snapshot(c,key,m,now)
            try:
                weather = conditions.snapshot(c,key,m,now)
            except INPUT_ERRORS+(sqlite3.Error,):
                pass
    s = dict(meta=m,balls=balls,pos=len(balls),intel=intel,newsBoard={'current':news},
             evidence=[],forecast={},metrics=dict(n=view['metrics']['scored'],brier=view['metrics'].get('brier')),
             accepted_major=view['forecast'],weather_grid=weather_grid,
             reported_toss=str(fixture['toss'])[:180]+' (Sportmonks)' if fixture.get('toss') else None)
    results = dict(intelligence.status(s,observe))
    results.update(form)
    if not fixture.get('consistent'):
        results['Score checks'] = 'No reconciled full delivery prefix.'
    elif str(results.get('Score checks','')).startswith('Run totals reconcile.'):
        results['Score checks']='Run totals reconcile. '+link_check
    if intel.get('competition'):
        results['Tournament'] = str(intel['competition'])+' earlier matches with this competition label.'
    if intel.get('teams'):
        teams = [t+' '+''.join(v) for t,v in intel['teams'].items() if v]
        if teams:
            results['Teams'] = 'Prior results, newest first. '+' · '.join(teams)
    if weather.get('forecast',{}).get('air_c') is not None:
        results['Weather'] = 'Weather forecast '+str(weather['forecast']['air_c'])+' °C. Ground moisture not implied.'
    results['Source checks'] = 'Sportmonks only. No independent confirmation.'
    if view['forecast'] and results.get('Prediction checks')=='Distribution error':
        view.update(forecast={},status='Withheld',reason='Invalid research probabilities.')
    if view['metrics']['scored']:
        results['Accuracy'] = str(view['metrics']['scored'])+' provisional, single-source next-ball scores.'
    view['intelligence'] = [[name,text] for name,text in results.items()]
    return view

def _explain_windows(forecast,body):
    """Explain omissions in the view only. Never revise an issued prediction."""
    n=body['clock']['legal'];u=body['unit'];left=body['limit']-n
    windows={'current':u-n%u,'current_total':u-n%u,'next':2*u-n%u,
             **{str(i):i*u for i in (2,3,5,6,10,12,15)},'innings':1,'ball':1}
    if body['limit']>20*u:windows['20']=20*u
    windows['chase' if body.get('target') else 'match']=1
    for k,needed in windows.items():
        if k in forecast['horizons'] or (k=='ball' and forecast.get('ball')):continue
        reason='Insufficient legal deliveries remaining.' if left<needed else 'No approved estimate for this state.'
        forecast['withheld'].setdefault(k,reason)
