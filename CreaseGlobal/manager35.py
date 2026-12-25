"""Desktop manager. Separate process, no listener, offline except encrypted directory handoff."""
import os,sys,time,json,sqlite3,shutil,datetime,zipfile,io,csv,re,base64,ctypes,hashlib,msvcrt
from contextlib import closing,contextmanager
from pathlib import Path
import core,vault,sync35 as sync
from sync35 import check,enc,sha,local,save
COLUMNS='match,date,format,gender,innings,attempt,batter,bowler,runs,wicket,legal'.split(',')
MB=1024**2
class Paused(Exception):pass
class Busy(ValueError):pass
@contextmanager
def guard(wait_seconds=0):
    with (local()/'lock').open('a+b') as f:
        f.seek(0)
        until=time.monotonic()+min(30,max(0,wait_seconds))
        while True:
            try:
                msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
                break
            except OSError as exc:
                if exc.errno not in (11,13,36):raise
                if time.monotonic()>=until:raise Busy('Training manager already busy') from None
                time.sleep(.2)
        try:yield
        finally:f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
def status():
    p=core.DATA/'manager35';stamp=0;state='Not started';active=False
    if p.exists():
        try:
            row=json.loads((p/'state.json').read_bytes())
            state=row['state'];stamp=row['at']
            if row['active']:
                try:
                    with guard():state='Interrupted. Resume from the last checkpoint.'
                except ValueError:active=True
        except (OSError,ValueError,KeyError):pass
    return dict(active=active,state=state,at=stamp,role='Server' if (core.DATA/'server35.flag').exists() else 'Laptop',
        paired=(p/'pair.dpapi').exists(),automatic=(p/'auto').exists(),sync=(p/'last-sync').stat().st_mtime if (p/'last-sync').exists() else None)
def progress(state,active=True):
    save(local()/'state.json',enc(dict(at=time.time(),state=state,active=active)))
    if active and (local()/'pause').exists():raise Paused()
def space(n):
    check(shutil.disk_usage(local()).free>n+512*MB,'Insufficient free space. Free SSD space first.')
def table(c):
    c.executescript("""pragma trusted_schema=off;
    create table if not exists games(id integer primary key,day text,format text,gender text,source text,body text,hash text unique);
    create index if not exists chronology on games(day,id);
    create table if not exists models(rev integer primary key,stamp real,sha text unique,model blob,report text);
    create table if not exists selected(id integer primary key,rev integer,prior integer);
    """)
def parse(name,body,depth=0):
    ext=Path(name).suffix.lower()
    if ext in ('.zip','.docx'):
        check(not depth or ext=='.docx')
        with zipfile.ZipFile(io.BytesIO(body))as z:
            check(len(z.infolist())<=100 and sum(f.file_size for f in z.infolist())<=12*MB)
            if ext=='.docx':
                from xml.etree import ElementTree as et
                raw=z.read('word/document.xml')
                check(b'<!DOCTYPE' not in raw.upper() and b'\0' not in raw)
                tree=et.fromstring(raw)
                body='\n'.join(''.join(x.text or '' for x in p.iterfind('.//{*}t')) for p in tree.iterfind('.//{*}p')).encode()
                ext='.txt'
            else:
                for f in z.infolist():
                    if f.is_dir():continue
                    check(Path(f.filename).suffix.lower() in ('.json','.csv','.txt'))
                    yield from parse(f.filename,z.read(f),depth+1)
                return
    text=body.decode('utf-8-sig')
    if ext=='.json':
        import membership
        rows=json.loads(text,object_pairs_hook=membership.no_duplicates)
        check(type(rows)==list)
        for row in rows:
            check(type(row)==dict and set(row)==set(COLUMNS))
            yield [row[k]for k in COLUMNS]
    else:
        check(ext in ('.txt','.csv'))
        rows=csv.reader(io.StringIO(text.strip()),strict=True)
        check(next(rows,[])==COLUMNS,'Check the column names in the dataset template')
        yield from rows
def integer(x,lo,hi):
    check(type(x)in (int,str) and re.fullmatch('[0-9]{1,12}',str(x)) and lo<=int(x)<=hi)
    return int(x)
