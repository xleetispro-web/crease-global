"""Additional audited run comparison. Does not change reviewed numeric outputs."""
import math,time,json,sqlite3,re
from functools import lru_cache
import quality_players as people
from version44 import VERSION

@lru_cache(maxsize=1)
def model():
    try:
        import behaviour19
        return behaviour19._model()[1]
    except Exception:return 'unavailable'

def compare(m,b,rows,wicket,state_id,forecast_id,observation=None):
    t=time.perf_counter()
    try:
        import behaviour19
        x=behaviour19.evaluate(m,b,rows,wicket)
        if x.get('status')=='Experimental':
            if x['weight']!=0 or x['forecasts']['baseline']!=rows['ball']['value']:raise ValueError()
            if x['observed']['legal']!=sum(r['legal'] for r in b):raise ValueError()
            if not all(math.isfinite(p) and 0<=p<=1 for group in x['forecasts'].values() for p in group.values()):raise ValueError()
        x.update(state_id=state_id,forecast_id=forecast_id,version19=VERSION,
          evidence=(observation or {}).get('version'),elapsed_ms=round((time.perf_counter()-t)*1000,3),
          used_news=False,used_grid=False,independent=False)
        x['receipt']=people.digest(x)
        return x
    except Exception as e:return dict(status='Withheld',reason='Comparison unavailable · '+type(e).__name__)

def weather(c,f,cut):
    """Display scope only. Never copy a grid or quotation into a training table."""
    import major_context as mc,situation_evidence as se,major_http as net,core
    try:
        if f.get('status')!='Live' or not mc._recent(f,cut):return []
        mc._active(c,f,cut,net.pin(core.DATA))
        if c.execute('select paused from live_controls').fetchone()[0]:return []
        return se._weather(c,f,cut)
    except Exception:return []

def issued_support(saved):
    """Frozen next-delivery Bayesian lookup counts, distinct from today's profile samples."""
    rows=(saved.get('execution') or {}).get('engines') or []
    if len(rows)!=5 or rows[1].get('error'):return None
    inputs=rows[1].get('inputs') or {}
    pair=inputs.get('players')
    if not isinstance(pair,(list,tuple)) or len(pair)!=3:return None
    a,z,b=pair
    if any(v is not None and (not isinstance(v,str) or not re.fullmatch('[a-f0-9]{8}',v)) for v in pair):return None
    keys=(f'bat{a}',f'bowl{b}',f'{a}:{b}')
    support=inputs.get('support') or {}
    if set(keys)!=set(support) or any(type(n) is not int or n<0 for n in support.values()):return None
    return dict(striker=a,partner=z,bowler=b,attempts=dict(zip(('bat','bowl','pair'),(support[k] for k in keys))))

def issue_trace(row,saved):
    """Read only the fields bound by the existing issue witness. No replay or model loads."""
    z=saved['forecast']
    ref=saved.get('receipt54') or {}
    if ref and (ref.get('mappingSegment')!=saved.get('mappingSegment54') or
                ref.get('policy')!='single' or ref.get('attempt')!=row[4]+1 or
                ref.get('innings')!=row[3] or ref.get('revision')!=saved.get('revision') or
                ref.get('receipt')!=row[5] or ref.get('expires')!=row[7] or
                (z.get('review_id') and ref.get('forecastId')!=z['review_id'])):
        raise ValueError('Receipt does not refer to this publication')
    import prospective54
    shadow=(saved.get('execution') or {}).get('six29')
    votes={v['name']:v['wicket'] for v in z.get('engines',[]) if 'wicket' in v}
    return dict(forecast=z.get('review_id') or ref.get('forecastId'),fixture=row[1],sequence=row[2],
                innings=row[3],attemptsSeen=row[4],targetAttempt=row[4]+1,
                revision=saved.get('revision'),state=saved.get('state_id'),prefix=saved.get('prefix'),
                lastKnown=saved.get('clock'),event=saved.get('event'),update=ref.get('stamp'),
                receipt=row[5],computed=row[6],published=row[10],expires=row[7],
                version=ref.get('app'),manifest=ref.get('release'),engine=ref.get('engine'),
                mapping=saved.get('mapping54'),mappingSegment=saved.get('mappingSegment54'),
                issuedIds={k:v for k,v in (saved.get('roles') or {}).items() if k in people.ROLE_FIELDS},
                nextBayesian=issued_support(saved),
                engineVotes=votes,wicket=z['wicket'],method=z.get('method'),
                shadowWitnessed=bool(prospective54.six_ok(shadow,saved.get('state_id'),row[10])) if shadow else False,
                verification='Sportmonks only',independent=False)

