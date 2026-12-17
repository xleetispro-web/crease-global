"""Local owner projections. Only aggregates and clock receipts leave the memory store."""
from contextlib import closing
import datetime as dt,re,statistics,time,json,shutil,collections as co,math
import memory37 as m,core,timeline38 as tl
from memory37 import check
def cuts(day):
    return [('Career',0)]+[(str(n)+' months',tl.back(day,n))for n in (60,36,24,12,6,3)]+[('30 days',tl.ordinal(day)-30)]
def windows(rows,day):
    for label,start in cuts(day):yield label,[r for r in rows if r[0]>=start]
    for n in (3,5,10,20,50):yield 'Last '+str(n),rows[-n:]
def summarize(rows,day):
    def div(x,y):return round(x/y,3) if y else None
    out=[]
    for label,seq in windows(rows,day):
        k=sum(v[1]for v in seq);w=sum(v[2]for v in seq);r=sum(v[3]for v in seq)
        out.append([label,len(seq),k,w,r,div(r,k),div(w*100,k)])
    return out
def at(c,player,g,day,clock):
    # Do not back-project a replacement version when a correction arrived after the requested clock.
    return c.execute("""select p.stats,b.game,b.id,b.comp,b.end,b.ground,b.site,b.version,b.day from people p
      cross join books b on b.id=p.id where pid=? and b.g=? and b.end<? and b.received<=?
      and b.id=(select r.after from revisions r where r.game=b.game and r.stamp<=? order by r.id desc limit 1)
      order by b.end,b.game""",(player,g,day,clock,clock))
def book(c,v):return c.execute("select * from books where id=?",(v['id'],)).fetchone()
def pairdata(c,rows,pid,z,clock):
    result=[];hist=co.defaultdict(list);tech=co.Counter();last=[]
    for x in rows:
        if not c.execute('select 1 from people where pid=? and id=?',(z,x['id'])).fetchone():continue
        n=out=runs=0
        for inn,frame in enumerate(m.decoded(book(c,x)),1):
            for j,b in enumerate(frame[4],1):
                if b[0]!=pid or b[2]!=z:continue
                n+=1;out+=int(b[8] in m.CREDIT and b[9]==pid);runs+=b[4]
                last.append([x['end'],m.record(x['game'],inn,j),b[4],b[8]or '—'])
        if n:
            k=(tl.ordinal(x['end']),n,out,runs)
            result.append(k);hist[x['comp']].append(k)
    return result,hist,last[-12:]
def delta(rows,day):
    cut=tl.back(day,24)
    def group(seq):
        n=sum(row[1]for row in seq);w=sum(row[2]for row in seq)
        return [len(seq),n,w,tl.probability(n,w,prior=30)]
    old=group([v for v in rows if v[0]<cut]);new=group([v for v in rows if v[0]>=cut])
    if min(old[0],new[0])<5 or min(old[1],new[1])<60:return dict(old=old,new=new,state='Sparse direct evidence')
    z=(new[3]-old[3])/math.sqrt(sum(v[3]*(1-v[3])/(v[1]+30) for v in (old,new)))
    return dict(old=old,new=new,z=z,state='Fewer dismissals' if z<-3 else 'More dismissals' if z>3 else 'Unclear')
def profile(c,pid,z,g,day,clock,site,comp):
    rows=list(at(c,pid,g,day,clock));roles={'bat':[],'bowl':[]};byseason=co.defaultdict(lambda:[0]*6)
    tech=co.defaultdict(lambda:[0,0,0]);recent=[];ground=[];on_site=[]
    if not rows:return dict(id=pid,empty=True)
    latest=rows[-1]
    site=site or latest['site'];comp=comp or latest['comp']
    for x in rows:
        a=json.loads(x['stats']);d=tl.ordinal(x['end'])
        b=(d,a[0],a[5],a[2]);v=(d,a[8],a[11],a[10])
        if a[0]:roles['bat'].append(b)
        if a[8]:roles['bowl'].append(v)
        if x['site']==site and a[0]:on_site.append(b)
        k=byseason[x['day'][:4]]
        for i,n in enumerate([*b[1:],*v[1:]]):k[i]+=n
        tags=list(c.execute("""select * from facts where game=? and version=? and kind='commentary'
          and received<=? and coalesce(published,0)<=? and coalesce(observed,0)<=? and (pid=? or bowler=?)""",
          (x['game'],x['version'],clock,clock,clock,pid,pid)))
        if tags:
            frames=m.decoded(book(c,x))
            for row in tags:
                obs=json.loads(row['features'])
                if obs.get('conflicts'):continue
                b1=frames[row['inning']-1][4][row['j']-1]
                for tag in set(obs.get('literal',[])):
                    v=tech[x['day'][:4],'bat' if row['pid']==pid else 'bowl',tag]
                    v[0]+=1;v[1]+=b1[4];v[2]+=int(b1[8]in m.CREDIT)
    for x in rows[-3:]:
        for i,frame in enumerate(m.decoded(book(c,x)),1):
            for j,b in enumerate(frame[4],1):
                if pid in (b[0],b[2]):recent.append([x['day'],m.record(x['game'],i,j),'bat'if pid==b[0]else 'bowl',b[4],b[8]or '—'])
    report=dict(id=pid,site=site,competition=comp,day=day,clock=clock,g=g,asof=memo(c,latest['game'],day,clock),
        windows={k:summarize(seq,day)for k,seq in roles.items()},shifts={k:tl.classify(seq,k)for k,seq in roles.items()},
        at_site=summarize(on_site,day)[0],seasons=[[k,*v]for k,v in sorted(byseason.items())],
        competitions=sorted({x['comp']for x in rows if x['comp']}),sites=sorted({(x['ground'],x['site'])for x in rows if x['site']}),
        technique=[[*k,*v]for k,v in sorted(tech.items())],recent=recent[-16:])
    if z:
        ties,buckets,last=pairdata(c,rows,pid,z,clock)
        rival=[(tl.ordinal(x['end']),a[8],a[11],a[10]) for x in at(c,z,g,day,clock) if (a:=json.loads(x['stats']))[8]]
        report.update(pair=summarize(ties,day),pair_change=delta(ties,day),last=last,opponent=tl.classify(rival,'bowl'),
             competition_pair=summarize(buckets.get(comp,[]),day)[0])
    seasons=co.defaultdict(lambda:[0]*4)
    for x in c.execute("""select b.* from books b where b.site=? and b.g=? and b.end<? and b.received<=?
        and b.id=(select after from revisions r where r.game=b.game and r.stamp<=? order by r.id desc limit 1)
        order by b.end,b.game""",(site,g,day,clock,clock)):
        d=tl.ordinal(x['end'])
        for inn,frame in enumerate(m.decoded(x),1):
            _,r,n,w,_=frame;ground.append((d,n,w,r))
            t=seasons[x['day'][:4],inn];t[0]+=1;t[1]+=n;t[2]+=w;t[3]+=r
    report.update(ground=summarize(ground,day),ground_seasons=[[*k,*v]for k,v in sorted(seasons.items())])
    return report