def ingest(c,rows,source):
    grouped={};count=0
    for row in rows:
        count+=1
        check(len(row)==11 and count<=200000)
        k,day,fmt,gender,n,j,a,b,r,w,l=row
        k=integer(k,1,10**12-1)
        check(type(day)==str and datetime.date.fromisoformat(day).isoformat()==day and day<datetime.date.today().isoformat())
        check(fmt in ('T20','ODI','T10','List A') and gender in ('male','female'))
        n=integer(n,1,2);j=integer(j,1,500)
        a,b=[integer(v,1,10**12-1)for v in (a,b)]
        check(a!=b)
        entry=grouped.setdefault(k,[day,fmt,gender,{}])
        check(entry[:3]==[day,fmt,gender])
        slots=entry[3].setdefault(n,{})
        record=[a,b,integer(r,0,15),integer(w,0,1),integer(l,0,1)]
        check(j not in slots or slots[j]==record,'Conflicting delivery')
        slots[j]=record
    added=0
    for k,(day,fmt,gender,innings) in grouped.items():
        data=[]
        for n in sorted(innings):
            entries=innings[n]
            check(sorted(entries)==list(range(1,len(entries)+1)),'Gap in attempt sequence')
            ordered=[entries[j]for j in sorted(entries)]
            maximum={'ODI':300,'List A':300,'T20':120,'T10':60}[fmt]
            check(sum(x[-1] for x in ordered[:-1])<maximum and sum(x[-2]for x in ordered[:-1])<10)
            data.append([n,ordered])
        sig=sha(enc([day,fmt,gender,data]))
        known=c.execute('select hash from games where id=?',(k,)).fetchone()
        check(not known or known[0]==sig,'Changed match detected. Review source before replacing.')
        if c.execute('insert or ignore into games values(?,?,?,?,?,?,?)',(k,day,fmt,gender,source,json.dumps(data),sig)).rowcount:added+=sum(len(x)for _,x in data)
    return added
