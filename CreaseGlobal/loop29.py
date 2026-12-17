"""Durable six-engine governance. Non-production stream only, independent of the published champion."""
from contextlib import closing
from collections import defaultdict,Counter
from datetime import datetime,timezone,timedelta,date
from pathlib import Path
import sqlite3,time,math,json,statistics
import archive29 as ar,core,world,features29 as f
DAY=86400
def due(data,state,now):
    if not (data/'library.db').is_file() or not (data/'provider-policy29').is_file():return False
    v=state.get('six',{})
    if v.get('status')!='OK':return now-v.get('stamp',0)>=3600
    return (v.get('build')!=31 or not (data/'six29.db').exists() or now-v['stamp']>=DAY or
        v['stamp']<state.get('archive',{}).get('stamp',0) or (v.get('pending') and now-v['stamp']>=300))

def refresh(data):
    import train29
    start=time.time()
    state=ar.scan(data,budget=480)
    if not state['complete']:return True
    with closing(ar.connect(data)) as db:
        if ar.read(db,'blocked'):return False
        done=ar.read(db,'fit')
    if not done or not done['complete']:
        train29.build(data,budget=520)
        with closing(ar.connect(data)) as db:
            if not (ar.read(db,'fit') or {}).get('complete'):return True
    import season29
    season29.compare(data)
    with closing(ar.connect(data)) as db:
        import surface29
        surface29.advance(db)
        with db:monitor(db,time.time())
        import cycles31
        if cycles31.advance(data,seconds=90):return True
        return weekly(db,start,540)

def interval(v):
    # One loss gap per independent calendar-day cluster.
    if len(v)<2:return (-math.inf,math.inf)
    width=3.29*statistics.stdev(v)/math.sqrt(len(v))
    avg=statistics.mean(v)
    return avg-width,avg+width
def decision(rows,watch=False):
    days=defaultdict(list);games=set()
    for day,game,q,champ,prior,y in rows:
        if not all(0<p<1 for p in (q,champ,prior)) or y not in (0,1):raise ValueError('Bad prospective row')
        games.add(game)
        ll=lambda v:-math.log(v if y else 1-v)
        days[day].append(((q-y)**2-(champ-y)**2,ll(q)-ll(champ),(q-y)**2-(prior-y)**2,ll(q)-ll(prior),q-y,champ-y))
    result=dict(games=len(games),n=len(rows),dates=len(days),action='Holding')
    if len(games)<75 or len(days)<30 or len(rows)<1500:return result
    bands=[interval([statistics.mean(x[i] for x in batch) for batch in days.values()]) for i in range(4)]
    result['bands']=bands
    bias=[abs(statistics.mean(x[i] for batch in days.values() for x in batch)) for i in (4,5)]
    if watch and any(lo>0 for lo,hi in bands):result['action']='Rollback'
    elif not watch and all(hi<0 for lo,hi in bands) and bias[0]<=bias[1]:result['action']='Promote research model'
    else:result['action']='Monitor' if watch else 'Retain incumbent'
    return result

