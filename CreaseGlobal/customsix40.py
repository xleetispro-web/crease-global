"""Training Manager only. Signed-off private imports, next-attempt wicket research.
Read each match in full, fit prefix-only features, keep the last two date blocks unseen.
This module never writes to the production registry or the manager's selected pointer.
"""
from collections import Counter,defaultdict
from contextlib import closing
import datetime as dt,hashlib,json,sqlite3,time
import archive29 as archive,features29 as features,train29 as pipeline,six29
from membership import no_duplicates
from sync35 import enc,sha

VERSION='custom-wicket-40.1'
PHASES=('fit','cal','validation','test')
MINS=(5000,2500,2500,2500)
LABELS=features.NAMES
def check(ok,message='Inconsistent match records'):
    if not ok:raise ValueError(message)
def meta(c,game):
    return {(n,j):json.loads(s,object_pairs_hook=no_duplicates) for n,j,s in
        c.execute('select inning,attempt,meta from evidence40 where game=?',(game,))}
def label(data,key):
    values={v[key].strip() for v in data if v.get(key)}
    check(len(values)<=1 and all(0<len(k)<=160 and k.isprintable() for k in values),'Conflicting identity metadata')
    return next(iter(values),'')
def normal(row,metadata):
    game,day,fmt,gender,digest,body,pin=row
    data=json.loads(body)
    check(sha(enc([day,fmt,gender,data]))==pin,'Input hash mismatch')
    check(gender in ('male','female') and fmt in ('T20','ODI','List A','T10'))
    check(dt.date.fromisoformat(day).isoformat()==day and day<dt.date.today().isoformat())
    check([p[0] for p in data] in ([1],[1,2]),'First innings is missing')
    check(all(type(d)is dict for d in metadata.values()))
    ground=label(metadata.values(),'ground');competition=label(metadata.values(),'competition')
    parts=[];teams=[];observed=set();coarse=False
    maxballs=features.config(fmt)[0]
    for n,entries in data:
        check(0<len(entries)<=500)
        side=label((v for (k,_),v in metadata.items() if k==n),'team')
        teams.append(side)
        score=wickets=legal=0
        balls=[]
        target=parts[0][0][1]+1 if n==2 else None
        for j,(a,b,r,w,l)in enumerate(entries,1):
            check(all(type(x)is int for x in (a,b,r,w,l)) and min(a,b)>0 and a!=b
                and 0<=r<=15 and w in (0,1) and l in (0,1))
            check(wickets<10 and legal<maxballs and (not target or score<target),'Play after innings closed')
            observed.add((n,j));m=metadata.get((n,j),{})
            if m.get('target') is not None:
                check(type(m['target'])is int and m['target']==target,'Nonstandard or revised target')
            wd,nb=m.get('wide',0),m.get('noball',0)
            check(type(wd)is type(nb)is int and 0<=wd<=r and 0<=nb<=r and not(wd and nb)
                and bool(l)==(not (wd or nb)),'Missing or conflicting illegal-delivery extras')
            bat=m.get('bat')
            check(bat is None or (type(bat)is int and 0<=bat<=r-wd-nb and not(wd and bat)),'Conflicting bat runs')
            striker=m.get('non_striker')
            check(striker is None or (type(striker)is int and striker>0 and striker not in (a,b)))
            if bat is None and r>=4 and l:coarse=True
            # No inferred boundaries are used as labels. The only target is next-attempt wicket.
            balls.append(dict(batter_id=str(a),bowler_id=str(b),non_striker_id=str(striker) if striker else None,
                runs=r,wicket=w,legal=l,noball=nb,wide=wd,bat=bat,boundary=False))
            score+=r;wickets+=w;legal+=l
        check(wickets==10 or legal==maxballs or (target and score>=target),'Incomplete or shortened innings')
        parts.append(([side,score,wickets,legal,False,False],balls,0))
    check(set(metadata)<=observed,'Evidence references missing deliveries')
    check(len(teams)==1 or not all(teams) or teams[0]!=teams[1],'Conflicting team identities')
    if coarse:
        # A consistent reduced token vocabulary for *all* events in this cohort. R means a
        # positive total on a legal ball. Never guess whether four runs came off the bat.
        for _,balls,_ in parts:
            for x in balls:x['bat']=None
    site=bool(ground and competition and all(teams))
    info=dict(teams=teams)
    head=dict(game=str(game),day=day,ground=ground,competition=competition,attempts=len(observed),
           cohort=features.key(fmt,gender),file=digest,site=site,coarse=coarse)
    return head,info,parts
