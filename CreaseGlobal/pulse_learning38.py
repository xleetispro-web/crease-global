"""Laptop-only walk-forward challenger. Snapshots persist once per game and model revision."""
import json,math,time,sqlite3,os,statistics,hashlib,random,sys
from collections import Counter,defaultdict
from contextlib import closing
from pathlib import Path
import core,world,engine_rules as er,inference42,horizons,over_forecast,six29,features29,archive29
import pulse38 as pulse,pulse_archive38 as archive,pulse_profiles38 as prof

ORIGINS={'T20':[15,39,63,87,99,111],'ODI':[33,63,123,183,243,273]}
ARM=['champion','profiles','patterns','both','both+sense']
PROTOCOL=dict(version='mp38-a2',origins=ORIGINS,train='2026-01-01',cal='2026-07-01',test='2026-09-01',
    final='2026-12-15',target='next attempted delivery team wicket',regularization=16,scope='regular T20 and ODI',
    approval='Shadow only. Require independent prospective evidence, stable slices and lower paired loss before any promotion.',
    veto='Incumbent wicket method and horizon screens saw results through 2026-12-14. Report overlaps separately.')
def fvec(s):
    return [s['lead'],s['priorLow'],s['switches']/2,s['share'] or 0,s['stand']/s['reference']['par'],
            (s['rate'] if s['rate'] is not None else 1)-1,s['lost']/2]+[float('P%02d'%i in s['tags']) for i in range(1,25)]
def inputs(row,arm):
    return ((row['profile'] if arm in ('profiles','both','both+sense') else [])+
            (row['pattern'] if arm in ('patterns','both','both+sense') else [])+
            ([er.logit(row['sense'])-er.logit(row['q'])] if arm=='both+sense' else []))
def features(s,p,q,sense):
    return dict(q=q,pattern=fvec(s),profile=p['values'],sense=sense)
def sense_vote(m,b,model):
    s=features29.State(m['format'],m['number'],m.get('target'))
    for x in b:s.update(x)
    if s.free:return
    obs=s.features()
    if obs[1] not in model['dist']:return
    site=six29.context(m['venue'],m['competition'],m['team'],s.i,m.get('toss',{}).get('winner'))
    votes,_=six29.raw(model,obs,s,site)
    return six29.adjust(votes,model['coeff'])[5]
def origin(m,balls,book,model,ref):
    # This function never receives future balls, result, XI from the final scorecard, or labels.
    raw=inference42.prepare(balls,m['format'],m['target'],None,m['gender'],m['date'],m['competition'],m['venue'],m['team'],prospective=True)
    if not isinstance(raw,tuple):return
    v=raw[0]
    q=v['probs']['wicket']
    if not 0<q<1:return
    sense=sense_vote(m,balls,model)
    if sense is None:return
    s=pulse.prefix(m,balls,ref)
    cards=prof.profiles(m,s,book)
    if s['target']:
        pre=prof.prior(m,book(prof.subject(m,s['team'],'team')))[:40]
        chase=[v for v in pre if v['teams'][1]==s['team']]
        if len(chase)>=20 and sum(v['regulation']=='chase' for v in chase)<.35*len(chase):s=pulse.prefix(m,balls,ref,True)
    expanded=horizons.forecast(m,balls)
    extra=over_forecast.forecast(m,balls,dict(verified=True,expanded=expanded))
    scores={k:[z['value'],z.get('low'),z.get('high')] for k,z in {**expanded['horizons'],**extra['horizons']}.items()
          if k in ('current','next','2','3','5','innings','chase') and z['status']=='Enabled'}
    return dict(features(s,cards,q,sense),n=s['n'],i=m['number'],r=s['score'],w=s['w'],target=s['target'],
        band='first' if not s['target'] else 'large' if s['target']-1>=ref['high'] else 'small' if s['target']-1<=ref['low'] else 'typical',
        phase=s['phase'],mapped=all(s['pair']),tags=s['tags'],est=scores,
        votes=[x['wicket'] for x in v['engines']],weights=[x['weight'] for x in v['engines']],
        evidence=archive.digest([c['sources'] for c in cards['cards']]),prefix=archive.digest(balls),attempt=len(balls))

