"""Append-only private cricket memory. One revision per audited scorebook.
Delivery keys are game/innings/attempt, including all illegal attempts. Exact event UTC is nullable."""
from contextlib import closing
import collections as co, datetime as dt, hashlib,json,math,sqlite3,time
import archive29 as ar,core,world,make_data,features29 as f
REV='memory-37.1'
KINDS=('player','batting','bowling','matchup','ground','pitch','weather','strategy','competition','commentary','error')
def check(v,msg='Inconsistent record'):
    if not v:raise ValueError(msg)
def ident(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,allow_nan=False,separators=(',',':')).encode()).hexdigest()
def open_db(ro=False):
    path=core.DATA/'memory37.db'
    check(not path.is_symlink() and not path.is_junction() and (not path.exists() or path.is_file() and path.stat().st_nlink==1))
    c=sqlite3.connect(path.as_uri()+('?mode=ro' if ro else '?mode=rwc'),uri=True,timeout=8)
    c.row_factory=sqlite3.Row
    c.execute('pragma trusted_schema=off')
    c.execute('pragma cache_size=-16384')
    if not ro:c.executescript("""
    create table if not exists books(id integer primary key,game,version unique,provider,sha,day,end,g,site,ground,comp,n,received,source,quality,hash,body);
    create index if not exists dates37 on books(g,end,game);
    create index if not exists site37 on books(site,end);
    create index if not exists venue37 on books(site,g,end,game);
    create index if not exists snapshot37 on books(provider,g,end,game,day,version,n,site);
    create index if not exists bygame37 on books(game,id);
    create table if not exists current37(game primary key,id unique);
    create table if not exists people(pid,id,stats,primary key(pid,id)) without rowid;
    create index if not exists team37 on people(id);
    create table if not exists revisions(id integer primary key,stamp,game,before,after,reason);
    create table if not exists states(k primary key,v);
    create table if not exists permits(id primary key,source,stamp,scope,rights,until);
    create table if not exists facts(id integer primary key,proof unique,kind,game,version,inning,j,delivery,pid,bowler,site,day,observed,published,received,src,quality,permit,features);
    create index if not exists facttime on facts(game,inning,j,received);
    create index if not exists playerfacts on facts(pid,day);
    create table if not exists runs(id primary key,g,started,updated,phase,trigger,split,model,hash,report,decision);
    create index if not exists jobs37 on runs(g,updated);
    create table if not exists logs(run,game,version,day,stamp,horizon,n,sha,body,primary key(run,game,horizon)) without rowid;
    create table if not exists faults(run,engine,horizon,kind,label,n,diff,bias,evidence,primary key(run,engine,horizon,kind,label)) without rowid;
    create table if not exists champions(g primary key,id,prior,stamp,scope);
    create table if not exists journal(seq integer primary key,stamp,kind,job,detail);
    create table if not exists pending(src primary key,stamp,reason,retry);
    """)
    return c
def state(c,key,default=None):
    z=c.execute('select v from states where k=?',(key,)).fetchone()
    return json.loads(z[0])if z else default
def store(c,k,v):c.execute('insert or replace into states values(?,?)',(k,json.dumps(v,allow_nan=False)))
def event(c,kind,key,**data):
    c.execute('insert into journal(stamp,kind,job,detail)values(?,?,?,?)',(time.time(),kind,key,json.dumps(data,allow_nan=False)))
def grant(c,source,basis,right,until=None):
    v=ident([source,basis,right,until])
    c.execute('insert or ignore into permits values(?,?,?,?,?,?)',(v,source,time.time(),basis,json.dumps(right,sort_keys=True),until))
    return v
def ground(name):
    return 'cs:venue:'+ident(' '.join(name.split()).casefold())[:24] if name and name!='-' else None