def fingerprint(triple):
    h,info,parts=triple
    # Ignore publisher text, optional unmodelled fields and local paths when detecting unchanged inputs.
    return sha(enc([h['game'],h['cohort'],h['day'],h['ground'],h['competition'],info,parts]))
def stream(c,refs,used=None,stage=None,m=None):
    for key,day,count,file,pin in refs:
        row=c.execute("""select g.id,g.day,g.format,g.gender,i.digest,g.body,g.hash from games g
                      join importgames40 i on i.game=g.id where g.id=?""",(key,)).fetchone()
        check(bool(row) and row[4]==file,'Import changed during training')
        sample=normal(row,meta(c,key))
        check(fingerprint(sample)==pin,'Import changed during training')
        if used is not None:
            eligible=count if stage=='fit' else sum(
                1 for s,_,_,_,_ in pipeline.steps(*sample) if not s.free and s.features()[1] in m['dist'])
            used[file][stage]+=eligible
        yield sample
def fit(c,refs,used,site,coarse):
    tables=features.empty();n=0
    for h,_,parts in stream(c,refs,used,'fit'):
        features.learn(tables,(h['cohort'],h['game'],h['ground'],h['competition'],None),parts)
        n+=h['attempts']
    check(40<=tables[5]['*'][1]<n,'Insufficient fit events')
    if not site:tables[4].clear()
    blob=archive.pack(tables);cut=refs[-1][1];group=h['cohort']
    # Use the same histogram booster and game-bucket bootstrap as historical six-engine training.
    with closing(sqlite3.connect(':memory:'))as tmp:
        tmp.execute('create table shards(id,cohort,cut,rows,hash,data)')
        tmp.execute('insert into shards values(1,?,?,?,?,?)',(group,cut,n,archive.digest(blob),blob))
        model=pipeline.merge(tmp,group,cut)
    check(model,'Insufficient fit rows')
    model.update(scope=VERSION,context_supported=site,coarse=coarse)
    return model
def measure(c,refs,used,stage,m,site):
    result=pipeline.evaluate(m,stream(c,refs,used,stage,m))
    check(result,'No supported '+stage+' attempts')
    rep,_,_=result
    check(rep['test']>=2500 and rep['scores']['Combined']['events']>=40 and rep['matches']>=8,
          'Insufficient '+stage+' attempts, matches or events')
    check(sum(x[stage]for x in used.values())==rep['test'],'Attribution mismatch')
    scores=rep['scores']
    if not site:scores.pop('Context',None)
    active=[j for j in range(6)if site or j!=4]
    return dict(scores=scores,rows=rep['test'],matches=rep['matches'],dates=rep['dates'],
                skipped_free=rep['free'],unsupported=rep['unsupported'],ci_vs_phase=rep['ci'],
                raw={LABELS[j]:rep['raw'][j]for j in active},
                brier_impact={LABELS[j]:rep['ablation'][j]for j in active}if site else {})
