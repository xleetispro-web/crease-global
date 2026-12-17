"""Weekly opening-score challenger training using date-embargoed regular matches.
Anchored archive validation on fixed calendar years. New data roll the windows annually.
"""
from collections import defaultdict,deque
from datetime import date,datetime,timezone
from statistics import median,mean,stdev
import json,hashlib,math,time,os
from pathlib import Path
import world,science

VERSION='opening-0.3.1'
BASE=('circuit60','median30','recent15','teams')
def group(row):
    fmt=row['format']
    return ('T20I' if fmt=='T20' and row['scope']=='International' else fmt)+'/'+row['gender']
def context(r):
    i=json.loads(r['innings'])[0]
    a=i[0]
    return science.Opening(r['id'],r['date'],group(r).split('/')[0],r['gender'],r['code'],r['competition'],
        r['vid'],a,r['team2'] if r['team1']==a else r['team1'])
def features(h,x):
    vector,typical=h.features(x)
    recent=list(h.data['circuit',x.circuit])
    a=list(h.data['batting',x.batting]);b=list(h.data['fielding',x.fielding])
    tm=(science.pool(a[-12:],typical,5)+science.pool(b[-12:],typical,5))/2
    med=median(recent[-30:]) if len(recent)>=8 else typical
    last=mean(recent[-15:]) if len(recent)>=8 else typical
    form=[(science.pool(s[-5:],typical,4)-typical)/30 for s in (a,b)]
    return (*vector,*form),dict(circuit60=typical,median30=med,recent15=last,teams=tm)
def compare(a,b,days):
    # Cluster differences by calendar day. Positive means candidate is better.
    by=defaultdict(list)
    for x,y,d in zip(a,b,days,strict=True):by[d].append(x-y)
    deltas=[mean(v) for v in by.values()]
    return mean(deltas)-1.96*stdev(deltas)/math.sqrt(len(deltas)) if len(deltas)>1 else -999
def train_group(rows,year):
    fmt,gender=group(rows[0]).split('/')
    h=science.History(fmt,gender);queue=deque();samples=[];models={}
    splits=[[],[],[]]
    start=date(year-3,1,1).toordinal()
    for r in rows:
        x=context(r);day=science.ordinal(x.date)
        while queue and science.ordinal(queue[0].last_day)+2<=day:h.add(queue.popleft())
        f,base=features(h,x)
        y=json.loads(r['innings'])[0][1]
        queue.append(science.Label(x,r['end'],y))
        if day<start:
            if day+2<=start:samples.append((f,y-h.center))
            continue
        if len(samples)<100:continue
        if not models:
            models={name:science.fit(samples,range(n)) for name,n in [('ridge',7),('form',9)]}
        values={**base,**{k:science.point(f,h.center,w) for k,w in models.items()}}
        period=int(r['date'][:4])-(year-3)
        if period<0 or period>2:continue
        if day+2>date(year-2+period,1,1).toordinal():continue
        splits[period].append((x.date,values,y))
    validate,gate,test=splits
    report=dict(train=len(samples),validation=len(validate),gate=len(gate),test=len(test),method='withheld')
    if min(map(len,splits))<30:return report
    def errors(items,name):return [abs(y-v[name]) for d,v,y in items]
    def best(items,names):return min(names,key=lambda name:sum(errors(items,name)))
    champion=best(validate,BASE)
    alternative=best(validate,models)
    gate_leader=best(gate,BASE)
    lower=compare(errors(gate,gate_leader),errors(gate,alternative),[x[0] for x in gate])
    winner=alternative if lower>0 and mean(errors(gate,alternative))<mean(errors(gate,gate_leader)) else champion
    summary={k:round(mean(errors(test,k)),4) for k in (*BASE,*models)}
    strongest=min(summary[k] for k in BASE)
    loss=summary[winner]
    # The holdout is a veto, never a selector for a substitute complex model.
    allow=loss<=strongest and len(test)>=50
    report.update(method=winner if allow else 'withheld',candidate=winner,selected_baseline=champion,
        gate_lower=round(lower,4),mae=loss,baseline=strongest,all_mae=summary,
        weights=models.get(winner,{}) if allow else {})
    return report

