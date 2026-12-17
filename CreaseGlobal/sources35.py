"""Permission and research scheduler read the same grants as the ingestors."""
from contextlib import closing
import core,worker,time,datetime as dt,sqlite3
import incremental31,field32,archive29 as ar,trial31 as trial
def report():
    now=time.time()
    sm=incremental31.rights(core.DATA,now)
    paired=incremental31.linked(core.DATA,now)
    news=field32.grants(core.DATA,now)
    rows=[
        ['Cricsheet · ODC-By','Yes','Yes','Attributed','Attributed','Attribution required','No text feed'],
        ['Sportmonks structured','Private match service','Until grant expiry' if sm else 'No research grant','Scoped' if sm else 'No research grant',len(sm.get('ids',())),'Unconfirmed','Unconfirmed'],
        ['Sportradar trial','Internal field checks','No','Transient field counts','No','No','No'],
        ['Separate paired grant','Signed scope','Delete-by only','Scoped' if paired['ok'] else 'Closed',paired['count'],'No','No'],
        ['Licensed commentary','Per source','Delete-by only','Scoped feeds '+str(len(news)),sum(int(v['fit']) for v in news.values()),'No','No'],
        ['Owner World Cup sheets','Private alignment','No text archive','Audit only','Rights and clocks missing','No','No'],
        ['Open-Meteo free','Private weather','Dated evidence','Private grid','As-of gate','Separate agreement','No'],
        ['Publisher / Gemini','Per source','Permitted evidence','Authorised only','Requires source rights and clock','Unconfirmed','Unconfirmed']]
    excluded=[]
    if (core.DATA/'six29.db').exists():
        with closing(ar.connect(core.DATA,True))as db:
            excluded=db.execute("select excluded,count(*),sum(attempts) from audited group by excluded order by sum(attempts) desc").fetchall()
    return dict(rows=rows,archive=[list(row)for row in excluded])
def next_day(c,now,available,end):
    # Leave the existing live-evaluation channel first use of the allowance.
    if available<2 or end<=now:return None
    recent=c.execute("select max(at) from field31").fetchone()[0]
    if recent and now-recent<max(3600,8*(end-now)/available):return None
    seen=set(k for k, in c.execute("select route from field31 where kind='schedule'"))
    today=dt.datetime.fromtimestamp(now,dt.timezone.utc).date()
    for i in range(1,366):
        day=str(today-dt.timedelta(days=i))
        if trial.key('schedules/'+day+'/schedule.json') not in seen:return day
def trial_tick():
    if worker.offline() or not trial.old.path().is_file():return
    with core.db()as db:
        if db.execute('select paused from live_controls').fetchone()[0]:return
        if db.execute("select 1 from major_fixtures where status='Live' limit 1").fetchone():return
    now=time.time();a=trial.old.authority(now)
    if not a or not trial.r._path().exists():return
    with closing(sqlite3.connect(trial.r._path()))as c:
        cap=trial.old.caps(c,a,now)
        if not cap.get('study31'):return
        day=next_day(c,now,cap['available'],cap['expires'])
    if day:
        events=trial.sample(day,min(3,cap['available']-1))
        return dict(status='Private field evaluation',samples=len(events))