def memo(c,game,day,clock):
    stamp=tl.clocks(c,game,day,clock)
    if stamp:stamp.pop('version')
    return stamp
def lookup(q):
    check(set(q)<=set('op pid bowler day g clock site comp term'.split())and all(type(v)is str and len(v)<=160 for v in q.values()))
    if 'term'in q:
        import players33
        with closing(players33.connect())as d:
            return dict(players=list(map(list,d.execute("""select pid,min(name),sum(games) from names33
              where instr(lower(name),lower(?))>0 or pid=? group by pid order by 3 desc limit 25""",(q['term'],q['term'])))))
    pid=q['pid'];z=q.get('bowler','');day=q['day'];g=q['g']
    for v in (pid,z or pid):check(re.fullmatch('[0-9a-f]{8}',v))
    check(z!=pid and dt.date.fromisoformat(day).isoformat()==day)
    now=time.time()
    clock=float(q['clock'])if q.get('clock')else now
    check(0<clock<=now+1 and math.isfinite(clock))
    with closing(m.open_db(True))as c:
        c.execute('begin')
        check(c.execute('select 1 from books where g=? limit 1',(g,)).fetchone())
        return profile(c,pid,z,g,day,clock,q.get('site'),q.get('comp'))
def report():
    out=dict(free=shutil.disk_usage(core.DATA).free,groups=[],weight=0)
    if not (core.DATA/'memory37.db').is_file():return out
    with closing(m.open_db(True))as c:
        c.execute('begin')
        if not c.execute("select 1 from sqlite_master where name='jobs38'").fetchone():return out
        import horizon38
        hz=horizon38.report(c)
        out['horizons']={key:[v['counts'][-1],v['selected'],v['before'].get('mae',v['before'].get('brier')),v['after'].get('mae',v['after'].get('brier'))] for key,v in hz.get('metrics',{}).items()}
        out['formats']=[v[0]for v in c.execute('select distinct g from books order by g')]
        out['review']=[list(r) for r in c.execute('select *from reviews38 order by stamp desc limit 2')]
        out['next_review']=out['review'][0][0]+259200 if out['review']else None
        out['next_check']=(m.state(c,'heartbeat')or{}).get('at',0)+180
        out['due']=m.state(c,'gate38')
        out['size']=(core.DATA/'memory37.db').stat().st_size
        out['trends']=m.state(c,'trends38')
        out['reviewStatus']=m.state(c,'review38')
        if out['reviewStatus']:out['next_review']=out['reviewStatus']['at']+259200
        out['growth']=list(map(list,c.execute("select stamp,records,games,versions,observations,features,jobs from reviews38 order by stamp desc limit 8")))
        if out['growth']:
            games,records=c.execute('select count(*),sum(n) from books join current37 using(id)').fetchone()
            versions=c.execute('select count(*) from people').fetchone()[0]
            obs=c.execute('select count(*) from facts').fetchone()[0]
            out['growth'].insert(0,[time.time(),records,games,versions,obs,c.execute("select count(*) from inputs38").fetchone()[0],c.execute("select count(*)from jobs38 where stage='complete'").fetchone()[0]])
        for row in c.execute("""select id,g,stage,ready,decision,report from jobs38 order by at desc limit 20"""):
            d=json.loads(row['report']or'{}')
            out['groups'].append(dict(g=row['g'],id=row['id'][:14],phase=row['stage'],stamp=row['ready'],decision=row['decision'],
            old=d.get('scores',[[]])[0],new=d.get('chosen',[]),compare=[s[-1]['brier']for s in d.get('scores',[])],support=d.get('support')))
    return out
