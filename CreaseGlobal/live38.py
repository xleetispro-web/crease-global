"""Low-latency temporal shadow. Warm one requested format in the offline worker.
Live record retention and outcome comparison use the existing pre-outcome journal and its grant.
"""
import json,time,datetime as dt,math,collections as co,sqlite3
from contextlib import closing
from functools import lru_cache
import core,memory37 as m,archive29 as ar,timeline38 as tl,adjust38 as ad,research34 as r
from memory37 import check
def init(c):
    c.executescript("""
      create table if not exists warm38(g primary key,day,rev,at,sha,body);
      create table if not exists ask38(g primary key,day,at);
      create table if not exists watch38(job primary key,stamp,state,metrics);
    """)
def warm(c,stop):
    init(c)
    row=c.execute("select g,day from ask38 order by at limit 1").fetchone()
    if not row:return
    g,day=row;key=tl.ordinal(day)
    if abs(key-dt.datetime.now(dt.timezone.utc).date().toordinal())>3:
        with c:c.execute('delete from ask38 where g=?',(g,))
        return
    check(c.execute("select 1 from jobs38 where g=? and stage='complete'",(g,)).fetchone())
    rev=c.execute("select max(id) from revisions").fetchone()[0]
    roll=tl.Rolling(set());players=set()
    for i,v in enumerate(c.execute("""select b.* from books b join current37 a on a.id=+b.id
      where b.provider='Cricsheet' and b.g=? and b.end<? order by b.end,b.game""",(g,day))):
        if i%75==0 and stop():return
        roll.add(v)
    players={pid for pid,k in roll.roles}
    view=roll.view(dict(site=None,day=day,comp=None),players,[],[],tl.evidence(c,day,tl.before(day)))
    mu=roll.rate('all')
    view.update(mu=mu,competitions={k:20*(roll.rate(k)-mu)for k in roll.sums if isinstance(k,str)},
                locations={site+'/'+str(i):tl.venuevec(seq,key,tl.back(day,24),int(day[5:7]))for (site,i),seq in roll.sites.items()if site})
    blob=ar.pack(view)
    with c:
        c.execute("insert or replace into warm38 values(?,?,?,?,?,?)",(g,day,rev,time.time(),ar.digest(blob),blob))
        c.execute('delete from ask38 where g=? and day=?',(g,day))
        m.event(c,'ready for shadow',g,day=day,players=len(players))
@lru_cache(maxsize=3)
def cached(path,g,digest):
    check(path==str(core.DATA))
    with closing(m.open_db(True))as c:
        v=c.execute("select body from warm38 where g=? and sha=?",(g,digest)).fetchone()
        check(v and ar.digest(v[0])==digest)
        return ar.unpack(v[0])
@lru_cache(maxsize=1024)
def pair(path,rev,a,z,g,day,mu):
    check(path==str(core.DATA))
    by=co.defaultdict(lambda:[0,0,0,0])
    if a and z:
        with closing(m.open_db(True))as c:
            for obs in m.matchup(c,a,z,g,day):
                row=by[obs['end']];row[0]+=1;row[1]+=int(obs['dismissal']in m.CREDIT and obs['player_out']==a);row[2]+=obs['bat']
    return tl.pairvec([(tl.ordinal(k),*v)for k,v in by.items()],tl.back(day,24),mu)
def shadow(g,day,s,obs,match,balls,t,old,state,now):
    if not old or day<=t['cut'] or abs(tl.ordinal(day)-dt.datetime.now(dt.timezone.utc).date().toordinal())>3:return
    with closing(m.open_db(True))as c:
        c.execute('pragma busy_timeout=35')
        job=c.execute("""select *from jobs38 where ref=? and stage='complete' and ready<=?
         and not exists(select 1 from watch38 w where w.job=jobs38.id and w.state='Rollback') order by ready desc limit 1""",
         (old['version'],now)).fetchone()
        if not job:return
        current=c.execute("select max(id) from revisions").fetchone()[0]
        warm=c.execute('select sha,at from warm38 where g=? and day=? and rev=? and at<=?',(g,day,current,now)).fetchone()
        if not warm:
            if not c.execute('select 1 from ask38 where g=? and day=?',(g,day)).fetchone():
                with closing(sqlite3.connect(core.DATA/'memory37.db',timeout=.03))as writer,writer:
                    writer.execute('insert or replace into ask38 values(?,?,?)',(g,day,now))
            return
        check(ar.digest(job['artifact'])==job['hash']);art=ar.unpack(job['artifact'])
        site=m.ground(match.get('venue'));comp=match.get('competition')
        base=cached(str(core.DATA),g,warm[0]);a,_,z=s.pair
        duel=pair(str(core.DATA),current,a,z,g,day,base['mu'])
        view=dict(base,comp=base['competitions'].get(comp,0.),duels={(a or '')+'/'+(z or ''):duel},
          ground={str(s.i):base['locations'].get((site or '')+'/'+str(s.i),[0.]*4)})
        q=old['control'];ph=obs[1];raw=old['_raw'];x=old['_vector']
        v=tl.vector(view,a,z,s.i,x,q)
        full=list(ad.predicted(old['p'],raw,v,art))[-1]
        new=ad.final(old['p'],full,ph,art);weights=art['mixture'].get(ph,art['mixture']['all'])
        vote=dict(version=job['id'],trained=job['ready'],cut=t['cut'],day=day,built=time.time(),weight=0,state=state,p=new[:6],
           weights=weights,blend=new[6],group=g,reference=old['version'],snapshot=warm[0],available=warm[1],features=v,phase=ph)
        check(r.valid(vote,state,vote['built']))
        return vote
def verify(rows,now):
    if not (core.DATA/'memory37.db').is_file():return
    import loop29,study32
    with closing(m.open_db())as c:
        init(c)
        for job,data in rows.items():
            info=c.execute('select ready,decision from jobs38 where id=? and stage="complete"',(job,)).fetchone()
            if not info:continue
            prev=c.execute('select state,stamp from watch38 where job=?',(job,)).fetchone()
            if prev and prev[0]=='Rollback':continue
            watch=bool(prev and prev[0]=='Qualified for review')
            test=[v for v in data if v[6]>(prev[1]if watch else info[0])]
            if not test:continue
            verdict=loop29.decision([v[:6]for v in test],watch)
            scores=[study32.Score()for _ in range(8)]
            for v in test:
                for score,p in zip(scores,v[7]+[v[2],v[3]],strict=True):score.add(p,v[5])
            metrics=[s.report()for s in scores]
            state=verdict['action']
            if watch and state!='Rollback':continue
            if state=='Promote research model':
                state='Qualified for review'if info[1]=='Hold for prospective evidence' and metrics[-2]['ece']<=metrics[-1]['ece']else 'Hold'
            with c:c.execute('insert or replace into watch38 values(?,?,?,?)',(job,now,state,json.dumps(dict(gate=verdict,scores=metrics))))
