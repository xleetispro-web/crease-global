"""Source-specific adapters. Temporary permissions never become permanent licences."""
import time,json,sqlite3,collections as co,hashlib,datetime as dt
from contextlib import closing
import core,archive29 as ar,memory37 as mem,field32,language32,history36,features29 as f
from memory37 import check,grant,ident,event
# Adapted facts from Wikinews contributors, CC BY 2.5. Exact event times are unknown.
# Source publication day is not an issuance timestamp. No target-day narrative may be a feature.
REVIEWED=[
 ('247505','2007-04-24','2007_Cricket_World_Cup_-_1st_Semi-Final:_Sri_Lanka_vs_New_Zealand',[
 (1,159,'7ed9fd56','d7c6af50',0,'bowled','The opener was bowled.'),
 (2,9,'eea6b7f1','a12e1d51',0,'lbw','An early wicket in the reply.'),
 (2,66,'b61a3e1a','bcce309e',0,'lbw','Second wicket of the reply.'),
 (2,140,'57efa3be','5bdcdb72',0,'caught','The partnership ended.'),
 (2,191,'f5390243','f233bbb4',6,'','Six immediately before the dismissal.'),
 (2,192,'f5390243','f233bbb4',0,'bowled','The batter missed the ball.'),
 (2,200,'4f629497','4ba44e19',0,'bowled','Fourth wicket for the bowler.')]),
 ('287873','2007-09-19','2007_ICC_World_Twenty20:_England_vs_India',[
 (1,j,'1c914163','eba6a852',6,'','A six in the sequence against Broad.')for j in range(119,125)]),
 ('287879','2007-09-24','India_defeat_Pakistan_in_2007_ICC_World_Twenty20_final',[
 (1,85,'1c914163','16dfcc19',0,'caught and bowled','Return catch by the bowler.'),
 (1,97,'4a8a2e3b','16dfcc19',0,'bowled','Bowled by Gul.')])]
