"""One prespecified calibration experiment. Held-out outcomes do not select a production model."""
import math,statistics,time
from collections import defaultdict
from contextlib import closing
import core,world,archive29 as ar,make_data,train29 as tr,six29 as sx,features29 as f,engine_rules as er,proof30
def transformed(row,b):
    weights=[max(v,1e-12)**b for v in row[:7]]
    total=sum(weights)
    return [v/total for v in weights]
def temp(m,db):
    cases=[]
    for blob,digest in db.execute('select data,hash from shards where cohort=? and cut=?',(m['group'],m['through'])):
        if ar.digest(blob)!=digest:raise ValueError('Source revision')
        for name,c in ar.unpack(blob)[6].items():
            cells=name.split('/')
            if len(cells)!=9 or cells[-1]!='0' or cells[0] not in m['dist']:continue
            logs=[math.log(max(x,1e-12)) for x in sx.run_rates(m,cells[0],'/'.join(cells[:5]),name)[1][:7]]
            cases.append((logs,sum(c[:7]),math.sumprod(logs,c[:7])))
    if sum(n for _,n,_ in cases)!=m['calibration']:raise ValueError('Inconsistent calibration set')
    b=1.
    for _ in range(10):
        g=100*(b-1);h=100.
        for logs,n,sy in cases:
            w=[math.exp(b*v) for v in logs];d=sum(w);mu=math.sumprod(w,logs)/d
            g+=n*mu-sy;h+=n*sum(k*(v-mu)**2 for k,v in zip(w,logs))/d
        b=min(2.,max(.5,b-g/h))
        if abs(g/h)<1e-8:break
    return b
def candidates(m,site,base):
    return [base]+[sx.rate(m['context'],k,base,400) for k in site]+([base] if len(site)==3 else [])
def fit(m,src):
    # Preserve the phase prior as a candidate. Do not assign any minimum feature share.
    gram=[[0.]*6 for _ in range(6)];rhs=[0.]*6
    n=0
    for g,info,innings in src:
        for s,site,ball,j,limits in tr.steps(g,info,innings):
            if s.free:continue
            ph=s.features()[1]
            if ph not in m['dist']:continue
            base=sx.rate(m['six'],ph,m['rate'],200)
            v=candidates(m,site,base);n+=1
            for i,x in enumerate(v):
                rhs[i]+=x*ball['wicket']
                for k,p in enumerate(v):gram[i][k]+=x*p
    if n!=m['calibration']:raise ValueError('Support mismatch')
    return tr.mixture(gram,rhs,omit=5)[:5]
def start(data):
    t=time.time()
    with closing(ar.connect(data,True)) as db,world.database() as w,make_data.database() as pin:
        for group,v,b,r in db.execute("select cohort,version,data,report from models where fold='2025-12-31' order by trained"):
            out=data/'proof30'/(v+'.cal')
            if out.exists():continue
            if ar.digest(b)!=v:raise ValueError('Model hash')
            m=ar.unpack(b);coef=temp(m,db)
            weights=fit(m,tr.stream(db,w,pin,group,m['fit_end'],m['through']))
            old=tr.Score();new=tr.Score();curve=[[0,0.,0,0.] for _ in range(20)]
            hist=defaultdict(lambda:[0]+[0.]*4)
            loss=br=0.
            for g,info,innings in tr.stream(db,w,pin,group,m['through'],'2026-12-31'):
                z=hist[g['day']]
                for s,site,ball,j,limits in tr.steps(g,info,innings):
                    if s.free:continue
                    _,ph,_,mom,sit=s.features()
                    if ph not in m['dist']:continue
                    base=sx.rate(m['six'],ph,m['rate'],200)
                    vals=candidates(m,site,base)
                    a,beta=m['coeff'][4]
                    p=er.sigmoid(a+beta*er.logit(sum(vals[1:1+len(site)])/len(site)))
                    q=math.sumprod(weights,vals)
                    y=ball['wicket'];old.add(p,y);new.add(q,y)
                    z[0]+=1;z[1]+=(q-y)**2-(p-y)**2;z[2]+=math.log((p if y else 1-p)/(q if y else 1-q))
                    raw=sx.run_rates(m,ph,mom,sit)[1][:7]
                    adj=transformed(raw,coef);k=f.RUN.get(ball['runs'],6);top=max(range(7),key=adj.__getitem__)
                    proof30.track(curve,adj[top],int(k==top))
                    b1=1-2*adj[k]+math.sumprod(adj,adj);br+=b1;loss-=math.log(adj[k])
                    z[3]+=b1-(1-2*raw[k]+math.sumprod(raw,raw));z[4]+=math.log(max(raw[k],1e-12)/adj[k])
            report=ar.unpack(r)
            if abs(report['scores']['Context']['brier']-old.result()['brier'])>1e-10:raise ValueError('Different current model')
            result=dict(group=group,version=v,exponent=coef,weights=weights,previous=old.result(),candidate=new.result(),
                brier=br/new.n,logloss=loss/new.n,curve=curve,days=hist)
            tmp=out.with_suffix('.tmp');tmp.write_bytes(ar.pack(result));tmp.replace(out)
            print(group,new.n,round(time.time()-t,1),flush=True)
