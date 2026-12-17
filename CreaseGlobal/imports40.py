"""Rights-confirmed structured file intake. Runs only in the desktop manager or isolated training worker."""
from pathlib import Path
from contextlib import closing
import csv,io,datetime,sqlite3,json,hashlib,os,re,time,zipfile,zlib
import core,manager35 as m
from sync35 import check,sha,enc
MB=1024**2
COLUMNS=m.COLUMNS
EXTRA='ground competition season team commentary technical pitch at toss bat wide noball non_striker target boundary'.split()
EXT=('.csv','.txt','.json','.zip','.docx','.pdf')
def schema(c):
    for sql in (
        'create table if not exists importgames40(game integer primary key,digest text)',
        'create table if not exists evidence40(game integer,inning integer,attempt integer,meta text,primary key(game,inning,attempt))',
        'create table if not exists imports40(digest text primary key,at real,name text,size integer,basis text,summary text)',
        'create table if not exists fits40(id text primary key,at real,body text)',
        'create table if not exists backlog40(id integer primary key,stamp real,fail integer,due real,error text)'):
        c.execute(sql)
def pdf(body):
    # A conservative subset. Only plain, literal Tj rows inside unencrypted text streams.
    check(body.startswith(b'%PDF-') and b'%%EOF'in body[-2048:]and b'/Encrypt'not in body)
    lines=[];total=0
    for mat in re.finditer(rb'(?m)^stream\r?\n',body):
        j=body.find(b'endstream',mat.end());check(j>0)
        data=body[mat.end():j]
        head=body[max(0,mat.start()-320):mat.start()].split(b'<<')[-1]
        if b'/Filter'in head:
            check(b'/FlateDecode'in head)
            obj=zlib.decompressobj()
            data=obj.decompress(data,12*MB-total+1)
            check(obj.eof)
        total+=len(data);check(total<=12*MB)
        for line in data.splitlines():
            row=re.fullmatch(rb'[ \t]*\(([^()\\\r\n]{1,4096})\)[ \t]*Tj[ \t]*',line)
            if row:lines.append(row[1])
            elif b'Tj'in line or b'TJ'in line:raise ValueError('Unsupported PDF text layout')
    check(lines)
    return b'\n'.join(lines)
def structured(name,raw,level=0):
    ext=Path(name).suffix.lower()
    if ext=='.pdf':raw=pdf(raw);ext='.csv'
    if ext=='.zip':
        check(not level)
        with zipfile.ZipFile(io.BytesIO(raw))as z:
            check(len(z.infolist())<=100 and sum(v.file_size for v in z.infolist())<=12*MB)
            for f in z.infolist():
                if not f.is_dir():
                    check(Path(f.filename).suffix.lower()in ('.csv','.txt','.json'))
                    yield from structured(f.filename,z.read(f),1)
        return
    if ext=='.docx':
        for row in m.parse(name,raw):yield row,{}
        return
    check(ext in EXT)
    text=raw.decode('utf-8-sig')
    if ext=='.json':
        import membership
        data=json.loads(text,object_pairs_hook=membership.no_duplicates)
        check(type(data)is list)
    else:
        reader=csv.reader(io.StringIO(text.strip()),strict=True)
        header=next(reader,[])
        check(len(set(header))==len(header)and set(COLUMNS)<=set(header)<=set(COLUMNS+EXTRA))
        data=(dict(zip(header,items,strict=True))for items in reader)
    for item in data:
        check(type(item)is dict and set(COLUMNS)<=set(item)<=set(COLUMNS+EXTRA))
        meta={}
        for k in EXTRA:
            v=item.get(k)
            if v is None or v=='':continue
            if k in ('bat','noball','wide'):v=m.integer(v,0,15)
            elif k in ('non_striker','target'):v=m.integer(v,1,10**12-1)
            elif k=='boundary':
                if type(v)is not bool:v=bool(m.integer(v,0,1))
            else:
                check(type(v)is str and v.isprintable()and len(v)<=(1600 if k=='commentary'else 160))
                if k=='at':
                    stamp=datetime.datetime.fromisoformat(v)
                    check(stamp.tzinfo and stamp.timestamp()<time.time())
            meta[k]=v
        yield [item[k]for k in COLUMNS],meta
def files(root):
    root=Path(root)
    check(root.is_absolute() and not str(root).startswith('\\\\') and ':'not in str(root)[2:])
    check(not any(p.is_symlink()or p.is_junction()for p in (root,*root.parents)))
    found=[];size=0
    for p in root.iterdir() if root.is_dir()else [root]:
        if not p.is_file()or p.suffix.lower()not in EXT:continue
        check(not p.is_symlink()and not p.is_junction()and p.stat().st_nlink==1)
        n=p.stat().st_size;size+=n
        check(n<=12*MB and size<=32*MB and len(found)<100)
        found.append(p)
    check(found);return sorted(found)
