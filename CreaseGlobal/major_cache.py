"""Local normalized cache. Commits precede publication. No entries in the paired live inbox."""
import json,time,sqlite3,recovery21,timing42
import major_schedule as schedule
from major_schedule import health, overview, brief
import core,major_match as mm,major_research as research,major_http as net
def init(c):
    net.init(c)
    research.init(c)
    schedule.init(c)
    c.execute('create table if not exists major_queue(id integer primary key,requested real,attempted real)')
    c.execute('create table if not exists major_audit(id integer primary key, fixture integer, received real, stamp real, deliveries integer, gaps integer, corrections integer, reason text, calc real, ms integer)')
    c.execute('create index if not exists major_audit_time on major_audit(received)')
    c.execute('create index if not exists major_audit_fixture on major_audit(fixture, received)')
def dump(d):return json.dumps(d,allow_nan=False,separators=(',',':'))
def prepare(c,raw,now,detailed=False,ms=None):
    started_ns=time.perf_counter_ns()
    net.exact(not c.in_transaction)
    key=raw.get('id')
    net.exact(type(key)==int and 0<key<2**53)
    old=c.execute('select detail,received,summary,status from major_fixtures where id=?',(key,)).fetchone()
    if old and now<old[1]:return None
    prior=json.loads(old[0]) if old and old[0] else None
    reference=recovery21.before(c,key,prior) if detailed else None
    row=mm.normalize(raw,now,reference)
    if detailed and 'Repeated or out-of-order delivery' in row['diagnostics']:
        row=recovery21.reinsert(c,raw,row,reference,now)
    old_summary=json.loads(old[2]) if old else {}
    if old:
        if old[3]=='Completed' and row['status']!='Completed':
            return None
        if not detailed and old[3]=='Live' and row['status'] in ('Live','Upcoming'):
            # A thin schedule is never confirmation of play or a reschedule.
            return None
        if not detailed and prior and schedule.same_card(prior,row):
            return None
    return row,old_summary,prior,started_ns
_UNSET=object()
def store(c,raw,now,detailed=False,ms=None,*,exact_fixture=None,prepared=_UNSET):
    if prepared is _UNSET:prepared=prepare(c,raw,now,detailed,ms)
    if not prepared:return None
    row,old_summary,prior,started_ns=prepared
    key=row['id']
    slim={k:row.get(k) for k in schedule.SLIM}
    if detailed and row['status']=='Live' and row.get('events') and row.get('consistent'):
        # Retain only the public role labels, not the delivery history, on the list.
        import situation_state
        try:
            frame=situation_state.capture(row)
            if frame['complete'] and not frame['terminal'] and not frame['rules']['revised']:
                slim['roles']={k:frame.get(k) for k in ('striker','bowler','non_striker')}
        except (ValueError,KeyError,TypeError,IndexError):
            pass
    c.execute('begin immediate')
    try:
        if detailed:
            recovery21.reconcile(c,raw,row,prior,now)
            # Only a direct full response can attest to its own receipt. Never alter
            # another fixture or promote a thin date-list or a stale delivery.
            if exact_fixture==key and mm.eligible(row,now) and not row.get('repair_reason'):
                slim['detail_receipt']=row['detail_receipt']=now
        schedule.plan(c,row,old_summary,detailed,now)
        c.execute('insert or replace into major_fixtures values(?,?,?,?,?,?,?)',
          (key,row['start'],row['status'],row['league'],now,dump(slim),dump(row) if detailed else None))
        try:
            import context39
            context39.notify(c,row,old_summary,now)
        except (KeyError,ValueError,TypeError,sqlite3.Error):
            pass  # The regular context sweep reconciles even when the optional wake-up failed.
        if detailed and row['status'] in ('Live','Completed'):
            start=time.monotonic()
            with timing42.capture('live'):
                timing42.elapsed('Event ingestion',started_ns)
                v=research.observe(c,row,time.time())
            c.execute("insert into major_audit(fixture,received,stamp,deliveries,gaps,corrections,reason,calc,ms) values(?,?,?,?,?,?,?,?,?)",
                    (key,now,row.get('stamp'),len(row['events']),row['gaps'],row['corrections'],v['reason'][:180],
                     round((time.monotonic()-start)*1000,2),ms))
        elif not detailed and row['status']=='Completed':
            # Downtime results close the fixture even without a detailed reconciliation.
            c.execute('insert or replace into sm_highwater values(?,0,0,1)',(key,))
            c.execute("update sm_cursor set eligible=0,reason='Result received.' where fixture=?",(key,))
        if detailed:
            import gateway52
            gateway52.finish(c,key)
        c.commit()
    except BaseException:
        c.rollback()
        raise
    if detailed:
        import pipeline47
        try:pipeline47.record(c,row,now)
        except Exception as exc:
            pipeline47.pulse('checkpoint','Checkpoint failed: '+type(exc).__name__)
    if detailed and row['status']=='Live':
        publication_ns=time.perf_counter_ns()
        issued=research.publish(c,key)
        c.commit()
        if issued:
            import gateway52
            gateway52.count("published")
            timing42.publication(row,publication_ns)
            try:
                snapshot=research._row(c,key)
                if snapshot and snapshot[10]:
                    sealed=research._valid(snapshot)
                    timing42.witness(snapshot[10],sealed.get('event'))
                    try:
                        import forecast34
                        forecast34.warm_published54(row,sealed)
                    except Exception:
                        gateway52.count('pairWarmFailed')
            except (ValueError,KeyError,TypeError,sqlite3.Error):pass
    if detailed:
        try:
            import situation
            situation.publish(c,row)
            c.commit()
        except Exception as err:
            c.rollback()
            # The separately committed baseline stays valid if the experiment fails.
            c.execute("update major_watch set experiment=? where id=?",
                      ('Context unavailable: '+type(err).__name__,key))
            c.commit()
    if detailed or row['status']=='Completed':
        try:
            import intake31
            intake31.observe(row,raw if detailed else None)
        except Exception:
            import logging
            logging.getLogger(__name__).warning('Sportmonks profile update withheld')
    if detailed and row['status']=='Completed':
        import quality_players
        quality_players.learn(row,raw)
    return row
def catalogue(c,rows,now):
    pairs=[]
    for row in rows:
        k=row.get('id')
        name=mm._text(row.get('name'))
        net.exact(type(k)==int and 0<k<2**53 and name)
        pairs.append((k,name,now))
    net.exact(pairs and len(pairs)==len(set(x[0] for x in pairs)))
    c.execute('delete from major_leagues')
    c.executemany('insert into major_leagues values(?,?,?)',pairs)
    c.commit()
