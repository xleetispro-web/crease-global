"""Private Sportmonks reconciliation. Never merge snapshots or generate missing balls."""
import json,zlib
import major_match as mm

RETRY={'No deliveries available','Delivery gap','No matching player record',
       'Runs or wickets disagree with scoreboard','Delivery count disagrees with scoreboard',
       'Batter total disagrees with deliveries','Repeated or out-of-order delivery',
       'Ambiguous order within repeated delivery','Conflicting duplicate delivery',
       'Missing innings scoreboard','Missing or conflicting score','Missing player ID',
       'Delivery behind observed score','Missing or inconsistent delivery update clock',
       'Incomplete innings history','Changed snapshot. Awaiting confirmation'}
KEEP=('id start format gender team_ids venue_id league_id teams league venue innings batting_team '
      'target periods events delivery_ids revision score stamp received batting bowling legal replacement_slots').split()

def init(c):
    c.execute("""create table if not exists major_recovery(
        fixture integer primary key, good blob, since real, issue text, attempted real,
        last_result text, restored real, evidence text, innings integer, floor integer, seen integer)""")
    c.execute("create table if not exists major_backfill(fixture integer, at real)")
    c.execute("create index if not exists backfill_time on major_backfill(at)")

def pack(row):
    return zlib.compress(json.dumps({k:row.get(k) for k in KEEP},separators=(',',':')).encode(),1)

def load(c,key):
    r=c.execute("select good,since,issue,attempted,last_result,restored,evidence,innings,floor,seen from major_recovery where fixture=?",(key,)).fetchone()
    if not r:return None
    return dict(zip(('good','since','issue','attempted','last_result','restored','evidence','innings','floor','seen'),r))

def unpack(r):
    return json.loads(zlib.decompress(r['good'])) if r and r['good'] else None

def before(c,key,prior):
    rec=load(c,key)
    # A proposed correction needs a subsequent complete response agreeing with it.
    # A proposed replacement that also failed card checks cannot serve as
    # the first of the two agreeing complete reads.
    confirmed_shape={'Changed snapshot. Awaiting confirmation','Stale last delivery',
                     'Missing or inconsistent delivery update clock','Play or innings unconfirmed',
                     'Innings complete','Delivery clock regressed'}
    if prior and prior.get('events') and (prior.get('consistent') or
            (prior.get('changed') and set(prior.get('diagnostics',[]))<=confirmed_shape)):
        return prior
    return unpack(rec) or prior

def trace(raw,row,reference):
    # Only primitive delivery facts, no feed text, URLs, identifiers of people or credentials.
    values=[]
    target='S'+str(row.get('innings'))
    for item in mm._rows(raw,'balls',7000):
        if type(item)!=dict or item.get('scoreboard')!=target:continue
        try:
            event=mm._score(item)
            values.append([mm._id(item['id']),mm._overs(item['ball']),mm._id(item['score_id']),
                           event['runs'],int(event['legal']),int(event['wicket'])])
        except (ValueError,KeyError,TypeError,AttributeError):continue
    card=(row.get('periods') or [{}])[-1]
    return dict(received=row['received'],innings=row.get('innings'),board=mm._overs(card['overs']) if card.get('overs') is not None else None,
                runs=card.get('runs'),wickets=card.get('wickets'),
                expected=row.get('expected_slot'),encountered=row.get('found_slot'),
                changed_at=first_change(reference,row),attempts=values[:420])

def _groups(facts):
    groups={}
    for uid,slot,code,runs,legal,wicket in facts:
        groups.setdefault(slot,[]).append([uid,code,runs,legal,wicket])
    return groups

