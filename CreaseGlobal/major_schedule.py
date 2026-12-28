"""Single-flight Sportmonks scheduler state. All times are UTC epochs. No egress."""
import json, math, os, time, recovery21, sqlite3
from contextlib import contextmanager
import core, major_http as net, major_match as mm, major_research as research, worker

SIGNATURE=('status','start','venue_id','league_id','gender','format','teams','venue','team_ids',
           'country_id','city','season_id','provider_status','score','result','rpc_overs','rpc_target')
SLIM=SIGNATURE+('source','id','title','league','updated','received','stamp','date','season','periods','innings',
                'batting_team','target','scorer_batter','scorer_bowler','toss','xi_confirmed',
                'diagnostics','legal','super_over','follow_on','revised','corrections','gaps')
def init(c):
    recovery21.init(c)
    import intel38
    intel38.schema(c)
    # Match release40.json exactly. Old receivers install this schema before starting any worker.
    c.execute("create table if not exists cg_ext_collection35 (id text primary key,v_pages INTEGER)")
    c.execute("create table if not exists cg_ext_removed35 (id text primary key,v_binding TEXT)")
    if not c.execute("select 1 from cg_ext_collection35 where id='1'").fetchone():
        prior={row[0] for row in c.execute("select name from sqlite_master where type='table' and name in ('pacing34','removed34')")}
        if 'pacing34' in prior:
            c.execute("insert or ignore into cg_ext_collection35 select '1',pages from pacing34 where id=1 and typeof(pages)='integer' and pages>0")
        if 'removed34' in prior:
            c.execute("insert or ignore into cg_ext_removed35 select pin,binding from removed34 where pin is not null and binding is not null")
        c.execute("insert or ignore into cg_ext_collection35 values('1',1)")
    c.execute("""create table if not exists major_watch(
        id integer primary key,due real, failures integer default 0,reason text default '',
        lineup_at real,experiment text default '',prepare real,brief text)""")
    c.execute("create index if not exists major_due on major_watch(due,id)")
    c.execute("create index if not exists major_prepare on major_watch(prepare,id)")
    c.execute("""create table if not exists major_pages(
        kind text primary key,page integer,started real,dates text,errors integer)""")
    c.execute("""create table if not exists major_pacing(
        id integer primary key,period integer,other real,reason text,delay real)""")
    c.execute("insert or ignore into major_pacing values(1,15,0,'',0)")
    c.execute("""create table if not exists major_results(
        seq integer primary key, fixture integer, received real, score text, result text, provider_status text,
        periods text, source text)""")
    c.execute('create index if not exists major_final on major_results(fixture,seq)')
    c.execute('''create table if not exists major_poll(
        k integer primary key check(k=1),success real,n integer,total integer default 0,
        aux_error text default '',aux_at real,warning text default '')''')
    c.execute('''insert or ignore into major_poll(k,success,n)
        select 1,(select last_live from major_ctl where k=1),
        (select n from major_calls where kind='sync' and resource='livescores' and reason='OK'
            and finished<=(select last_live from major_ctl where k=1) order by id desc limit 1)''')
    # Older installations have thin result rows with no worker entry. Queue just
    # those rows once. Respect retry deadlines for any existing jobs.
    now=time.time()
    c.execute('''insert or ignore into major_watch(id,due,reason)
        select id,?,'Retrieve completed card' from major_fixtures
        where status='Completed' and detail is null and start>=?''',(now,now-32*86400))
    # Schedules observed by an older release are still eligible for advance preparation.
    c.execute("""insert or ignore into major_watch(id,due,prepare)
        select id,start-3600,start-30*86400 from major_fixtures where status='Upcoming' and start>?""",
        (time.time()-3600,))

@contextmanager
def exclusive():
    """OS releases the lock on process exit, including crashes. Never unlink a locked file."""
    with open(core.DATA/'.major-worker.lock','a+b') as f:
        f.seek(0)
        try:
            if os.name=='nt':
                import msvcrt
                msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError:
            yield False
            return
        yield True

