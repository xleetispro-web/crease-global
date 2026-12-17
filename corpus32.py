"""Licensed local replay. Synthetic score narration is never classified as publisher evidence."""
import sys,hashlib,json,time,sqlite3,math,collections as co,threading
from pathlib import Path
from contextlib import closing
import archive29 as ar,core,world,make_data,train29 as tr,six29 as sx,features29 as f,language32 as lang
REV='words-32a'
def connect(data,read=False):
    path=data/'words32.db'
    if path.is_symlink() or path.is_junction() or path.exists() and path.stat().st_nlink!=1:raise ValueError('private storage')
    db=sqlite3.connect(path.as_uri()+'?mode=ro' if read else str(path),timeout=4,uri=read)
    db.row_factory=sqlite3.Row;db.execute('pragma trusted_schema=OFF')
    if not read:db.executescript("""
    create table if not exists games32(game text primary key,sha text,day text,last text,cohort text,competition text,ground text,scope text,ver text,n integer,eligible integer,stamp real,body blob);
    create index if not exists clock32 on games32(day,game);
    create table if not exists runs32(version text primary key,stamp real,state text,metrics blob);
    create table if not exists people32(pid text,game text,role text,body blob,primary key(pid,game,role));
    create index if not exists bygame32 on people32(game);
    create table if not exists settings32(k text primary key,v text);""")
    return db
def book():return [0,0,0,0,0]
def note(row,b):
    row[0]+=1;row[1]+=b['bat'];row[2]+=b['runs']==0;row[3]+=int(b['boundary']);row[4]+=int(b['wicket'])
def add(db,data,src,pin,g,version,m):
    key=g['game'];sha,obj=ar.source(src,pin,key)
    if sha!=g['sha']:raise ValueError('Source revision')
    parts=list(f.events(obj));fmt=g['cohort'].split('/')[0];count=0
    prof=co.defaultdict(lambda:co.defaultdict(book));events=[];windows=[];chron=[]
    # Reuse archived pre-delivery forecasts only if their source still matches.
    source=data/'windows30'/(key+'.bin');by={}
    if source.is_file() and not source.is_symlink():
        w=ar.unpack(source.read_bytes())
        if w['source']==sha:by={(i,j):q for i,j,label,q in w['rows'] if label}
    for n,(summary,balls,gap) in enumerate(parts,1):
        if gap or summary[4]:continue
        target=parts[0][0][1]+1 if n==2 and f.config(fmt) else None
        state=f.State(fmt,n,target);prefix=lang.Prefix();tokens=[]
        context=sx.context(g['ground'],g['competition'],summary[0],n,obj['info'].get('toss',{}).get('winner'))
        for j,b in enumerate(balls):
            try:features=state.features()
            except ValueError:break
            phase=features[1];counts=prefix.features()
            if j and not state.free and m and phase in m['dist']:
                votes=sx.adjust(sx.raw(m,features,state,context)[0],m['coeff'])
                # Every input above predates the target b. The outcome appears only as a label.
                events.append([n,j,phase,counts,[round(v,10) for v in votes],int(b['wicket']),b['batter_id']])
            if j and (n,j) in by:
                q={k:v for k,v in by[n,j].items() if k in ('ball','current','next','5','innings')}
                if q:windows.append([phase,counts[3],q])
            code=lang.from_words(lang.words(b));tokens.append(code)
            chase='first' if not target else 'chase '+str((target//50)*50)+'+'
            stress='open' if not target else ('required > 9' if (target-state.score)*6>9*(state.cfg[0]-state.n) else 'required <= 9')
            for role,pid in [('bat',b['batter_id']),('bowl',b['bowler_id'])]:
                if not pid:continue
                profile=prof[pid,role]
                for tag in ('all',phase,chase,stress):note(profile[tag],b)
            count+=1;prefix.add(code,b['runs']);state.update(b)
        chron.append([n,''.join(tokens)])
    with db:
        db.execute('delete from people32 where game=?',(key,))
        db.executemany('insert into people32 values(?,?,?,?)',((pid,key,role,ar.pack(dict(v))) for (pid,role),v in prof.items()))
        db.execute('insert or replace into games32 values(?,?,?,?,?,?,?,?,?,?,?,?,?)',
          (key,sha,g['day'],g['end'],g['cohort'],g['competition'],g['ground'],g['scope'],version,count,len(events),time.time(),
            ar.pack([events,windows,chron])))
    return count
def ingest(data,budget=30):
    begin=time.monotonic();new=0
    with closing(ar.connect(data,True)) as source,closing(connect(data)) as db,world.database()as src,make_data.database()as pin:
        if ar.read(source,'blocked'):raise ValueError('Archive on hold')
        rows={r['game']:r for r in source.execute("select * from audited where day>='2026-01-01' and excluded='' order by day,game")}
        versions={k:v for k,v in source.execute("select cohort,version from models where fold='2025-12-31' order by stamp")}
        models={}
        with db:
            for key,sha in db.execute('select game,sha from games32').fetchall():
                if key not in rows or rows[key]['sha']!=sha:
                    db.execute('delete from people32 where game=?',(key,));db.execute('delete from games32 where game=?',(key,))
                    db.execute("delete from settings32 where k='current'")
        known=dict(db.execute('select game,ver from games32'))
        for key,g in rows.items():
            version=versions.get(g['cohort'],'')
            if known.get(key)==REV+version:continue
            if time.monotonic()-begin>=budget:return dict(added=new,more=True)
            if version and version not in models:models[version]=sx.cached(data,version)[0]
            add(db,data,src,pin,g,REV+version,models.get(version));new+=1
            if __name__=='__main__' and new%300==0:print(new,round(time.monotonic()-begin,1),flush=True)
    return dict(added=new,more=False)
def signature(db):
    return ar.digest(ar.pack([list(r) for r in db.execute('select game,sha,ver,n,eligible from games32 order by game')]))
def player(db,pid,role,through):
    rows=[]
    for d,v,c,venue,raw in db.execute('select last,cohort,competition,ground,p.body from people32 p join games32 g using(game) where pid=? and role=? and last<? order by last,game',(pid,role,through)):
        rows.append([d,v,c,venue,ar.unpack(raw)])
    return rows
if __name__=='__main__':
    if sys.argv[1:]!=['study']:raise SystemExit(2)
    core.DATA=Path(__file__).resolve().parent.parent/'study29'
    print(ingest(core.DATA,1200))