def custom(c):
    """Fit player posterior means on earlier days. Never activate or train on the last days."""
    days=[r[0] for r in c.execute('select distinct day from games order by day')]
    check(len(days)>=3,'Need three or more distinct completed match dates')
    cut=days[max(1,len(days)*4//5)]
    data={};n=held=0;loss=[0.,0.];runs=[0.,0.]
    for day,fmt,gender,body in c.execute('select day,format,gender,body from games order by day,id'):
        for inning,balls in json.loads(body):
            for a,b,y,w,l in balls:
                root=fmt+'/'+gender
                keys=[root,root+'/a'+str(a),root+'/b'+str(b)]
                if day<cut:
                    for key in keys:
                        v=data.setdefault(key,[0,0,0])
                        v[0]+=1;v[1]+=w;v[2]+=y
                    n+=1
                elif root in data:
                    held+=1
                    for i,out,metric,square in [(1,w,loss,True),(2,y,runs,False)]:
                        base=data[root][i]/data[root][0]
                        adjusted=sum((data.get(k,[0]*3)[i]+80*base)/(data.get(k,[0])[0]+80) for k in keys[1:])/2
                        for arm,x in enumerate((base,adjusted)):metric[arm]+=abs(x-out)**(2 if square else 1)
    check(held,'No overlapping format and division in chronological holdout')
    provenance=sha(enc([r[0] for r in c.execute('select hash from games order by day,id')]))
    raw=enc(dict(model='role-shrinkage-35',counts=data,cut=cut,evaluation=provenance))
    summary=dict(training=n,test=held,cut=cut,brier=[v/held for v in loss],mae=[v/held for v in runs])
    result=c.execute('insert or ignore into models(stamp,sha,model,report) values(?,?,?,?)',(time.time(),sha(raw),raw,json.dumps(summary)))
    if result.rowcount:
        c.execute('insert or replace into selected values(1,?,(select rev from selected where id=1))',(result.lastrowid,))
    return summary
def openlab():
    p=local()/'experiments.db'
    check(not p.is_symlink() and not p.is_junction())
    c=sqlite3.connect(p)
    table(c)
    return c
def dataset(path,basis):
    import imports40
    return imports40.intake(path,basis)
def backup():
    with closing(openlab())as db:
        space((local()/'experiments.db').stat().st_size*2)
        dst=local()/('snapshot-'+secrets_hex()+'.new')
        check(not dst.exists() and not dst.is_symlink())
        with closing(sqlite3.connect(dst))as b:
            db.backup(b)
            check(b.execute('pragma quick_check').fetchone()[0]=='ok')
        key=local()/'backup.dpapi'
        if not key.exists():vault.write(key,secrets_hex())
        with dst.open('rb')as f:h=hashlib.file_digest(f,'sha256').digest()
        name=local()/('backup-'+str(time.time_ns())+'.db')
        save(name.with_suffix('.mac'),sync.hmac.digest(bytes.fromhex(vault.read(key)),h,'sha256'))
        os.replace(dst,name)
    return 'Backup checked and saved for custom datasets and their model history.'
def secrets_hex():return os.urandom(32).hex()
def restore():
    files=sorted(local().glob('backup-*.db'))
    check(files,'No local backup')
    p=files[-1]
    with p.open('rb')as f:h=hashlib.file_digest(f,'sha256').digest()
    check(sync.hmac.compare_digest(p.with_suffix('.mac').read_bytes(),sync.hmac.digest(bytes.fromhex(vault.read(local()/'backup.dpapi')),h,'sha256')))
    with closing(sqlite3.connect(p.as_uri()+'?mode=ro',uri=True))as c:
        check(c.execute('pragma quick_check').fetchone()[0]=='ok')
        backup()
        with closing(openlab())as dest:c.backup(dest)
    return 'Custom lab restored. Pre-restore backup retained.'
def rollback():
    with closing(openlab()) as c,c:
        row=c.execute('select rev,prior from selected').fetchone()
        check(row and row[1],'No prior custom candidate')
        raw,h=c.execute('select model,sha from models where rev=?',(row[1],)).fetchone()
        check(sha(raw)==h)
        c.execute('update selected set rev=prior,prior=rev')
    return 'Prior custom model restored. Production unchanged.'

def synchronize():
    cfg=sync.config()
    check(cfg.get('transfer'),'Configure a paired folder and confirm transfer rights first.')
    if cfg['role']=='Server':
        amount=sync.export_closed(cfg)
        result=f'{amount} authorized live attempts exported. '+sync.stage(cfg)
    else:
        packet=sync.receive('closed',cfg)
        result='No training packet available.'
        if packet:
            manifest,rows=packet
            p=local()/'received.json'
            prev=json.loads(p.read_bytes()) if p.exists() else {}
            check(prev.get('stamp',0)<=manifest['stamp'],'Replay of older records refused')
            if prev.get('sha')==manifest['sha']:result='No changed eligible attempts.'
            else:
                # Keep limited-duration provider inputs transient. Do not train custom uploads on them.
                with closing(sqlite3.connect(':memory:'))as c:
                    table(c)
                    n=ingest(c,rows,'permitted-live')
                    result=f'{n} authorized attempts validated in memory.'
                    if n and c.execute('select count(distinct day) from games').fetchone()[0]>=3:
                        scores=custom(c)
                        check(time.time()<manifest['expires'])
                        result+=' Player posterior experiment, test n='+str(scores['test'])+' Brier '+str([round(x,6)for x in scores['brier']])
                    if n:result+=' Temporary rights. No permanent player write.'
            save(p,enc(manifest))
    try:
        import govern37,live_validation
        policy=live_validation.journal._policy(core.DATA,time.time())
        if policy:result+=' '+govern37.exchange(cfg,policy['token'])
    except Exception as exc:result+=' Memory transfer held '+type(exc).__name__
    try:
        import relay38
        result+=' Rolling buffer · '+str(relay38.tick(manual=True).get('status','Checked'))
    except Exception as exc:result+=' Rolling sync held '+type(exc).__name__
    save(local()/'last-sync',b'checked')
    return result
def history():
    import research34 as r,features29 as f
    out=['Engine progress and chronological comparison','Rows show Brier before -> candidate. Lower is better. Shadow only.']
    import training35,evolution35
    import auto37
    import owner38,relay38,offsite38
    import control39
    room=control39.report()
    if room:
        out.append('Master Supervisor · '+room['master']['stage']+' · daily league profiles '+str(room['latest'][0]))
        for v in room['workers']:
            out.append(f"{v['i']:02d} {v['label']:<22} {v['status']:<22} {v['processed']:,} {v['units']}  pending {v['pending']}  retries {v['retries']}")
        out.append('20.19 League and venue corrections · historical, zero public weight')
        for k,(old,new,*_) in zip((*f.NAMES,'Combined'),room['study']['metrics']):
            out.append(f"  {k:<21} tested {room['study']['positions']:,}  {old:.8f} -> {new:.8f}")
        for row in room['study']['jobs'][:12]:
            out.append(row['group']+' / '+row['job']+' / '+(row['decision'] or 'In progress'))
    timeview=owner38.report()
    relay=relay38.report();safe=offsite38.report()
    out.extend(['72 h feed sync · '+relay.get('status','Pending')+' · pending '+str(relay['pending']),
      'Off-site recovery · '+safe['state'],str(safe.get('location')or''),
      'Time-aware research · zero customer weight','Player role screens '+str((timeview.get('trends')or{}).get('counts',{}))])
    for row in timeview.get('groups',[]):
        out.append(row['g']+'   '+row['phase']+'   '+str(row['decision'])+'   two-year pair rows '+str(row['support'].get('two years',0) if row['support']else 0))
        for k,old,new in zip((*f.NAMES,'Ensemble'),row['old'],row['new']):
            out.append(f"  {k:<21} test {new['n']:,}  {old['brier']:.8f} -> {new['brier']:.8f}")
    mem=auto37.report()
    if mem:
        games,balls,day=mem['archive']
        out.append(f'Permanent memory: {games:,} games / {balls:,} attempts through {day}.')
        out.append('Source facts '+str(mem['facts'])+'   Holds '+str(mem['held']))
        out.append('Background checks: '+str(mem['heartbeat']))
        for group,d in mem.get('trigger',{}).items():
            out.append(f"{group} since {d['previous']} | new match IDs {d['newIDs']}, revised inputs {d['changed']} | changed profiles {d['found']}/{d['games']}, attempts {d['n']}/{d['attempts']}, dates {d['dates']}/{d['days']}")
        for cycle in mem['cycles']:
            out.append(cycle['group']+' '+cycle['id']+' '+cycle['phase']+' '+str(cycle['decision']))
            for name,line in zip((*f.NAMES,'Combined'),cycle['scores']):
                out.append(f"  {name:<21} fit {cycle['fit']:,} test {cycle['n']:,} Brier {line[0]['brier']:.7f} -> {line[2]['brier']:.7f} ECE {line[2]['ece']:.6f}")
    latest=training35.report()
    if latest:
        out+=['All-date fits for future tests only']+[name+'   '+str(n) for name,n in zip(f.NAMES,latest['counts'])]
    for row in evolution35.report().get('groups',[]):
        out.append(row['group']+'   error correction fit '+str(row['fit'])+'   test '+str(row['test']))
        for name,line in zip((*f.NAMES,'Combined'),row['scores']):
            out.append('  '+name+'   %.7f -> %.7f'%(line[0]['brier'],line[2]['brier']))
    view=r.report()
    for group,job,stamp,detail in view.get('queue',[]):
        out.append(group+'   '+job+'   '+detail)
    for g in view.get('groups',[]):
        out.append(g['group']+'   '+g['version'][:12]+'   test '+str(g['test'])+'   '+('selected shadow' if g['active']==g['version'] else 'research'))
        for name,line,count in zip((*f.NAMES,'Combined'),g['metrics'],[*g['support'],g['trained']]):
            out.append(f"{name:<21} {count:>10,} supported   {line[0]['brier']:.7f} -> {line[-1]['brier']:.7f}   loss {line[0]['loss']:.5f} -> {line[-1]['loss']:.5f}")
    if not view.get('groups'):out+=['No fitted archive receipt. '+name+' pending.' for name in f.NAMES]
    for at,g,v,action in view.get('lifecycle',[]):out.append(str(datetime.datetime.fromtimestamp(at).date())+' '+g+' '+v+' '+action)
    if (local()/'experiments.db').exists():
        with closing(openlab())as c:
            for rev,h,body,sel in c.execute('select m.rev,m.sha,m.report,s.rev from models m left join selected s on m.rev=s.rev order by m.rev desc limit 8'):
                x=json.loads(body)
                out.append('Custom #'+str(rev)+' '+h[:12]+' '+('selected' if sel else '')+' n='+str(x['training'])+' test='+str(x['test'])+
                    ' Brier '+str([round(v,6)for v in x['brier']])+' run MAE '+str([round(v,4) for v in x['mae']]))
    return '\n'.join(out)
def train(mode):
    import players33,research34,archive29,train29
    check(mode in ('Full Historical Training','Incremental Training','Custom Dataset Training'))
    check(not (core.DATA/'server35.flag').exists(),'Laptop only. Server training disabled.')
    space(300*MB if mode.startswith('Custom') else 3*1024*MB)
    save(local()/'mode',mode.encode())
    if mode.startswith('Custom'):
        progress('Custom role model and chronological test')
        import imports40
        with closing(openlab())as c,c:
            result=imports40.fit(c)
            x=result.get('posterior')
            if not x:return 'Additional eligible match dates required. Champion unchanged.'
        return 'Custom player posterior fitted. Training '+str(x['training'])+'  Test '+str(x['test'])+'. Open Model history.'
    check((core.DATA/'library.db').exists() and (core.ROOT/'deliveries.sqlite').exists(),'Install the historical data pack on the laptop first.')
    if mode.startswith('Full'):
        import bootstrap
        progress('Verifying immutable historical files')
        bootstrap.prepare_data(core.ROOT,audit_only=True)
    while True:
        progress('Index player identities and new matches')
        n,_=players33.update(500)
        if n<500:break
    while True:
        progress('Archive permission, deduplication and feature checks')
        space(3*1024*MB)
        result=archive29.scan(core.DATA,budget=25)
        if result['complete']:break
    while True:
        progress('Historical engine fits. Reusing completed folds.')
        space(3*1024*MB)
        train29.build(core.DATA,budget=30)
        with closing(archive29.connect(core.DATA,True))as c:
            if (archive29.read(c,'fit') or {}).get('complete'):break
    progress('Six-engine rolling fit, calibration and test. Pause at next checkpoint.')
    # A checkpoint between groups keeps each stage resumable via the normal durable receipts.
    groups=research34.GROUPS
    try:
        for cohort in groups:
            progress(cohort+' - six joint estimators, calibration and test')
            research34.GROUPS=(cohort,)
            research34.run(True)
    finally:research34.GROUPS=groups
    progress('Checking next research revision')
    if (core.ROOT/'evolution35.py').is_file():
        import evolution35
        for cohort in evolution35.GROUPS:
            progress(cohort+' - behaviour and phase experiments')
            evolution35.run((cohort,))
        import training35
        progress('Refreshing eligible player and format models')
        training35.run()
        import context35
        context35.run()
        import deep36
        progress('Dated player profiles and reserved forward evaluation')
        deep36.update()
        if (local()/'auto').exists():
            import auto37
            auto37.step()
    return 'Cycle checked. Open Model history for support, held jobs and comparisons.'
def execute(op,q):
    if op=='pair':
        check(q['transfer'] is True)
        if sync.config():return 'A connector is saved. Use Connector to add another server without replacing the key.'
        sync.configure(q['folder'],q['role'],q['key'],True)
        return 'Pair settings encrypted under this Windows account. Restart server after role changes.'
    if op=='sync':
        import relay38
        result=relay38.tick(manual=True)
        return 'Relay '+result['status']+'. '+synchronize()
    if op=='deploy':return sync.deploy(sync.config())
    if op=='stage':
        cfg=sync.config()
        check(cfg.get('role')=='Laptop' and cfg.get('transfer'))
        return str(sync.export_models(cfg))+' research groups sent for isolated staging.'
    if op=='rollback' and (core.DATA/'server35.flag').exists():
        prior=local()/'prior.dpapi'
        check(prior.exists(),'No earlier staging package')
        pkg=json.loads(vault.read(prior))
        check(pkg['manifest']['expires']>time.time() and pkg['manifest']['app']==sha((core.ROOT/'FILES.sha256').read_bytes()))
        sync.validate_models(pkg['rows'])
        save(local()/'stage.dpapi',prior.read_bytes())
        return 'Previous research staging package restored. Champion unchanged.'
    check(not (core.DATA/'server35.flag').exists(),'Use the laptop for this operation.')
    if op=='train':return train(q['mode'])
    if op=='resume':
        saved=local()/'mode'
        if not saved.is_file():
            # No interrupted manual fit. Restore the ordinary low-priority autoscheduler.
            main('auto',{'value':True})
            return 'Automatic training resumed. No interrupted manual fit. Waiting for eligible changes.'
        return train(saved.read_text())
    if op in ('preview','import'):
        import imports40
        check(q['rights'] is True)
        return imports40.intake(q['path'],q['basis'],op=='preview',q.get('pin'))
    if op=='backup':return backup()
    if op=='restore':return restore()
    if op=='rollback':return rollback()
    raise ValueError()
def performance50():
    p=core.DATA/'manager35'/'pace50'
    mode=p.read_bytes() if p.is_file() else b'High'
    return 'Balanced' if mode==b'Balanced' else 'High'

def resources50():
    # Laptop process only. Thread ceilings are upper bounds for supported CPU backends.
    check(not (core.DATA/'server35.flag').exists())
    fast=performance50()=='High'
    cores=os.cpu_count() or 1
    threads=max(1,cores-2 if fast else cores//2)
    for var in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):
        os.environ[var]=str(threads)
    return (3 if fast else 1),threads

def connector50(q):
    """One explicit active peer, separate Exchange path for each saved laptop profile."""
    import relay38
    check(not (core.DATA/'server35.flag').exists())
    command=q['action']
    if command=='check':return relay38.probe50()
    active=sync.config()
    check(not active or active.get('role')=='Laptop')
    home=core.ROOT.parent
    def location(label):
        check(type(label)==str and re.fullmatch('[a-z0-9][a-z0-9_-]{0,23}',label))
        return home/('Exchange' if label=='primary' else 'Exchange-'+label)
    def profile(label):
        location(label)
        return local()/('connector-'+label+'.dpapi')
    if command=='list':
        names=sorted(p.stem[10:] for p in local().glob('connector-*.dpapi') if relay38.valid(p))
        name=active.get('connector','primary' if active else '')
        if name and name not in names:names.append(name)
        return dict(active=name,names=names,mode=performance50(),role='Laptop',contact=relay38.report().get('roundtrip'))
    if command=='pace':
        check(q['mode'] in ('High','Balanced'))
        save(local()/'pace50',q['mode'].encode())
        return 'Saved. Takes effect on the next laptop check.'
    label=q['label']
    p=profile(label)
    check(q.get('transfer') is True and relay38.valid(p))
    with guard(),relay38.exclusive():
        active=sync.config()
        check(not active or active.get('role')=='Laptop')
        if active:
            old=active.get('connector','primary')
            if old==label:return 'Already active. Existing key unchanged.'
            previous=profile(old)
            check(relay38.valid(previous))
            if previous.exists():check(json.loads(vault.read(previous))==active)
            else:vault.write(previous,enc(active).decode())
        if command=='add':
            if p.exists():return 'Name already in use. Choose a different name or select the saved connector.'
            path=location(label)
            path.mkdir(exist_ok=True)
            check(path.is_dir() and not path.is_symlink() and not path.is_junction() and not any(path.iterdir()))
            secret=q['key']
            check(re.fullmatch('[a-fA-F0-9]{64}',secret) and len(set(bytes.fromhex(secret)))>12)
            cfg=dict(folder=str(path),role='Laptop',key=secret.lower(),transfer=True,connector=label)
            for previous in local().glob('connector-*.dpapi'):
                check(relay38.valid(previous))
                prev=json.loads(vault.read(previous))
                if prev['key']==cfg['key'] or Path(prev['folder']).resolve()==path.resolve():
                    return 'Use a separate folder and key for a different server.'
            vault.write(p,enc(cfg).decode())
        else:
            check(command=='use' and p.is_file())
            cfg=json.loads(vault.read(p))
            check(cfg['role']=='Laptop' and cfg['transfer'] is True and cfg.get('connector','primary')==label)
            sync.exchange_path(cfg,'disk38-Laptop')
        vault.write(local()/'pair.dpapi',enc(cfg).decode())
        with closing(relay38.connect()) as c,c:
            for key,val in [('peer',{}),('roundtrip',0),('disk_at',0),('last_sync',None),('last_archive',None)]:
                relay38.setmark(c,key,val)
            for src in relay38.SOURCES:relay38.setmark(c,'accepted:'+src,None)
        return 'Laptop saved. Link only '+Path(cfg['folder']).name+' to the server Exchange. Run Check connection on both.'

def main(op,q):
    if op=='connector50':return connector50(q)
    if op=='status':return status()
    if op=='history':return history()
    if op=='pause':
        save(local()/'pause',b'pause')
        (local()/'auto').unlink(missing_ok=True)
        return 'Pause requested. Current transaction or cohort will finish before exit.'
    if op=='auto':
        if q['value'] is True:
            (local()/'pause').unlink(missing_ok=True)
            save(local()/'auto',b'on')
        else:(local()/'auto').unlink(missing_ok=True)
        return 'Preference saved. The installed laptop service continues with the window closed.'
    with guard():
        if op=='cycle' and not (local()/'auto').exists():return 'Automatic mode disabled.'
        if op=='sync' and (local()/'pause').exists():return 'Paused. Enable automatic transfer to resume.'
        if op in ('resume','train'):(local()/'pause').unlink(missing_ok=True)
        progress('Working on '+op)
        try:
            if op=='cycle':
                msg=''
                if sync.config():
                    try:msg=synchronize()+' '
                    except Exception:msg='Sync held. Check the pair, rights and availability. '
                if not (core.DATA/'server35.flag').exists():msg+=train('Incremental Training')
            else:msg=execute(op,q)
        except Paused:msg='Paused at a safe checkpoint. Resume Training to continue.'
        except Exception as e:
            msg='Held. '+(str(e) if type(e)==ValueError and str(e) and e.__traceback__.tb_next and e.__traceback__.tb_next.tb_frame.f_code.co_filename==__file__ and str(e)in SAFE else type(e).__name__+'. Review configuration, permissions, source format and free space.')
        progress(msg,False)
        return msg
SAFE={'No prior custom candidate','No local backup','Need three or more distinct completed match dates',
      'Provide the agreement reference','Check the column names in the dataset template','Conflicting delivery','Gap in attempt sequence',
      'Changed match detected. Review source before replacing.','Configure a paired folder and confirm transfer rights first.',
      'No matching application package','Several files differ. Use full application rollback.','No earlier staging package',
      'Both installations must use identical application manifests','Use the laptop for this operation.',
      'No overlapping format and division in chronological holdout','Insufficient free space. Free SSD space first.',
      'Laptop only. Server training disabled.','Install the historical data pack on the laptop first.','Use the Generate pairing key button'}
if __name__=='__main__':
    os.environ['CREASE_OFFLINE']='1'
    try:
        ct=ctypes.windll.kernel32
        ct.SetPriorityClass(ctypes.c_void_p(-1),0x4000)
        print(json.dumps(main(sys.argv[1],json.loads(sys.stdin.buffer.read() or b'{}'))))
    except Exception as exc:
        print(json.dumps('Unavailable. '+('Wait for the active operation.' if str(exc)=='Training manager already busy' else type(exc).__name__)))

def sync_tick(wait_seconds=0):
    # Service-side sync continues when the GUI is closed. Heavy local work has its own scheduler.
    if not (core.DATA/'manager35'/'pair.dpapi').exists():return {'status':'Unpaired'}
    if not (core.DATA/'manager35'/'auto').exists():return {'status':'Manual'}
    with core.db()as c:
        if c.execute('select paused from live_controls').fetchone()[0]:return {'status':'Paused'}
    with guard(wait_seconds):
        if (local()/'pause').exists():return {'status':'Paused'}
        last=local()/'last-sync'
        if last.exists() and last.stat().st_mtime>time.time()-3600:return {'status':'Waiting'}
        msg=synchronize()
        progress(msg,False)
        return {'status':'Checked'}

