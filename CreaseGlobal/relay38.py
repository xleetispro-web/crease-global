"""48-hour, licence-bound handoff. The transport ledger contains no account or model tables.
No API calls. The existing profile pairing key authenticates both data and acknowledgments.
Both receiving and sending machines independently check their grants on every tick.
"""
import re,json,secrets,time,sqlite3,threading,shutil,zlib,datetime as dt,msvcrt,hmac
from pathlib import Path
from contextlib import closing,contextmanager
import core,incremental31 as inc,intake31 as intake,observation26 as obs,field32,policy29
import vault,sync35 as wire
from sync35 import check,sha,enc
AGE=48*3600
BATCH=512
MAX=4*1024**2
HEADROOM=512*1024**2
LIMIT=512*1024**2
SOURCES=('sm','sr','words','weather','eval')
LOCK=threading.Lock()
def valid(p):
    return not p.is_symlink() and not p.is_junction() and (not p.exists() or p.is_file() and p.stat().st_nlink==1)
def ledger():
    return wire.local()/'relay38.db'
def connect(ro=False):
    p=ledger()
    check(valid(p))
    c=sqlite3.connect(p.as_uri()+('?mode=ro' if ro else '?mode=rwc'),uri=True,timeout=2)
    c.execute('pragma trusted_schema=off')
    if not ro:c.executescript("""
    pragma secure_delete=on;
    pragma synchronous=full;
    pragma auto_vacuum=incremental;
    create table if not exists queue(id primary key,side,src,scope,kind,at,expires,payload,verified);
    create table if not exists receipts50(batch text primary key,source text,items int,digest text,confirmed real,removed int);
    create index if not exists ready38 on queue(side,src,verified,at);
    create index if not exists expire38 on queue(expires);
    create table if not exists mark(k primary key,v);
    """)
    return c
def setmark(c,key,value):
    c.execute("insert or replace into mark values(?,?)",(key,enc(value)))
def count54(c,src,metric,n=1):
    key='transport54:'+src
    totals=get(c,key,{})
    totals[metric]=totals.get(metric,0)+n
    setmark(c,key,totals)
def get(c,key,default=None):
    row=c.execute("select v from mark where k=?",(key,)).fetchone()
    return json.loads(row[0]) if row else default
@contextmanager
def exclusive():
    path=wire.local()/'relay38.lock'
    check(valid(path))
    with path.open('a+b')as f:
        f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        try:yield
        finally:f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
def rights(now):
    # Same scope digests on each peer. A trial key on its own never qualifies.
    sm=inc.rights(core.DATA,now)
    grants={}
    if sm.get('transfer'):grants['sm']={sm['token']:sm['end']}
    try:
        # Permit a first download when a peer has approved mapping and rights but no prior observations.
        import providers
        sr=providers.configuration(core.DATA/'providers.json')
        end=obs.grant(sr,now)
        providers.approved_credentials(core.DATA,sr)
        if sr['observations26'].get('private_transfer') is True:grants['sr']={obs.digest(sr):end}
    except Exception:pass
    words=field32.grants(core.DATA,now,inbox=not (core.DATA/'server35.flag').exists())
    # Local extraction is separate from exporting derived records between devices.
    transferable={r['scope']:r['end'] for r in words.values() if r.get('transfer') is True}
    if transferable:grants['words']=transferable
    if policy29.active():grants['weather']={'Open-Meteo-private-CC-BY-4':None}
    import evaluation34
    policy=evaluation34.approval(now)
    if policy:grants['eval']={policy['scope']:policy['delete_by']}
    return grants,sm
def allowed(rules,src,token,expires,now):
    return token in rules.get(src,{}) and rules[src][token]==expires and (expires is None or now<expires)
def doc(scope,kind,at,key,value):
    return dict(scope=scope,kind=kind,received=at,key=key,data=value)
def view(path):
    check(valid(path))
    c=sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=1)
    c.row_factory=sqlite3.Row;c.execute('pragma trusted_schema=off')
    return c

