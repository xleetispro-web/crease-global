"""Matched checkpoint experiment. Unchanged cut dates and labels, plus interval measurement."""
import json,time,math,collections as co
import archive29 as ar,horizon38 as h,memory37 as m,prior39 as pr,lab39 as lab,cycle38 as cy
from memory37 import check
def features(c,links,pools):
    needed=co.defaultdict(set);out={}
    for parts in pools.values():
        for seq in parts:
            for x,p,y,d,game,i,j,*_ in seq:needed[game].add((i,j))
    groups=co.defaultdict(list)
    for game,(version,digest,sig,sha,part) in links.items():
        rec=dict(c.execute('select id,g,site,comp,day,game from books where version=?',(version,)).fetchone(),sig=sig)
        groups[rec['g']].append(rec)
    for group,rows in groups.items():
        for rec,meta in pr.snapshots(c,rows):
            matrix=cy.matrix(c,rec)
            frames=m.decoded(c.execute("select body,hash from books where id=?",(rec['id'],)).fetchone())
            view=cy.cached(c,rec)
            game=rec['game'];which=needed[game]
            sub=[row for row in matrix if (row[0],row[1]) in which]
            for row,v,x in pr.positions(frames,sub,meta,view):
                out[game,row[0],row[1]]=tuple(x)
    return out
def interval(cal,test,model):
    # Fixed calibration residual quantile. Empirical coverage only on correlated rolling positions.
    e=sorted(abs(r[2]-h.infer(r,*model))for r in cal)
    w=e[min(len(e),math.ceil((len(e)+1)*.9))-1]
    hits=0
    for r in test:
        p=h.infer(r,*model)
        hits+=int(max(r[7],p-w)<=r[2]<=min(r[8],p+w))
    return dict(n=len(test),hits=hits,coverage=hits/len(test),radius=w)
def run(c,k):
    if c.execute('select 1 from windows39 where id=?',(k,)).fetchone():return {18:0}
    old=c.execute('select * from horizon38 order by finished desc limit 1').fetchone()
    check(k=='windows/'+m.ident([lab.REV,old['id'],old['hash']]))
    check(ar.digest(old['model'])==old['hash'])
    orig=ar.unpack(old['model']);current=h.plan(c,h.candidates(c))
    pools,support,links=h.load(c,current)
    check(orig['links']==links)
    x=features(c,links,pools)
    arms={'global':19,**{'add_'+a:d+19 for a,d in pr.WIDTHS.items()}}
    specs={};measures={};logs={};n=0
    for name,prior in orig['models'].items():
        parts=pools[name]
        for seq in parts:
            for idx,r in enumerate(seq):
                seq[idx]=(r[0]+x.get((r[4],r[5],r[6]),(0.,)*len(pr.LABELS)),*r[1:])
        # Refit the existing arms as controls, select on validation alone.
        spec=h.candidate(name,parts,19+len(pr.LABELS),dict(h.ARMS,**arms))
        specs[name]=spec;n+=len(parts[0])
    at=time.time()
    for name,spec in specs.items():
        parts=pools[name];test=parts[-1];store=[]
        original=orig['models'][name];before=original['models'][original['selected']]
        best=spec['models'][spec['selected']]
        metrics={a:h.measure(test,name,model) for a,model in spec['models'].items()}
        rows=[(r[0],h.infer(r,*before),*r[2:])for r in test]
        # The baseline delta is relative to v20.18. Run and probability adjustments both use the original prefix.
        by=co.defaultdict(lambda:[0,0.])
        for rec,control in zip(test,rows):
            x0,_,y,day,game,i,j,*_=rec
            q=h.infer(rec,*best);p=control[1]
            diff=h.error(q,y,name)-h.error(p,y,name)
            by[day][0]+=1;by[day][1]+=diff
            store.append([game,i,j,p,q,y,diff])
        nday=len(by);delta=sum(v[1]for v in by.values())/len(test)
        se=math.sqrt(nday/(nday-1)*sum((e-t*delta)**2 for t,e in by.values()))/len(test)
        summary=dict(fit=len(parts[0]),n=len(test),prior=original['selected'],selected=spec['selected'],
            arms=metrics,delta=delta,se=se,baseline=h.measure(test,name,before),updated=metrics[spec['selected']])
        if name not in h.PROB:summary['interval']=interval(parts[1],test,best)
        if name=='next':
            full=[r for r in test if r[-1]]
            summary['complete']=dict(before=h.measure(full,name,before),after=h.measure(full,name,best))
        measures[name]=summary;logs[name]=store
    blob=ar.pack(dict(frozen=at,models=specs,logs=logs,cuts=h.CUTS,source=old['hash'],count=len(x)))
    with c:
        c.execute("insert into windows39 values(?,?,?,?,?,?)",(k,old['id'],time.time(),ar.digest(blob),blob,json.dumps(measures,allow_nan=False)))
        m.event(c,'horizons39',k,positions=len(x),fits=n)
    return {18:n}
