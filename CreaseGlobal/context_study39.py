"""One locked diagnostic, no publisher credentials, no production import or automatic promotion."""
from collections import defaultdict
from contextlib import closing
from pathlib import Path
import time,json
import archive29,world,engine_global as eg,pulse_model38 as model,pulse_audit38 as audit
import core,pulse_runtime38 as rt,pulse_archive38 as ar,history39 as hist,evolution38 as evo
RULE=dict(version='role-calendar-39.1',target='next attempt team wicket',fitBefore='2026-07-01',
          calibrateBefore='2026-09-01',end='2027-01-01',weight=0,
          design='Prior role rates centered against prior years, last five, calendar, ground, all direct pairs. No weather reconstruction.')
def design(m,s,vid,get):
    from pulse_profiles38 import subject
    a,z,b=s['pair'];day=m['date']
    if not a or not b:return
    roles={name:hist.window(get(subject(m,pid,'person')),pid,name,day,vid) for name,pid in [('batter',a),('bowler',b)]}
    pair=evo.matchup(get(subject(m,(a,b),'pair')),a,b,day)
    return dict(roles=roles,pair=pair,profile=hist.vector(roles,pair))
def stream(db,rows):
    people=defaultdict(list);pairs=defaultdict(list)
    games=iter(db.execute("""select available,packet from source join active using(id,sha)
                            where ver=? and reason='' order by available,id""",(ar.REV,)))
    g=next(games,None);mid=None
    for r in rows:
        while g and g[0]<r['day']:
            v=archive29.unpack(g[1]);group=v['fmt'],v['gender']
            ref={k:v[k] for k in ('id','day','end','available','revision','sha','venue','competition','teams')}
            for pid,t in v['players'].items():
                people[group,pid].append(dict(ref,players={pid:t}))
            for p,t in v['pairs'].items():
                pairs[group,tuple(p.split(':'))].append(dict(ref,pairs={p:t}))
            g=next(games,None)
        if mid!=(r['game'],r['i']):
            mid=r['game'],r['i'];m=world.replay(*mid)
            vid=db.execute('select ground from idx39 where id=?',(mid[0],)).fetchone()[0]
        b=m['balls'][:r['attempt']]
        if ar.digest(b)!=r['prefix']:raise ValueError('Prefix changed')
        def get(key):
            fmt,gender,day,omit,role,pid=key
            return (pairs if role=='pair' else people)[(fmt,gender),pid][::-1]
        pair=eg.next_pair(b[-1],r['n'],eg.rules(m['format']))
        x=design(m,dict(pair=pair),vid,get)
        if x:yield dict(r,profile=x['profile'],direct=x['pair']['recent']['attempts'])
def fit(train,cal):
    coef=model.fit(train,'profiles')
    ds=[(model.vote(r,'profiles',coef)-r['q'],r['labels']['wicket']-r['q']) for r in cal]
    scale=max(0.,min(1.,sum(a*b for a,b in ds)/(sum(a*a for a,b in ds)+1e-10)))
    return dict(coef=coef,scale=scale,fit=len(train),cal=len(cal))
def predict(fit,q,x):
    p=model.vote(dict(q=q,profile=x),'profiles',fit['coef'])
    return dict(champion=q,raw=p,calibrated=q+(p-q)*fit['scale'])
def compare(rows):
    out=dict(n=len(rows),matches=len(set(r['game'] for r in rows)),direct=sum(r['direct']>0 for r in rows))
    for key in ('champion','raw','calibrated'):
        score=audit.metric([(r['pred'][key],r['labels']['wicket']) for r in rows])
        score.pop('bins',None);out[key]=score
    out['difference95']=audit.boot(rows,'calibrated','champion')
    return out
def run(folder,out):
    if (core.DATA/'server35.flag').exists():raise ValueError('Laptop only')
    rev=rt.read('audit')['origins']['revision']
    dest=Path(out);dest.mkdir(exist_ok=True,parents=True)
    job=ar.digest([RULE,rev])
    receipt=dest/(job+'.json')
    if receipt.exists():return json.loads(receipt.read_bytes())
    with closing(ar.open_db(folder)) as db:
        index=hist.update(db)
        origins=[r for x, in db.execute('select packet from snapshots where ver=? order by id',(rev,)) for r in archive29.unpack(x)['rows']]
        origins.sort(key=lambda r:(r['day'],r['game'],r['i'],r['attempt']))
        rows=list(stream(db,origins))
    result=dict(protocol=RULE,source=rev,origins=len(origins),mapped=len(rows),index=index)
    train=[r for r in rows if r['available']<RULE['fitBefore']]
    cal=[r for r in rows if RULE['fitBefore']<=r['day'] and r['available']<RULE['calibrateBefore']]
    test=[r for r in rows if RULE['calibrateBefore']<=r['day']<RULE['end']]
    ids=[set(r['game'] for r in b) for b in (train,cal,test)]
    if any(ids[i]&ids[j] for i,j in ((0,1),(0,2),(1,2))):raise ValueError('Match overlap')
    models={fmt:fit([r for r in train if r['fmt']==fmt],[r for r in cal if r['fmt']==fmt]) for fmt in ['T20','ODI']}
    art=dict(protocol=RULE,model=models,through=max(r['available'] for r in cal),source=rev)
    result['artifact']=ar.digest(art)
    path=dest/(result['artifact']+'.json')
    if not path.exists():path.write_text(json.dumps(art,allow_nan=False))
    if ar.digest(json.loads(path.read_bytes()))!=result['artifact']:raise ValueError('Model mismatch')
    for r in test:r['pred']=predict(models[r['fmt']],r['q'],r['profile'])
    result.update(full=compare(test),groups={k+'/'+value:compare([r for r in test if r[k]==value])
        for k in ('group','fmt','competition','phase') for value in set(r[k] for r in test)},
        decision='Already inspected replay. No promotion.',at=time.time())
    tmp=receipt.with_suffix('.tmp');tmp.write_text(json.dumps(result,allow_nan=False));tmp.replace(receipt)
    return result

def evaluate_prefix(folder,dest,m,s,q):
    """Private laptop replay job. Do not run in an HTTP handler or load mutable model paths."""
    if (core.DATA/'server35.flag').exists():return
    rev=rt.read('audit')['origins']['revision']
    job=ar.digest([RULE,rev])
    def read(name):
        p=Path(dest)/(name+'.json')
        if p.is_symlink() or not p.is_file() or p.stat().st_size>8000000:raise ValueError('Invalid study')
        return json.loads(p.read_bytes())
    r=read(job);artifact=r['artifact']
    if len(artifact)!=64 or set(artifact)-set('abcdef0123456789'):raise ValueError('Study reference')
    saved=read(artifact)
    if (ar.digest(saved)!=artifact or saved['protocol']!=RULE or saved['source']!=rev
        or m['date']<=saved['through'] or m['format'] not in saved['model']):return
    with closing(ar.open_db(folder)) as db:
        info=db.execute('select ground from idx39 where id=?',(str(m['match_id']),)).fetchone()
        if not info:return
        x=design(m,s,info[0],hist.Index(db))
    if not x:return
    return dict(artifact=artifact,target=RULE['target'],asOf=m['date'],input=x,weight=0,
                output=predict(saved['model'][m['format']],q,x['profile']),status='Private replay only')

