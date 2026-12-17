"""Paired 2026 replay on identical positions. All training products are quarantined."""
import math,statistics,time,collections as co,sqlite3,json
from contextlib import closing
import engine_rules as er,features29 as f,archive29 as ar,core,corpus32 as cp
FIRST='2026-07-01';LAST='2026-09-01';END='2027-01-01'
class Score:
    def __init__(self):
        self.n=0;self.brier=self.loss=self.hit=0.;self.cal=co.defaultdict(lambda:[0.,0])
    def add(self,p,y):
        self.n+=1
        if type(p)==list:
            prob=p[y];ok=p.index(max(p))==y
            self.brier+=1-2*prob+math.sumprod(p,p)
            confidence=max(p);out=int(ok)
        else:
            prob=p if y else 1-p;ok=(p>=.5)==bool(y)
            self.brier+=(p-y)**2;confidence=p;out=y
        self.loss-=math.log(max(1e-12,prob));self.hit+=ok
        row=self.cal[int(confidence*20)];row[0]+=confidence-out;row[1]+=1
    def report(self):
        n=self.n
        if not n:return {}
        return dict(n=n,brier=self.brier/n,loss=self.loss/n,hit=self.hit/n,ece=sum(abs(x[0]) for x in self.cal.values())/n)
def zero():return [0,0.,0.]
def accumulate(t,q,y):
    t[0]+=1;t[1]+=y-q;t[2]+=q*(1-q)
def bump(q,delta):
    if not delta:return q
    return er.sigmoid(er.logit(q)+delta)
def correction(t):
    if not t or t[0]<100:return 0.
    return t[1]/(10+t[2])
def change(table,k,q):
    return bump(q,correction(table.get(k)))
def choose(values):
    if not values or values[0].n<400:return 0
    candidates=[i for i,v in enumerate(values) if v.loss<=values[0].loss and v.brier<=values[0].brier]
    return min(candidates,key=lambda i:values[i].loss)
def split(d,e):
    if e<FIRST:return 0
    if d>=FIRST and e<LAST:return 1
    if d>=LAST and e<END:return 2
    return -1
