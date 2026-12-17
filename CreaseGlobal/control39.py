"""Owner-only observability. All shared work is billed to physical lanes once."""
import time,math,json,datetime as dt,sqlite3,collections as co
from contextlib import closing
import core,network39 as net,memory37 as m,prior39 as pr,archive29 as ar
from memory37 import check
# Columns refer to one specific measured design. Old inputs continue to run in v20.18.
COLS={6:[6,7,8,9,14,15],7:[31],8:[29,30],9:[29],10:[28],11:[16,17,18],13:[19,20,21],
      14:list(range(2,16)),16:[22,23,24,25],18:[26,27]}
ARMS={14:('A','D'),6:('B','C'),11:('D','pressure'),13:('pressure','partnership'),16:('partnership','state'),18:('state','E')}
UNITS={7:'facts',8:'venue days',9:'forecast spreads',10:'facts',15:'facts',17:'error groups',18:'fit positions across targets'}
def delta(v):
    n=sum(x[0]for x in v.values())
    if not n:return None
    avg=sum(x[1]for x in v.values())/n;k=len(v);width=None
    if k>1:width=1.96*math.sqrt(k/(k-1)*sum((x[1]-avg*x[0])**2 for x in v.values()))/n
    return [n,avg,width]
def models(c):
    out=[];support=[0]*len(pr.LABELS)
    weights=co.Counter();loss=co.Counter();n=0
    effects=co.defaultdict(lambda:co.defaultdict(lambda:[0,0.]))
    selected={}
    for job in c.execute("""select id,g,queued,frozen,finished,sha,result,decision from experiment39 order by queued desc limit 60"""):
        group=job['g'];info=json.loads(job['result']or'{}')
        out.append(dict(group=group,job=job['id'][:12],queued=job['queued'],sha=job['sha'],frozen=job['frozen'],
               finished=job['finished'],decision=job['decision'],fit=info.get('fit'),parts=info.get('parts'),mask=info.get('mask'),
               old=info.get('metrics',{}).get('base',[]),new=info.get('metrics',{}).get('selected',[])))
        if not info or group in selected:continue
        selected[group]=True
        support=[sum(z)for z in zip(support,info['active'],strict=True)]
        names=['base',*pr.WIDTHS,'selected']
        for i,(a,b)in {**ARMS,0:('base','selected')}.items():
            for day,vals in info['days'].items():
                v=effects[i][day];v[0]+=vals[0]
                v[1]+=vals[names.index(b)]-(vals[names.index(a)] if a!='base' else 0.)
        for i in range(7):
            for tag in ('base','selected'):
                v=info['metrics'][tag][i]
                weights[i,tag]+=v['n']*v['brier'];loss[i,tag]+=v['n']*v['loss']
        n+=info['parts'][3]
    means=[[weights[i,t]/n for t in ('base','selected')]+[loss[i,t]/n for t in ('base','selected')]for i in range(7)] if n else []
    return dict(jobs=out,positions=n,metrics=means,columns=pr.LABELS,active=support,paired={i:delta(v)for i,v in effects.items()})
def refresh(c):
    # Cache sufficient per-column counts only. No training credit for queue acknowledgements.
    totals=models(c)
    for i in range(1,19):
        n=sum(totals['active'][k]for k in COLS.get(i,()))
        c.execute('update worker39 set training=? where i=?',(n,i))
def lookup(q):
    check(set(q)<=set('op league format site season pid other day clock'.split()) and
        all(type(x)is str and len(x)<=200 and not any(ord(t)<32 for t in x)for x in q.values()))
    with closing(m.open_db(True))as c:
        c.execute('begin')
        if 'pid'in q:
            import signals39
            check(q.get('day')and q.get('format'))
            return signals39.report(c,q['pid'],q.get('other')or None,q['day'],q['format'],
                  float(q['clock'])if q.get('clock')else None,q.get('league')or None)
        import league39
        view=league39.report(c,q);group=view['selected']['format'];league=view['selected']['league']
        rec=c.execute("select result from experiment39 where g=? and finished is not null order by finished desc limit 1",(group,)).fetchone()
        if rec:
            a=json.loads(rec[0])['leagues'].get(league)
            if a:view['paired']=[a[0],*[v/a[0]for v in a[1:]]]
        return view
def details(c):
    master=m.state(c,'master39',{})
    now=time.time();age=now-master.get('at',0);master.update(age=age,stale=age>540)
    tally=models(c)
    queues=[dict(r)for r in c.execute("""select lane,state,count(*) n,sum(tries) retries,min(next) due,min(started) oldest,
       max(error) error from queue39 group by lane,state""")]
    workers=[]
    for r in c.execute('select * from worker39 order by i'):
        d=dict(r);i=r['i'];lanes=[k for k,v in net.LANES.items()if i in v];q=[v for v in queues if v['lane']in lanes]
        d['pending']=sum(x['n']for x in q if x['state']in ('Ready','Retry','Running'))
        d['dead']=sum(x['n']for x in q if x['state']=='Dead')
        d['retries']=sum(x['retries']for x in q)
        d['lanes']=lanes;d['units']=UNITS.get(i,'attempts');d['fields']=[pr.LABELS[k]for k in COLS.get(i,())]
        d['effect']=tally['paired'].get(i)
        if any(x['state']=='Running'for x in q):d['status']='Running'
        if master['stale']:d['status']='Stalled or offline'
        elif d['dead']:d['status']='Dead letters'
        elif any(x['state']=='Retry' for x in q):d['status']='Retry scheduled'
        workers.append(d)
    grants=[]
    for r in c.execute('select source,stamp,rights,until from permits order by stamp desc'):
        a=json.loads(r['rights']);grants.append([r['source'],r['stamp'],bool(a.get('retain')),
               a.get('train',a.get('training','No permanent grant')),r['until']])
    windows={}
    for row in c.execute('select report from windows39 order by stamp desc limit 1'):
        for name,r in json.loads(row[0]).items():
            metric='mae'if 'mae'in r['baseline']else 'brier'
            windows[name]=[r['fit'],r['n'],metric,r['baseline'][metric],r['updated'][metric],r['selected'],
                  r.get('interval',{}).get('coverage'),r['arms']['add_D'][metric]-r['arms']['add_A'][metric]]
    failed=[list(v)for v in c.execute('select lane,substr(k,1,12),tries,error,at from dead39 order by at desc limit 16')]
    prior=c.execute('select summary from faults39 order by stamp desc limit 1').fetchone()
    return dict(master=master,workers=workers,queue=queues,dead=failed,permissions=grants,windows=windows,
        study=tally,latest=list(c.execute("select count(*),max(stamp) from league_trends39").fetchone()),
        probes=json.loads(prior[0])['probes'] if prior else [],watch=list(map(list,c.execute('select stamp,state from forward39'))),
        alerts=list(map(list,c.execute("select reason,count(*) from pending group by reason"))))
def report():
    if not (core.DATA/'memory37.db').exists():return {}
    with closing(m.open_db(True))as c:
        c.execute('begin')
        if c.execute("select 1 from sqlite_master where name='experiment39'").fetchone():return details(c)
    return {}