def research(c,key,refs,site,coarse):
    days=sorted({x[1]for x in refs})
    check(len(days)>=4,'Need at least four non-overlapping match dates')
    n=len(days)
    i=max(1,n//2);j=max(i+1,n*7//10);k=max(j+1,n*85//100)
    chunks=[days[:i],days[i:j],days[j:k],days[k:]]
    split={d:i for i,dates in enumerate(chunks)for d in dates}
    groups=[[]for _ in PHASES]
    for row in refs:groups[split[row[1]]].append(row)
    for stage,block,minimum in zip(PHASES,groups,MINS):
        check(len(block)>=8 and sum(x[2]for x in block)>=minimum,
              f'{stage} needs at least 8 matches and {minimum} delivery attempts')
    job=sha(enc([VERSION,features.REV,key,[item[-1]for item in refs]]))
    cache=c.execute('select sha,artifact,report,counts,proof from custommodels40 where job=?',(job,)).fetchone()
    if cache:
        checksum,blob,report,counts,proof=cache
        check(sha(blob)==checksum and sha(enc([checksum,report,counts]))==proof,'Candidate integrity error')
        return json.loads(report),json.loads(counts),False
    used=defaultdict(Counter)
    m=fit(c,groups[0],used,site,coarse)
    check(pipeline.calibrate(m,stream(c,groups[1],used,'cal',m),chunks[1][-1]),
          'Calibration needs 2,500 supported attempts, 40 wickets and 8 matches')
    check(sum(x['cal']for x in used.values())==m['calibration'],'Calibration attribution mismatch')
    if not site:
        # Optimize over five engines only. A missing context is not evidence for the sixth weight.
        m['weights']=m['ablated'][4]
        check(m['weights'][4]==0)
    validation=measure(c,groups[2],used,'validation',m,site)
    final=measure(c,groups[3],used,'test',m,site)
    active=[j for j in range(6) if site or j!=4]
    # The importer has no boundary or over forecast contract. Never export such heads.
    for k in ('dist','over','over_mix','run_mix','ablated'):m.pop(k,None)
    blob=archive.pack(m);checksum=sha(blob)
    rep=dict(status='trained',scope='Historical custom shadow only',promoted=False,target='next attempt wicket',
        artifact=checksum,job=job,fit=m['total'],cal=m['calibration'],test=final['rows'],scores=final['scores'],
        validation=validation,holdout=final,engines=[LABELS[j] for j in active],weights={LABELS[j]:m['weights'][j] for j in active},
        support={LABELS[j]:m['support'][j] for j in active},versions={LABELS[j]:m['versions'][j]for j in active},
        chronology={stage:[days[0],days[-1]]for stage,days in zip(PHASES,chunks)},
        excluded=[] if site else ['Context requires ground, competition and batting team'],
        sequence='legal positive total, no boundary token' if coarse else 'off-bat 4/6 token',
        inputs=['prefix score','legal count','pressure','phase','previous known players','previous attempts']
           +(['venue','competition','batting side'] if site else []))
    report=enc(rep).decode();counts=enc(dict(used)).decode()
    c.execute('insert into custommodels40 values(?,?,?,?,?,?,?,?)',
        (job,key,time.time(),checksum,blob,report,counts,sha(enc([checksum,report,counts]))))
    return rep,used,True
def train(c):
    """Consume only rights-confirmed imports mapped by importgames40. Caller owns the transaction."""
    files={};groups={};batches=defaultdict(list);rejected=Counter();changed=False
    def packet(digest):
        return files.setdefault(digest,dict(rows=0,eligible=0,fit=0,cal=0,validation=0,test=0,features=0))
    c.execute("""create table if not exists custommodels40(job text primary key,cohort text,at real,
               sha text,artifact blob,report text,counts text,proof text)""")
    c.execute("""create table if not exists evidence40(game integer,inning integer,attempt integer,meta text,
               primary key(game,inning,attempt))""")
    if not c.execute("select 1 from sqlite_master where type='table' and name='importgames40'").fetchone():
        return dict(status='pending',changed=False,files={},groups={},reason='No rights-confirmed imports')
    for row in c.execute("""select g.id,g.day,g.format,g.gender,i.digest,g.body,g.hash from games g
               join importgames40 i on i.game=g.id order by g.day,g.id"""):
        game,day,fmt,gender,digest,body,pin=row
        f=packet(digest)
        try:
            size=sum(len(balls)for _,balls in json.loads(body))
            f['rows']+=size
            sample=normal(row,meta(c,game));h=sample[0]
        except (ValueError,TypeError,KeyError,AttributeError,RecursionError)as exc:
            reason=str(exc)if type(exc)is ValueError else 'Invalid match metadata'
            rejected[reason]+=1
            continue
        f['eligible']+=size
        name=h['cohort']+('/no-site'if not h['site']else '')+('/total-only'if h['coarse']else '')
        batches[name,h['site'],h['coarse']].append([game,day,size,digest,fingerprint(sample)])
    for (key,site,coarse),refs in batches.items():
        try:
            groups[key],used,added=research(c,key,refs,site,coarse)
            changed=changed or added
            for digest,counts in used.items():
                f=packet(digest)
                for stage in PHASES:f[stage]+=counts.get(stage,0)
                f['features']+=sum(counts.get(stage,0)for stage in PHASES)
        except ValueError as err:
            groups[key]=dict(status='pending',reason=str(err),matches=len(refs),rows=sum(x[2]for x in refs))
    return dict(status='trained' if any(v['status']=='trained' for v in groups.values())else 'pending',
        groups=groups,files=files,changed=changed,rejected_matches=dict(rejected),feature_unit='attempts with prefix features',
        unmodeled=['commentary text','technical text','pitch descriptions','weather','post-delivery timestamps'])