def monitor(db,now):
    import live_validation as lv,integrity
    policy=lv.journal._policy(core.DATA,now)
    if not policy:
        ar.save(db,'adaptive30',dict(enabled=False,groups=[],reason='No active paired training grant'))
        ar.save(db,'prospective',dict(status='No authorized independent training pair',groups={},at=now))
        return
    import research34
    arms=defaultdict(list);memory=defaultdict(list);chronological=defaultdict(list);compared=defaultdict(list);receipts=defaultdict(list);expected=Counter()
    grouped=defaultdict(list);learning=defaultdict(list);seen=set()
    with core.db() as c,closing(sqlite3.connect('')) as snap:
        c.backup(snap,pages=128,sleep=.03)
        integrity.verify(snap)
        if snap.execute('select paused from live_controls').fetchone()[0]:return
        for row in lv.dataset(snap,now,policy,Counter()):
            if row['final'] and row['settled']<=now-2*DAY:expected[row['game']]+=1
            p=row['p'];s=p.get('six29') or {}
            if not (row['final'] and row['settled']<=now-2*DAY and s.get('state') and s['state']==p.get('prefix')
              and s.get('weight')==0 and s.get('scope')=='Prospective shadow' and s['trained']<=s['built']<=row['issued']<row['event']):continue
            identity=(row['key'],row['pos'])
            if identity in seen:raise ValueError('Duplicate verified row')
            seen.add(identity)
            if (len(s.get('probabilities',()))==6 and all(0<x<1 for x in s['probabilities']) and s.get('independent') is False
                and s['group']==row['format']+'/'+row['gender'] and s['through']<row['day']):
                item=s.get('memory37')
                if research34.valid(item,s['state'],row['issued']) and item['day']==row['day'] and item['group']==s['group']:
                    memory[item['version']].append((row['day'],row['game'],item['blend'],p['probs']['wicket'],s['blend'],row['actual']['wicket']))
                    new=item.get('temporal38')
                    if research34.valid(new,s['state'],row['issued']) and new['available']<=new['built'] and new['day']==row['day'] and new['group']==s['group'] and new['reference']==item['version']:
                        chronological[new['version']].append((row['day'],row['game'],new['blend'],p['probs']['wicket'],item['blend'],row['actual']['wicket'],row['issued'],new['p']))
                        candidate=item.get('league39')
                        if research34.valid(candidate,s['state'],row['issued']) and candidate['day']==row['day'] and candidate['group']==s['group'] and candidate['reference']==new['version'] and candidate['available']<=candidate['built']:
                            if candidate.get('ablation42'):
                                receipts[row['game']].append((row,candidate))
                            compared[candidate['version']].append((row['day'],row['game'],candidate['blend'],p['probs']['wicket'],new['blend'],row['actual']['wicket'],row['issued'],candidate['p']))
                arm=s.get('research34')
                if research34.valid(arm,s['state'],row['issued']) and arm['day']==row['day']:
                    arms[arm['version']].append((row['day'],row['game'],arm['blend'],p['probs']['wicket'],s['blend'],row['actual']['wicket']))
                learning[s['version']].append((row['day'],row['game'],row['actual']['wicket'],s['probabilities'],
                    s['blend'],s.get('adaptive') or {},row['issued'],p['probs']['wicket']))
            grouped[(s['group'],s['version'])].append((row['day'],row['game'],s['blend'],p['probs']['wicket'],s['reference'],row['actual']['wicket']))
    research34.govern(arms,policy["token"],now)
    if receipts:
        try:
            import forward42
            ar.save(db,'paired42',forward42.collect(receipts,expected,now,policy))
        except Exception as exc:ar.save(db,'paired42',dict(at=now,held=type(exc).__name__))
    if compared:
        try:
            import shadow39
            shadow39.verify(compared,now)
        except Exception as exc:ar.save(db,'competition39-hold',dict(stamp=now,reason=type(exc).__name__))
    if chronological:
        try:
            import live38
            live38.verify(chronological,now)
        except Exception as exc:ar.save(db,'time38-hold',dict(stamp=now,reason=type(exc).__name__))
    if memory:
        try:
            import govern37
            govern37.govern(memory,policy["token"],now)
        except Exception as exc:ar.save(db,'memory37-hold',dict(stamp=now,reason=type(exc).__name__))
    import adaptive30
    for k, in db.execute("select k from state where k like 'arm30/%'").fetchall():learning.setdefault(k.split('/')[1],[])
    adaptive30.update(db,learning,now,policy['token'])
    groups={}
    for (cohort,version),rows in grouped.items():
        if not db.execute('select 1 from models where version=? and cohort=?',(version,cohort)).fetchone():continue
        previous=ar.read(db,'choice/'+cohort) or {}
        if previous.get('revoked')==version:continue
        watch=previous.get('version')==version
        if watch:rows=[r for r in rows if r[0]>previous['after']]
        result=decision(rows,watch)
        groups[version[:12]]=result
        if result['action']=='Promote research model' and not previous.get('version'):
            ar.save(db,'choice/'+cohort,dict(version=version,after=datetime.fromtimestamp(now,timezone.utc).date().isoformat(),token=policy['token']))
        elif result['action']=='Rollback':
            ar.save(db,'choice/'+cohort,dict(revoked=version,token=policy['token']))
        else:continue
        db.execute('insert into lifecycle values(?,?,?,?)',(now,cohort,version,result['action']))
    ar.save(db,'prospective',dict(at=now,status='Prospective evaluation only',groups=groups))