def record(k,n,j):return f'{k}/{n}/{j}'
# Fixed columns. Bowlers receive no credit for run outs, retirements or obstruction.
def empty():return [0]*18
CREDIT=('caught','bowled','lbw','stumped','caught and bowled','hit wicket')
def compact(obj):
    ids=obj['info']['registry']['people']
    stat=co.defaultdict(empty);frames=[];num=0
    for i,inn in enumerate(obj['innings'],1):
        rows=[];runs=legal=outs=0
        for ov in inn.get('overs',[]):
            for b in ov['deliveries']:
                a=ids[b['batter']];z=ids[b['bowler']];p=ids[b['non_striker']]
                check(a and z and p and len({a,z,p})==3,'Role collision')
                ex=b.get('extras',{});wide=ex.get('wides',0);nb=ex.get('noballs',0)
                r=b['runs'];y=r['total'];v=r['batter'];ok=int(not (wide or nb))
                out=next((x for x in b.get('wickets',()) if x['kind']!='retired hurt'),None)
                kind=out['kind'] if out else ''
                victim=ids.get(out['player_out'])if out else None
                bound=int(v in (4,6) and not r.get('non_boundary'))
                row=[a,p,z,ok,v,y,wide,nb,kind,victim,bound]
                rows.append(row);num+=1
                for who in (a,z,p):stat[who][17]+=1
                t=stat[a];t[0]+=1;t[1]+=int(not wide);t[2]+=v;t[3]+=bound;t[4]+=y==0
                t[6]+=int(v in (1,3));t[7]+=int(v==6 and bound)
                t=stat[z];t[8]+=1;t[9]+=ok;t[10]+=v+wide+nb;t[11]+=kind in CREDIT
                t[12]+=int(y==0);t[13]+=int(not ok);t[14]+=kind in ('bowled','lbw')
                t[15]+=bound
                if victim:stat[victim][5]+=1;stat[victim][16]+=kind in ('bowled','lbw')
                legal+=ok;runs+=y;outs+=bool(kind)
        frames.append([inn['team'],runs,legal,outs,rows])
    return frames,stat,num
def decoded(b):
    check(ar.digest(b['body'])==b['hash'],'Memory integrity')
    return ar.unpack(b['body'])
def history(c,pid,cut,g,limit=32):
    check(type(limit)is int and 0<limit<=200)
    return [dict(game=v['game'],day=v['end'],ground=v['site'],version=v['version'],values=json.loads(v['stats']))
        for v in c.execute("""select b.game,b.end,b.site,b.version,p.stats from people p cross join books b on p.id=b.id cross join current37 a on a.id=p.id
        where pid=? and b.end<? and g=? order by b.end desc,b.game desc limit ?""",(pid,cut,g,limit))]
def incoming(c,row,body,stats,source,version,medium='Cricsheet',quality='audited, day precision'):
    k=row['game'];prior=c.execute('select id from current37 where game=?',(k,)).fetchone()
    prior=prior[0] if prior else None
    now=time.time();site=ground(row['ground'])
    c.execute('insert or ignore into books values(null,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
      (k,version,medium,row['sha'],row['day'],row['end'],row['cohort'],site,row['ground'],row['competition'],row['attempts'],now,source,quality,ar.digest(body),body))
    i=c.execute('select id from books where version=?',(version,)).fetchone()[0]
    if prior==i:return 0
    c.executemany('insert or ignore into people values(?,?,?)',((p,i,json.dumps(t,separators=(',',':')))for p,t in stats.items()))
    c.execute('insert or replace into current37 values(?,?)',(k,i))
    c.execute('insert into revisions(stamp,game,before,after,reason)values(?,?,?,?,?)',(now,k,prior,i,'correction' if prior else 'arrival'))
    return row['attempts']
def version(row):
    return ident([REV,row['game'],row['sha'],row['day'],row['end'],row['cohort'],row['ground'],row['competition']])