def sport(sm,now):
    with intake.LOCK:games=intake.BOX['fixtures'].copy()
    for fid,g in games.items():
        if fid not in sm['ids'] or not sm['start']<=g['changed']<=g['time']<=now or g['changed']<=now-AGE:continue
        # Arrival and corrections can be handed off now. A closed card seal references
        # the already exported attempts. The 48-hour stability check stays on the laptop.
        for n,(x,items) in sorted(g['rows'].items()):
            if x['start']<sm['start']:continue
            keep='venue_id date format gender start team_ids league_id target batting_team'.split()
            base={k:x.get(k)for k in keep}
            proofs=[]
            for j,row in enumerate(items):
                def at(field):
                    dates=x.get(field) or []
                    return dates[j] if j<len(dates) else None
                event=x['events'][j]
                # The ordinary team wicket flag alone cannot credit a bowler.
                credit=event.get('credited_wicket') if row[6] else False
                value=dict(base,attempt=j+1,event=at('event_times'),updated=at('update_times'),
                        batter=row[1],bowler=row[2],bat=row[3],runs=row[4],legal=row[5],wicket=row[6],wide=row[7],nb=row[8],
                        extras=event['extras'],wide_runs=event.get('wide',0),nb_runs=event.get('noball',0),
                        credited_wicket=credit if type(credit)==bool else None)
                if g['status']=='Completed':proofs.append(sha(enc([row[0],value])))
                yield doc(sm['token'],'delivery',g['time'],[fid,n,row[0]],value)
            # Send the observed toss and confirmed player IDs once per innings, not on every ball.
            # No wire payload or names. This snapshot is descriptive, never backdated as a feature.
            # A complete ordered identity list records a withdrawal or reorder without adding totals.
            frame=dict(status=g['status'],changed=g['changed'],ids=[b[0] for b in items])
            if g['status']=='Completed':
                frame['closed54']=dict(innings=sorted(g['rows']),digest=sha(enc(proofs)),
                    context={k:x.get(k) for k in ('id','innings','venue','league','venue_id','league_id','date',
                    'format','gender','start','team_ids','target','batting_team','revised','follow_on','super_over','gaps')})
            profile=intake.context44(x)
            if profile:frame['selection']=profile
            yield doc(sm['token'],'order',g['time'],[fid,n],frame)
        if not g['rows']:yield doc(sm['token'],'withdrawn',g['time'],[fid],dict(changed=g['changed']))
    # No post-deadline re-export of older server research snapshots.
    if not (core.DATA/'crease.db').exists():return
    import major_research as mr
    with closing(view(core.DATA/'crease.db'))as db:
        if not db.execute("select 1 from sqlite_master where name='sm_publication'").fetchone():return
        for row in db.execute("""select s.seq,s.fixture,s.episode,s.inning,s.pos,s.received,s.built,s.valid_until,
           s.body,s.proof,p.issued,p.witness from sm_shadow s join sm_publication p using(seq)
           where p.issued between ? and ? order by s.seq""",(max(sm['start'],now-AGE),now)):
            fid,n,j=row[1],row[3],row[4]
            if fid not in sm['ids'] or row[5]<sm['start']:continue
            try:v=mr._valid(row)
            except ValueError:continue
            six=v.get('execution',{}).get('six29')or{}
            ps=six.get('probabilities') or []
            if len(ps)!=6 or six.get('state')!=v.get('state_id') or not six['trained']<=six['built']<=row[10]:continue
            y=ev=received=None
            snapshot=games.get(fid,{}).get('rows',{}).get(n)
            if snapshot:
                x,balls=snapshot
                if (0<j<len(balls) and row[10]<x['received'] and v['prefix']==mr._digest([x['delivery_ids'][:j],x['events'][:j]])
                    and v['target']==x['target'] and v['team']==x['batting_team']):
                    y=balls[j][6];ev=x['event_times'][j];received=x['received']
            # A missing event clock never becomes an independently verified score.
            timed=bool(ev and row[10]<ev<=row[7] and 0<=received-ev<=mr.LIFE)
            value=dict(prefix=v['prefix'],input_received=row[5],built=row[6],issued=row[10],event=ev,
                       actual=y,timed=timed,independent=False,model={k:six.get(k) for k in
                       ('state','version','trained','model_ids','probabilities','weights','blend','reference')},
                       brier=[(p-y)**2 for p in ps+[six['blend']]] if timed else None)
            yield doc(sm['token'],'prediction',received or row[10],[fid,n,j,row[9]],value)

def radar(grants,now):
    if not (core.DATA/'observations26.db').is_file():return
    with closing(view(core.DATA/'observations26.db'))as db:
        for token in grants:
            for table in ('obs','surface'):
                for r in db.execute('select * from '+table+' where scope=? and expires>? and received<=? order by received',(token,now,now)):
                    body=dict(r)
                    if r['expires']!=grants[token]:continue
                    key=[r['fixture'],r['inning'],body.get('seq'),r['received']]
                    # A withdrawal is timestamped at withdrawal, never at the original observation.
                    yield doc(token,table,body.get('until') or r['received'],key,body)
def words(grants,now):
    if not field32.dbpath(core.DATA).exists():return
    with closing(field32.conn(core.DATA,True))as db:
        for scope in grants:
            for r in db.execute('select * from observations where scope=? and expires>? and received<=?',(scope,now,now)):
                if r['expires']!=grants[scope]:continue
                safe={k:r[k] for k in 'feed attempt batter bowler ground observed published proof features training'.split()}
                yield doc(scope,'commentary',r['received'],[r['game'],r['inning'],r['delivery']],safe)
def weather(grants,now):
    import major_context as mc,conditions,major_http
    path=core.DATA/'crease.db'
    if not path.is_file():return
    with closing(view(path))as db:
        if not db.execute("select 1 from sqlite_master where name='weather_location'").fetchone():return
        pin=major_http.pin(core.DATA)
        if not pin:return
        for site,_ in mc.ALIASES.values():
            loc,scope=mc._location(site,pin)
            r=db.execute('select attempted,sample,proof,error from weather_location where location=? and scope=?',(loc,scope)).fetchone()
            if not r or r[3] or conditions.digest([loc,scope,r[0],r[1],r[3]])!=r[2]:continue
            sample=json.loads(r[1])
            if not r[0]<=sample['received']<=now:continue
            blocks=[dict(kind=v['kind'],valid=v['valid'],values=v['values']) for v in sample['blocks']]
            if blocks:yield doc(next(iter(grants)),'atmosphere',sample['received'],[site['venue'],sample['received']],
                dict(blocks=blocks,grid=sample.get('grid'),source='https://open-meteo.com/'))

def space(c):
    # Do not evict pending transfers to make more room for new work.
    return (shutil.disk_usage(ledger().parent).free>=HEADROOM+MAX and
            c.execute('pragma page_count').fetchone()[0]*c.execute('pragma page_size').fetchone()[0]<LIMIT-MAX)
