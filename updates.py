"""Append-only local additions to the pinned Cricsheet research snapshot."""
import datetime as dt
import hashlib,io,json,re,shutil,sqlite3,time,zipfile,zlib,os
from contextlib import closing
from pathlib import Path
import build_index,world,history

RECENT='https://cricsheet.org/downloads/recently_added_30_json.zip'
NAME=re.compile(r'[A-Za-z0-9_]{1,32}\.json')
def initialize(path):
    if path.exists():return
    stage=path.with_suffix('.building')
    shutil.copyfile(world.ROOT/'world.db',stage)
    with closing(sqlite3.connect(stage)) as c:
        c.executescript("""CREATE TABLE additions(id TEXT PRIMARY KEY,sha TEXT,added REAL,body BLOB);
          CREATE TABLE revisions(id TEXT,sha TEXT,noticed REAL,PRIMARY KEY(id,sha));""")
        if c.execute('pragma integrity_check').fetchone()[0]!='ok':raise ValueError('Bad archive copy')
    os.replace(stage,path)
def unpack(raw):
    if len(raw)>24_000_000:raise ValueError('Update exceeds limit')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        entries=z.infolist()
        if len(entries)>3000 or sum(x.file_size for x in entries)>350_000_000:raise ValueError('Excessive update')
        if len(entries)!=len(set(x.filename for x in entries)):raise ValueError('Duplicate file')
        if any(f.file_size>6_000_000 or (f.filename not in ('README.txt','LICENSE.txt') and not NAME.fullmatch(f.filename)) for f in entries):
            raise ValueError('Unexpected entry')
        manifest={}
        for line in z.read('README.txt').decode('utf8').splitlines():
            x=line.split(' - ')
            if len(x)>=6 and NAME.fullmatch(x[4]+'.json'):
                if x[4] in manifest:raise ValueError('Duplicate match')
                manifest[x[4]]=x
        if not manifest or set(manifest)!={f.filename[:-5] for f in entries if f.filename.endswith('.json')}:raise ValueError('Manifest mismatch')
        for key,x in manifest.items():
            yield key,x,z.read(key+'.json')
def apply(data,raw):
    path=data/'library.db'
    if (world.ROOT/'deliveries.sqlite').exists():
        import make_data
        with make_data.database() as c:pinned=dict(c.execute('select id,sha from records'))
    else:pinned=None
    existing={}
    revisions=[];pending=[]
    if path.exists():
        with closing(sqlite3.connect(path)) as c:existing=dict(c.execute('select id,sha from additions'))
    report=dict(checked=0,added=0,unchanged=0,revisions=0,sha256=hashlib.sha256(raw).hexdigest())
    countries=json.loads((world.ROOT/'venue_countries.json').read_bytes())
    for key,fields,body in unpack(raw):
        report['checked']+=1
        sha=hashlib.sha256(body).hexdigest()
        before=existing.get(key)
        if pinned is not None:before=pinned.get(key,before)
        elif key+'.json' in world.source().NameToInfo:before=hashlib.sha256(world.source().read(key+'.json')).hexdigest()
        if before:
            if before!=sha:revisions.append((key,sha,time.time()))
            else:report['unchanged']+=1
            continue
        game=json.loads(body);info=game['info']
        if (fields[0]!=info['dates'][0] or fields[3]!=info['gender'] or info['gender'] not in ('male','female')
          or len(set(info['teams']))!=2 or len(info['teams'])!=2 or not 1<=len(game['innings'])<=20
          or any(not isinstance(t,str) or len(t)>120 for t in info['teams'])
          or dt.date.fromisoformat(info['dates'][-1])>dt.datetime.now(dt.timezone.utc).date()+dt.timedelta(days=1)):
            raise ValueError('Metadata mismatch')
        for inn in game['innings']:
            for over in inn.get('overs',[]):
                for d in over['deliveries']:
                    runs=d['runs']
                    if (not all(type(runs[k]) is int and runs[k]>=0 for k in ('total','batter','extras'))
                        or sum(d.get('extras',{}).values())!=runs['extras']
                        or runs['batter']+runs['extras']!=runs['total']):raise ValueError('Run mismatch')
        m,players=build_index.aggregate(game,fields[2],key,json.loads((world.ROOT/'city_lookup.json').read_bytes()))
        if m[18]=='Run mismatch' or not m[16] or not all(i['team'] in info['teams'] for i in game['innings']):
            raise ValueError('Invalid innings')
        if not m[18]:history.parse(game,key)
        m=(*m[:13],countries.get(m[11],m[13]),*m[14:])
        pending.append((key,sha,zlib.compress(body,3),m,players))
    if pending or revisions:
        initialize(path)
        with closing(sqlite3.connect(path,timeout=20)) as c,c:
            c.executemany('insert or ignore into revisions values(?,?,?)',revisions)
            for key,sha,body,m,players in pending:
                c.execute('insert into games values('+','.join('?'*len(m))+')',m)
                c.executemany('insert into stats values(?,?,?,?,?,?,?,?,?,?,?)',players)
                c.execute('insert into additions values(?,?,?,?)',(key,sha,time.time(),body))
        for fn in (world.raw,world.facets,world.coverage,world.research,world.profiles,world.context):fn.cache_clear()
    report.update(added=len(pending),revisions=len(revisions))
    return report
def raw(db,key):
    record=db.execute('select sha,body from additions where id=?',(key,)).fetchone()
    if not record:raise ValueError('Unknown match')
    result=zlib.decompress(record[1])
    if hashlib.sha256(result).hexdigest()!=record[0]:raise ValueError('Damaged match file')
    return json.loads(result)
def coverage(c):
    rows=c.execute("""SELECT competition,code,gender,format,scope,min(date) first,max(end) last,count(*) matches,
        sum(attempts) attempts,sum(players) player_records,count(distinct vid) venue_ids,sum(reason='') replay_candidates,
        'Unconnected' live,CASE WHEN sum(reason='')=0 THEN 'Archive only' WHEN sum(reason='')<50 THEN 'Sparse'
        ELSE 'Research only' END readiness FROM games GROUP BY competition,code,gender,format,scope ORDER BY matches DESC""")
    return [dict(r) for r in rows]