def supplemental(c,db,src,pin,approved=()):
    """Audit append-only Cricsheet arrivals without mutating any frozen learner or its audit."""
    if not src.execute("select 1 from sqlite_master where type='table' and name='additions'").fetchone():
        check(not state(c,'supplement43'),'Supplemental source unavailable')
        return [],set()
    import zlib
    bad=set(r[0] for r in src.execute('select distinct id from revisions'))-set(approved)
    known={k for k, in db.execute('select game from audited')}
    refs={k for k, in db.execute("select semantic from audited where semantic<>''")}
    shas={k for k, in db.execute("select sha from audited where sha<>''")}
    today=dt.datetime.now(dt.timezone.utc).date().isoformat()
    latest=db.execute('select max(end) from audited').fetchone()[0]
    extra=[];held={};totals=co.Counter()
    current=state(c,'supplement43',{})
    with c:
        c.execute('create table if not exists inbound43(game,sha,ver,stamp,semantic,reason,primary key(game,sha,ver))')
        for g in src.execute('select g.*,a.sha as filehash from games g join additions a using(id) order by g.end,g.id'):
            k=g['id'];sha=g['filehash']
            if k in known:continue
            totals['seen']+=g['attempts']
            if k in bad:held[k]='conflicting revision';continue
            if g['end']>=today or g['date']>g['end']:held[k]='await complete day';continue
            if latest and g['end']<=latest:held[k]='backdated arrival';continue
            found=c.execute('select semantic,reason from inbound43 where game=? and sha=? and ver=?',(k,sha,ar.REV)).fetchone()
            if found:sig,why=found
            else:
                try:
                    h,obj=ar.source(src,pin,k)
                    check(h==sha)
                    parts,sig,gaps,unknown,why=ar.examine(g,obj)
                    if unknown:why='missing player identity'
                except (ValueError,TypeError,KeyError,IndexError,zlib.error,OverflowError):
                    sig,why='','integrity failed'
                c.execute('insert into inbound43 values(?,?,?,?,?,?)',(k,sha,ar.REV,time.time(),sig,why))
            if why or sig in refs or sha in shas:
                held[k]=why or 'duplicate';continue
            refs.add(sig);shas.add(sha)
            extra.append(dict(game=k,sha=sha,day=g['date'],end=g['end'],cohort=f.key(g['format'],g['gender']),
                ground=g['venue'],competition=g['competition'],attempts=g['attempts']))
            totals['audited']+=g['attempts']
        blocked=sorted({r[1] for r in db.execute('select game,cohort from audited') if r[0] in bad})
        row=dict(games=len(extra),counts=dict(totals),held=held,changed=sorted(bad),blocked=blocked)
        if current!=row:
            store(c,'supplement43',row)
            event(c,'source reconciliation','Cricsheet',**row)
    return extra,bad