def same_card(prior,row):
    """A list response without a lineup cannot disprove the detailed identity.
    Do not keep a card across a reschedule, correction or explicit disagreement.
    This comparison is never used to merge people or to refresh a live receipt.
    """
    if any(prior.get(k)!=row.get(k) for k in SIGNATURE if k!='gender'):return False
    if row.get('toss') and row['toss']!=prior.get('toss'):return False
    if prior.get('gender')==row.get('gender'):return True
    if row.get('gender_evidence')=='insufficient':return True
    return prior.get('gender_evidence')=='conflict' and row.get('gender_evidence')=='competition'

def _save_result(c,row,now,detailed):
    # Keep A -> B -> A corrections, ignoring metadata-only refreshes.
    key=row['id']
    prior=c.execute("""select score,result,provider_status,periods from major_results
                       where fixture=? order by seq desc limit 1""",(key,)).fetchone()
    fields=(row['score'],row['result'],row['provider_status'],json.dumps(row['periods']))
    if not prior or tuple(prior)!=fields:
        c.execute("""insert into major_results(fixture,received,score,result,provider_status,periods,source)
                  values(?,?,?,?,?,?,?)""",(key,now,*fields,'detail' if detailed else 'schedule'))

def results(c,fixture):
    """Suppress pre-upgrade repeated result snapshots without rewriting the ledger."""
    return [dict(received=a,score=b,result=d,status=e) for a,b,d,e in c.execute("""
      select received,score,result,provider_status from (
        select seq,received,score,result,provider_status,
          lag(score) over w old_score,lag(result) over w old_result,lag(provider_status) over w old_status
        from major_results where fixture=? window w as (order by seq)
      ) where score is not old_score or result is not old_result or provider_status is not old_status
      order by seq desc limit 10""",(fixture,))]

def plan(c,row,old,detailed,now):
    """Called in the cache transaction. Repeated discovery must not push a job to the back."""
    key=row['id']
    status=row['status']
    c.execute('insert or ignore into major_watch(id) values(?)',(key,))
    same=all(old.get(k)==row.get(k) for k in SIGNATURE)
    if row.get('toss') and row.get('toss')!=old.get('toss'):same=False
    partial=detailed and status=='Live' and row.get('repair_reason')
    if partial:
        # A detail retry is *additional* to the regular bulk poll. Never reset the
        # last retry deadline just because the thin public card keeps repeating.
        c.execute('update major_watch set lineup_at=?,experiment=\'\' where id=?',
                  (now if row.get('lineup') else None,key))
        defer(c,key,now,'Incomplete live detail. '+row['repair_reason'])
    elif detailed:
        c.execute("""update major_watch set failures=0,reason='',experiment='',due=null,lineup_at=?
                     where id=?""",(now if row.get('lineup') else None,key))
        c.execute('update major_queue set attempted=? where id=?',(now,key))
    elif not same:
        c.execute("update major_watch set lineup_at=null, failures=0, reason='', due=null where id=?",(key,))
    if status=='Upcoming' and row.get('start'):
        start=row['start']
        if not same:
            c.execute("update major_watch set prepare=?,brief=null where id=?",(start-30*86400,key))
        if detailed or not same:
            # Staggered checks for the toss and confirmed teams. Back off delayed starts.
            due=start-3600
            if detailed and due<=now:
                if row.get('toss') and row.get('xi_confirmed'):
                    # The bulk feed remains authoritative. Re-check a delayed start,
                    # without repeatedly fetching a full unchanged confirmed XI.
                    due=max(start+180,now+(900 if now<=start+1800 else 1800))
                else:
                    due=now+(600 if start-now>1800 else 180 if now<=start+1800 else 1800)
            if now>start+86400:due=None
            c.execute('update major_watch set due=? where id=?',(due,key))
            if detailed:
                c.execute("update major_watch set prepare=? where id=?",(max(now,start-30*86400),key))
    else:
        c.execute('update major_watch set prepare=null,brief=null where id=?',(key,))
        if status=='Completed':
            _save_result(c,row,now,detailed)
            if not detailed and (not same or not old):
                reason='Reconcile result' if old else 'Retrieve completed card'
                c.execute("update major_watch set due=?,reason=? where id=?",(now,reason,key))
        elif status=='Live' and not detailed:
            defer(c,key,now,'Awaiting live detail')

