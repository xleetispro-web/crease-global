"""Rights-confirmed structured file intake. Runs only in the desktop manager or isolated training worker."""
from pathlib import Path
from contextlib import closing
import csv,io,datetime,sqlite3,json,hashlib,os,re,time,zipfile,zlib,stat,struct,subprocess
import core,manager35 as m
from sync35 import check,sha,enc
MB=1024**2
COLUMNS=m.COLUMNS
EXTRA='ground competition season team commentary technical pitch at toss bat wide noball non_striker target boundary'.split()
EXT=('.csv','.txt','.json','.zip','.docx','.pdf')
MAX_FILE=12*MB
MAX_FOLDER=32*MB
MAX_EXPANDED=48*MB
MAX_ROWS=200000
MAX_BATCH_ROWS=600000

def _plain(p,folder=False):
    x=p.lstat()
    kind=stat.S_ISDIR(x.st_mode) if folder else stat.S_ISREG(x.st_mode) and x.st_nlink==1
    check(kind and not getattr(x,'st_file_attributes',0)&stat.FILE_ATTRIBUTE_REPARSE_POINT,
          'Choose ordinary local files and folders without links.')
    return x
def _local(p):
    check(p.is_absolute()and not str(p).startswith('\\\\')and ':'not in str(p)[2:]
          and '..'not in p.parts and all(not os.path.isreserved(n)for n in p.parts[1:]),
          'Choose a local drive without special names or alternate streams.')
    for parent in reversed(p.parents):_plain(parent,True)
