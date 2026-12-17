"""Private dashboard and bounded incremental processing, no calls from views."""
from contextlib import closing
import collections as co,time,threading,json,sqlite3,re,math
from datetime import datetime,timezone
import core,worker,field32 as records,corpus32 as cp,study32,archive29 as ar
LOCK=threading.Lock()
LAST={}
LEAGUES=['Indian Premier League',"Women's Premier League",'Big Bash League',"Women's Big Bash League",
'Pakistan Super League','Caribbean Premier League','SA20','International League T20','Major League Cricket',
'Lanka Premier League','Bangladesh Premier League',"The Hundred Men's Competition","The Hundred Women's Competition",
'Syed Mushtaq Ali Trophy','Ranji Trophy','Vijay Hazare Trophy']
SOURCES=[
['Cricsheet','Licensed numerical archive','Derived score narration only','https://cricsheet.org/matches/'],
['Wikinews','CC BY 2.5 · selected articles','Post-match descriptions only','https://en.wikinews.org/wiki/Wikinews:Copyright'],
['Sportmonks','Primary match state','Requires text and training grant','https://www.sportmonks.com/terms-of-service/'],
['Sportradar','Trial field counts','No trial text training','https://developer.sportradar.com/sportradar-updates/page/terms-and-conditions'],
['Cricbuzz','Blocked','No automation or training rights established','https://www.cricbuzz.com/info/termsofuse'],
['CREX','Blocked','Personal-use restriction','https://crex.com/terms-and-conditions'],
['ESPNcricinfo','Blocked','No automated extraction grant','https://disneytermsofuse.com/english/'],
['ICC','Blocked','No archival model licence established','https://www.icc-cricket.com/about/the-icc/legal-notices/website-terms-of-use'],
['IPL / BCCI','Blocked','No model-training rights established','https://www.iplt20.com/terms-and-conditions'],
['Other boards / feeds','Withheld','Require source-specific permission','']]
def run():
    if worker.offline() or not LOCK.acquire(False):return dict(status='Idle')
    try:
        data=core.DATA;now=time.time()
        if not (data/'words32.db').exists():return dict(status='No local corpus')
        records.sweep(data)
        with core.db() as db:
            if db.execute('select paused from live_controls').fetchone()[0]:return dict(status='Paused')
        with closing(cp.connect(data))as db:
            last=db.execute("select v from settings32 where k='sweep'").fetchone()
            if not last or now-float(last[0])>=86400:
                made=cp.ingest(data,12)
                if not made['more']:
                    current=study32.current(db)
                    due=not current or now-current['at']>=7*86400
                    if due and db.execute("select count(*) from games32 where stamp>?",(current.get('at',0),)).fetchone()[0]>=12:
                        study32.train(db)
                    with db:db.execute("insert or replace into settings32 values('sweep',?)",(str(now),))
            else:made=dict(added=0,more=False)
        import words_ai32
        gem=words_ai32.run(data)
        LAST.update(at=time.time(),status='Monitoring',ai=gem,**made)
    except Exception as err:
        LAST.update(status='Withheld',at=time.time(),reason=type(err).__name__)
    finally:LOCK.release()
    return dict(LAST)