def issue_totals(c,fid):
    # Use only the fixture index and the issue table. Neither bodies nor player profiles
    # are scanned across the archive. Retain revisions separately from counted attempts.
    return [dict(innings=n,episodes=episodes,recorded=recorded,published=issued,
                 unpublished=recorded-issued,first=first,last=last)
            for n,episodes,recorded,issued,first,last in c.execute("""
            select s.inning,count(distinct s.episode),count(*),count(p.issued),min(p.issued),max(p.issued)
              from sm_shadow s left join sm_publication p using(seq)
             where s.fixture=? group by s.inning order by s.inning""",(fid,))]

@lru_cache(maxsize=256)
def profile_counts(rev,person,cut,group):
    import player54 as p
    _,games,names=p.directory(rev)
    tok=p.handle(person)
    if tok not in names:return 'Missing profile'
    rows=p.player_rows(games,p.read_person(rev,tok),cut)[0]
    if not rows:return 'No pre-match rows'
    selected=[r for r in rows if p.cohort(r[0])==group]
    if not selected:return 'No matching cohort'
    h=p.total(selected)
    return f"{h['games']} matches, {h['balls']} faced, {h['attempts']} bowled"

def service_roles(f,checks):
    """Private diagnostic only. Observe service inputs, never replay or replace an issued ID."""
    import core,major_match,major_research,player54 as p,world
    files={}
    for path in (core.DATA/people.FILENAME,core.DATA/'rosters.json',core.ROOT/'open54.sqlite'):
        try:
            st=path.lstat()
            files[path.name]=[st.st_size,st.st_mtime_ns]
        except OSError:files[path.name]=None
    result=dict(files=files,dataRoot=people.digest(str(core.DATA))[:12],mapping=people.MAPPING)
    try:
        history=people.stored(core.DATA)
        result['priorEvidence']=dict(digest=people.digest(history)[:16],games=len(history),
          conflicts=sum(bool(x.get('conflict')) for x in history.values()),
          reasons={key:sum((r.get('reason') or 'Verified')==key for r in checks)
                   for key in sorted({r.get('reason') or 'Verified' for r in checks})})
    except (OSError,KeyError,ValueError,AttributeError,TypeError):
        result['priorEvidence']=dict(error='Unverified local identity evidence')
    try:
        rev=p.revision(core.ROOT/'open54.sqlite',p.PIN)
        result['profilePin']=rev[2][:12]
    except (ValueError,OSError):
        rev=None
    if not checks or not f.get('events'):return result
    m=major_match.metadata(f)
    m['teams']=f['teams']
    scope=world.division53(m)
    group=' / '.join([m['format'],m['gender'],scope]) if scope else None
    key=major_research._key(f['id'],f.get('innings') or 0)
    owner=world.reviewed_people(key,m)
    players=people.lineup(f)
    roster={str(r['provider']):[r['name'],r['registry'],players[r['provider']][1]] for r in checks if r['registry']}
    ids,how=people.freeze_roles(key,m,f['events'],people.active(f,roster),people=owner,fixture=f)
    result['teams']=[dict(provider=tid,name=t,players=sorted(pid for pid,(_,side) in players.items() if side==tid))
                     for tid,t in zip(f['team_ids'],f['teams'])]
    result.update(cohort=group,before=m['date'],reason=how['reason'],currentIds=ids,
                  roster=people.digest(roster),owner=how['ownerDigest'],
                  prefix=people.prefix_evidence(f,owner,roster))
    roles={}
    for pair in f.get('role_ids54') or []:
        for role,pid in zip(('bat','bowl'),pair):roles.setdefault(pid,set()).add(role)
    for role,pid in zip(('last batter','partner','last bowler'),f.get('last_roles') or []):
        if pid and not (role=='partner' and f['events'][-1].get('wicket')):roles.setdefault(pid,set()).add(role)
    for r in checks:
        if r['provider'] not in roles:continue
        r['roles']=', '.join(sorted(roles[r['provider']]))
        person=owner.get(r['name']) or r['registry']
        if not person:continue
        if r['name'] in owner:r['reviewed']=person
        r['sample']=('Missing or unverified snapshot' if not rev else 'Unknown cohort' if not group else
                     profile_counts(rev,person,m['date'],group))
    return result