def collect(c,src,rules,rows,now):
    if not space(c):return 'Storage hold'
    n=size=revised=deliveries=0
    damaged=get(c,'damaged:'+src)
    with c:
        for item in rows:
            token=item['scope'];at=item['received']
            if not now-AGE<at<=now or token not in rules[src] or not allowed(rules,src,token,rules[src][token],now):continue
            version=sha(enc(item['data']))
            key='seen:'+sha(enc([token,item['kind'],item['key']]))
            prev=get(c,key)
            if damaged and prev and prev[0]==version and at>=prev[1]:
                # A fresh copy can repair a damaged local row only if it reproduces
                # every byte of the exact earlier observation including both clocks.
                original=dict(item,received=prev[1])
                if sha(enc(original))!=damaged:
                    original['change_received']=prev[1]
                    if len(prev)>3 and prev[3]:original['replaces']=prev[3]
                raw=enc(original)
                if sha(raw)==damaged:
                    c.execute("update queue set payload=? where id=? and side='out' and verified is null",
                              (vault.transform(zlib.compress(raw),True),damaged))
                    setmark(c,'damaged:'+src,None);damaged=None
                    setmark(c,'repaired',get(c,'repaired',0)+1)
            if prev and (prev[0]==version or prev[1]>=at):continue
            if prev:item=dict(item,change_received=at,replaces=prev[2])
            raw=enc(item)
            check(len(raw)<MAX)
            k=sha(raw);body=vault.transform(zlib.compress(raw),True)
            added=c.execute("insert or ignore into queue values(?,'out',?,?,?,?,?,?,null)",
               (k,src,token,item['kind'],at,rules[src][token],body)).rowcount
            if not added:continue
            if item['kind']=='delivery':
                deliveries+=1
                revised+=int(bool(prev))
            setmark(c,key,[version,at,k,prev[2] if prev else None])
            n+=1;size+=len(body)
            if n>=BATCH*2 or size>=MAX:break
        if n:count54(c,src,'queuedRecords',n)
        if deliveries:
            count54(c,src,'newAttempts',deliveries-revised)
            count54(c,src,'revisedAttempts',revised)
    return n
def unpack(k,body):
    item=wire.unpack(vault.transform(body,False))
    check(sha(enc(item))==k)
    return item
def prune(c,rules,now):
    with c:
        for src,token,expiry in c.execute('select distinct src,scope,expires from queue').fetchall():
            if not allowed(rules,src,token,expiry,now):
                lost=c.execute("select count(*) from queue where src=? and scope=? and verified is null",(src,token)).fetchone()[0]
                if lost:
                    setmark(c,'unacknowledged_purged',get(c,'unacknowledged_purged',0)+lost)
                    setmark(c,'last_purge',dict(at=now,source=src,unacknowledged=lost,reason='Grant expired or withdrawn'))
                    setmark(c,'expired:'+src,get(c,'expired:'+src,0)+lost)
                n=c.execute("delete from queue where src=? and scope=?",(src,token)).rowcount
                setmark(c,'rights_purged',get(c,'rights_purged',0)+n)
        # A transport lease is never extended by a retry, missing ACK or laptop outage.
        # The two separately licensed archive copies use their own grant deadlines.
        for src,count in c.execute("select src,count(*) from queue where at<=? and verified is null group by src",(now-AGE,)).fetchall():
            setmark(c,'unacknowledged_purged',get(c,'unacknowledged_purged',0)+count)
            setmark(c,'last_purge',dict(at=now,source=src,unacknowledged=count,reason='48h transport expiry'))
            setmark(c,'expired:'+src,get(c,'expired:'+src,0)+count)
        removed=c.execute("delete from queue where at<=?",(now-AGE,)).rowcount
        if removed:setmark(c,'ttl_purged',get(c,'ttl_purged',0)+removed)
        c.execute("""delete from mark where k like 'seen:%' and json_extract(cast(v as text),'$[1]')<=?
                  and not exists (select 1 from queue where id=json_extract(cast(mark.v as text),'$[2]') and verified is null)""",
                  (now-AGE,))
        for src in SOURCES:
            damaged=get(c,'damaged:'+src)
            if damaged and not c.execute("select 1 from queue where id=? and verified is null",(damaged,)).fetchone():
                setmark(c,'damaged:'+src,None)
    c.execute('pragma incremental_vacuum(128)')
def path(cfg,kind):
    check(wire.channel(kind))
    root=Path(cfg['folder'])
    check(root.is_dir() and not root.is_symlink() and not root.is_junction())
    p=root/(kind+'.cg35')
    check(valid(p))
    return p
def forget(cfg,kind):
    p=path(cfg,kind)
    if p.exists():p.unlink()