def train(db):
    started=time.time();suffix=ar.digest(("control-v2"+cp.signature(db)).encode())
    prior=db.execute('select version from runs32 where version=?',(suffix,)).fetchone()
    if prior:return False
    tables=co.defaultdict(zero);bins=co.defaultdict(list)
    cal=[[Score()for _ in range(3)] for _ in range(6)]
    metrics=[[Score(),Score(),Score(),Score()]for _ in range(6)]
    control=[[Score()for _ in range(3)] for _ in range(6)]
    medians=co.defaultdict(list);alt=co.defaultdict(lambda:[0.,0.,0.])
    phase_score=Score()
    ablate=co.defaultdict(lambda:[0.,0]);rows=[0]*3;matches=[0]*3
    days=co.defaultdict(lambda:[[0.,0]for _ in range(6)])
    classfit=co.defaultdict(lambda:[[0.,0.,0.] for _ in f.BINS])
    cats=[Score(),Score()];runs=co.defaultdict(lambda:[0,0.,0.]);calrun=co.defaultdict(lambda:[0.,0.,0])
    catcal=[Score(),Score()];picked=[0]*6;weights=(0.,.5,1.)
    for section in range(3):
        if section==2:
            picked=[choose(a)for a in cal]
            numeric=[choose(a)for a in control]
        for r in db.execute("select * from games32 where eligible>0 order by day,game"):
            if split(r['day'],r['last'])!=section:continue
            events,windows,_=ar.unpack(r['body'])
            cohort=r['cohort'];matches[section]+=1;rows[section]+=len(events)
            for n,j,phase,codes,q,y,pid in events:
                g=(cohort,phase,n);base=tables[g]
                if section==0:accumulate(base,0.,y)
                if section==2 and base[0]:phase_score.add((base[1]+1)/(base[0]+2),y)
                shift=0.
                for i,x in enumerate(q):
                    k=(g,i,codes[i])
                    if section==0:
                        accumulate(tables[k],x,y);accumulate(tables[g,i],x,y);continue
                    delta=correction(tables.get(k))
                    ctl=correction(tables.get((g,i)))
                    if section==1:
                        for h,w in enumerate(weights):
                            cal[i][h].add(bump(x,w*delta),y)
                            control[i][h].add(bump(x,w*ctl),y)
                        continue
                    val=bump(x,weights[picked[i]]*delta)
                    m=metrics[i];m[0].add(x,y);m[1].add(val,y)
                    m[2].add(change(tables,k,x),y)
                    comparator=bump(x,weights[numeric[i]]*ctl)
                    m[3].add(comparator,y)
                    diff=(val-y)**2-(comparator-y)**2
                    day=days[r['day']][i];day[0]+=diff;day[1]+=1;shift+=diff/6
                if section==2:
                    for key in [('competition',r['competition']),('phase',cohort+' '+phase),('batter',pid),('venue',r['ground'])]:
                        a=ablate[key];a[0]+=shift;a[1]+=1
            for phase,c,targets in windows:
                for kind,v in targets.items():
                    k=(cohort,phase,c,kind)
                    if kind=='ball':
                        pp=[v[0][b]for b in f.BINS];lab=f.BINS.index(v[1])
                        if section==0:
                            for j,u in enumerate(pp):accumulate(classfit[k][j],u,int(j==lab))
                            continue
                        qq=[u*math.exp(max(-3,min(3,correction(t))))for u,t in zip(pp,classfit[k])]
                        qq=[x/sum(qq)for x in qq]
                        if section==1:catcal[0].add(pp,lab);catcal[1].add(qq,lab)
                        else:cats[0].add(pp,lab);cats[1].add(qq if choose(catcal) else pp,lab)
                    else:
                        pred,actual=v[:2]
                        no_text=(cohort,phase,kind)
                        if section==0:
                            bins[k].append(actual-pred);medians[no_text].append(actual-pred);continue
                        aux=medians.get(no_text,())
                        numeric_error=abs(max(0,pred+(statistics.median(aux) if len(aux)>=30 else 0))-actual)
                        if section==1:alt[kind][0]+=numeric_error
                        else:alt[kind][1]+=numeric_error
                        sample=bins.get(k,())
                        shift=statistics.median(sample) if len(sample)>=30 else 0
                        a,b=abs(pred-actual),abs(max(0,pred+shift)-actual)
                        ca=calrun[kind]
                        if section==1:ca[0]+=a;ca[1]+=b;ca[2]+=1
                        else:
                            row=runs[kind];row[0]+=1;row[1]+=a;row[2]+=b if ca[2]>=100 and ca[1]<ca[0] else a
    if not min(rows):return False
    report=[]
    for i,name in enumerate(f.NAMES):
        before,after,full,simple=[x.report()for x in metrics[i]]
        gap=after['brier']-simple['brier'];v=[t[i][0]-gap*t[i][1]for t in days.values()]
        ci=1.96*math.sqrt(sum(x*x for x in v)*len(v)/max(1,len(v)-1))/rows[2]
        report.append(dict(name=name,before=before,after=after,full=full,control=simple,scale=weights[picked[i]],band=[gap-ci,gap+ci]))
    segments=co.defaultdict(list)
    for (kind,k),(u,n)in ablate.items():
        if k and n>=250:segments[kind].append([k,n,u/n])
    for kind,items in segments.items():
        items.sort(key=lambda x:x[2]);segments[kind]=items[:3]+items[max(3,len(items)-3):]
    obj=dict(id=suffix,at=time.time(),rows=rows,games=matches,days=len(days),scores=report,cat=[x.report() for x in cats],
        cat_used=bool(choose(catcal)),runs={k:[n,b/n,v/n,calrun[k][2]>=100 and calrun[k][1]<calrun[k][0]]for k,(n,b,v)in runs.items()},
        run_control={k:(alt[k][1]/n if calrun[k][2]>=100 and alt[k][0]<calrun[k][0] else b/n)for k,(n,b,v) in runs.items()},
        phase=phase_score.report(),segments=dict(segments),elapsed=time.time()-started,source='Score-derived narration only',weight=0)
    if ar.digest(("control-v2"+cp.signature(db)).encode())!=suffix:raise ValueError('Revision during fitting')
    with db:
        db.execute('insert into runs32 values(?,?,?,?)',(suffix,time.time(),'Historical control',ar.pack(obj)))
        db.execute("insert or replace into settings32 values('current',?)",(suffix,))
    return True
def current(db):
    r=db.execute("select metrics from runs32 where version=(select v from settings32 where k='current')").fetchone()
    return ar.unpack(r[0]) if r else {}
if __name__=='__main__':
    from pathlib import Path
    with closing(cp.connect(Path(__file__).resolve().parent.parent/'study29')) as db:
        print(train(db),current(db).get('rows'),flush=True)