def append(c,k,n,j,day,url,permit,tags,proof,feed='commentary',observed=None,published=None):
    book=c.execute('select b.* from books b join current37 l on b.id=l.id where b.game=?',(k,)).fetchone()
    check(book is not None and n>0 and j>0)
    a,_,z=mem.decoded(book)[n-1][4][j-1][:3]
    check(book['day']<=day and 'conflicts' in tags)
    if tags['conflicts']:return 0
    return c.execute("""insert or ignore into facts values(null,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
       (ident([book['version'],proof]),feed,k,book['version'],n,j,mem.record(k,n,j),a,z,book['site'],day,observed,published,
       time.time(),url,'matched to source, date only' if not published else 'verified time',permit,json.dumps(tags))).rowcount
def wiki(c):
    count=0
    with c:
        rule=grant(c,'Wikinews','https://en.wikinews.org/wiki/Wikinews:Copyright • adapted facts • CC BY 2.5',
           dict(retain=True,extract=True,training='later games only, no live clock'))
        for key,day,page,entries in REVIEWED:
            book=c.execute('select b.* from books b join current37 a on b.id=a.id where b.game=?',(key,)).fetchone()
            if not book:continue
            data=mem.decoded(book)
            for n,j,a,z,v,method,text in entries:
                b=data[n-1][4][j-1]
                check((b[0],b[2],b[4],b[8])==(a,z,v,method),'Commentary alignment')
                info=language32.extract(text);info.update(bat=v,dismissal=method,retrospective=True)
                count+=append(c,key,n,j,day,field32.WIKI+page,rule,info,ident([page,n,j,text]))
        if field32.dbpath(core.DATA).is_file():
            with closing(field32.conn(core.DATA,True))as base:
                for row in base.execute("select * from observations where feed='Wikinews' and expires is null"):
                    k=row['game'];n=row['inning'];j=row['attempt']
                    if k not in field32.OPEN or not any((j,row['batter'],row['bowler'])==x[:3]for x in field32.OPEN[k][3]):continue
                    if c.execute("select 1 from current37 where game=?",(k,)).fetchone():
                        count+=append(c,k,n,j,row['day'],row['source'],rule,json.loads(row['features']),row['proof'])
        if count:event(c,'new commentary','Wikinews',received=count,observed='post-match')
    return count
def registry(c):
    import incremental31 as inc
    now=time.time();seen={}
    def scope(source,right):
        with c:
            grant(c,source,'Existing scoped provider controls',right,right.get('expiry'))
            seen[source]=right
    for name in ('Sportmonks','Sportradar','Gemini','Open-Meteo','commentary32'):
        try:
            if name=='Sportmonks':
                a=inc.rights(core.DATA,now)
                scope(name,dict(retain=False,grant_count=len(a.get('ids',[])),expiry=a.get('end'),scope=a.get('token'),temporary=bool(a)))
            elif name=='Sportradar':scope(name,dict(retain=False,temporary=bool(inc.paired(core.DATA,now)),trial='diagnostics only'))
            elif name=='Gemini':scope(name,dict(retain=False,derived='context35 reviewed labels subject to original grant'))
            elif name=='Open-Meteo':scope(name,dict(retain=True,train='private only, venue day',conditions='https://open-meteo.com/en/terms'))
            else:
                rights=field32.grants(core.DATA,now)
                scope(name,dict(retain=False,temporary=[(k,x['scope'],x['end'],x['fit'])for k,x in sorted(rights.items())]))
        except Exception:scope(name,dict(retain=False,temporary=False))
    with c:mem.store(c,'rights',seen)
def imports(c):
    p=core.DATA/'manager35'/'experiments.db'
    if not p.is_file():return 0
    check(p.stat().st_nlink==1 and not p.is_symlink() and not p.is_junction())
    import sync35 as sync
    count=0
    with closing(sqlite3.connect(p.as_uri()+'?mode=ro',uri=True))as src:
        src.execute('pragma trusted_schema=off')
        for k,day,fmt,gender,basis,body,digest in src.execute('select * from games order by day,id'):
            key='owner:'+str(k);scope=ident(basis);version=ident([key,scope,digest])
            if c.execute('select 1 from books where version=?',(version,)).fetchone():continue
            data=json.loads(body);check(digest==sync.sha(sync.enc([day,fmt,gender,data]))and basis!='permitted-live')
            stat=co.defaultdict(mem.empty);frames=[];n=0
            for i,balls in data:
                rows=[]
                for a,z,r,w,l in balls:
                    a,z='owner:'+str(a),'owner:'+str(z)
                    stat[a][0]+=1;stat[z][8]+=1;stat[a][4]+=r==0;stat[z][12]+=r==0
                    stat[z][9]+=l;stat[z][13]+=not l
                    rows.append([a,None,z,l,None,r,None,None,'unknown'if w else '',None,None]);n+=1
                frames.append([None,sum(b[5]for b in rows),sum(b[3]for b in rows),sum(bool(b[8])for b in rows),rows,i])
            row=dict(game=key,sha=digest,day=day,end=day,ground=None,competition=None,cohort=fmt+'/'+gender,attempts=n)
            with c:
                grant(c,'Owner import',scope,dict(retain=True,train=True,transfer=False))
                count+=mem.incoming(c,row,ar.pack(frames),stat,'owner:'+scope,version,'Owner','validated columns, partial context')
    return count
def forecasts(c):
    if not (core.DATA/'deep36.db').exists():return 0
    added=0
    with closing(history36.connect(True))as db,c:
        permit=grant(c,'Open-Meteo','https://open-meteo.com/ CC BY 4.0 • forecast summary',dict(retain=True,train='private only'))
        after=mem.state(c,'forecast_row',0)
        for i,v,d,t,sha,raw in db.execute("select rowid,venue,day,received,sha,body from weather where status='OK' and rowid>? order by rowid",(after,)):
            check(ar.digest(raw)==sha)
            x=ar.unpack(raw)
            check((v,d,t)==(x['venue'],x['day'],x['received']))
            proof=ident([sha,d,t])
            added+=c.execute("""insert or ignore into facts(proof,kind,site,day,received,src,quality,permit,features)
              values(?,'weather',?,?,?,'https://open-meteo.com/','venue-day forecast, not observed dew',?,?)""",
              (proof,mem.ground(v),d,t,permit,json.dumps(x['x']))).rowcount
            mem.store(c,'forecast_row',i)
    return added
def run(c):
    result={}
    for method in (registry,forecasts,imports,custom_cycle,wiki,notes,pitch):
        try:
            n=method(c);result[method.__name__]=n or 0
        except Exception as exc:
            c.rollback();result[method.__name__]='held '+type(exc).__name__
    with c:mem.store(c,'feed',result)
    return result

def notes(c):
    """Already-reviewed permanent feeds. Keep only canonical features and proofs, never prose."""
    import membership,context35 as cx,extract36
    root=core.DATA/'permitted37'
    if not root.exists():return 0
    check(root.is_dir() and not root.is_symlink() and not root.is_junction())
    total=0
    for folder in root.iterdir():
        try:
            check(folder.is_dir() and not folder.is_symlink() and not folder.is_junction())
            def read(p):
                check(p.is_file() and not p.is_symlink() and p.stat().st_nlink==1 and p.stat().st_size<=2*1024**2)
                return json.loads(p.read_bytes(),object_pairs_hook=membership.no_duplicates)
            scope=read(folder/'scope.json')
            check(scope['origin']in ('owner-original','open-licensed'))
            check(all(scope[k]is True for k in ('rights_checked','reviewed','permanent_storage','extraction','training','backup','automatic')))
            check(scope['basis'] and type(scope['basis'])is str and len(scope['basis'])<=180)
            from urllib.parse import urlsplit
            url=scope['source'];u=urlsplit(url)
            check(u.scheme=='https' and u.hostname and not u.username and not u.password and not u.query and not u.fragment and len(url)<=300)
            check(not any(u.hostname==s or u.hostname.endswith('.'+s)for s in ('sportmonks.com','sportradar.com','espncricinfo.com','cricbuzz.com')))
            with c:permit=grant(c,scope['origin'],ident(scope),dict(train=True,retain=True,transfer=False))
            for packet in sorted(folder.glob('*.news')):
                try:
                    import news39
                    with c:
                        total+=news39.import_items(c,read(packet),permit,url)
                except Exception as exc:
                    with c:mem.store(c,'feed-error/'+ident(str(packet)),type(exc).__name__)
            for packet in sorted(folder.glob('*.notes')):
                try:
                    entries=read(packet)
                    check(type(entries)is list and len(entries)<=1000)
                    digest=ident([permit,entries])
                    if mem.state(c,'notes/'+digest):continue
                    count=0
                    with c:
                        for x in entries:
                            k=x['game'];n=x['inning'];j=x['attempt']
                            check(type(k)is str and k.isnumeric() and type(n)is int and type(j)is int)
                            b=next(a for a in mem.trace(c,k,inning=n,through=j)if a['attempt']==j)
                            check((x['sha'],x['batter'],x['bowler'],x['ground'])==(b['hash'],b['batter'],b['bowler'],b['ground']))
                            obs,pub=x['observed'],x['published']
                            check(all(type(v)in (float,int)for v in (obs,pub)) and 0<obs<=pub<=time.time())
                            at=dt.datetime.fromtimestamp(obs,dt.timezone.utc).date()
                            check(dt.date.fromisoformat(b['day'])-dt.timedelta(days=1)<=at<=dt.date.fromisoformat(b['end'])+dt.timedelta(days=1))
                            check(dt.datetime.fromtimestamp(pub,dt.timezone.utc).date()>=dt.date.fromisoformat(b['day'])-dt.timedelta(days=1))
                            check(x['reviewed'] is True and type(x['text'])is str and 0<len(x['text'])<=1500)
                            gold=set(x['tags']);check(gold<=set(cx.TAGS))
                            extracted=language32.extract(x['text']);check(not extracted['conflicts'])
                            supported=gold.intersection(extracted['literal'])
                            if x.get('gemini_labels'):
                                check(scope.get('external_extraction')is True)
                                supported.update(extract36.reviewed(x['gemini_labels'],gold))
                            extracted['literal']=sorted(supported)
                            count+=append(c,k,n,j,b['day'],url,permit,extracted,ident([permit,x]),'commentary',obs,pub)
                        mem.store(c,'notes/'+digest,True)
                        event(c,'new commentary',permit,received=count)
                    total+=count
                except Exception as exc:
                    with c:mem.store(c,'feed-error/'+ident(str(packet)),type(exc).__name__)
        except Exception as exc:
            with c:mem.store(c,'source-error/'+ident(str(folder)),type(exc).__name__)
    return total
def custom_cycle(c):
    p=core.DATA/'manager35'/'experiments.db'
    if not p.exists():return
    import manager35
    with closing(manager35.openlab())as lab:
        if lab.execute('select count(distinct day) from games').fetchone()[0]<3:return
        digest=ident([v[0] for v in lab.execute('select hash from games order by day,id')])
        if mem.state(c,'custom')==digest:return
        with lab:out=manager35.custom(lab)
        with c:
            mem.store(c,'custom',digest)
            event(c,'partial-context import',digest,**out)
    return out['training']
def pitch(c):
    count=0
    with c:
        for z in c.execute("""select * from facts where kind='commentary' and id>? order by id""",(mem.state(c,'notes_head',0),)).fetchall():
            labels=[t for t in json.loads(z['features'])['literal']if t.startswith('pitch/')]
            if labels:
                count+=append(c,z['game'],z['inning'],z['j'],z['day'],z['src'],z['permit'],dict(literal=labels,conflicts=[]),ident(['pitch',z['proof']]),'pitch',z['observed'],z['published'])
            mem.store(c,'notes_head',z['id'])
    return count
