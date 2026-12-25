"""Private observation store. Never persist unlicensed text. Delivery clocks are not publish clocks."""
import time,hashlib,json,sqlite3,os,collections as co,threading,math,re
from contextlib import closing
from pathlib import Path
import core,language32 as lang,archive29 as ar,providers as p,incremental31 as inc
WIKI='https://en.wikinews.org/wiki/'
# Adapted facts from Wikinews, CC BY 2.5. Exact time unknown. Retrospective use only.
OPEN={
 '433558':('2011-02-21','2011_Cricket_World_Cup:_India_vs_Bangladesh',2,[
   (4,'3b041a12','6b8eb6e5','','Yorker. Decision remained not out.')]),
 '267708':('2007-01-27','West_Indies_wins_the_third_match_of_the_cricket_series_against_India',2,[
   (1,'db584dad','fa463154','lbw','Wicket falls on the opening ball.')]),
 '247500':('2007-04-17','2007_Cricket_World_Cup:_England_vs_South_Africa',1,[
   (216,'ddc0828d','6b0c3a20','bowled','Reverse swing. The batter was bowled.'),
   (221,'f14c62e4','6b0c3a20','caught','The batter fell for 1.'),
   (228,'e97aefe2','6b0c3a20','bowled','The batter was bowled.'),
   (229,'5a37ec26','6b0c3a20','','The batter missed the ball.')]),
 '287862':('2007-09-14','2007_Twenty20_World_Championship:_India_vs_Pakistan',2,[
   (16,'3eb7c45d','c3d1402f','bowled','The batter was bowled.'),
   (49,'4d6d6280','fa463154','caught','Caught behind.'),
   (58,'33cb3411','5fa06777','bowled','The batter was bowled.'),
   (126,'7eae4418','6b8eb6e5','run out','Run out on the last ball.')]),
 '287865':('2007-09-16','2007_ICC_World_Twenty20:_India_vs_New_Zealand',1,[
   (119,'d7c6af50','c3d1402f','bowled','The batter was bowled in the last over.')])}
LOCK=threading.Lock()
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
def dbpath(data):return data/'observed32.db'
def conn(data,read=False):
    path=dbpath(data)
    p.require(not path.is_symlink() and not path.is_junction() and (not path.exists() or path.stat().st_nlink==1))
    db=sqlite3.connect(path.as_uri()+'?mode=ro' if read else str(path),timeout=3,uri=read)
    db.row_factory=sqlite3.Row;db.execute('pragma trusted_schema=OFF')
    if not read:db.executescript("""
    pragma secure_delete=ON;
    create table if not exists observations(feed text,game text,inning integer,attempt integer,delivery text,
       batter text,bowler text,ground text,observed real,published real,day text,received real,expires real,
       source text,proof text,features text,training integer,scope text,primary key(feed,game,inning,delivery));
    create index if not exists join32 on observations(game,inning,attempt);
    create index if not exists role32 on observations(batter,bowler,received);
    create table if not exists glossary(id text primary key,started real,uid integer,status text,matched integer,n integer);
    create table if not exists seen32(file text primary key,revision text,stamp real,status text);
    """)
    return db

def save(c,feed,key,n,idx,did,a,z,venue,observed,pub,day,now,expire,url,words,training,scope):
    record=(feed,str(key),n,str(did))
    proof=digest([record,idx,a,z,venue,observed,pub,day,url,words,scope])
    previous=c.execute('select proof,received from observations where feed=? and game=? and inning=? and delivery=?',record).fetchone()
    if previous and (previous[0]==proof or previous[1]>=now):return 0
    data=lang.extract(words)
    if data['conflicts']:training=False
    c.execute('insert or replace into observations values(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
      (feed,str(key),n,idx,str(did),a,z,str(venue),observed,pub,day,now,expire,url,proof,json.dumps(data),int(training),scope))
    return 1

def archive(data):
    import world
    count=0;now=time.time()
    with closing(conn(data))as c,c:
        v=digest(OPEN)
        if c.execute("select 1 from seen32 where file='Wikinews' and revision=?",(v,)).fetchone():return 0
        for key,(day,url,n,events)in OPEN.items():
            game=world.replay(key,n)
            for i,a,z,how,text in events:
                row=game['balls'][i-1]
                p.require(row['batter_id']==a and row['bowler_id']==z and row['dismissal']==how and day>=game['date'])
                count+=save(c,'Wikinews',key,n,i,i,a,z,game['venue'],None,None,day,now,None,WIKI+url,text,False,v)
        c.execute("insert or replace into seen32 values('Wikinews',?,?,'Reviewed archive')",(v,now))
    return count