def label(balls,j,n,r,L,reg,total,reply):
    # Settle through the requested legal endpoint or actual end, including illegal events.
    labels={'wicket':int(balls[j]['wicket']),'runs':balls[j]['runs'],'result':reg,'first':total[0],'reply':reply[0],
        'replyOut':reply[1]==10,'earlyWin':reg=='chase' and reply[2]<=L-6}
    need=6-n%6
    endpoints={'current':need,'next':need+6,'2':12,'3':18,'5':30,'innings':L-n}
    legal=added=lost=0
    for x in balls[j:]:
        legal+=x['legal'];added+=x['runs'];lost+=int(x['wicket'])
        if x['legal']:
            for k,t in endpoints.items():
                if legal==t:labels[k]=[added,lost]
    for k in endpoints:labels.setdefault(k,[added,lost])
    labels['next']=[a-b for a,b in zip(labels['next'],labels['current'])]
    labels['innings'][0]+=r
    return labels

def extract(folder,limit=None,extension=None):
    if (core.DATA/'server35.flag').exists():raise ValueError('Laptop only')
    with closing(archive.open_db(folder)) as db:
        db.execute('create table if not exists snapshots(ver text,id text,sha text,packet blob,primary key(ver,id,sha))')
        ids=[tuple(r) for r in db.execute("select id,sha from source join active using(id,sha) where ver=? and reason='' order by id",(archive.REV,))]
        versions={k:six29.current(core.DATA,k,'2026-01-01') for k in ['T20/male','T20/female','ODI/male','ODI/female']}
        if any(not v or v[1]['through']>='2026-01-01' for v in versions.values()):raise ValueError('sixth cutoff')
        meta=dict(protocol=PROTOCOL,six={k:v[0] for k,v in versions.items()},archive=archive.digest(ids),
            engine=[hashlib.sha256((core.ROOT/n).read_bytes()).hexdigest() for n in ['engine_models.json.gz','wicket_review.json']])
        rev=archive.digest(meta)
        if extension:
            if any(meta[k]!=extension[k] for k in ('engine','six','protocol')):raise ValueError('Unmatched frozen learners')
            if not inference42.models():raise ValueError('Missing delivery model')
            # Use a new partition for later samples. The original fold and checkpoints stay immutable.
            rev='next-'+extension['revision']
        else:archive.log(db,'protocol',dict(meta,revision=rev))
        done={r[0] for r in db.execute('select id from snapshots where ver=?',(rev,))}
        games=[r for r in db.execute("select id,sha,fmt,gender,packet from source join active using(id,sha) where ver=? and reason='' and day>=? order by day,id",(archive.REV,PROTOCOL['train'])) if r[0] not in done]
        if extension:games=[r for r in games if not db.execute("select 1 from snapshots where ver=? and id=?",(extension['revision'],r[0])).fetchone()]
        if not games:return rev
        book=prof.Book(db);start=time.perf_counter()
        for index,row in enumerate(games,1):
            game,sha,fmt,gender,packet=row
            doc=archive29.unpack(packet);model=versions[fmt+'/'+gender][1];rows=[];missing=0
            ref=pulse.reference(fmt,gender,doc['scope'])
            if ref:
                for i in (1,2):
                    sample=world.replay(game,i)
                    balls=sample.pop('balls')
                    m={k:sample[k] for k in ('match_id','number','format','gender','date','competition','venue','team','teams','target','scope','toss')}
                    n=0
                    for j,b in enumerate(balls[:-1],1):
                        n+=b['legal']
                        if not b['legal'] or n not in ORIGINS[fmt]:continue
                        features0=origin(m,balls[:j],book,model,ref)
                        if not features0:missing+=1;continue
                        labels=label(balls,j,n,features0['r'],archive.RULE[fmt][0],doc['regulation'],*[x['end'] for x in doc['stages']])
                        rows.append(dict(features0,game=game,day=m['date'],available=doc['available'],scope=m['scope'],group=fmt+'/'+gender,
                             competition=m['competition'],labels=labels,fmt=fmt,season=m['date'][:4]))
            db.execute('insert or ignore into snapshots values(?,?,?,?)',(rev,game,sha,archive29.pack(dict(rows=rows,abstained=missing))))
            if index%20==0 or index==len(games) or index==limit:
                archive.log(db,'extension' if extension else 'origins',dict(done=len(done)+index,total=len(done)+len(games),revision=rev))
                print('origin',index,len(games),game,round(time.perf_counter()-start,1),flush=True)
            if index==limit:break
        return rev