def weekly(db,start,budget):
    """Latest complete six-month shards for fitting, recent disjoint dates for calibration and evaluation.
    A new experimental snapshot may be logged but never overrides a production vote."""
    import train29,make_data
    now=time.time();today=datetime.fromtimestamp(now,timezone.utc).date()
    with world.database() as src,make_data.database() as pin:
        for (group,) in db.execute('select distinct cohort from shards order by cohort').fetchall():
            key='weekly/'+group
            record=ar.read(db,key) or {}
            anchor=record.get('at') or (ar.read(db,'fit') or {}).get('at',now)
            dates=[x[0] for x in db.execute("select day from audited where cohort=? and excluded='' and stamp>? order by day",(group,anchor))]
            if len(dates)<12:continue
            # Drift may advance the next run if the previous live comparison is deteriorating.
            alert=any(g.get('action')=='Rollback' for g in (ar.read(db,'prospective') or {}).get('groups',{}).values())
            if not alert and now-anchor<7*DAY:continue
            if time.time()-start>budget:return True
            boundary=(today-timedelta(days=35)).isoformat()
            end=db.execute('select max(cut) from shards where cohort=? and cut<?',(group,(today-timedelta(days=125)).isoformat())).fetchone()[0]
            if not end:continue
            if db.execute("select count(*) from audited where cohort=? and excluded='' and day>?",(group,boundary)).fetchone()[0]<10:continue
            m=train29.merge(db,group,end)
            if not m or not train29.calibrate(m,train29.stream(db,src,pin,group,end,boundary),boundary):continue
            result=train29.evaluate(m,train29.stream(db,src,pin,group,boundary,today.isoformat()))
            if not result:continue
            rep,details,_=result
            b=ar.pack(m);version=ar.digest(b)
            rep['seconds']=time.time()-now
            with db:
                db.execute('insert or ignore into models values(?,?,?,?,?,?,?,?,?)',(group,boundary,version,time.time(),m['total'],m['calibration'],rep['test'],b,ar.pack(rep)))
                db.executemany('insert or ignore into validation29 values(?,?,?)',[(k,version,ar.pack(v)) for k,v in details.items()])
                db.execute('insert into lifecycle values(?,?,?,?)',(now,group,version,'Weekly research only'))
                ar.save(db,key,dict(at=now,version=version,new=len(dates)))
    return False

def run(data,state):
    if not due(data,state,time.time()):return False
    try:
        pending=refresh(data)
        state['six']=dict(build=31,status='OK',stamp=time.time(),pending=pending)
    except Exception as e:
        state['six']=dict(status='Retry in one hour',stamp=time.time(),error=type(e).__name__)
    return True

def report(data):
    if not (data/'six29.db').exists():return None
    with closing(ar.connect(data,True)) as db:
        db.execute('begin')
        out={k:ar.read(db,k) for k in ('progress','fit','prospective','blocked')}
        z=ar.read(db,'season')
        if z:out['season']={k:z[k] for k in ('season','attempts','vectors','n','intervals','scores','phase','calls','median','p95')}
        import surface29
        out['surface']={g:{k:v for k,v in card.items() if k!='params'} for g in surface29.GROUPS if (card:=ar.read(db,'surface/'+g))}
        out['cycles']=[list(row) for row in db.execute('select at,cohort,substr(version,1,12),decision from lifecycle order by at desc limit 20')]
        out.update(names=f.NAMES,counts=dict(db.execute("""select excluded,sum(attempts) from audited group by excluded""")),
            audit=list(db.execute("select count(*),sum(parsed),count(distinct sha),count(distinct nullif(semantic,'')),count(distinct competition),count(distinct ground) from audited").fetchone()),
            coverage=[list(r) for r in db.execute("select cohort,count(*),sum(attempts),sum(case when excluded='' then attempts else 0 end) from audited group by cohort")],
            versions=[],size=round((data/'six29.db').stat().st_size/1048576,2))
        for r in db.execute('select cohort,fold,version,stamp,report from models order by fold desc,cohort limit 40'):
            summary=ar.unpack(r['report'])
            out['versions'].append(dict(group=r[0],fold=r[1],id=r[2],at=r[3],**{k:v for k,v in summary.items() if k not in ('conditions','phases')}))
        return out
