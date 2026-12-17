"""Attach a separate research vote to the pre-existing, permission-gated issue. No customer weighting."""
import time,math,json,collections as co
from contextlib import closing
import memory37 as m,prior39 as pr,lab39 as lab,archive29 as ar,research34 as r,engine_rules as er,core
from functools import lru_cache
@lru_cache(maxsize=96)
def lookup(path,rev,now,g,day,comp,inning,site,season):
    m.check(path==str(core.DATA))
    with closing(m.open_db(True))as c:
        c.execute('pragma busy_timeout=35')
        c.execute('begin')
        m.check(c.execute('select max(id) from revisions').fetchone()[0]==rev)
        sums={}
        for v in c.execute("""select p.inning,l.league,l.site,l.season,p.attempts,p.runs,p.wickets,p.boundaries,p.dots
          from league39 l join phases39 p on p.id=l.id join current37 a on a.id=+l.id
          where l.g=? and l.league=? and l.eligible and l.end<? and l.stamp<=? and p.inning=? and p.phase='all' and p.finished""",
           (g,comp,day,now,inning)):pr.update(sums,v)
        if not sums:return
        # The parent format baseline must include other competitions as in retrospective training.
        glob=c.execute("""select sum(attempts),sum(runs),sum(wickets),sum(boundaries),sum(dots)
            from league39 l join phases39 p on p.id=l.id join current37 a on a.id=+l.id
            where l.g=? and l.eligible and l.end<? and l.stamp<=? and p.inning=? and p.phase='all' and p.finished""",(g,day,now,inning)).fetchone()
        sums[inning]=list(glob)
        return pr.prior(sums,inning,comp,site,season)

def shadow(match,balls,s,obs,old,tm,now):
    if not tm:return
    g=tm['group'];day=tm['day'];comp=match.get('competition')
    if not comp or not old or not tm or not (core.DATA/'memory37.db').is_file():return
    with closing(m.open_db(True))as c:
        c.execute('pragma busy_timeout=40')
        job=c.execute("""select id,sha,artifact,frozen,finished from experiment39
          where ref=? and finished<=? and not exists(select 1 from forward39 v where v.job=experiment39.id and v.state='Rollback')
          order by finished desc limit 1""",(tm['version'],now)).fetchone()
        if not job:return
        m.check(ar.digest(job['artifact'])==job['sha'])
        model=ar.unpack(job['artifact'])
        m.check(model['rev']==lab.REV and model['cut']<day and model['schema']==pr.LABELS)
        # Exact competition and season evidence only. Never infer a season by year or approximate name.
        season=match.get('season')
        season=str(season)if type(season)in (str,int)else None
        rev=c.execute('select max(id) from revisions').fetchone()[0]
        head=c.execute('select max(stamp) from league39').fetchone()[0]
        if not head or head>now:return
        profile=lookup(str(core.DATA),rev,head,g,day,comp,s.i,m.ground(match.get('venue')),season)
        if not profile:return
        parent=c.execute('select artifact,hash from jobs38 where id=?',(tm['version'],)).fetchone()
        m.check(ar.digest(parent[0])==parent[1])
        coeff=ar.unpack(parent[0])['weights'][-1]
    a,_,z=s.pair;prefix=pr.Prefix()
    for b in balls:prefix.add(b.get('batter_id'),b.get('bowler_id'),b['runs'],b['bat'],b['wicket'],b['legal'])
    view=tm['features'];q=old['control']
    x=prefix.vector(profile,a,z,old['_vector'],q,view,0)
    logits=[b+math.sumprod(w,view)for b,w in zip(old['_raw'],coeff,strict=True)]
    full=lab.probability(model['arms']['E'],x,logits)
    w=tm['weights'];p=lab.custom(tm['p'],full,model['mask'],w)
    vote=dict(version=job['id'],trained=job['finished'],cut=model['cut'],day=day,built=time.time(),weight=0,state=tm['state'],
         p=p[:6],weights=w,blend=p[6],group=g,reference=tm['version'],available=max(tm['available'],job['finished']),
         snapshot=m.ident([x,tm['snapshot'],job['sha']]),phase=obs[1],applied=model['mask'])
    try:
        import forward42
        if forward42.authorized(now):
            vote['ablation42']=forward42.measure(model['arms']['E'],x,logits,w)
    except Exception as exc:vote['held42']=type(exc).__name__
    m.check(r.valid(vote,vote['state'],vote['built']))
    return vote
def verify(rows,now):
    import loop29,study32
    with closing(m.open_db())as c:
        for job,data in rows.items():
            info=c.execute('select finished,decision from experiment39 where id=?',(job,)).fetchone()
            if not info or not info[0]:continue
            prior=c.execute('select stamp,state from forward39 where job=?',(job,)).fetchone()
            if prior and prior[1]=='Rollback':continue
            watch=bool(prior and prior[1]=='Qualified for review')
            test=[row for row in data if row[6]>(prior[0]if watch else info[0])]
            if not test:continue
            gate=loop29.decision([row[:6]for row in test],watch)
            metrics=[study32.Score()for _ in range(8)]
            for row in test:
                for score,p in zip(metrics,row[7]+[row[2],row[3]],strict=True):score.add(p,row[5])
            results=[s.report()for s in metrics]
            state=gate['action']
            if watch and state!='Rollback':continue
            if state=='Promote research model':
                state='Qualified for review'if info[1]=='Hold for independent review' and results[-2]['ece']<=results[-1]['ece']else 'Hold'
            with c:c.execute('insert or replace into forward39 values(?,?,?,?)',(job,now,state,json.dumps(dict(gate=gate,metrics=results))))