def facts(data,now):
    report=dict(deliveries=0,matches=0,records=0,player=0,pitch=0,eligible=0,publish_missing=0,ai=[],sources={},links=[],tags={},pitch_sites=[],errors=0)
    if not records.dbpath(data).is_file():return report
    allowed=records.grants(data,now)
    with closing(records.conn(data,True)) as c:
        groups=co.defaultdict(set);links=set();sources=co.Counter();valid=set();games=set();pitch=co.Counter()
        for row in c.execute('select * from observations'):
            if not records.eligible(row,now,allowed):continue
            key=row['game'],row['inning'],row['delivery']
            games.add(row['game']);sources[row['feed']]+=1
            if row['feed']=='Wikinews':links.add((row['day'],row['source']))
            report['publish_missing']+=int(not row['published'])
            if row['training']:valid.add(key)
            tags=json.loads(row['features'])['literal']
            groups[key].update(tags)
            for t in tags:
                if t.startswith('pitch/'):pitch[row['ground'],t,key]=1
        report.update(deliveries=len(groups),matches=len(games),records=sum(sources.values()),sources=dict(sources),
            links=sorted(links),eligible=len(valid),tags=dict(co.Counter(x for tags in groups.values()for x in tags)),
            pitch_sites=[[g,t,k] for (g,t),k in co.Counter((g,t) for g,t,ident in pitch).most_common(15)],
            ai=[list(r)for r in c.execute('select started,status,matched,n from glossary order by started desc limit 5')],
            errors=c.execute("select count(*)from seen32 where status='Rejected'").fetchone()[0])
        report['pitch']=sum(n for t,n in report['tags'].items()if t.startswith('pitch/'))
        report['player']=sum(n for t,n in report['tags'].items()if not t.startswith(('outcome/','pitch/')))
    report['joined']=records.linked_profiles(data,now)
    return report
def short(data):
    result=dict(LAST)
    try:
        with closing(cp.connect(data,True)) as db:
            r=db.execute('select count(*),sum(n),max(stamp) from games32').fetchone()
            result.update(games=r[0],attempts=r[1],asof=r[2],weight=0)
    except (OSError,sqlite3.Error):result.update(status='Awaiting corpus')
    return result

def evolution(db,pid,role,day):
    if not re.fullmatch('[0-9a-f]{8}',pid) or role not in ('bat','bowl'):raise ValueError('Identity')
    if datetime.strptime(day,'%Y-%m-%d').date().isoformat()!=day:raise ValueError('Day')
    rows=cp.player(db,pid,role,day)
    totals=co.defaultdict(lambda:[0]*5);by=co.defaultdict(lambda:[0]*5)
    for date,group,comp,ground,x in rows:
        for tag,t in x.items():
            for k in ((group,date[:7],tag),(group,'all',tag)):
                totals[k]=[u+v for u,v in zip(totals[k],t)]
        for k in (('competition',comp,group),('venue',ground,group)):
            by[k]=[u+v for u,v in zip(by[k],x['all'])]
    def rate(t):
        n,r,d,b,w=t
        return [n,r,d,b,w,(b+.5)/(n+1)]
    name=pid
    if rows:
        import world
        key=db.execute('select p.game from people32 p join games32 g using(game) where p.pid=? and p.role=? and g.last<? order by g.last desc limit 1',(pid,role,day)).fetchone()
        people=world.raw(key[0])['info']['registry']['people']
        name=next((k for k,v in people.items() if v==pid),pid)
    return dict(id=pid,name=name,role=role,cut=day,games=len(rows),
                rows=[[*k,*rate(t)]for k,t in sorted(totals.items())][:600],
                context=[[*k,*rate(t)]for k,t in sorted(by.items())][:150])
def report(data):
    state=short(data)
    try:
        evidence=facts(data,time.time())
        with closing(cp.connect(data,True))as c:
            c.execute('begin')
            counts={r[0]:list(r[1:])for r in c.execute('select competition,count(*),sum(n) from games32 group by competition')}
            players=c.execute('select count(distinct pid) from people32').fetchone()[0]
            samples=[list(r)for r in c.execute("select pid,role,count(*) as n from people32 group by pid,role order by n desc,pid limit 15")]
            formats=[list(r)for r in c.execute('select cohort,scope,count(*),sum(n),sum(eligible) from games32 group by cohort,scope order by cohort,scope')]
            return dict(state=state,study=study32.current(c),facts=evidence,permissions=SOURCES,
                samples=samples,players=players,formats=formats,version_count=c.execute('select count(*) from runs32').fetchone()[0],
                coverage=[[n,*counts.get(n,[0,0])] for n in LEAGUES])
    except Exception as err:return dict(state=state,error=type(err).__name__)