def dispatch(c,cfg,src,now):
    move='move38-'+src;ack='ack38-'+src
    p=path(cfg,move);path(cfg,ack)
    pairing=hmac.digest(bytes.fromhex(cfg['key']),b'Crease pending relay frame','sha256').hex()
    tx=get(c,move)
    if tx:
        # Trust a receipt only for the exact immutable batch issued by this machine.
        rows=c.execute("select count(*) from queue where side='out' and verified is null and id in (select value from json_each(?))",
                       (json.dumps(tx['ids']),)).fetchone()[0]
        if rows!=len(tx['ids']) or tx['until']<=now:
            forget(cfg,move);tx=None
        else:
            try:reply=wire.receive(ack,cfg)
            except (OSError,ValueError):reply=None
            if (reply and reply[1]==dict(batch=tx['batch'],ids=tx['ids'],archive=archive_digest(src,tx['batch'],tx['ids']))
                and tx.get('pairing')==pairing and tx.get('build')==sha((core.ROOT/'FILES.sha256').read_bytes())):
                with c:
                    removed=c.execute("delete from queue where side='out' and src=? and verified is null and id in (select value from json_each(?))",
                                      (src,json.dumps(tx['ids']))).rowcount
                    check(removed==rows)
                    c.execute('insert or replace into receipts50 values(?,?,?,?,?,?)',
                              (tx['batch'],src,rows,reply[1]['archive'],now,removed))
                    count54(c,src,'archiveAcknowledged',removed)
                    setmark(c,'last_backup_ack',dict(at=now,batch=tx['batch'],rows=removed))
                    setmark(c,move,None)
                    setmark(c,'last_sync',now);setmark(c,'acknowledged',get(c,'acknowledged',0)+rows)
                forget(cfg,move)
                tx=None
            elif p.exists() and tx['until']>now+60 and tx.get('pairing')==pairing and tx.get('build')==sha((core.ROOT/'FILES.sha256').read_bytes()):
                if p.stat().st_size<=MAX*2 and sha(p.read_bytes())==tx['wire']:return 'Awaiting receipt'
        if not tx:
            with c:setmark(c,move,None)
    # A single outstanding frame per feed. A missing/damaged file is rebuilt from durable rows.
    packet=[];size=0;end=now+AGE
    for k,expiry,body in c.execute("""select id,expires,payload from queue where src=? and side='out' and verified is null
                order by at,rowid limit ?""",(src,BATCH)):
        try:item=unpack(k,body)
        except (OSError,ValueError,zlib.error):
            with c:setmark(c,'damaged:'+src,k)
            raise
        size+=len(enc(item))+128
        if packet and size>MAX:break
        # Old persisted rows and failed writes have the same original deadline.
        end=min(end,item['received']+AGE)
        if expiry is not None:end=min(end,expiry)
        packet.append([k,expiry,item])
    if not packet:
        if p.exists():forget(cfg,move)
        return 'Current'
    ids=[r[0] for r in packet]
    batch=sha(enc([src,packet]))
    wire.release(move,dict(batch=batch,packet=packet),cfg,end)
    check(valid(p) and p.stat().st_size<=MAX*2)
    with c:setmark(c,move,dict(batch=batch,ids=ids,until=end,sent=now,pairing=pairing,wire=sha(p.read_bytes()),
                              build=sha((core.ROOT/'FILES.sha256').read_bytes())))
    return 'Sent '+str(len(packet))

def apply(src,item,sm,now):
    if src=='sm' and item['kind'] in ('withdrawn','order'):
        # Withdraw old laptop study rows immediately when a newer revision
        # arrives. A replacement must pass the full settlement gate again.
        # Older pending frames have no change clock. Use their recorded receipt
        # only as a conservative invalidation cutoff, never as an event time.
        fid=item['key'][0];changed=item['data'].get('changed',item['received'])
        check(fid in sm['ids'] and item['scope']==sm['token'] and 0<changed<=item['received'])
        path=core.DATA/'research31.db'
        if path.exists():
            check(valid(path))
            with closing(sqlite3.connect(path.as_uri()+'?mode=rw',uri=True,timeout=2))as db,db:
                db.execute('pragma trusted_schema=off')
                db.execute('pragma secure_delete=on')
                db.execute("delete from approved31 where id=? and scope=? and changed<?",(fid,sm['token'],changed))
    # Only an independently licensed, already closed card can join temporary research.
    if src=='sm' and item['kind']=='settled':
        fid=item['key'][0];g=item['data']
        g=dict(g,rows={int(n):v for n,v in g['rows'].items()})
        check(inc.authorized({fid:g},sm,now))
        current=inc.buffer(core.DATA,{},sm,now).get(fid)
        if current and current['changed']>=g['changed']:return
        stored=inc.buffer(core.DATA,{fid:g},sm,now)
        check(stored[fid]['changed']==g['changed'])
    if src=='weather':
        # Distinct series. A time-specific live grid cannot stand in for a pre-match day forecast.
        import memory37 as mem
        data=item['data'];venue,at=item['key']
        check(at==item['received'] and data['source']=='https://open-meteo.com/' and item['kind']=='atmosphere')
        with closing(mem.open_db())as m,m:
            permit=mem.grant(m,'Open-Meteo','CC BY 4.0, private live grid',dict(retain=True,train=False))
            for block in data['blocks']:
                day=dt.datetime.fromtimestamp(block['valid'],dt.timezone.utc).date().isoformat()
                proof=mem.ident([item['key'],data['grid'],block])
                m.execute("""insert or ignore into facts(proof,kind,site,day,received,src,quality,permit,features)
                      values(?,'atmosphere38',?,?,?,?,'model grid, no direct dew measurement',?,?)""",
                   (proof,mem.ground(venue),day,now,data['source'],permit,json.dumps(dict(block,server_received=at,grid=data['grid']))))

def archive_digest(src,batch,ids):
    return sha(enc(['archive-and-backup-v1',src,batch,ids]))

def copies50():
    # Keep licence-bound payloads out of long-lived software rollback snapshots.
    folder=core.DATA.parent/'LicensedArchive50'
    check(not folder.is_symlink() and not folder.is_junction())
    folder.mkdir(exist_ok=True)
    return (folder/'history50.sqlite',folder/'history50-backup.sqlite')