def reinsert(c,raw,failed,reference,now):
    """Resolve late *replacement blocks* from this response alone.

    Require previous evidence of every displaced slot. A prior ID is never
    inserted, nor is any outcome constructed from aggregate scores. Leave
    ordinary swaps, duplicate legal balls and ambiguous illegal ordering held.
    """
    try:
        inning=failed['innings']
        final=failed['status']=='Completed' and failed['provider_status'].casefold() in ('finished','completed')
        playing=failed['status']=='Live' and mm.PLAY.get(failed['provider_status'].casefold())==inning
        if (not reference or not (final or playing) or failed['format'] not in ('ODI','T20','List A')
                or any(failed.get(k)!=reference.get(k) for k in
                       ('id','start','innings','team_ids','batting_team','format','target','venue_id','league_id'))):
            return failed
        raw_balls=mm._rows(raw,'balls',7000)
        items=[b for b in raw_balls if b['scoreboard']=='S'+str(inning)]
        attempts=trace(raw,failed,None)['attempts']
        if len(items)!=len(attempts) or len({a[0] for a in attempts})!=len(items):return failed
        groups=_groups(attempts)
        if not groups or sorted(groups)!=list(range(1,max(groups)+1)):return failed
        # One contiguous run per slot, with at most one preceding illegal.
        if any([x[3] for x in g] not in ([1],[0,1]) for g in groups.values()):return failed
        slots=list(groups)
        if [k for k in slots for _ in groups[k]]!=[a[1] for a in attempts]:return failed
        moved=[]
        high=0
        for k in slots:
            if k<high:
                if not moved or k!=moved[-1][-1]+1:
                    if high-k<6:return failed
                    moved.append([])
                moved[-1].append(k)
            else:high=k
        if not moved or len(moved)>6:return failed
        if any(len(run)<2 or (run[0]-1)//6!=(run[-1]-1)//6 for run in moved):return failed
        rec=load(c,failed['id'])
        if not rec:return failed
        prior=json.loads(rec['evidence'] or '[]')
        known=[_groups(t['attempts']) for t in prior
               if t.get('innings')==inning and t['received']<now]
        # Retain only the matched ID/code signatures of the displaced slots.
        # Subsequent sweeps can outlive the four-snapshot incident ring.
        witness=(prior[0].get('replacements',{}) if prior else {}).get(str(inning),{})
        baseline=set((unpack(rec) or reference).get('delivery_ids',[]))
        moved_slots=[k for block in moved for k in block]
        for k in moved_slots:
            g=groups[k]
            if witness.get(str(k))==g:continue
            if any(v[0] in baseline for v in g):return failed
            if not any(k in old and len(old[k])==len(g) and all(
                    before[0]!=after[0] and before[1:]==after[1:]
                    for before,after in zip(old[k],g)) for old in known):return failed
        # Sort only in the recheck. The full original fixture, team, player,
        # wicket, target, extras, clock and scorecard checks still run.
        ordered=iter(sorted(items,key=lambda b:mm._overs(b['ball'])))
        checked=dict(raw,balls=[next(ordered) if b['scoreboard']=='S'+str(inning) else b for b in raw_balls])
        candidate=mm.normalize(checked,now,reference)
        candidate['reordered']=True
        candidate['replacement_slots']=moved_slots
        if final:
            # Finished cards may confirm only a previously reconciled complete snapshot.
            good=unpack(rec)
            if (not good or rec.get('since') or not candidate['consistent'] or candidate.get('eligible')
                    or candidate['changed'] or any(candidate.get(k)!=good.get(k) for k in
                        ('delivery_ids','events','periods','legal','score','innings','target','team_ids','start',
                         'format','gender','batting_team','league_id','venue_id'))
                    or any(witness.get(str(k))!=groups[k] for k in moved_slots)):
                return failed
            return candidate
        candidate['_replacements']={str(k):groups[k] for k in moved_slots}
        return candidate
    except (ValueError,KeyError,TypeError,AttributeError,IndexError):
        return failed

def first_change(old,row):
    if not old or old.get('innings')!=row.get('innings'):return None
    for i,(a,b) in enumerate(zip(old.get('events',[]),row.get('events',[]))):
        if a!=b or old['delivery_ids'][i]!=row['delivery_ids'][i]:return i+1
    return None

def reconcile(c,raw,row,prior,now):
    if row['status']!='Live' or row.get('format') not in ('ODI','T20','List A','T10'):return
    key=row['id']
    r=load(c,key) or {}
    ref=unpack(r)
    if not ref and prior and prior.get('consistent') and prior.get('events') and not prior.get('changed'):ref=prior
    good=r.get('good') or (pack(ref) if ref else None)
    innings=r.get('innings') or (ref or {}).get('innings') or 0
    floor=r.get('floor') if r.get('floor') is not None else ((ref or {}).get('legal') or 0)
    seen=r.get('seen') if r.get('seen') is not None else len((ref or {}).get('events',[]))
    current=row.get('innings') or 0
    if row.get('periods') and current in (1,2) and row['provider_status'].casefold() in mm.PLAY:
        legal=mm._overs(row['periods'][-1]['overs'])
        if current>innings:innings,floor,seen=current,0,0
        if current==innings and legal<=mm.engine_rules.rules(row['format'])[0]:
            floor=max(floor,legal)
            seen=max(seen,row.get('observed_attempts',0))
    # An incomplete but later scoreboard can disclose outcomes. Never rewind to
    # publish against that position. The old score is informational only.
    if row.get('events') and (current<innings or (current==innings and (row['legal']<floor or len(row['events'])<seen))):
        row['diagnostics'].append('Delivery behind observed score')
        row.update(eligible=False,consistent=False)
    reason=next((a for a in row['diagnostics'] if a in RETRY),'')
    structural=bool(row.get('events') and row.get('consistent') and not row.get('changed'))
    since=r.get('since')
    active=row['provider_status'].casefold() in mm.PLAY
    # After the innings ends there is no forecast to revive. A late edit clock
    # still withholds publication, but should not burn retries for a complete card.
    if structural and 'Innings complete' in row['diagnostics']:reason=''
    incident=bool(active and reason)
    evidence=r.get('evidence')
    replacements=row.pop('_replacements',None)
    restored=r.get('restored')
    if incident:
        if (not since or reason!=r.get('issue') or row.get('changed')
                or (prior or {}).get('gaps')!=row.get('gaps')):
            try:
                log=json.loads(evidence) if evidence and since else []
                retained=json.loads(evidence)[0].get('replacements',{}) if evidence else {}
                log.append(trace(raw,row,ref))
                if retained:log[0]['replacements']=retained
                # Keep the initial failure as well as recent correction evidence.
                evidence=json.dumps(log[:1]+log[1:][-3:],separators=(',',':'))
            except (ValueError,TypeError,AttributeError,KeyError,IndexError):pass
        since=since or now
    elif structural:
        if since:
            restored=now
            row['resumed_card']=True
        since=None
        # A fresh response may still have a stale delivery. Do not retime an old state.
        if not ref or any(row.get(k)!=ref.get(k) for k in ('events','delivery_ids','innings','revision','score')):
            good=pack(row)
    if evidence and replacements:
        log=json.loads(evidence)
        log[0].setdefault('replacements',{})[str(current)]=replacements
        evidence=json.dumps(log,separators=(',',':'))
    c.execute("""insert or replace into major_recovery values(?,?,?,?,?,?,?,?,?,?,?)""",
              (key,good,since,reason if incident else (r.get('issue') if since else ''),
               r.get('attempted'),r.get('last_result'),restored,evidence,innings,floor,seen))
    if incident:row['repair_reason']=reason

def reserve(c,key,now):
    # The ordinary scheduler holds the inter-process lock. This is a stricter
    # rolling limit on extra live detail reads, in addition to transport quotas.
    if not c.execute("select 1 from major_fixtures where id=? and status='Live'",(key,)).fetchone():return True
    c.execute('delete from major_backfill where at<=?',(now-3600,))
    rows=c.execute('select fixture,at from major_backfill order by at desc').fetchall()
    local=[t for k,t in rows if k==key]
    deadlines=[now]
    if local:deadlines.append(local[0]+30)
    if len(local)>=4:deadlines.append(local[3]+900)
    if len(local)>=8:deadlines.append(local[7]+3600)
    if len(rows)>=24:deadlines.append(rows[23][1]+3600)
    until=max(deadlines)
    if until>now:
        c.execute("update major_watch set due=?,reason='Recovery limit · live sweeps continue' where id=?",(until,key))
        c.execute("update major_queue set attempted=? where id=?",(now,key))
        c.commit()
        return False
    c.execute("insert into major_backfill values(?,?)",(key,now))
    c.execute("""insert into major_recovery(fixture,attempted,last_result) values(?,?,'Requested')
                 on conflict(fixture) do update set attempted=excluded.attempted,last_result='Requested'""",(key,now))
    c.commit()
    return True

def finish(c,key,outcome):
    c.execute("update major_recovery set last_result=? where fixture=?",(outcome,key))

def view(c,key,now):
    r=load(c,key)
    if not r:return {}
    good=unpack(r) or {}
    when=good.get('received')
    job=c.execute('select due from major_watch where id=?',(key,)).fetchone()
    return dict(good_score=good.get('score'),good_at=when,since=r['since'],reason=r['issue'],
                attempted=r['attempted'],result=r['last_result'],restored=r['restored'],
                next_try=job[0] if job and r['since'] else None)