def archive(c,seconds=15,stop=None):
    start=time.monotonic();n=added=0
    with closing(ar.connect(core.DATA,True))as db,world.database()as src,make_data.database()as pin:
        db.execute('begin')
        check(ar.read(db,'protocol')==f.REV and not ar.read(db,'blocked') and (ar.read(db,'progress')or{}).get('complete'),'Archive pending')
        rows=list(db.execute("select * from audited where excluded='' order by end,game"))
        import identity46
        patches=identity46.overlays(src,pin)
        extra,bad=supplemental(c,db,src,pin,patches)
        patched={}
        for row in rows:
            k=row['game']
            if k in patches and patches[k][0]==row['sha']:
                # Preserve actual match day. Use end as the conservative upper bound
                # for prior queries. Never backdate corrected identity knowledge.
                patched[k]=dict(row,sha=patches[k][1],end=max(row['end'],identity46.REVIEW_DAY),prior46=version(row))
        rows=[patched.get(r['game'],r) for r in rows]
        rows=[r for r in rows if r['game'] not in bad]+extra
        latest={k:(v,i)for k,v,i in c.execute("select b.game,b.version,b.id from books b join current37 a on a.id=+b.id where provider='Cricsheet'")}
        with c:
            grant(c,'Cricsheet','https://cricsheet.org/downloads/ ODC-By 1.0',dict(retain=True,train=True,derivative=True))
            for k in latest.keys()-{r['game']for r in rows}:
                c.execute('delete from current37 where game=?',(k,))
                c.execute("insert into revisions(stamp,game,before,reason) values(?,?,?,'withdrawal')",(time.time(),k,latest[k][1]))
        plan=[row for row in rows if latest.get(row['game'],(None,))[0]!=version(row)]
        blocked={v[0] for v in c.execute("select src from pending where reason='Role collision'")}
        plan=[row for row in plan if version(row) not in blocked]
        for row in plan:
            if time.monotonic()-start>seconds or stop and stop():break
            sha,obj=patches[row['game']][1:] if row['game'] in patched else ar.source(src,pin,row['game'])
            check(sha==row['sha'],'Archive revision')
            try:frames,stats,count=compact(obj)
            except ValueError as exc:
                if str(exc)!='Role collision':raise
                with c:
                    c.execute('insert or ignore into pending values(?,?,?,null)',(version(row),time.time(),'Role collision'))
                    event(c,'quarantine',row['game'],reason='Same identity in two simultaneous roles',n=row['attempts'])
                    c.execute('delete from current37 where game=?',(row['game'],))
                continue
            check(count==row['attempts'])
            body=ar.pack(frames)
            with c:
                quality='audited, day precision'
                if row['game'] in patched:
                    quality='team-scoped homonyms only' if row['game'] in identity46.DUAL else 'reviewed revision 2'
                added+=incoming(c,row,body,stats,'https://cricsheet.org/downloads/',version(row),quality=quality)
                if row['game'] in patched:
                    event(c,'identity audit',row['game'],previous=row['prior46'],current=version(row),scope=quality,available=row['end'])
                    c.execute("delete from pending where src=? and reason='Role collision'",(row['prior46'],))
                n+=1
                if n%500==0:event(c,'checkpoint','Cricsheet',books=n,rows=added)
        with c:
            if n:event(c,'intake','Cricsheet',books=n,rows=added,left=len(plan)-n)
            store(c,'pending',len(plan)-n)
    return dict(games=n,attempts=added,pending=len(plan)-n)

def trace(c,key,version=None,inning=None,through=None):
    """Return ordered, canonical observation vectors with an explicit timestamp precision."""
    b=c.execute('select b.* from books b join current37 l on l.id=+b.id where b.game=?',(key,)).fetchone()if version is None else c.execute('select *from books where game=? and version=?',(key,version)).fetchone()
    if not b:return
    for i,item in enumerate(decoded(b),1):
        side,total,legal,outs,balls=item[:5]
        if len(item)>5:i=item[5]
        if inning and i!=inning:continue
        for j,(a,p,z,ok,v,y,wide,nb,kind,victim,bound)in enumerate(balls,1):
            if through and j>through:break
            yield dict(delivery=record(key,i,j),game=key,inning=i,attempt=j,day=b['day'],end=b['end'],observed=None,received=b['received'],
                source=b['source'],hash=b['sha'],quality=b['quality'],version=b['version'],ground=b['site'],team=side,
                competition=b['comp'],batter=a,partner=p,bowler=z,legal=ok,bat=v,runs=y,wide=wide,noball=nb,
                dismissal=kind,player_out=victim,boundary=bound)
def matchup(c,a,z,g,cut):
    for row in c.execute("""select b.game,b.version from people p cross join people q on q.id=p.id
        cross join books b on b.id=p.id cross join current37 l on l.id=p.id
        where p.pid=? and q.pid=? and b.g=? and b.end<? order by b.end,b.game""",(a,z,g,cut)):
        for obs in trace(c,row[0],row[1]):
            if (obs['batter'],obs['bowler'])==(a,z):yield obs
