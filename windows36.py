"""Offline checkpoint challengers. Uses the frozen prior window models and pre-ball inputs only."""
import collections as co,math,statistics as stats,time,json
from contextlib import closing
import history36 as h,deep36 as d,features29 as f,research34 as r,archive29 as ar,train29 as tr,core,world,study32 as st
CLASSES=('ball','match')
def prefix(group,n,balls,target):
    cfg=f.config(group.split('/')[0]);legal=sum(int(b['legal'])for b in balls)
    runs=sum(b['runs']for b in balls);lost=sum(int(b['wicket']) for b in balls)
    recent=balls[-12:];stage=legal/cfg[0];chase=int(n==2)
    req=min(4,(target-runs)/max(1,cfg[0]-legal))if chase else 0.
    rate=(runs-1.25*legal)/(legal+18)
    return [1.,int(group.startswith('ODI')),int(group.endswith('/female')),chase,stage,stage**2,lost/5,rate,
       sum(b['runs']-1.25 for b in recent)/16,sum(int(b['wicket'])for b in recent)/3,req,
       stage*rate,lost*rate/5,chase*stage,stage*lost/5,req*stage,req*lost/5]
def items(v,matches):
    for n,j,label,values in v['rows']:
        if not label:continue
        m=matches[n];balls=m['balls'][:j]
        x=prefix(v['group'],n,balls,m['target'])
        for k,t in values.items():
            if k in ('current_total','chase'):continue
            key=json.dumps([v['group'],n,label])
            if k in CLASSES:
                p,y=t;p0=list(p.values());y=list(p).index(y)
                if not math.isclose(sum(p0),1,abs_tol=1e-6):raise ValueError('Distribution')
                xx=x+p0
            else:
                p0,y=t[:2];xx=x+[math.log1p(p0)/4]
            yield k,[v['day'],key,xx,p0,y]
def read():
    out=co.defaultdict(lambda:[[],[],[],[]]);seen=set()
    with closing(ar.connect(core.DATA,True))as db:
        if ar.read(db,'blocked'):raise ValueError('Archive')
        sources={k:(sha,day,end,g)for k,sha,day,end,g in db.execute("select game,sha,day,end,cohort from audited where excluded=''")}
    for path in sorted((core.DATA/'windows30').glob('*.bin')):
        v=ar.unpack(path.read_bytes());k=v['game'];sha,day,end,g=sources[k]
        if k in seen or path.stem!=k or (sha,day,g)!=(v['source'],v['day'],v['group']):raise ValueError('Receipt')
        seen.add(k)
        if day<=h.CUT or end>d.CUT:continue
        fold=lambda a:0 if a<'2026-07-01' else 1 if a<'2026-09-01' else 2 if a<'2026-11-01' else 3
        if fold(day)!=fold(end):continue
        for name,row in items(v,{n:world.replay(k,n) for n in (1,2)}):out[name][fold(day)].append(row)
    return out
def base(k,par,key,p):
    if k not in CLASSES:return max(0,p+par.get(key,0.))
    v=[a**par for a in p];return [a/sum(v)for a in v]
def infer(k,t,row,scale):
    day,key,x,p,y=row
    b=base(k,t['prior'],key,p)
    if scale==0:return b
    if k in CLASSES:
        logits=[v*math.exp(max(-2,min(2,scale*math.sumprod(x,w))))for v,w in zip(b,t['beta'],strict=True)]
        return [v/sum(logits)for v in logits]
    return max(0.,b+math.sumprod(x,t['beta'][0])*scale)
def calc(k,t,subset,scale):
    s=st.Score()
    if k not in CLASSES:return dict(n=len(subset),mae=stats.fmean(abs(infer(k,t,a,scale)-a[-1])for a in subset))
    for row in subset:s.add(infer(k,t,row,scale),row[-1])
    return s.report()