def grants(data,now,*,inbox=False):
    try:
        d=p.configuration(data/'commentary32.json')
        p.require(d['private_only'] is True and d['owner_approved'] is True)
        a=inc.rights(data,now)
        if not a:return {}
        approved={}
        for k,r in d['sources'].items():
            # A missing scope on one feed may not grant it rights or mute other feeds.
            try:
                p.require(re.fullmatch('[a-z][a-z0-9_]{1,24}',k) and p.label(r['written_basis']))
                start,end=p.instant(r['start']),p.instant(r['delete_by'])
                if not start<=now<end or not all(r[j] is True for j in ('automated','retention','extraction')):continue
                if type(r.get('fixtures')) is not list or not all(type(fid) is int and fid>0 for fid in r['fixtures']):continue
                ids=set(r['fixtures'])&a['ids']
                transfer=r.get('private_transfer') is True and a.get('transfer') is True
                if not ids:continue
                if k=='sportradar':
                    # A receive-only laptop has checked archive rows instead of a collector DB.
                    # Do not relax the server collector or import API secrets from its peer.
                    if inbox and not (data/'server35.flag').exists():
                        temporal=p.configuration(data/'providers.json')
                        if temporal['observations26'].get('private_transfer') is not True:continue
                        p.approved_credentials(data,temporal)
                    else:
                        temporal=inc.paired(data,now)
                    if not temporal:continue
                    import observation26
                    if end>observation26.grant(temporal,now):continue
                    transfer=transfer and temporal['observations26'].get('private_transfer') is True
                    r=dict(r,pair_scope=digest(temporal))
                approved[k]=dict(start=max(a['start'],start),end=min(a['end'],end),ids=ids,
                    fit=r['training'] is True,transfer=transfer,scope=digest([r,a['token']]),url=r['source_url'])
            except (p.Reject,KeyError,ValueError,TypeError,OverflowError,AttributeError,OSError):
                continue
        return approved
    except Exception:return {}
def expire(c,allowed,now):
    c.execute('delete from observations where expires<=?',(now,))
    for feed,scope in c.execute("select distinct feed,scope from observations where expires is not null").fetchall():
        if allowed.get(feed,{}).get('scope')!=scope:
            c.execute('delete from observations where feed=? and scope=?',(feed,scope))
def ingest(c,rights,feed,item,now):
    r=rights[feed];i=item['fixture'];obs=p.instant(item['observed'])
    pub=p.instant(item['published']) if item.get('published') else None
    p.require(i in r['ids'] and r['start']<=obs<=now<r['end'] and (pub is None or obs<=pub<=now))
    p.require(all(type(item[k])==int and 0<item[k]<2**53 for k in ('fixture','innings','attempt','delivery','batter','bowler','venue')))
    p.require(item['innings'] in (1,2) and item['batter']!=item['bowler'] and item['attempt']<=7000)
    p.require(item['source_url']==r['url'] and r['url'].startswith('https://') and '?' not in r['url'] and '@' not in r['url'])
    return save(c,feed,'sm-'+str(i),item['innings'],item['attempt'],item['delivery'],item['batter'],item['bowler'],item['venue'],obs,pub,None,
                now,r['end'],r['url'],item['text'],r['fit'] and pub is not None and item.get('live') is True,r['scope'])

def sweep(data):
    now=time.time();rules=grants(data,now)
    with closing(conn(data)) as db,db:
        expire(db,rules,now)
        for k,r in rules.items():
            if k=='sportradar':continue
            f=data/('commentary-'+k+'.json')
            if not f.is_file() or f.stat().st_size>256000 or f.is_symlink() or f.stat().st_nlink!=1:continue
            revision=hashlib.sha256(f.read_bytes()+r['scope'].encode()).hexdigest()
            if db.execute('select 1 from seen32 where file=? and revision=?',(k,revision)).fetchone():continue
            db.execute('savepoint packet')
            try:
                d=p.configuration(f);p.require(type(d['items'])==list and len(d['items'])<=500)
                for item in d['items']:ingest(db,rules,k,item,now)
                db.execute('release packet')
                status='Processed'
            except Exception:
                db.execute('rollback to packet');db.execute('release packet');status='Rejected'
            db.execute('insert or replace into seen32 values(?,?,?,?)',(k,revision,now,status))
