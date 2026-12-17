"""Owner-cleared retrospective context joins to independent Cricsheet targets.
Never writes source text. No private provider or trial permission inferred from an import.
"""
from contextlib import closing
from collections import defaultdict
import json,time,math,datetime as dt,threading,hashlib,re
import core,language32 as lang,archive29 as ar,evolution35 as ev,incremental31 as inc,membership
from urllib.parse import urlsplit
LOCK=threading.Lock()
CACHE={}
TAGS=[k+'/'+v for k in ('shot','length','movement','variation','contact','pitch','style','rotation')for v in lang.GROUPS[k]]
GRID={'temperature':(-70,65,40),'humidity':(0,100,100),'dew_point':(-90,60,40),'rain':(0,400,25),
      'wind':(0,350,50),'surface_proxy':(0,1,1)}
def check(b):
    if not b:raise ValueError('Source scope, clocks or identity')
def features(row,obs,labels):
    grid=row.get('weather',{});check(set(grid)<=set(GRID))
    base=[]
    for k,(lo,hi,norm) in GRID.items():
        val=grid.get(k)
        if val is not None:check(type(val)in (float,int) and lo<=val<=hi)
        base.extend([float(val is not None),val/norm if val is not None else 0.])
    if 'temperature'in grid and 'dew_point'in grid:base+=[1.,(grid['temperature']-grid['dew_point'])/25]
    else:base+=[0.,0.]
    stage=obs[2]
    tech=[int(k in labels)for k in TAGS]
    pace=sum(int(k in labels) for k in ('pitch/extra','pitch/fast surface','pitch/low','pitch/uneven'))
    grip=sum(int(k in labels)for k in ('pitch/grip','pitch/wet ball','pitch/skid'))
    spin=sum(int(k in labels)for k in ('movement/turn','style/off spin','style/leg spin'))
    seam=int('movement/seam' in labels)
    return base+tech+[pace*seam,spin*int('pitch/turning' in labels),spin*grip,pace*int('shot/defence' in labels),
        int('variation/slower'in labels)*pace,obs[5][29]*pace,obs[5][29]*spin]+[v*grip for v in base]+[
        v*int(stage==s) for v in base for s in ('powerplay','death','long')]
def eligible(row,scope,day,ground,obs):
    check(row['venue']==ground and row['date']==day and row['url'].startswith('https://') and urlsplit(row['url']).hostname in scope['hosts'])
    pub,available,event=[row[k]for k in ('published','available','target_time')]
    check(all(type(t)in (int,float)for t in (pub,available,event)) and 0<pub<=available<event<time.time())
    # Must be an authenticated pre-outcome issue time, not retrospective observation time.
    check(scope['clock_basis'] and row['attempt']==obs[1] and row['inning']==obs[0])
    check(abs((dt.datetime.fromtimestamp(event,dt.timezone.utc).date()-dt.date.fromisoformat(day)).days)<=1)
    check(event-available<=86400 and row['event_id'] and row['issued_proof'])
    check(row.get('batter')==obs[3] and row.get('bowler')==obs[4])
    if row.get('weather'):
        check(scope['forecast_archive'] and available<=row['valid']<=event+3600 and abs(row['valid']-event)<=3600)
    tags=set()
    if row.get('commentary'):
        check(scope['commentary'] and 0<row['prior_attempt']<row['attempt'] and row['observed']<=pub)
        check(row.get('reviewed') is True)
        tags=set(row['annotations']);check(tags<=set(TAGS))
        literal=lang.extract(row['commentary'])
        check(not literal['conflicts'])
        extracted=set(literal['literal']).intersection(TAGS)
        if row.get('gemini_labels'):
            import extract36
            check(scope.get('external_extraction')is True and row.get('reviewed')is True)
            extracted.update(extract36.reviewed(row['gemini_labels'],tags))
        return tags,extracted
    check(row.get('weather'))
    return tags,set()
def read_source(c,scope,p):
    check(scope['source'] in ('owner-original','open-licensed') and scope['basis'].strip() and scope['hosts'])
    check(all(scope[k]is True for k in ('rights_checked','retention','training','extraction','audit_clock')))
    check(scope['expires']>time.time() and scope['start']<=time.time())
    check(not p.is_symlink() and not p.is_junction() and p.stat().st_nlink==1)
    with p.open('rb')as file:check(hashlib.file_digest(file,'sha256').hexdigest()==scope['sha256'])
    seen=set();items=defaultdict(list);gold=hit=pred=0;known=None
    with p.open('rb')as feed:
        while text:=feed.readline(65537):
            check(len(text)<=65536)
            x=json.loads(text,object_pairs_hook=membership.no_duplicates)
            k=str(x['game']);key=k,x['inning'],x['attempt']
            check(k in scope['games'] and key not in seen)
            seen.add(key)
            if known!=k:
                val=c.execute('select cohort,day,source,sha,body from samples where game=? and source=?',(k,scope['games'][k])).fetchall()
                check(len(val)==1)
                g,day,source,h,raw=val[0];check(ar.digest(raw)==h)
                ground,comp,rows=ar.unpack(raw)
                pos={(v[0],v[1]):v for v in rows};known=k
            check(g in ('T20/male','T20/female','ODI/male','ODI/female'))
            obs=pos[key[1:]]
            tags,result=eligible(x,scope,day,ground,obs)
            gold+=len(tags);pred+=len(result);hit+=len(tags&result)
            # Only manually reviewed labels can enter. Never learn from unreviewed parse results.
            if tags or x.get('weather'):
                items[g].append((day,k,obs[7],obs[6],obs[5][:5],features(x,obs,tags)))
    with p.open('rb')as file:check(hashlib.file_digest(file,'sha256').hexdigest()==scope['sha256'])
    groups={g:inc.compare(rows,True)for g,rows in items.items()}
    check(scope['expires']>time.time())
    return dict(groups=groups,labels=gold,extracted=pred,correct=hit,expires=scope['expires'])
def run():
    root=core.DATA/'context35'
    if not root.exists() or (core.DATA/'server35.flag').exists():CACHE.clear();return {}
    check(root.is_dir() and not root.is_symlink() and not root.is_junction())
    with LOCK,closing(ev.storage(True))as c,closing(ar.connect(core.DATA,True))as archive:
        if ar.read(archive,'blocked'):CACHE.clear();return {}
        versions=dict(c.execute('select g,id from selected'))
        out={}
        for path in root.glob('*.grant'):
            try:
                check(re.fullmatch('[a-z0-9_-]{1,40}',path.stem))
                check(not path.is_symlink() and path.stat().st_nlink==1 and path.stat().st_size<4*1024**2)
                scope=json.loads(path.read_bytes(),object_pairs_hook=membership.no_duplicates)
                check(all(archive.execute("select 1 from audited where game=? and sha=? and excluded=''",(k,h)).fetchone()for k,h in scope['games'].items()))
                p=path.with_suffix('.jsonl')
                check(not p.is_symlink() and not p.is_junction() and p.stat().st_nlink==1)
                with p.open('rb')as file:check(hashlib.file_digest(file,'sha256').hexdigest()==scope['sha256'])
                key=ar.digest(ar.pack([scope,versions,p.stat().st_mtime_ns]))
                if key in CACHE and CACHE[key]['expires']>time.time():out[key]=CACHE[key]
                else:out[key]=read_source(c,scope,p)
            except Exception:out[path.stem]=dict(error='Withheld',expires=time.time()+60)
        CACHE.clear();CACHE.update(out)
        return report()
def report():
    return [v for v in CACHE.copy().values() if v['expires']>time.time()]