def history_db(p,ro=False):
    check(valid(p))
    db=sqlite3.connect(p.as_uri()+('?mode=ro' if ro else '?mode=rwc'),uri=True,timeout=4)
    db.execute('pragma trusted_schema=off')
    if not ro:
        db.executescript("""
        pragma synchronous=full;
        pragma secure_delete=on;
        create table if not exists records(id text primary key,src,scope,kind,at,expires,payload blob,verified);
        create index if not exists source50 on records(src,kind,at);
        create index if not exists expiry50 on records(src,scope,expires);
        create table if not exists manifest(batch text primary key,src,scope,expires,ids text,digest,stamp);
        """)
    return db

def clear_restore54():
    # Only the fixed uncommitted scratch name, never the original or the mirror.
    scratch=copies50()[0].with_name('history50.pending54')
    for tail in ('-journal','-wal','-shm',''):
        temp=Path(str(scratch)+tail)
        check(valid(temp))
        if temp.exists():temp.unlink()
    return scratch

def expire50(rules,now):
    clear_restore54()
    for p in copies50():
        if not p.exists():continue
        with closing(history_db(p)) as db,db:
            for src,token,end in db.execute('select distinct src,scope,expires from records').fetchall():
                if allowed(rules,src,token,end,now):continue
                args=(src,token,end)
                db.execute('delete from manifest where batch in (select m.batch from manifest m,json_each(m.ids) j join records r on j.value=r.id where r.src=? and r.scope=? and r.expires is ?)',args)
                for table in ('manifest','records'):
                    db.execute('delete from '+table+' where src=? and scope=? and expires is ?',args)

def verify50(db,src,batch,ids,digest):
    check(db.execute('select ids,digest from manifest where batch=? and src=?',(batch,src)).fetchone()==(json.dumps(ids),digest))
    check(digest==archive_digest(src,batch,ids))
    for k in ids:
        r=db.execute('select scope,kind,at,expires,payload,verified from records where id=? and src=?',(k,src)).fetchone()
        check(r is not None and r[5]>0)
        item=unpack(k,r[4])
        check((item['scope'],item['kind'],item['received'])==r[:3])
        check(r[3] is None or r[5]<r[3])

def archive50(c,src,batch,ids,rules,now):
    # Independent SQLite commits and full readback of every new encrypted payload.
    # These are local redundant copies on one physical volume.
    check(not (core.DATA/'server35.flag').exists())
    check(shutil.disk_usage(ledger().parent).free>HEADROOM+4*MAX,'Storage hold')
    digest=archive_digest(src,batch,ids)
    payload=[]
    for k in ids:
        row=c.execute("select id,src,scope,kind,at,expires,payload,verified from queue where side='in' and src=? and id=?",(src,k)).fetchone()
        check(row and allowed(rules,src,row[2],row[5],time.time()))
        unpack(k,row[6])
        payload.append((*row[:7],row[7] or now))
    for p in copies50():
        with closing(history_db(p)) as db,db:
            db.executemany('insert or ignore into records values(?,?,?,?,?,?,?,?)',payload)
            # A batch can carry observations under multiple grants. Retire its
            # manifest at the first withdrawal of any of its component records.
            db.execute('insert or ignore into manifest values(?,?,?,?,?,?,?)',
                       (batch,src,payload[0][2],payload[0][5],json.dumps(ids),digest,now))
        with closing(history_db(p,True)) as db:
            verify50(db,src,batch,ids,digest)
    return digest

def restore50():
    """Offline recovery of a missing laptop history into an empty path only."""
    check(not (core.DATA/'server35.flag').exists())
    dst,src=copies50()
    check(not dst.exists() and valid(dst) and src.is_file())
    rules,_=rights(time.time())
    with closing(history_db(src,True)) as b:
        check(b.execute('pragma integrity_check').fetchone()==('ok',))
        for origin,token,end in b.execute('select distinct src,scope,expires from records'):
            check(allowed(rules,origin,token,end,time.time()))
        for k,body in b.execute('select id,payload from records'):unpack(k,body)
        for origin,batch,keys,digest in b.execute('select src,batch,ids,digest from manifest'):
            verify50(b,origin,batch,json.loads(keys),digest)
        with exclusive():
            candidate=clear_restore54()
            try:
                with closing(sqlite3.connect(candidate)) as a:
                    b.backup(a)
                    check(a.execute('pragma integrity_check').fetchone()==('ok',))
                now=time.time()
                rules,_=rights(now)
                for origin,token,end in b.execute('select distinct src,scope,expires from records'):
                    check(allowed(rules,origin,token,end,now))
                check(not dst.exists())
                candidate.rename(dst)
            finally:clear_restore54()