def inspect(c,p,basis):
    raw=p.read_bytes();check(len(raw)<=12*MB)
    digest=sha(raw)
    facts={};people=set();matches=set();rows=[]
    kinds={k:set()for k in ('ground','competition','season')}
    counts={k:0 for k in ('commentary','technical','pitch','at')}
    for row,meta in structured(p.name,raw):
        check(len(rows)<200000)
        rows.append(row)
        slot=tuple(m.integer(row[j],1,10**12-1)for j in (0,4,5))
        matches.add(slot[0]);people.update(int(r)for r in row[6:8])
        check(slot not in facts or facts[slot]==meta,'Conflicting delivery')
        facts[slot]=meta
    check(rows)
    old={k for k in matches if c.execute('select 1 from games where id=?',(k,)).fetchone()}
    added=m.ingest(c,rows,basis)
    new=set()
    for game in matches-old:
        # A duplicate match hash under a second ID never earns new credit.
        if c.execute('select 1 from games where id=?',(game,)).fetchone():
            c.execute('insert into importgames40 values(?,?)',(game,digest));new.add(game)
    for key,meta in facts.items():
        if not meta:continue
        for k in kinds:
            if k in meta:kinds[k].add(meta[k])
        for k in counts:counts[k]+=int(k in meta)
        if key[0]in new:
            c.execute('insert into evidence40 values(?,?,?,?)',(*key,json.dumps(meta,sort_keys=True)))
        elif key[0] in old:
            previous=c.execute('select meta from evidence40 where game=? and inning=? and attempt=?',key).fetchone()
            check(previous and json.loads(previous[0])==meta,'Changed match detected. Review source before replacing.')
    info=dict(rows=len(rows),matches=len(matches),players=len(people),added=added,duplicates=len(rows)-added,invalid=0,**counts,**{k:len(v)for k,v in kinds.items()})
    c.execute('insert or ignore into imports40 values(?,?,?,?,?,?)',(digest,time.time(),p.name,len(raw),basis,json.dumps(info)))
    return digest,info
def intake(path,basis,preview=False,pin=None):
    check(re.fullmatch(r'[A-Za-z0-9 ._/-]{6,80}',basis)and basis.strip(),'Provide the agreement reference')
    paths=files(path);m.space(300*MB)
    with closing(m.openlab())as c,c:
        schema(c);c.execute('begin immediate')
        details=[]
        for i,p in enumerate(paths):
            m.progress('Inspecting dataset '+str(i+1)+' of '+str(len(paths)))
            details.append(inspect(c,p,basis))
        n=sum(v['added']for _,v in details)
        digest=sha(enc([basis,details]))
        if preview:
            c.rollback()
            return 'Preview · '+str(len(details))+' files. Eligibility requires confirmed identity and rights. Counts summed per file.\n'+', '.join(k+' '+str(sum(v[k]for _,v in details))for k in details[0][1])+'\nReview ID '+digest
        if pin is not None:check(pin==digest,'File changed since preview')
        if n:c.execute('insert or replace into backlog40 values(1,?,0,?,null)',(time.time(),time.time()))
    return str(n)+' new attempts imported. Automatic evaluation queued for eligible new data.'if n else '0 new attempts. No repeat training.'
def fit(c):
    import customsix40
    schema(c)
    key=sha(enc([customsix40.VERSION,list(c.execute('select digest from importgames40 group by digest order by digest'))]))
    old=c.execute('select body from fits40 where id=?',(key,)).fetchone()
    if old:
        c.execute('delete from backlog40 where id=1')
        return json.loads(old[0])
    report=customsix40.train(c)
    if c.execute('select count(distinct day)from games').fetchone()[0]>=3:
        try:report['posterior']=m.custom(c)
        except ValueError as exc:
            if str(exc)!='No overlapping format and division in chronological holdout':raise
    c.execute('insert into fits40 values(?,?,?)',(key,time.time(),json.dumps(report,allow_nan=False)))
    c.execute('delete from backlog40 where id=1')
    return report
def tick():
    # Called under manager35.guard by the supervised offline worker, never on the server.
    import auto37
    if auto37.disabled() or not (core.DATA/'manager35'/'experiments.db').is_file():return 'Inactive'
    with closing(m.openlab())as c:
        schema(c)
        r=c.execute('select fail,due from backlog40 where id=1').fetchone()
        if not r or r[1]>time.time()or r[0]>=6:return 'Waiting'
        try:
            with c:
                c.execute('begin immediate')
                return fit(c)['status']
        except Exception as exc:
            with c:c.execute('update backlog40 set fail=fail+1,due=?,error=? where id=1',(time.time()+min(7200,180*2**r[0]),type(exc).__name__))
            raise
def report():
    p=core.DATA/'manager35'/'experiments.db'
    if not p.is_file():return {}
    with closing(sqlite3.connect(p.as_uri()+'?mode=ro',uri=True,timeout=2))as c:
        if not c.execute("select 1 from sqlite_master where name='imports40'").fetchone():return {}
        outstanding=c.execute('select fail,error from backlog40').fetchone()
        rec=c.execute('select body from fits40 order by at desc limit 1').fetchone()
        result=json.loads(rec[0])if rec else {}
        used=result.get('files',{});entries=[]
        for digest,stamp,name,size,stats in c.execute('select digest,at,name,size,summary from imports40 order by at desc limit 50'):
            file=used.get(digest,{})
            detail=json.loads(stats);detail['timestamps']=detail.pop('at',0)
            entries.append(dict(name=name,at=stamp,size=size,features=file.get('features'),result='Fit' if file.get('fit')else 'Holdout' if file.get('test')else 'No six-engine fit',**detail))
        state=('Training queued'if not outstanding[0]else 'Check import · '+str(outstanding[1])+' · attempts '+str(outstanding[0]))if outstanding else result.get('status','Waiting')
        return dict(files=entries,used=used,state=state,groups=result.get('groups',{}),posterior=result.get('posterior'))