def defer(c,key,now,reason,failure=False):
    c.execute("insert or ignore into major_watch(id) values(?)",(key,))
    if failure:
        c.execute("""update major_watch set due=?+min(1800,30*(1<<min(6,failures))),
            failures=failures+1, reason=? where id=?""",(now,reason,key))
        c.execute('update major_queue set attempted=? where id=?',(now,key))
    else:
        c.execute("""update major_watch set due=coalesce(due,?),reason=case when
            failures=0 then ? else reason end where id=?""",(now,reason,key))
    c.execute("update sm_cursor set eligible=0,reason=? where fixture=?",(reason,key))

def prepare_one(c,now):
    """Bound local work to one due fixture per pass. These are descriptive priors only."""
    item=c.execute("""select w.id,coalesce(f.detail,f.summary) from major_watch w join major_fixtures f using(id)
        where f.status='Upcoming' and (
          (w.prepare is not null and (w.prepare<=? or (w.brief is null and f.start<=? and w.prepare=f.start-86400)))
          or (w.prepare is null and w.brief is not null and
             case when json_valid(w.brief) then json_extract(w.brief,'$.scopeVersion') else null end is not 53))
        order by w.prepare is null,f.start,w.id limit 1""",(now,now+30*86400)).fetchone()
    if not item:return False
    key,source=item
    try:
        import major_history,quality_players,quality_venues,world
        f=json.loads(source)
        f['date']=time.strftime('%Y-%m-%d',time.gmtime(f['start']))
        teams={}
        players={}
        result=dict(ground=quality_venues.summary(f),teams=teams,players=players,provisional=True,
                    scopeVersion=53,division=world.division53(f),
                    at=now,start=f['start'],xi_confirmed=bool(f.get('xi_confirmed')),
                    note='Prior archive appearances only. No implied lineup, batting order or current players.')
        if not result['ground'].get('n'):
            import intel38
            try:result['ground']=intel38.descriptive(f) or result['ground']
            except (ValueError,KeyError,TypeError,OSError,sqlite3.Error):pass
        if f['gender'] in ('male','female') and all(f['teams']):
            with world.database() as db:
                for t in f['teams']:
                    label=major_history.archive_team(f,t)
                    games=world.scoped53(db,f,"(team1=? or team2=?) and reason=''",(label,label),10)
                    teams[t]=['W' if g['result']==label else 'L' if g['result'] in (g['team1'],g['team2']) else '-' for g in games]
                pair=[major_history.archive_team(f,t) for t in f['teams']]
                head=world.scoped53(db,f,"((team1=? and team2=?) or (team1=? and team2=?)) and reason=''",(*pair,*reversed(pair)),10)
                result['priorMeetings']={'games':len(head),'wins':[sum(g['result']==t for g in head) for t in pair]}
                resolved=quality_players.roster(f)
                if resolved:
                    import player54,matrix53
                    xi=matrix53.lineups(f,resolved)
                    if xi:player54.stage_pairs(f,xi['roster'],result['division'],xi['fixture'].get('vid'),'confirmed')
                    elif f.get('xi_confirmed'):
                        subset={name:[uid for _,uid,side in resolved.values() if side==tid]
                                for name,tid in zip(f['teams'],f['team_ids'])}
                        player54.stage_pairs(f,subset,result['division'],result['ground'].get('vid'),'confirmed')
                    import history39
                    result['form39']=history39.compact(db,f,resolved,result['ground'].get('vid'))
                for name,pid,side in resolved.values():
                    players[name]={role:world.form(db,dict(f,vid=None),pid,role)[:1] for role in ('bat','bowl')}
        if not players and not f.get('xi_confirmed'):
            try:
                import history39
                result['prior39']=history39.prior_sides(f,warm=True)
            except (ValueError,KeyError,OSError,TypeError,IndexError,AttributeError,sqlite3.Error):
                result['prior39']={}
        body=json.dumps(result,allow_nan=False,separators=(',',':'))
        c.execute('update major_watch set brief=?,prepare=null where id=?',(body,key))
    except Exception as exc:
        c.execute("update major_watch set prepare=?,experiment=? where id=?",
                  (now+1800,'Pre-match history unavailable: '+type(exc).__name__,key))
    c.commit()
    return True