def build(today=None):
    today=today or datetime.now(timezone.utc).date()
    year=today.year if today.month>=3 else today.year-1
    # Year is inclusive latest evaluation year.
    rows=defaultdict(list)
    with world.database() as c:
        for r in c.execute("select * from games where reason='' and end<=date(?,'-2 days') order by date,id",(str(today),)):
            if r['format'] in ('T20','ODI','Hundred','List A'):rows[group(r)].append(r)
    out={k:train_group(v,year+1) for k,v in sorted(rows.items())}
    total=sum(x['test'] for x in out.values() if 'mae' in x)
    for name,v in out.items():
        if v['method']=='withheld':continue
        h=science.History(*name.split('/'))
        for r in rows[name]:h.add(science.Label(context(r),r['end'],json.loads(r['innings'])[0][1]))
        # Sufficient statistics for each shrunk mean. Preserve only the needed circuit median.
        stats={}
        for k,values in h.data.items():
            z=list(values)
            if not z:continue
            windows={'all':[150],'circuit':[15,60],'venue':[30],'batting':[5,12,20],'fielding':[5,12,20]}[k[0]]
            part={str(n):[sum(z[-n:]),len(z[-n:])] for n in windows}
            if k[0]=='circuit' and len(z)>=8:part['med']=median(z[-30:])
            stats.setdefault(k[0],{})[k[-1]]=part
        v['context']=stats
    return dict(version=VERSION,through=str(today),validation=year-2,gate=year-1,test=year,total=total,
                groups=out,source_rows=sum(map(len,rows.values())))
def save(report,dest):
    data=json.dumps(report,indent=1,sort_keys=True,allow_nan=False).encode()
    digest=hashlib.sha256(data).hexdigest()
    path=dest.with_suffix('.pending')
    path.write_bytes(data)
    if json.loads(path.read_bytes())['version']!=VERSION:raise ValueError('Model version')
    os.replace(path,dest)
    return digest
def current(data):
    path=data/'models'/'opening.json'
    return json.loads((path if path.is_file() else world.ROOT/'opening03.json').read_bytes())
def refresh(data,today=None):
    folder=data/'models';folder.mkdir(exist_ok=True)
    report=build(today)
    if not report['total'] or not report['groups']:raise ValueError('Incomplete training set')
    for r in report['groups'].values():
        if r['method']!='withheld' and not (r['mae']<=r['baseline'] and r['test']>=50):
            raise ValueError('Model gate failed')
    sha=save(report,folder/(str(time.time_ns())+'.json'))
    import quality_learning
    review=quality_learning.cycle(data,report,time.time())
    return dict(digest=sha,through=report['through'],eligible=sum(v['method']!='withheld' for v in report['groups'].values()),evaluated=report['total'],review=review)
def projected(v,x):
    c=v['context']
    def load(kind,key):return c.get(kind,{}).get(key,{})
    def pool(row,n,prior,strength):
        total,size=row.get(str(n),(0,0))
        return (total+strength*prior)/(size+strength)
    center=science.MILESTONE[x.format]
    base=pool(load('all','all'),150,center,10)
    circ=load('circuit',x.circuit)
    typical=pool(circ,60,base,8)
    a,b=load('batting',x.batting),load('fielding',x.fielding)
    simple=dict(circuit60=typical,median30=circ.get('med',typical),
                recent15=pool(circ,15,typical,0) if 'med' in circ else typical,
                teams=(pool(a,12,typical,5)+pool(b,12,typical,5))/2)
    if v['method'] in simple:return simple[v['method']]
    scale=center/5
    vec=[1,(base-center)/scale,(typical-base)/scale,(pool(circ,15,typical,10)-typical)/scale,
        (pool(load('venue',x.venue),30,typical,8)-typical)/scale,
        (pool(a,20,typical,5)-typical)/scale,(pool(b,20,typical,5)-typical)/scale,
        (pool(a,5,typical,4)-typical)/30,(pool(b,5,typical,4)-typical)/30]
    return science.point(vec,center,{int(i):w for i,w in v['weights'].items()})
def infer(m,data):
    if m.get('target') or not m.get('date') or not m.get('gender') or not m.get('team'):return None
    report=current(data)
    if m.get('indexed') and m.get('match_id'):
        if m['date']<=report['through']:return None
        x=context(world.game(m['match_id']))
    else:
        if m['date']<report['through']:return None
        teams=m['name'].split(' vs ')
        if len(teams)!=2 or m['team'] not in teams:return None
        with world.database() as db:
            rows=db.execute('select distinct code,scope from games where competition=? and format=? and gender=? and end<?',
                (m['competition'],m['format'],m['gender'],report['through'])).fetchall()
            grounds=db.execute('select distinct vid from games where venue=? and end<?',(m['venue'],report['through'])).fetchall()
        if len(rows)!=1 or len(grounds)!=1:return None
        fmt='T20I' if m['format']=='T20' and rows[0]['scope']=='International' else m['format']
        x=science.Opening('',m['date'],fmt,m['gender'],rows[0]['code'],m['competition'],grounds[0][0],m['team'],next(t for t in teams if t!=m['team']))
    v=report['groups'].get(x.format+'/'+x.gender)
    if not v or v['method']=='withheld' or 'context' not in v:return None
    return dict(mean=round(projected(v,x),2),model=v['method'],through=report['through'],test=v['test'],mae=v['mae'])
if __name__=='__main__':
    report=build()
    print(save(report,world.ROOT/'opening03.json'))
    print([(k,r['method'],r.get('mae'),r.get('baseline')) for k,r in report['groups'].items()])
