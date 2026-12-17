"""Rolling historical six-vote blend. Daily sufficient statistics, weekly and adverse-drift fits.
Only the authorized archive. The live evidence gate is independent. No production promotion."""
from collections import defaultdict
from contextlib import closing
from pathlib import Path
from datetime import date
import math,time,sqlite3,itertools,statistics
import archive29 as ar,features29 as f,six29 as sx,train29 as tr,study30,world,make_data
def initial(v):
    return dict(version=v,through='2025-12-31',last=None,weights=None,n=0,games=0,agram=[[0.]*6 for _ in range(6)],rhs=[0.]*6,cycles=[],daily=[],pending=0,signature='')
def stats():
    return [0,0.,0.,0.,0.]
def score(row,y,x,q):
    row[0]+=1;row[1]+=(x-y)**2;row[2]+=(q-y)**2
    row[3]-=math.log(x if y else 1-x);row[4]-=math.log(q if y else 1-q)
def digest(value):return ar.digest(ar.pack(value))
def connect(data,read=False):
    path=data/'cycle31.db'
    if path.is_symlink() or path.is_junction() or path.exists() and path.stat().st_nlink!=1:raise ValueError('Cycle path')
    c=sqlite3.connect(path.as_uri()+'?mode=ro' if read else str(path),uri=read,timeout=3)
    if not read:c.execute('create table if not exists state(k text primary key,v blob)')
    return c
def periodic(rec,day):
    last=date.fromisoformat(rec['last'] or '2025-12-31')
    recent=[(t[2]-t[1])/t[0] for d,t in rec['daily'][-14:] if d>str(last) and t[0]]
    drift=len(recent)>=7 and statistics.mean(recent)>3.29*statistics.stdev(recent)/math.sqrt(len(recent))
    if rec['pending']<12 or rec['n']<3000 or not drift and (date.fromisoformat(day)-last).days<7:return
    weights=tr.mixture(rec['agram'],rec['rhs'])
    if not math.isclose(sum(weights),1)or min(weights)<0:raise ValueError('Unstable refit')
    rec['weights']=weights;rec['last']=day;rec['pending']=0
    rec['cycles'].append(dict(cut=day,fit=rec['n'],games=rec['games'],reason='Drift' if drift else 'Weekly',
        id=digest([rec['signature'],weights]),weights=weights,out=stats()))
def advance(data,seconds=180):
    started=time.time()
    with closing(ar.connect(data,True))as db,closing(connect(data))as c,world.database()as src,make_data.database()as pin:
        if ar.read(db,'blocked'):return False
        for group in ('T20/female','T20/male','ODI/female','ODI/male'):
            version=study30.artifact()['versions'][group]
            record=ar.read(c,group)or initial(version)
            if record.get('held') or record['version']!=version:continue
            old=record['through']
            rows=lambda end:list(map(list,db.execute("select game,sha from audited where cohort=? and day>'2025-12-31' and day=end and day<=? and excluded='' order by day,game",(group,end))))
            known=rows(old)
            if record['signature'] and digest(known)!=record['signature']:
                record['held']='Archive changed. Re-evaluation required.'
                with c:ar.save(c,group,record)
                continue
            if not db.execute("select 1 from audited where cohort=? and day>? and day=end and excluded='' limit 1",(group,old)).fetchone():continue
            model,_=sx.cached(data,version)
            for day,items in itertools.groupby(tr.stream(db,src,pin,group,old,date.today().isoformat()),key=lambda x:x[0]['day']):
                if time.time()-started>seconds:return True
                daily=stats();count=0;engine=[[0.,0.] for _ in range(6)]
                for g,info,parts in items:
                    if g['end']!=day:continue
                    known.append([g['game'],g['sha']]);count+=1
                    for state,site,b,_,_ in tr.steps(g,info,parts):
                        if state.free:continue
                        obs=state.features()
                        if obs[1] not in model['dist']:continue
                        raw,_=sx.raw(model,obs,state,site)
                        q=sx.adjust(raw,model['coeff']);y=int(b['wicket'])
                        if record['weights'] is not None:
                            base=math.sumprod(q,model['weights']);pred=math.sumprod(q,record['weights'])
                            score(daily,y,base,pred);score(record['cycles'][-1]['out'],y,base,pred)
                        for j,v in enumerate(q):
                            engine[j][0]+=(v-y)**2;engine[j][1]-=math.log(v if y else 1-v)
                            record['rhs'][j]+=v*y
                            for k in range(6):record['agram'][j][k]+=v*q[k]
                        record['n']+=1
                if not count:continue
                record['through']=day;record['signature']=digest(known)
                record['games']+=count;record['pending']+=count
                record['daily'].append([day,daily])
                totals=record.setdefault('engines',[[0.,0.] for _ in range(6)])
                for j,v in enumerate(engine):
                    for i in (0,1):totals[j][i]+=v[i]
                periodic(record,day);record['at']=time.time()
                with c:ar.save(c,group,record)
            print(group,record['n'],len(record['cycles']),flush=True)
    return False
def report(data):
    if not (data/'cycle31.db').exists():return {}
    with closing(connect(data,True)) as db:
        out={}
        for name,raw in db.execute('select k,v from state'):
            d=ar.unpack(raw);scored=[x['out'] for x in d['cycles']if x['out'][0]]
            sums=[sum(x) for x in zip(*scored)]
            out[name]={k:d.get(k)for k in ('through','version','n','games','last','cycles','at','held','weights','engines')}
            out[name].update(completed=len(scored),overall=sums)
        return out