def _defender():
    """Use the fixed Windows scanner only if we can confirm an active, local-only configuration.
    Do not change operating-system policy, request updates, upload samples or silently remediate."""
    if os.name!='nt':return
    import ctypes
    try:
        buf=ctypes.create_unicode_buffer(32768)
        if ctypes.windll.shell32.SHGetFolderPathW(None,0x26,None,0,buf):return
        cli=Path(buf.value)/'Windows Defender'/'MpCmdRun.exe'
        if not ctypes.windll.kernel32.GetSystemDirectoryW(buf,len(buf)):return
        shell=Path(buf.value)/'WindowsPowerShell'/'v1.0'/'powershell.exe'
        if not cli.is_file() or not shell.is_file():return
        # No filename, data or supplied strings enter the command language.
        query=r"""$ErrorActionPreference='Stop'
$module="$PSHOME\Modules\ConfigDefender\ConfigDefender.psd1"
if (-not [System.IO.File]::Exists($module)) {$module="$PSHOME\Modules\Defender\Defender.psd1"}
Import-Module -Name $module
$s=Get-MpComputerStatus
$p=Get-MpPreference
if ($s.AMServiceEnabled -eq $true -and $s.AntivirusEnabled -eq $true -and
    $null -ne $p.MAPSReporting -and [int]$p.MAPSReporting -eq 0 -and
    [int]$p.SubmitSamplesConsent -eq 2) {exit 0}
exit 1"""
        result=subprocess.run([str(shell),'-NoLogo','-NoProfile','-NonInteractive','-Command',query],
            cwd=shell.parent,timeout=8,creationflags=subprocess.CREATE_NO_WINDOW,
            stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        if result.returncode==0:return cli
    except (OSError,subprocess.SubprocessError):return
def _scan(scanner,path):
    if not scanner:return False
    try:
        result=subprocess.run([str(scanner),'-Scan','-ScanType','3','-File',str(path),'-DisableRemediation'],
            cwd=scanner.parent,timeout=45,creationflags=subprocess.CREATE_NO_WINDOW,
            stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        check(result.returncode==0,'Windows Defender did not clear this file. Import stopped.')
    except (OSError,subprocess.SubprocessError):
        raise ValueError('Local security scan could not finish. Import stopped.')from None
    return True
def _source(path,scanner):
    _local(path)
    before=_plain(path)
    check(0<before.st_size<=MAX_FILE and path.suffix.lower()in EXT)
    with path.open('rb')as f:
        check(os.path.samestat(before,os.fstat(f.fileno())))
        scanned=_scan(scanner,path)
        raw=f.read(MAX_FILE+1)
        after=_plain(path)
        check(os.path.samestat(before,after)and before.st_mtime_ns==after.st_mtime_ns and
              len(raw)==before.st_size==after.st_size,'File changed while being checked.')
    return raw,scanned
def _archive(raw):
    """Preflight a small single-disk central directory before allocating ZipInfo objects."""
    check(raw.startswith(b'PK\x03\x04'))
    end=raw.rfind(b'PK\x05\x06',max(0,len(raw)-65557))
    check(0<end<=len(raw)-22)
    disk,first,entries,count,size,pos,comment=struct.unpack_from('<4H2LH',raw,end+4)
    check(disk==first==0 and 0<entries==count<=100 and pos+size==end and size<=512*1024
          and end+22+comment==len(raw),'Use one ZIP with up to 100 ordinary entries.')
    z=zipfile.ZipFile(io.BytesIO(raw))
    try:
        check(len(z.infolist())==count)
        seen=set();expanded=0
        for item in z.infolist():
            name=item.filename
            plain=name.rstrip('/')
            check(plain and len(name)<=240 and name==item.orig_filename and '\\'not in name
                and all(x not in ('','.', '..')and ':'not in x and x.isprintable()and not os.path.isreserved(x)
                        for x in plain.split('/'))and plain.casefold()not in seen,'Unsafe or duplicate archive member.')
            seen.add(plain.casefold())
            mode=stat.S_IFMT(item.external_attr>>16)
            check(not item.flag_bits&1 and mode in (0,stat.S_IFDIR if item.is_dir()else stat.S_IFREG)
                  and item.compress_type in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED))
            expanded+=item.file_size
            check(expanded<=MAX_FILE and (not item.is_dir()or not item.file_size),'Expanded dataset exceeds 12 MiB.')
    except Exception:
        z.close();raise
    return z
def _read(z,item):
    with z.open(item)as stream:body=stream.read(item.file_size+1)
    check(len(body)==item.file_size)
    return body
def _docx(raw):
    # Read bounded text only. Never resolve external references, start Office or run macros.
    import xml.etree.ElementTree as et
    with _archive(raw)as z:
        check('word/document.xml'in z.namelist())
        for item in z.infolist():
            if item.is_dir():continue
            key=item.filename.lower()
            check(key.endswith(('.xml','.rels','.jpeg','.png','.jpg','.gif','.emf','.wmf'))and
                  not any(k in key for k in ('vbaproject','embeddings/','activex/')))
            if key.endswith('.rels'):
                rel=_read(z,item)
                check(not re.search(rb'\bTargetMode\s*=\s*["\x27]External',rel,re.I)and b'\0'not in rel)
        data=_read(z,z.getinfo('word/document.xml'))
    check(b'<!DOCTYPE'not in data and b'<!ENTITY'not in data and b'\0'not in data)
    lines=[];depth=items=0;parts=[]
    for kind,node in et.iterparse(io.BytesIO(data),('start','end')):
        tag=node.tag.rsplit('}',1)[-1]
        if kind=='start':
            depth+=1;items+=1
            check(depth<=64 and items<=350000 and tag not in ('instrText','fldSimple','altChunk','object'))
            if depth==1:check(tag=='document')
            if tag=='p':parts=[]
        else:
            if tag=='t':parts.append(node.text or '')
            if tag=='p':
                line=''.join(parts).strip()
                if line:lines.append(line)
            node.clear();depth-=1
    return '\n'.join(lines).encode()
def _json_items(text):
    # Decode one record at a time. Handle all supplied text as inert data.
    import membership
    parser=json.JSONDecoder(object_pairs_hook=membership.no_duplicates)
    space=re.compile(r'[ \t\r\n]*')
    p=space.match(text).end();check(text[p:p+1]=='[')
    p=space.match(text,p+1).end()
    while text[p:p+1]!=']':
        check(text[p:p+1]=='{')
        row,end=parser.raw_decode(text,p)
        check(end-p<=20000 and type(row)is dict and len(row)<=len(COLUMNS)+len(EXTRA))
        yield row
        p=space.match(text,end).end()
        if text[p:p+1]==']':break
        check(text[p:p+1]==',')
        p=space.match(text,p+1).end()
        check(text[p:p+1]=='{')
    check(space.match(text,p+1).end()==len(text))
def _budget(quota,amount):
    if quota is not None:
        quota['expanded']+=amount
        check(quota['expanded']<=MAX_EXPANDED,'Choose a batch with at most 48 MiB of extracted content.')
        check(time.monotonic()<=quota['until'],'Import time limit reached. Try a smaller batch.')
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
    check(not re.search(rb'/(?:OpenAction|AA|JS|JavaScript|Launch|XFA|EmbeddedFiles?|RichMedia|SubmitForm)\b',body,re.I))
    lines=[];total=offset=streams=0
    start=re.compile(rb'(?m)^stream\r?\n')
    while mat:=start.search(body,offset):
        j=body.find(b'endstream',mat.end());check(j>0)
        offset=j+len(b'endstream');streams+=1
        check(streams<=1000)
        data=body[mat.end():j]
        head=body[max(0,mat.start()-320):mat.start()].split(b'<<')[-1]
        if b'/Filter'in head:
            check(b'/FlateDecode'in head)
            obj=zlib.decompressobj()
            data=obj.decompress(data,MAX_FILE-total+1)
            check(obj.eof and not obj.unused_data.strip())
        total+=len(data);check(total<=MAX_FILE)
        for line in io.BytesIO(data):
            line=line.rstrip(b'\r\n')
            row=re.fullmatch(rb'[ \t]*\(([^()\\\r\n]{1,4096})\)[ \t]*Tj[ \t]*',line)
            if row:
                check(len(lines)<=MAX_ROWS)
                lines.append(row[1])
            elif b'Tj'in line or b'TJ'in line:raise ValueError('Unsupported PDF text layout')
    check(lines)
    return b'\n'.join(lines)
def structured(name,raw,level=0,quota=None):
    ext=Path(name).suffix.lower()
    check(ext in EXT and 0<len(raw)<=MAX_FILE)
    if ext=='.pdf':raw=pdf(raw);ext='.csv'
    if ext=='.zip':
        check(not level)
        with _archive(raw)as z:
            for f in z.infolist():
                if not f.is_dir():
                    check(Path(f.filename).suffix.lower()in ('.csv','.txt','.json'))
                    yield from structured(f.filename,_read(z,f),1,quota)
        return
    if ext=='.docx':raw=_docx(raw);ext='.csv'
    _budget(quota,len(raw))
    check(b'\0'not in raw)
    text=raw.decode('utf-8-sig')
    if ext=='.json':
        data=_json_items(text)
    else:
        reader=csv.reader(io.StringIO(text.strip()),strict=True)
        header=next(reader,[])
        check(len(set(header))==len(header)and set(COLUMNS)<=set(header)<=set(COLUMNS+EXTRA))
        data=(dict(zip(header,items,strict=True))for items in reader)
    for index,item in enumerate(data,1):
        check(type(item)is dict and set(COLUMNS)<=set(item)<=set(COLUMNS+EXTRA))
        check(index<=MAX_ROWS and all(type(item[k])in (str,int) and len(str(item[k]))<=32 for k in COLUMNS))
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
    _local(root)
    _plain(root,root.is_dir())
    found=[];size=0
    for index,p in enumerate(root.iterdir() if root.is_dir()else [root],1):
        check(index<=10000,'Choose a smaller import folder.')
        if not p.is_file()or p.suffix.lower()not in EXT:continue
        n=_plain(p).st_size;size+=n
        check(0<n<=MAX_FILE and size<=MAX_FOLDER and len(found)<100,
              'Choose at most 100 files, 12 MiB each and 32 MiB total.')
        found.append(p)
    check(found);return sorted(found)
def inspect(c,p,basis,scanner=None,quota=None):
    raw,scanned=_source(p,scanner)
    digest=sha(raw)
    facts={};people=set();matches=set();rows=[]
    kinds={k:set()for k in ('ground','competition','season')}
    counts={k:0 for k in ('commentary','technical','pitch','at')}
    for row,meta in structured(p.name,raw,quota=quota):
        check(len(rows)<MAX_ROWS)
        if quota is not None:
            quota['rows']+=1
            check(quota['rows']<=MAX_BATCH_ROWS,'Choose a smaller set of matches.')
            if quota['rows']%2048==0:_budget(quota,0)
        rows.append(row)
        slot=tuple(m.integer(row[j],1,10**12-1)for j in (0,4,5))
        matches.add(slot[0]);people.update(int(r)for r in row[6:8])
        check(slot not in facts or facts[slot]==meta,'Conflicting delivery')
        facts[slot]=meta
    check(rows)
    last={}
    for (game,inning,j),fact in sorted(facts.items()):
        if 'at'in fact:
            instant=datetime.datetime.fromisoformat(fact['at']).timestamp()
            check(instant>=last.get(game,instant),'Out-of-order event timestamps. Check the match and innings.')
            last[game]=instant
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
    # Publisher prose remains inert provenance. Only the fixed numerical schema reaches custom model fitting.
    info=dict(rows=len(rows),matches=len(matches),players=len(people),added=added,duplicates=len(rows)-added,invalid=0,
              defender_scanned=int(scanned),not_scanned=int(not scanned),**counts,**{k:len(v)for k,v in kinds.items()})
    c.execute('insert or ignore into imports40 values(?,?,?,?,?,?)',(digest,time.time(),p.name,len(raw),basis,json.dumps(info)))
    return digest,info
def intake(path,basis,preview=False,pin=None):
    check(re.fullmatch(r'[A-Za-z0-9 ._/-]{6,80}',basis)and basis.strip(),'Provide the agreement reference')
    paths=files(path);m.space(300*MB)
    quota=dict(rows=0,expanded=0,until=time.monotonic()+180)
    scanner=_defender()
    with closing(m.openlab())as c,c:
        schema(c);c.execute('begin immediate')
        details=[]
        for i,p in enumerate(paths):
            m.progress('Inspecting dataset '+str(i+1)+' of '+str(len(paths)))
            details.append(inspect(c,p,basis,scanner,quota))
        n=sum(v['added']for _,v in details)
        digest=sha(enc([basis,details]))
        if preview:
            c.rollback()
            return 'Preview · '+str(len(details))+' files. Eligibility requires confirmed identity and rights. Counts summed per file.\n'+', '.join(k+' '+str(sum(v[k]for _,v in details))for k in details[0][1])+'\nReview ID '+digest
        if pin is not None:check(pin==digest,'File changed since preview')
        if n:c.execute('insert or replace into backlog40 values(1,?,0,?,null)',(time.time(),time.time()))
    summary=str(n)+' new attempts imported. Automatic evaluation queued for eligible new data.'if n else '0 new attempts. No repeat training.'
    return summary+(' Local Defender scan completed.' if scanner else ' Local-only Defender scan unavailable. No malware clearance.')
def _verified(c,report):
    for key,group in report.get('groups',{}).items():
        if group.get('status')!='trained':continue
        row=c.execute('select cohort,sha,artifact,report,counts,proof from custommodels40 where job=?',(group['job'],)).fetchone()
        check(row and row[0]==key and group['artifact']==row[1]==sha(row[2])
              and sha(enc([row[1],row[3],row[4]]))==row[5]and json.loads(row[3])==group,
              'Custom model differs from its training receipt. Review the local backup.')
    return report
def fit(c):
    import customsix40
    schema(c)
    key=sha(enc([customsix40.VERSION,list(c.execute('select digest from importgames40 group by digest order by digest'))]))
    old=c.execute('select body from fits40 where id=?',(key,)).fetchone()
    if old:
        cached=_verified(c,json.loads(old[0]))
        c.execute('delete from backlog40 where id=1')
        return cached
    report=_verified(c,customsix40.train(c))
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