def receive(c,cfg,src,rules,sm,now):
    move='move38-'+src;ack='ack38-'+src
    p=path(cfg,move);reply=path(cfg,ack)
    if not p.exists():return 'Waiting'
    check(p.stat().st_size<=MAX*2)
    head,record=wire.receive(move,cfg)
    batch=record['batch'];rows=record['packet']
    check(0<len(rows)<=BATCH and batch==sha(enc([src,rows])))
    previous=get(c,'accepted:'+src)
    if previous:check(head['stamp']>previous[0] or (head['stamp']==previous[0] and batch==previous[1]))
    ids=[row[0]for row in rows];check(len(set(ids))==len(ids))
    check(space(c),'Storage hold')
    with c:
        for k,expiry,item in rows:
            check(k==sha(enc(item)) and allowed(rules,src,item['scope'],expiry,time.time()))
            check(0<item['received']<=now+60 and time.time()<head['expires']<=item['received']+AGE
                  and (expiry is None or head['expires']<=expiry))
            # Refresh only an unfinished checkpoint from the reauthenticated frame.
            # A crash or damaged staging page never qualifies a record for an ACK.
            c.execute("""insert into queue values(?,'in',?,?,?,?,?,?,null)
                on conflict(id) do update set payload=excluded.payload
                where queue.side='in' and queue.verified is null""",
                (k,src,item['scope'],item['kind'],item['received'],expiry,vault.transform(zlib.compress(enc(item)),True)))
    # Checkpoint the durable post-commit bytes before derived writes or ACK. Replays are idempotent.
    fresh=0
    for k in ids:
        body,verified=c.execute("select payload,verified from queue where side='in' and id=?",(k,)).fetchone()
        item=unpack(k,body)
        if verified is None:
            apply(src,item,sm,now)
            fresh+=1
    verified=time.time()
    digest=archive50(c,src,batch,ids,rules,verified)
    if fresh:
        check(verified<head['expires'])
        with c:
            c.executemany("update queue set verified=? where side='in' and verified is null and id=?",[(verified,k)for k in ids])
            count54(c,src,'dualCopyVerified',fresh)
            setmark(c,'received',get(c,'received',0)+fresh);setmark(c,'last_sync',verified)
    check(time.time()<head['expires'])
    with c:
        setmark(c,'accepted:'+src,[head['stamp'],batch])
        if fresh:setmark(c,'last_archive',dict(at=verified,batch=batch,rows=len(ids)))
    content=dict(batch=batch,ids=ids,archive=digest)
    if not fresh and reply.exists():
        try:
            if wire.receive(ack,cfg)[1]==content:return 'Already verified'
        except (ValueError,OSError):pass
    wire.release(ack,content,cfg,head['expires'])
    return 'Verified '+str(fresh)

def as_of(src,cut,kind=None):
    """Temporary, internal replay only. Preserve both clocks and require local availability.
    Revisions are ordered by original receipt. Consumers must check the current ordered
    identity list, withdrawals and event times before scoring a historical position.
    """
    now=time.time()
    check(src in SOURCES and 0<cut<=now)
    if (core.DATA/'server35.flag').exists():return
    rules,_=rights(now)
    if src not in rules:return
    primary,backup=copies50()
    if not primary.exists() or not backup.exists():return
    with closing(history_db(primary,True))as c,closing(history_db(backup,True)) as mirror:
        for k,token,end,body,verified in c.execute("""select id,scope,expires,payload,verified from records
          where src=? and at<=? and verified<=? and (? is null or kind=?) order by at,rowid""",
          (src,cut,cut,kind,kind)):
            if allowed(rules,src,token,end,time.time()):
                matched=mirror.execute('select payload from records where id=? and src=? and scope=? and expires is ?',(k,src,token,end)).fetchone()
                check(matched and (matched[0]==body or unpack(k,matched[0])==unpack(k,body)))
                item=unpack(k,body)
                if src=='words' and not item['data']['training']:continue
                yield dict(item,available=verified,expires=end,proof=k)

def storage(c,cfg,now,reply=False):
    role=cfg['role'];other='Laptop' if role=='Server' else 'Server'
    local='disk38-'+role;remote='disk38-'+other
    # An echoed random challenge confirms both directions. A valid one-way
    # heartbeat is evidence of contact, never an archive acknowledgement.
    barrier=sha(bytes.fromhex(cfg['key'])+(core.ROOT/'FILES.sha256').read_bytes())
    if get(c,'connector')!=barrier:
        with c:
            for k,value in [('connector',barrier),('peer',{}),('disk_at',0),('nonce',secrets.randbits(120)+1),('roundtrip',0)]:
                setmark(c,k,value)
    peer=get(c,'peer',{})
    if not path(cfg,local).exists() or get(c,'disk_at',0)<=now-300 or peer.get('nonce',0)!=get(c,'echo',0):
        pending=c.execute('select count(*) from queue where verified is null').fetchone()[0]
        meter=dict(free=shutil.disk_usage(ledger().parent).free,bytes=ledger().stat().st_size,pending=pending)
        meter.update(nonce=get(c,'nonce'),echo=peer.get('nonce',0),archived=int((get(c,'last_archive') or {}).get('at',0)))
        if role=='Laptop':
            import receipt48
            meter.update(receipt48.counters())
            file=wire.local()/'worker50.json'
            if file.is_file() and valid(file) and file.stat().st_size<1024:
                sample=json.loads(file.read_bytes())
                for k in ('check','fit','evaluation','fits'):
                    if type(sample.get(k))==int and sample[k]>=0:meter[k]=sample[k]
        if role=='Server':
            try:
                import rz_archive66
                with closing(rz_archive66.r.nowdb()) as private:
                    until=rz_archive66.trial_signal(private,now)
                if until:meter['rzUntil67']=until
            except Exception:pass
        try:
            import pc_follow
            meter.update(pc_follow.stamp(cfg))
        except Exception:pass
        wire.release(local,meter,cfg,now+AGE)
        with c:
            setmark(c,'disk_at',now)
            setmark(c,'echo',meter['echo'])
    if not reply and path(cfg,remote).exists():
        record=wire.receive(remote,cfg)
        if not record:return
        meta,d=record
        import receipt48
        metrics={k:v for k,v in d.items() if k in receipt48.KEYS}
        check(not metrics or (role=='Server' and receipt48.valid(metrics)))
        check({'free','bytes','pending','nonce','echo','archived'}<=set(d)-set(metrics)<={'free','bytes','pending','nonce','echo','archived','check','fit','evaluation','fits','rzUntil67','pcMajor','pcMinor','pcState','pcTime','pcFollow'} and all(type(v)==int and 0<=v<2**121 for v in d.values()))
        if meta['stamp']>get(c,'peer',{}).get('at',0):
            if role=='Laptop' and d.get('rzUntil67',0)>now and d.get('echo')==get(c,'nonce') and now-1800<meta['stamp']<=now+60:
                try:
                    import rz_archive66
                    rz_archive66.enable_trial_channels(cfg,d['rzUntil67'])
                except Exception:pass
            with c:
                if d['echo']==get(c,'nonce'):setmark(c,'roundtrip',meta['stamp'])
                setmark(c,'peer',dict(d,role=other,at=meta['stamp']))
            if d['nonce']!=get(c,'echo',0):
                # Answer a new challenge during the same exchange, including a manual check.
                with c:setmark(c,'disk_at',0)
                storage(c,cfg,now,reply=True)