def brief(c,fixture_id):
    r=c.execute("""select brief from major_watch join major_fixtures using(id)
                    where id=? and status='Upcoming'""",(fixture_id,)).fetchone()
    if not r or not r[0]:return {}
    try:value=json.loads(r[0])
    except (TypeError,ValueError):return {}
    return value if isinstance(value,dict) and value.get('scopeVersion')==53 else {}

def cooldown(c,now):
    return c.execute('select max(retry) from major_calls where retry>?',(now,)).fetchone()[0]

def next_start(c,now,deadline,period):
    """Start a full sweep five minutes before kickoff, never ahead of quota pacing."""
    row=c.execute("select min(start) from major_fixtures where status='Upcoming' and start>?",(now+300,)).fetchone()
    if row and row[0]:return min(deadline,max(now+period,row[0]-300))
    return deadline

def cohort(c,key,now):
    """Bundle only already-due, same UTC date, comparable cards. No extra pages or live repairs."""
    first=c.execute("""select start,status from major_fixtures where id=?""",(key,)).fetchone()
    if not first or first[1] not in ('Upcoming','Completed') or not first[0]:return
    day=int(first[0]//86400)*86400
    group=c.execute("""select f.id,f.status,f.start,w.due,w.failures,w.reason,f.detail is null
        from major_fixtures f left join major_watch w using(id) where f.start>=? and f.start<?
        order by f.id limit 7""",(day,day+86400)).fetchall()
    if not 2<=len(group)<=6:return
    ids=set()
    for fid,status,start,due,failures,reason,thin in group:
        if status!=first[1] or due is None or due>now or failures or reason=='Individual card pending':return
        if status=='Upcoming' and not now+300<start<=now+3600:return
        if status=='Completed' and (not thin or not now-32*86400<=start<now):return
        ids.add(fid)
    return day,ids,first[1]

def rolling(c,state,now,pages=1):
    """Allocation only. The transport and owner gates are checked atomically on each request.
    Windows are estimates, never fixture status. Co-occurring matches share a bulk page.
    """
    import collector34,gateway52
    pages=max(1,min(100,int(pages)))
    end=state['reset']
    term=c.execute('select until from major_ctl where k=1 and enabled=1').fetchone()
    if term and term[0] and term[0]>now:end=min(end,term[0])
    seconds=max(1,end-now)
    left=state['remaining']
    settings=gateway52.policy(c)
    floor=max(settings['floor'],collector34.pace(dict(state,remaining=None),now,pages)[0])
    uniform,other=collector34.pace(state,now,pages)
    # Apply any observed, dated endpoint limit as an additional bound only.
    # A header with no known period isn't a daily allowance or a clock.
    available,until=net.available(c,'livescores',now)
    if available is not None:
        floor=max(floor,math.ceil((until-now)*pages/max(1,available)))
    live=upcoming=0
    periods=[]
    for start,status,raw in c.execute("""select start,status,summary from major_fixtures
            where (status='Live' or (status='Upcoming' and start between ? and ?))
            order by start limit 2049""",(now-5*86400,end+300)):
        if status=='Live':live+=1
        try:fmt=str(json.loads(raw or '{}').get('format','')).lower()
        except (TypeError,ValueError,AttributeError):fmt=''
        # Scheduling estimates, never inputs to a model or an innings limit.
        hours={'t10':2,'t20':4,'t20i':4,'hundred':3,'odi':9,'list a':9}.get(fmt,10)
        sessions=5 if fmt in ('test','fc','first-class','first class') else 1
        within=False
        if start:
            for j in range(sessions):
                a=start+j*86400
                lo=max(a-300,now);hi=min(end,a+3600*hours)
                if lo<hi:
                    periods.append((lo,hi))
                    within |= lo==now
                    if status=='Upcoming':upcoming+=1
        if status=='Live' and not within:
            periods.append((now,min(end,now+3600)))
    span=0;cursor=now
    for lo,hi in sorted(periods):
        span+=max(0,hi-max(cursor,lo));cursor=max(cursor,hi)
    # A sparse calendar has no basis for assuming the whole day will be live.
    populated=bool(periods) or bool(c.execute("""select 1 from major_fixtures where status='Upcoming'
        and start>? and received between ? and ? limit 1""",(end,now-21600,now)).fetchone())
    idle=max(0,seconds-span)
    correction=calendar=watch=0
    if left is None:
        interval=floor
        quiet=max(floor,settings['quiet'])
    elif left<=0:
        interval=quiet=other=max(floor,math.ceil(seconds))
    else:
        # Spend the overhead pool on repairs first, then the current calendar.
        # Avoid rounding a small remaining balance down to zero full sweeps.
        aux=min(max(0,left-pages),math.ceil(.08*left))
        correction=min(aux,max(1,math.ceil(.03*left))) if periods else 0
        calendar=aux-correction
        other=max(60,math.ceil(seconds/max(1,calendar)))
        sweeps=max(1,(left-aux)//pages)
        if span:
            watch=min(math.ceil(idle/600),max(0,sweeps//4))
            interval=max(floor,math.ceil(span/max(1,sweeps-watch)))
            quiet=max(settings['quiet'],interval,math.ceil(idle/max(1,watch)))
        else:
            interval=max(floor,uniform)
            quiet=max(interval,settings['quiet'],600 if populated else 120)
    due=math.ceil(span/interval)*pages if interval else 0
    return dict(planUntil=end,activeSeconds=interval,otherSeconds=other,quietSeconds=quiet,windowSeconds=round(span) or None,
        pages=pages,liveFixtures=live,scheduledWindows=upcoming,repairReserve=correction,calendarReserve=calendar,
        idlePolls=watch,projectedActiveCalls=due,remaining=left,headerWindowRemaining=available,
        headerReset=until,minimumSeconds=floor,completeSweepPossible=(
            (left is None or left>=pages) and (available is None or available>=pages)),
        nearStart=bool(periods and min(x[0] for x in periods)<=now+900))

def calendar_plan(c,state,now,pages=1):
    v=rolling(c,state,now,pages)
    return v['activeSeconds'],v['otherSeconds'],v['quietSeconds'],v['windowSeconds']

def trace_reset(c,now,*,complete=False):
    """At most three writes per capped UTC day. No provider payload or traffic."""
    import collector34,intel38
    if not intel38.exists(c):return
    key='recovery49'
    record=intel38.get(c,key,now)
    if not complete:
        if record.get('reset',0)>now:return
        state=collector34.snapshot('sportmonks',now)
        if state.get('remaining')!=0:return
        record=dict(held=now,reset=state['reset'],used=state['used'])
    else:
        if not record or record['reset']>now or record.get('issued'):return
        prior=record.get('sweep')
        record.setdefault('sweep',now)
        matched=c.execute("""select p.issued,s.valid_until from sm_cursor x
            join sm_publication p on p.seq=x.seq join sm_shadow s on s.seq=x.seq
            join major_fixtures f on f.id=x.fixture
            where x.eligible=1 and f.status='Live' and s.received>=? and p.issued>=?
            and p.issued<=? and s.valid_until>? order by p.issued desc limit 1""",
            (record['reset'],record['reset'],time.time(),time.time())).fetchone()
        if matched:record.update(issued=matched[0],expires=matched[1])
        elif prior:return
    intel38.put(c,key,record,record['reset']+86400)

def pacing(c,now,pages=1):
    """Use a shared live poll and spaced auxiliary fetches. Provider cooldowns take precedence."""
    import collector34
    state=collector34.snapshot('sportmonks',now)
    period,spacing=calendar_plan(c,state,now,pages)[:2]
    if worker.policy29.active():return max(period,math.ceil(3600*pages/2000)),spacing
    today=c.execute("select count(*) from usage where day=? and host=?",(worker.day(),net.HOST)).fetchone()[0]
    hour=c.execute("select count(*) from major_calls where started>?",(now-3600,)).fetchone()[0]
    daily=(86400-now%86400)/max(1,net.WINDOW-today)
    # Hourly checks remain hard gates in net.reserve even if a manual call races this calculation.
    base=max(daily,3600/net.MAX_HOUR)
    if hour>net.MAX_HOUR*.9:base=max(base,30)
    target=max(15,math.ceil(pages*base/.92))
    seconds=86400-now%86400
    available=net.WINDOW-today-math.ceil(pages*seconds/target)
    auxiliary=max(5,math.ceil(seconds/max(1,available)))
    return max(target,period),max(auxiliary,spacing)

def health(c,fixture_id,now):
    row=c.execute("""select f.status,f.received,f.summary,w.due,w.reason,w.lineup_at,w.experiment,
        (select calc from major_audit a where a.fixture=f.id order by received desc limit 1),
        t.last_live,t.enabled,t.until,p.delay,p.reason
        from major_fixtures f left join major_watch w using(id)
        left join major_ctl t on t.k=1 left join major_pacing p on p.id=1 where f.id=?""",(fixture_id,)).fetchone()
    if not row:return {}
    status,at,s,due,note,lineup,experiment,elapsed,last,on,until,delay,why=row
    slim=json.loads(s)
    stamp=slim.get('stamp')
    live=status=='Live'
    wait=cooldown(c,now) if live else None
    if live and delay and delay>now:wait=max(wait or 0,delay)
    if note and due:wait=max(wait or 0,due)
    fresh=bool(live and on and now<min(net.deadline(),until) and mm.witnessed(last,at,slim.get('detail_receipt'),now))
    stale=live and (not fresh or bool(stamp and now-stamp>mm.TTL))
    view=research.latest(c,fixture_id,now) if fresh else {}
    eligible=bool(view.get('forecast') and not note and not stale and not wait)
    reason=note or ((why or 'Provider cooldown') if wait else '') or (
            'No recent live discovery' if live and not fresh else
            'Stale last delivery' if stale else
            (slim.get('diagnostics') or [''])[0] or (view.get('reason') if live and not eligible else ''))
    state='Deferred' if live and wait else 'Stale' if stale else 'Updating' if eligible else 'Partial' if live else status
    return dict(state=state,reason=reason or '',received=at,lineup_at=lineup,forecast_at=view.get('issued'),
                score_age=max(0,round(now-at,1)),delivery_age=round(now-stamp,1) if stamp else None,
                deferred_until=wait,eligible=eligible,calc_ms=elapsed,experiment_error=experiment,
                stale=stale,updating=fresh and not wait and not stale,partial=live and not eligible)

def overview(c,now):
    out=dict(live=0,updating=0,eligible=0,partial=0,stale=0,deferred=0,reasons={},target_seconds=15)
    for key, in c.execute("select id from major_fixtures where status='Live'"):
        h=health(c,key,now)
        out['live']+=1
        for name in ('updating','eligible','partial','stale'):out[name]+=int(h[name])
        out['deferred']+=int(bool(h['deferred_until']))
        for reason in (h['reason'],h['experiment_error']):
            if reason:out['reasons'][reason]=out['reasons'].get(reason,0)+1
    t=c.execute("select next_live from major_ctl where k=1").fetchone()
    period,delay=c.execute('select period,delay from major_pacing where id=1').fetchone()
    out.update(next_live=t[0] if t else None,cooldown=max(cooldown(c,now) or 0,delay if delay>now else 0) or None,
               queued=c.execute("select count(*) from major_watch where due<=?",(now,)).fetchone()[0],
               planned_seconds=period)
    return out