def wire(data,cfg,game,raw,paired,now):
    rights=grants(data,now)
    if 'sportradar' not in rights:return
    import observation26
    p.require(inc.paired(data,now)==cfg and game in cfg['fixtures'])
    import wire_commentary
    wire_commentary.policy(data,'live-'+game['id'])
    expires=observation26.grant(cfg,now)
    r=rights['sportradar'];p.require(r['end']<=expires)
    feed=game['sportmonks'];n=paired['innings']
    events={observation26.digest(str(x['id'])):x for x in raw['timeline'] if x.get('type')in p.DELIVERY_TYPES and x.get('inning')==n}
    roles={label:int(k)for k,label in feed['batters'].items()};bowl={label:int(k)for k,label in feed['bowlers'].items()}
    with closing(conn(data))as c,c:
        for row in paired['rows']:
            e=events[row['sr']];v=e.get('commentary') or e.get('commentaries') or []
            if type(v)==dict:v=[v]
            if not v or type(v)!=list or len(v)>8:continue
            chunks=[x['text'] for x in v if type(x)==dict and isinstance(x.get('text'),str)]
            if not chunks or sum(map(len,chunks))>1500:continue
            # The timeline does not document commentary publication time. Keep research fit off.
            ingest(c,rights,'sportradar',dict(fixture=feed['fixture'],innings=n,attempt=row['seq'],delivery=row['sm'],batter=roles[row['batter']],
              bowler=bowl[row['bowler']],venue=feed['venue'],observed=e['time'],published=None,text='. '.join(chunks),source_url=r['url']),now)
def eligible(row,now,rules):
    if row['expires'] is None:return row['feed']=='Wikinews'
    return row['expires']>now and rules.get(row['feed'],{}).get('scope')==row['scope']
def join(data,x,attempts,now):
    # Target clocks come only from a licensed linked timeline, never from score corrections or commentary itself.
    import observation26
    rules=grants(data,now)
    if not rules or not dbpath(data).is_file():return {}
    cfg=inc.paired(data,now)
    if not cfg:return {}
    game=next((g for g in cfg['fixtures'] if g['sportmonks']['fixture']==x['id'] and g['sportmonks']['venue']==x['venue_id']
       and g['format']==x['format'] and g['gender']==x['gender'] and p.instant(g['start'])==x['start'] and g['target']==x['target']),None)
    if not game:return {}
    with closing(observation26.connect(data)) as ob:
        clocks=ob.execute('select * from obs where scope=? and fixture=? and inning=? and until is null and expires>? order by seq',
            (observation26.digest(cfg),game['id'],x['innings'],now)).fetchall()
    with closing(conn(data,True)) as db:
        items=db.execute('select * from observations where game=? and inning=? and training=1',('sm-'+str(x['id']),x['innings'])).fetchall()
    valid={}
    for j,k in enumerate(clocks):
        if j>=len(attempts) or k['seq']!=j+1:return {}
        did,a,z,bat,runs,legal,w,wd,nb=attempts[j]
        if (k['sm'],k['runs'],k['bat'],k['wicket'],k['extra']=='wide',k['extra']=='no_ball')!=(did,runs,bat,w,wd,nb):return {}
        for f,role,pid in [('batters','batter',a),('bowlers','bowler',z)]:
            if cfg['observations26']['registry'].get(game['sportmonks'][f].get(str(pid)))!=k[role]:return {}
        valid[j]=k['event']
    return prefix_join(items,x,attempts,valid,rules,now)