def probe50():
    """Owner-requested contact only. Does not collect, unpause or grant a source."""
    cfg=wire.config()
    check(cfg.get('role')==('Server' if (core.DATA/'server35.flag').exists() else 'Laptop'))
    check(cfg.get('transfer') is True)
    with LOCK,exclusive(),closing(connect()) as c:
        with c:setmark(c,'disk_at',0)
        storage(c,cfg,time.time())
        if get(c,'roundtrip',0)>time.time()-1800:return 'Two-way exchange verified in the last 30 minutes.'
        if get(c,'peer',{}).get('at',0)>time.time()-1800:return 'Peer message verified. Waiting for the return check.'
        return 'Check sent to Exchange. Waiting for a signed response from the other computer.'

def sweep_exchange(c,cfg,rules,now):
    # The local exclusive relay lock covers our own writes. Remote temporary
    # files are left to the writing peer. No scanning outside the designated path.
    server=cfg['role']=='Server'
    root=wire.exchange_path(cfg,'move38-sm').parent
    names=['closed']+[prefix+src for src in SOURCES for prefix in ('move38-','ack38-')]
    for kind in names:
        own=server if kind=='closed' or kind.startswith('move38-') else not server
        if own:
            # Only clean our atomically named partials. 'closed' is also written by
            # manager35 outside this lock, so leave its current writer untouched.
            for p in root.glob('.'+kind+'.cg35.*.partial54'):
                if valid(p) and p.is_file() and re.fullmatch(r'[a-z0-9_]{8}',p.name.split('.')[-2]):
                    if kind!='closed' or p.stat().st_mtime<=now-60:p.unlink(missing_ok=True)
        file=path(cfg,kind)
        if not file.exists():continue
        src='sm' if kind=='closed' else kind.split('-')[1]
        if own and src not in rules:
            forget(cfg,kind)
            continue
        try:
            wire.expired_transport(kind,cfg,now)
        except (ValueError,OSError,KeyError,TypeError,zlib.error):
            # A damaged frame is never imported. The original writer may
            # repair it from the ledger, including after a key change.
            pass
    if server:
        for src in SOURCES:
            name='move38-'+src
            tx=get(c,name)
            if not tx:continue
            count,end=c.execute('select count(*),min(at+?) from queue where side=? and src=? and id in (select value from json_each(?))',
                                (AGE,'out',src,json.dumps(tx['ids']))).fetchone()
            if count!=len(tx['ids']) or tx['until']<=now or tx['until']>end:
                forget(cfg,name)
                with c:setmark(c,name,None)

def run(c,cfg,now,enabled):
    rules,sm=rights(now)
    if cfg['role']=='Laptop':expire50(rules,now)
    prune(c,rules,now)
    result={'status':'Checked','at':now,'added':{},'channels':{},'held':{}}
    server=cfg['role']=='Server'
    try:sweep_exchange(c,cfg,rules,now)
    except Exception as e:result['held']['transport cleanup']=type(e).__name__
    if not enabled:result['status']='Paused'
    for src in SOURCES:
        if enabled and server and src in rules:
            try:
                import evaluation34
                producer={'sm':sport,'sr':radar,'weather':weather,'words':words,'eval':evaluation34.export}[src]
                n=collect(c,src,rules,producer(sm if src=='sm' else rules[src],now),now)
                if type(n)==int:result['added'][src]=n
                else:result['held'][src]=n
            except Exception as e:result['held'][src]='Collection '+type(e).__name__
        try:
            if not enabled or src not in rules:
                if server:
                    tx=get(c,'move38-'+src)
                    if src not in rules or tx and tx['until']<=now:forget(cfg,'move38-'+src)
                result['channels'][src]='No current grant' if src not in rules else 'Paused'
            elif server:result['channels'][src]=dispatch(c,cfg,src,now)
            else:result['channels'][src]=receive(c,cfg,src,rules,sm,now)
        except Exception as e:result['held'][src+' transfer']='Storage hold' if str(e)=='Storage hold' else type(e).__name__
    if enabled:
        try:storage(c,cfg,now)
        except Exception as e:result['held']['peer storage']=type(e).__name__
    if enabled and not server and 'eval' in rules:
        try:
            import evaluation34
            result['evaluation34']=evaluation34.refresh(c,time.time())
        except Exception as exc:result['held']['evaluation34']=type(exc).__name__
    try:
        import transfer53
        result['profiles53']=transfer53.tick(cfg,now,enabled)
    except Exception as exc:
        result['profiles53']={'state':'Held · '+type(exc).__name__}
    if result['held']:result['status']='Partial'
    with c:setmark(c,'last',result)
    return result

