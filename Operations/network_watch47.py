"""Laptop-only supervisor check. Existing trainer owns all fitting and deployment decisions."""
import datetime,os,time,sys,json,hashlib,sqlite3,shutil
from contextlib import closing
from pathlib import Path
OPS=Path(__file__).resolve().parent
HOME=OPS.parent
APP=HOME/'Training'
def check(ok,why):
    if not ok:raise ValueError(why)

def align(c):
    """Build missing phase projections for exact, reviewed Cricsheet corrections.
    Event dates validate the original match. Knowledge starts on the separate review day.
    """
    import league39 as lg,identity46 as approved,memory37 as m,world,make_data
    games=tuple(approved.DUAL)+(approved.GAME,)
    rows=c.execute("""select b.* from current37 a join books b on a.id=b.id
        where a.game in (?,?,?) and b.provider='Cricsheet'
          and not exists(select 1 from league39 l where l.id=b.id)""",games).fetchall()
    if not rows:return []
    with world.database()as src,make_data.database()as pin:
        reviewed=approved.overlays(src,pin)
    changed=[]
    with c:
        c.execute('begin immediate')
        for b in rows:
            k=b['game']
            if k not in reviewed:continue
            old,sha,obj=reviewed[k]
            if b['sha']==old:continue
            check(sha==b['sha'] and b['source']=='https://cricsheet.org/downloads/','Unapproved scorebook revision')
            check(c.execute("select 1 from current37 where id=? and game=?",(b['id'],k)).fetchone(),'Book superseded')
            info=obj['info'];played=info['dates'][-1]
            check(b['end']==max(played,approved.REVIEW_DAY),'Missing observation cutoff')
            check(played>=b['day'] and b['end']<=datetime.datetime.now(datetime.timezone.utc).date().isoformat(),'Premature review')
            frames,_,attempts=m.compact(obj)
            check(frames==m.decoded(b) and attempts==b['n'],'Delivery identity mismatch')
            policy,reason=lg._meta(dict(b,end=played),frames,obj)
            winner=info['outcome'].get('winner')
            season=str(info['season']).strip() if 'season' in info else None
            target=chased=None
            if policy['limit'] and not reason:
                target=frames[0][1]+1
                if winner:chased=int(winner==frames[1][0])
            ident=b['id']
            detail=[v for j,vals in enumerate(frames,1) for v in lg._summaries(ident,j,vals,policy)]
            check(sum(row[3] for row in detail if row[2]=='all')==attempts,'Incomplete derived phases')
            c.execute('insert into league39 values(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                (ident,b['comp'],season or None,b['site'],b['g'],b['end'],int(not reason),
                 json.dumps(policy,separators=(',',':')),reason,winner,target,chased,lg.RULE_REV,time.time()))
            c.executemany('insert into phases39 values(?,?,?,?,?,?,?,?,?,?)',detail)
            m.event(c,'verified league projection',k,observed=b['end'],played=played,attempts=attempts)
            changed.append([k,played,b['end'],attempts])
    return changed

def monitor():
    from model_archive import PIN
    check(not APP.is_junction() and not APP.is_symlink() and not (APP/'private/server35.flag').exists(),'Laptop only')
    check(hashlib.sha256((APP/'FILES.sha256').read_bytes()).hexdigest()==PIN,'Unverified release')
    os.environ.update(CREASE_DATA=str(APP/'private'),CREASE_OFFLINE='1')
    os.chdir(APP)
    sys.path.insert(0,str(APP))
    import bootstrap
    bootstrap.verify_app()
    import manager35,meta42,network39,auto37,memory37 as m,core
    check(core.DATA==APP/'private' and core.ROOT==APP,'Profile mismatch')
    def held():
        return auto37.disabled() or meta42.stopped() or shutil.disk_usage(APP).free<4*1024**3
    if held():return dict(status='Held by policy or resources')
    if not (core.DATA/'memory37.db').is_file():return dict(status='Awaiting initialization')
    with manager35.guard(),closing(m.open_db()) as c:
        if held():return dict(status='Paused')
        if not c.execute("select 1 from sqlite_master where name='queue39'").fetchone():return dict(status='Awaiting network initialization')
        corrected=align(c)
        network39.tick(c,held,seconds=3)
        master=m.state(c,'master39',{})
        workers=[dict(r) for r in c.execute('select i,label,status,processed,new,training,last_ok,error,missing from worker39 order by i')]
        backlog=[list(r) for r in c.execute("select lane,state,count(*) from queue39 where state in ('Ready','Retry','Running','Dead') group by lane,state")]
        return dict(status=master.get('stage','No checkpoint'),at=master.get('at'),corrected=corrected,workers=workers,backlog=backlog)
def main():
    sys.path.insert(0,str(OPS))
    from model_archive import write
    result=0
    try:record=monitor()
    except Exception as exc:
        busy=str(exc)=='Training manager already busy'
        record=dict(status='Busy with the scheduled trainer' if busy else 'Failed',error=type(exc).__name__)
        result=0 if busy else 1
    record['checked']=time.time()
    write(HOME/'Worker-health.json',json.dumps(record,indent=2).encode())
    if 'workers' in record:
        def stamp(at):
            return datetime.datetime.fromtimestamp(at).strftime('%Y-%m-%d %H:%M:%S') if at else 'No input yet'
        lines=['Crease Global | Laptop workers | '+stamp(record['checked']),'Offline learning check | '+record['status'],
            'Queues needing work | '+str(record['backlog']),'Local time. Processed totals overlap across workers. These counts do not measure accuracy.','']
        for w in record['workers']:
            lines.append("{:2d}  {:23s} | {:12,d} processed | {:>19} | {}".format(w['i'],w['label'],w['processed'],stamp(w['last_ok']),w['error'] or w['missing'] or w['status']))
        write(HOME/'Worker-health.txt',('\r\n'.join(lines)+'\r\n').encode())
    return result
def run_exclusive():
    # This lock is outside Training/private. The backup must be able to read
    # every byte under private, including the Training Manager lock file.
    import msvcrt
    p=OPS/'worker-update.lock'
    if p.is_symlink() or p.is_junction():return 1
    with p.open('a+b') as f:
        f.seek(0)
        try:msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:return 0
        try:return main()
        finally:f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
if __name__=='__main__':raise SystemExit(run_exclusive())