def screen(c,f,now,active):
    import quality_venues
    k=quality_venues.resolve(f)
    out=dict(version=VERSION,verified=False,venue=k.get('vid'),mapped=[],weather=[],history=[],
             division=f.get('gender_evidence'),updated=f.get('stamp'),received=f.get('received'),
             edits=f.get('interior_edits',0),ordered=f.get('reordered',False))
    if active:
        out['weather']=weather(c,f,now)
        # Only report current roster links, never reinterpret a stored publication.
        checks,reason=people.trace_roster(f)
        out['mapped']=[dict(provider=str(x['provider']),name=x['name'],registry=x['registry'])for x in checks if x['registry']]
        out['rosterChecks']=checks
        out['rosterHold']=reason
        try:out['identity54']=service_roles(f,checks)
        except (ValueError,KeyError,IndexError,TypeError,AttributeError,OSError,sqlite3.Error) as err:
            out['identity54']=dict(held=type(err).__name__)
    if f.get('status') in ('Live','Completed') and active:
        import major_research as sm
        live=f.get('status')=='Live'
        if not live:out['inningsLedger']=issue_totals(c,f['id'])
        # Bound the live owner view. Sort only indexed identifiers, not whole forecast bodies.
        rows=c.execute("""select s.seq,s.fixture,s.episode,s.inning,s.pos,s.received,s.built,s.valid_until,s.body,s.proof,
           p.issued,p.witness from sm_shadow s join sm_publication p using(seq)
           where s.seq in (select x.seq from sm_shadow x join sm_publication y using(seq)
                where x.fixture=? order by x.seq desc limit ?) order by s.seq desc""",(f['id'],3 if live else 12)).fetchall()
        for row in rows:
            try:
                saved=sm._valid(row);z=saved['forecast']
                trace=issue_trace(row,saved)
                out['history'].append(dict(id=trace['forecast'],trace=trace,issued=row[10],innings=row[3],attempts=row[4],
                   wicket=z['wicket'],five=z['horizons'].get('5',{}).get('value'),proof=row[9]))
            except (KeyError,TypeError,ValueError):out['integrity']='Receipt withheld'
    return out

def telegram_refs(c,now):
    """All IDs refer to the same live publications. Never return scores or participant names."""
    import major_live as ml,major_research as sm,major_cache as cache,major_match as mm,situation_state
    state,on=ml._view(c,now)
    if not on or state!='Connected':return []
    cfg=ml._ctl(c);out=[]
    for fid,raw in c.execute("select id,detail from major_fixtures where status='Live' and detail is not null order by id"):
        try:
            f=json.loads(raw)
            if not mm.eligible(f,now) or not mm.witnessed(cfg.get('last_live'),f['received'],f.get('detail_receipt'),now):continue
            health=cache.health(c,fid,now)
            if not health.get('eligible') or health.get('deferred_until'):continue
            row=sm._row(c,fid);v=sm._view(row,now)
            if not v.get('forecast') or not v['forecast'].get('checked'):continue
            import review17
            d=review17.deliver(sm._valid(row),row[10],now,fid,situation_state.capture(f)['id'])
            if d.get('review_status') in ('WARNING','CHECKS PASSED') and d.get('expires',0)>now:
                out.append(d['forecast_id'])
        except (KeyError,TypeError,ValueError,sqlite3.Error):continue
    return out
