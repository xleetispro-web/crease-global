"""Staging only, run with an isolated app as cwd. No vendor, distribution or ledger writes."""
from pathlib import Path
from contextlib import closing
import os, sys, math, sqlite3, json, time

def pacing():
    import major_schedule as plan, efficiency53 as policy
    # Paired quiet-window comparison using the same complete calendar; no matches before hour 6.
    def sample(use53):
        with closing(sqlite3.connect(':memory:')) as db:
            # Share production DDL, including renewal and timestamped endpoint limits.
            import major_http
            major_http.init(db)
            db.executemany("insert into major_fixtures(status,start,received,summary) values('Upcoming',?,0,?)",
                    [(t,json.dumps(dict(format='T20'))) for t in (21600,22200,22800)])
            at=0;trace=[]
            while at<21600:
                db.execute("insert into major_calls(kind,resource,n,http)values('sync','livescores',0,200)")
                state=dict(remaining=1200-len(trace)-1,reset=86400,detail=dict(gap=1,windows={'hour':1200}))
                period,other,idle,span=plan.calendar_plan(db,state,at)
                active=at>=21600-300
                interval=period if active else idle
                if not active:
                    if use53:interval=policy.empty_floor(db,at,interval,state['remaining'],False)
                    interval=plan.next_start(db,at,at+interval,period)-at
                trace.append([at,interval]);at+=interval
            return dict(polls=len(trace),trace=trace,firstDueAtOrAfterStart=at)
    return dict(scope='Synthetic schedule, six hours before 3 T20 fixtures with fresh calendar; no HTTP or jitter',
            baseline=sample(False),candidate=sample(True),onePage=policy.window(1200),twoPage=policy.window(1200,pages=2),
            reserveAssumption='96 other requests, 8% of 1200; one or two bulk pages at each tick.')

def reviewers():
    import review17
    result=[]
    for name in ('early','late','pitch'):
        a=review17.replay(None,name)
        assert review17.digest({k:v for k,v in a.items() if k!='seal'})==a['seal']
        engines=[{k:b.get(k) for k in ('name','status','wicket','weight')} for b in a['proof']['engines']]
        weighted=math.fsum(z['wicket']*z['weight'] for z in engines)
        assert len(engines)==5 and abs(1-sum(z['weight'] for z in engines))<1e-8
        reasons=a['limitations']+[k+' · '+str(v['warning']) for k,v in a['rows'].items() if v.get('warning')]
        result.append(dict(case=name,legal=a['state']['legal'],receiptIntact=True,engines=engines,
            weightedBeforeCalibration=weighted,selectedWicket=a['proof']['selected']['wicket'],
            calculation=a['calculation_sha256'],warning=reasons,review=a['review_status'],independent=a['independent'],timing=a['local_ms']))
    return result

if __name__=='__main__':
    if os.environ.get('CREASE_OFFLINE')!='1' or (Path.cwd()/'private'/'manager35'/'pair.dpapi').exists():
        raise SystemExit('Use an offline, unpaired staging app only')
    sys.path.insert(0,os.getcwd())
    data={'historical':reviewers()}
    if Path('efficiency53.py').exists():data['schedule']=pacing()
    print(json.dumps(data,indent=2))