def tick(manual=False):
    p=core.DATA/'manager35'
    paired=(p/'pair.dpapi').is_file()
    if not paired and not (p/'relay38.db').is_file():return {'status':'Unpaired'}
    if not LOCK.acquire(False):return {'status':'Busy'}
    try:
        with exclusive():
            # A disabled transfer or damaged credential must not pin expired BLOBs.
            cfg={}
            try:
                cfg=wire.config() if paired else {}
                if paired:check(cfg['role']==('Server' if (core.DATA/'server35.flag').exists() else 'Laptop'))
            finally:
                if cfg.get('transfer') is not True and (p/'relay38.db').is_file():
                    now=time.time()
                    rules,_=rights(now)
                    with closing(connect())as c:prune(c,rules,now)
                    if not (core.DATA/'server35.flag').exists():expire50(rules,now)
            if not paired:return {'status':'Unpaired'}
            if cfg.get('transfer') is not True:
                with closing(connect())as c:sweep_exchange(c,cfg,rights(time.time())[0],time.time())
                return {'status':'Paused'}
            enabled=(manual or (p/'auto').is_file()) and not (p/'pause').exists()
            if (core.DATA/'crease.db').exists():
                with closing(view(core.DATA/'crease.db'))as db:
                    if db.execute('select paused from live_controls').fetchone()[0]:enabled=False
            if cfg.get('role')=='Laptop' and enabled:
                try:
                    import rz_archive66
                    rz_archive66.laptop(cfg)
                except Exception as exc:
                    result='Roanuz held: '+type(exc).__name__
                else:result='Checked'
                with closing(connect())as c:return dict(run(c,cfg,time.time(),enabled),roanuz=result)
            with closing(connect())as c:return run(c,cfg,time.time(),enabled)
    except Exception as e:return {'status':'Held '+type(e).__name__}
    finally:LOCK.release()

def report():
    p=core.DATA/'manager35';file=p/'relay38.db'
    paired=(p/'pair.dpapi').is_file()
    out=dict(role='Server' if (core.DATA/'server35.flag').exists() else 'Laptop',paired=paired,hours=AGE//3600,
             status='Waiting' if paired else 'Unpaired',pending=0,overdue=0,received=0,acknowledged=0,last_sync=None,
             bytes=0,free=shutil.disk_usage(core.DATA if core.DATA.exists() else core.ROOT).free,counts=[],held={},
             alerts=[],damaged=[],oldest_pending=None,earliest_expiry=None,unacknowledged_purged=0,repaired=0)
    if not file.is_file():return out
    try:
        with closing(connect(True))as c:
            out.update(get(c,'last',{}))
            if 'evaluation34' in out:
                import evaluation34
                if not out['evaluation34'] or out['evaluation34'].get('scope')!=evaluation34.approval(time.time()).get('scope'):
                    out.pop('evaluation34',None)
            out['bytes']=file.stat().st_size
            contact=get(c,'peer')
            out['peer']={k:v for k,v in contact.items() if k not in ('nonce','echo')} if contact else None
            out['roundtrip']=get(c,'roundtrip',0)
            for k in ('last_sync','acknowledged','received','rights_purged','unacknowledged_purged','repaired'):out[k]=get(c,k,out.get(k,0))
            out['last_purge']=get(c,'last_purge')
            for name in ('last_archive','last_backup_ack'):out[name]=get(c,name)
            out['damaged']=[src for src in SOURCES if get(c,'damaged:'+src)]
            out['pending'],out['overdue'],out['oldest_pending'],out['earliest_expiry']=c.execute("""select count(*),coalesce(sum(at<=?),0),min(at),min(min(at+?,coalesce(expires,at+?)))
                 from queue where verified is null""",(time.time()-AGE,AGE,AGE)).fetchone()
            out['counts']=[list(r) for r in c.execute('select side,src,kind,count(*) from queue group by side,src,kind')]
            out['ttl_purged']=get(c,'ttl_purged',0)
            out['transport54']={src:get(c,'transport54:'+src,{}) for src in SOURCES}
            out['unsentExpiredBySource']={src:get(c,'expired:'+src,0) for src in SOURCES}
            if out['overdue']:out['alerts'].append('48h deadline passed. Expired staging data cannot be sent. Check the relay worker.')
            elif out['earliest_expiry'] and out['earliest_expiry']<=time.time()+3600:
                out['alerts'].append('Less than one hour left for pending transfers. Check both workers and the connection.')
            if out['unacknowledged_purged']:out['alerts'].append('Grant or transport window ended before receipt. Review unsynchronized purge totals.')
            if out['damaged']:out['alerts'].append('Data integrity hold. Automatic repair needs a byte-identical observation.')
            if paired and out.get('at',0)<time.time()-300:out['alerts'].append('Relay check overdue. Check local settings and service.')
            if out['alerts'] and out['status']=='Checked':out['status']='Attention'
    except (sqlite3.Error,OSError,ValueError):out['status']='Held'
    return out