def fit(k,prior,fit,cal,sel):
    cat=k in CLASSES
    if not cat:prior={json.dumps(key):x for key,x in prior}
    # Fit innovations against the original unadjusted receipts. Previous offsets are only used at inference.
    x=list(zip(*(row[2]for row in fit),strict=True))
    M=[[math.sumprod(a,b)+float(i==j)*70 for i,a in enumerate(x)]for j,b in enumerate(x)]
    t=dict(prior=prior,beta=[])
    for i in range(len(fit[0][-2])if cat else 1):
        y=[(int(v==i)-p[i]) if cat else v-p for _,_,_,p,v in fit]
        b=r.solve(M,[math.sumprod(a,y)for a in x])
        t['beta'].append([z*4 for z in b]if cat else b)
    metric='loss' if cat else 'mae'
    scale=min((0.,.5,1.),key=lambda z:calc(k,t,cal,z)[metric])
    a,b=[calc(k,t,sel,z)for z in (0.,scale)]
    if b[metric]>=a[metric] or (cat and (b['brier']>a['brier'] or b['ece']>a['ece'])):scale=0.
    t.update(scale=scale,sizes=list(map(len,(fit,cal,sel))))
    return t
def compare(k,t,rows):
    diff=co.defaultdict(lambda:[0.,0])
    for row in rows:
        day=row[0];y=row[-1]
        a,b=[infer(k,t,row,w)for w in (0.,t['scale'])]
        delta=int(b.index(max(b))==y)-int(a.index(max(a))==y) if k in CLASSES else abs(b-y)-abs(a-y)
        diff[day][0]+=delta;diff[day][1]+=1
    return dict(before=calc(k,t,rows,0.),raw=calc(k,t,rows,1.),after=calc(k,t,rows,t['scale']),
                scale=t['scale'],interval=tr.cluster(list(diff.values())),sizes=t['sizes'])
def run(params):
    groups=read()
    models={k:fit(k,params[k],*sub[:3])for k,sub in groups.items()if min(map(len,sub[:3]))>=40 and k in params}
    blob=ar.pack(dict(cut=d.CUT,model=models,schema=d.REV));ver=ar.digest(blob)
    with closing(h.connect())as c,c:
        c.execute('insert or ignore into horizons values(?,?,?)',(ver,time.time(),blob))
        c.commit()
        results={k:compare(k,t,groups[k][-1])for k,t in models.items()if groups[k][-1]}
        c.execute("insert or replace into eval36 values('windows',?,?)",(ver,json.dumps(results,allow_nan=False)))
    return dict(id=ver,results=results)

def forward(c,db):
    """Use the same reserved matches. Keep metrics sealed until the wicket study closes."""
    import windows30
    c.execute("create table if not exists nextwindows(id,game,src,sha,body,primary key(id,game))")
    row=c.execute("select id,body from horizons order by stamp limit 1").fetchone()
    if not row or ar.digest(row[1])!=row[0]:raise ValueError('Window artifact')
    ver,raw=row;t=ar.unpack(raw)
    if t['schema']!=d.REV or t['cut']!=d.CUT:raise ValueError('Schema')
    if c.execute("select 1 from eval36 where g='nextwindows' and rev=?",(ver,)).fetchone():return
    samples=co.defaultdict(list)
    for k,g,day in c.execute('select game,g,day from forward order by day,game'):
        if g not in r.GROUPS:continue
        expected=db.execute("select sha,attempts from audited where game=? and day=? and excluded='' and cohort=?",(k,day,g)).fetchone()
        if not expected or day<=d.CUT:raise ValueError('Game')
        found=c.execute('select sha,body from nextwindows where id=? and game=? and src=?',(ver,k,expected[0])).fetchone()
        if not found:
            v=windows30.evaluate(k,False)
            if v['attempts']!=expected[1]:raise ValueError('Positions')
            v.update(group=g,game=k,day=day)
            blob=ar.pack(list(items(v,{n:world.replay(k,n) for n in (1,2)})))
            found=ar.digest(blob),blob
            with c:c.execute('insert into nextwindows values(?,?,?,?,?)',(ver,k,expected[0],*found))
        if ar.digest(found[1])!=found[0]:raise ValueError('Window receipt')
        for name,z in ar.unpack(found[1]):samples[name].append(z)
    if c.execute('select count(*) from forward').fetchone()[0]==75:
        report={k:compare(k,t['model'][k],rows) for k,rows in samples.items() if k in t['model'] and rows}
        with c:c.execute("insert into eval36 values('nextwindows',?,?)",(ver,json.dumps(report,allow_nan=False)))
