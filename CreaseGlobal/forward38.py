"""Chronological release gates and the 72-hour evidence review. Local memory only."""
from contextlib import closing
import time,datetime as dt,collections as co,json,statistics,math,os,sqlite3
import core,timeline38 as tl,memory37 as m
def gate(c):
    import deep36,history36,evolution35
    # Reserve the entire arrival stream for the exact cohorts eligible for the sealed study.
    # An open group can use dated history up to its last completed benchmark.
    if not (core.DATA/'deep36.db').is_file():return False
    with closing(history36.connect(True))as d:
        row=d.execute('select stamp,decision from seal where rev=?',(deep36.REV,)).fetchone()
        if not row or row[1]=='Revision hold':return False
        results={k[0]for k in d.execute('select g from eval36 where rev=?',(deep36.REV,))}
        pending=d.execute('select count(*)from forward').fetchone()[0]
    if 'combined' not in results:return False
    finished=row[1]=='Frozen for independent review' and pending==75 and 'forward' in results
    protected=set() if finished else set(evolution35.GROUPS)
    cursor=c.execute('select coalesce(max(id),0)from revisions').fetchone()[0]
    initial=m.state(c,'installed38')
    if initial is None:
        initial=cursor
        with c:m.store(c,'installed38',cursor)
    # Never migrate an active reference solely because a clock tick elapsed. New independent
    # game versions after installation must support a new training question.
    fresh={}
    for g,k,dates,n in c.execute("""select b.g,count(*),count(distinct b.day),sum(n)
      from revisions r join books b on b.id=r.after join current37 a on a.id=b.id
      where r.id>? and b.provider='Cricsheet' and b.end<=? group by b.g""",
      (initial,dt.date.today().isoformat())):
        if k>=5 and dates>=3 and n>=1000:fresh[g]=k
    with c:m.store(c,'gate38',dict(through=deep36.CUT,reserved=sorted(protected),fresh=fresh,
        pending=pending,closed=finished,asof=row[0],status=row[1]))
    today=dt.datetime.now(dt.timezone.utc).date().isoformat()
    def admit(g,end):
        if end>=today:return False
        if end<='2026-10-31':return True
        if g in protected and end>deep36.CUT:return False
        return g in fresh or finished
    return admit
def screen(c):
    prior=m.state(c,'review38')
    if prior and time.time()-prior['at']<72*3600:return
    cursor=c.execute("select coalesce(max(id),0) from revisions").fetchone()[0]
    old=m.state(c,'trends38')
    if not old or old['rev']!=cursor:
        counts=co.Counter();roles=0;people=0;examples={}
        # Stream ordered by registry ID. No raw commentary, no global player array.
        import itertools
        rows=c.execute("""select p.pid,b.g,b.end,p.stats from people p cross join books b on b.id=p.id
            cross join current37 r on r.id=p.id where b.provider='Cricsheet' order by p.pid,b.g,b.end,b.game""")
        for pid,one in itertools.groupby(rows,key=lambda z:z[0]):
            people+=1
            for group,runs in itertools.groupby(one,key=lambda z:z[1]):
                bat=[];arm=[]
                for _,_,day,raw in runs:
                    a=json.loads(raw);d=tl.ordinal(day)
                    if a[0]:bat.append((d,a[0],a[5],a[2]))
                    if a[8]:arm.append((d,a[8],a[11],a[10]))
                for kind,data in (('bat',bat),('bowl',arm)):
                    if not data:continue
                    roles+=1
                    result=tl.classify(data,kind);label=result['state'];counts[label]+=1
                    if label not in ('Insufficient','Unclear'):examples.setdefault(label,[pid,group,kind])
        with c:m.store(c,'trends38',dict(rev=cursor,people=people,roles=roles,counts=dict(counts),examples=examples,updated=time.time()))
    issues=[];reviewed=0
    import archive29 as ar
    for job,h,artifact,raw in c.execute("select id,hash,artifact,report from jobs38 where stage='complete'"):
        if ar.digest(artifact)!=h:issues.append([job,'digest']);continue
        v=json.loads(raw);ref=v['scores'][0][-1];new=v['chosen'][-1]
        if new['ece']>ref['ece']:issues.append([job,'calibration'])
        if new['brier']>ref['brier']:issues.append([job,'Brier'])
        reviewed+=1
    with c:
        m.store(c,'review38',dict(at=time.time(),rev=cursor,checked=reviewed,flags=issues))
        m.event(c,'72h review','time38',models=reviewed,issues=len(issues),cursor=cursor)