def prefix_join(items,x,attempts,clocks,rules,now):
    joined=co.defaultdict(lambda:co.defaultdict(set))
    for row in items:
        pos=row['attempt']-1
        if not 0<=pos<len(attempts) or not row['training'] or pos not in clocks or not eligible(row,now,rules):continue
        if not row['published'] or not row['observed'] or not row['observed']<=row['published']<=row['received']:continue
        if abs(row['observed']-clocks[pos])>2 or row['ground']!=str(x['venue_id']):continue
        if (int(row['delivery']),int(row['batter']),int(row['bowler']))!=tuple(attempts[pos][:3]):continue
        tags=json.loads(row['features'])
        for target in range(pos+1,min(pos+13,len(attempts))):
            if not row['received']<clocks.get(target,0) or not clocks[pos]<clocks.get(target,0):continue
            joined[target][pos].update(t for t in tags['literal'] if not t.startswith('outcome/'))
    groups=('line','length','variation','movement','contact','shot','pitch','rotation','field','style')
    result={}
    for target,by in joined.items():
        rates=co.Counter()
        for pos,tags in by.items():
            for group in groups:
                found=[t for t in tags if t.startswith(group+'/')]
                if len(found)==1:rates.update(found)
        if rates:
            result[target]=[min(1.,rates[k+'/'+v]/len(by)) for k in groups for v in lang.GROUPS[k]]
    return result

def binding(data,now):
    approved=grants(data,now)
    if not approved or not dbpath(data).is_file():return None
    with closing(conn(data,True)) as db:
        return digest([sorted(x['scope'] for x in approved.values()),list(db.execute('select count(*),max(received) from observations where training=1 and expires>?',(now,)).fetchone())])

def linked_profiles(data,now):
    """Read-only assessment of covered text on the identical cache revision. No outcome estimate here."""
    rules=grants(data,now)
    if not rules:return dict(matched=0,conditions=[],rates=[],grids=0)
    import intake31,situation_evidence
    with intake31.LOCK:fixtures=intake31.BOX['fixtures'].copy()
    groups=co.defaultdict(set)
    with closing(conn(data,True)) as db:
        for v in db.execute("select * from observations where game like 'sm-%'"):
            if not eligible(v,now,rules):continue
            i=int(v['game'][3:]);n=v['inning'];idx=v['attempt']-1
            part=fixtures.get(i,{}).get('rows',{}).get(n)
            if not part:continue
            f,attempts=part
            if idx<0 or idx>=len(attempts) or str(f['venue_id'])!=v['ground']:continue
            if tuple(attempts[idx][:3])!=(int(v['delivery']),int(v['batter']),int(v['bowler'])):continue
            groups[i,n,idx].update(json.loads(v['features'])['literal'])
    rate=co.defaultdict(lambda:[0,0,0,0]);conditions=[];grids=0
    for (i,n,j),tags in groups.items():
        f,attempts=fixtures[i]['rows'][n]
        row=attempts[j];unit=5 if f['format']=='Hundred' else 6
        import features29
        cfg=features29.config(f['format']) if f['format'] in ('T20','ODI','List A','Hundred') else None
        balls=sum(v[5] for v in attempts[:j])
        phase='unclassified'
        if cfg:
            import engine_rules
            phase=engine_rules.phase(balls,cfg)
        tags=[t for t in tags if not t.startswith('outcome/')]
        for tag in tags:
            if sum(t.split('/')[0]==tag.split('/')[0] for t in tags)>1:continue
            for role,pid in [('batter',row[1]),('bowler',row[2])]:
                st=rate[role,pid,f['format'],f['date'][:7],phase,tag]
                st[0]+=1;st[1]+=row[3];st[2]+=row[4]==0;st[3]+=row[6]
            if tag.startswith('pitch/'):
                grid=None
                if f['status']=='Live' and f['received']<=now<=f['received']+90:
                    try:
                        with core.db()as c:
                            ev=situation_evidence.snapshot(c,f,now)
                            u=next((g for g in ev.get('weather',[]) if g.get('kind')=='estimate' and g['available']<=now and 0<=now-g['valid']<=1800),None)
                            if u:grid={k:u['values'].get(k) for k in ('air_c','spread_c','liquid_rain_mm')};grids+=1
                    except Exception:pass
                conditions.append(dict(venue=f['venue_id'],match=i,inning=n,id=row[0],phase=phase,tag=tag,grid=grid,asof=now))
    return dict(matched=len(groups),conditions=conditions[-40:],grids=grids,
        rates=[[*k,*v] for k,v in sorted(rate.items(),key=lambda x:-x[1][0])[:60]])
