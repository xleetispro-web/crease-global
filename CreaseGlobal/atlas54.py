"""Laptop-only supplement to the verified 53B matrix. No raw copies or provider lookups.
Cricsheet data and register https://cricsheet.org/licensing/ ODC-By 1.0.
"""
from pathlib import Path
from collections import defaultdict,Counter
from contextlib import closing
import hashlib,sqlite3,time,json,re,os,zlib,csv,shutil,unicodedata
from datetime import datetime,timezone
from matrix53_archive import read, archive29, identity46
from pulse_archive38 import CREDIT

REV='atlas54.1'
PAT=re.compile('[a-f0-9]{8}')
def pack(v):
    return zlib.compress(json.dumps(v,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode(),4)
def unpack(v):
    return json.loads(zlib.decompress(v))
def clean(s):
    return ' '.join(''.join(c for c in unicodedata.normalize('NFKD',s.casefold()) if not unicodedata.combining(c)).split())
def enrich(doc,g):
    """Attempt-level extraction. A duel is directed. No inferred physical conditions."""
    info=doc['info'];ids=info['registry']['people']
    teams={ids[p]:team for team,names in info['players'].items() for p in names}
    rows={p:[] for p in teams}
    if info['gender']!=g['gender'] or set(teams.values())!={g['team1'],g['team2']}:raise ValueError('wrong match')
    count=0
    for ix,inn in enumerate(doc['innings'],1):
        if inn.get('super_over'):raise ValueError('tiebreak')
        if inn.get('forfeited') and 'overs' not in inn:continue
        team=inn['team'];n=runs=0;order=[];last={};spells={};data=defaultdict(Counter)
        pairs=defaultdict(lambda:defaultdict(lambda:[0]*9))
        stages=defaultdict(lambda:defaultdict(Counter))
        target=inn.get('target',{}).get('runs')
        length=info.get('overs',0)*info['balls_per_over']
        for ov in inn['overs']:
            for x in ov['deliveries']:
                count+=1
                a,b,z=(ids[x[k]] for k in ('batter','bowler','non_striker'))
                if teams[a]!=team or teams[z]!=team or teams[b]==team:raise ValueError('team')
                for k in a,z:
                    if k not in order:order.append(k)
                    data[k]['pos']=order.index(k)+1
                bat,bowl=data[a],data[b]
                extra=x.get('extras',{});wd=extra.get('wides',0);nb=extra.get('noballs',0)
                legal=int(not(wd or nb));face=int(not wd)
                r=x['runs']['batter'];total=x['runs']['total']
                dot=int(legal and not total);bound=int(r in (4,6) and not x['runs'].get('non_boundary'))
                credit=0
                for w in x.get('wickets',[]):
                    k=ids[w['player_out']];kind=w['kind']
                    if kind not in ('retired hurt','retired not out','absent hurt'):data[k]['out']+=1
                    if kind in CREDIT:
                        if k!=a:raise ValueError('wrong dismissal')
                        credit+=1
                    if kind=='caught and bowled':bowl['catch']+=1
                    for f in w.get('fielders',[]):
                        k=ids.get(f.get('name'))
                        if k in teams and kind in ('caught','stumped','run out'):
                            data[k][{'caught':'catch','stumped':'stump','run out':'runout'}[kind]]+=1
                cost=r+wd+nb
                bat.update(dict(r=r,b=face,dot=int(face and not r),bd=bound))
                bowl.update(dict(l=legal,wd=wd,nb=nb,c=cost,w=credit,zd=dot,bc=bound,at=1))
                on=ov['over']
                if b not in last or on-last[b]>2:
                    spells[b]=0;bowl['sp']+=1
                spells[b]+=legal;last[b]=on;bowl['long']=max(bowl['long'],spells[b])
                fmt=g['fmt']
                if fmt in ('Test','First-class'):
                    phase='red · '+str(ix)
                elif not length:phase='unspecified'
                else:
                    # Descriptive length segments, not fielding restrictions.
                    phase='opening' if n*10<length*3 else 'middle' if n*4<length*3 else 'closing'
                role='chase' if ix==2 and length else 'innings '+str(ix)
                keys=[phase,role]
                if target and ix==2 and length>n:
                    req=(target-runs)*6/(length-n)
                    keys.append('RR/6 <6' if req<6 else 'RR/6 6–9' if req<=9 else 'RR/6 >9')
                for part in keys:
                    stages[a][part].update(dict(r=r,b=face,o=credit))
                    stages[b][part].update(dict(c=cost,l=legal,w=credit))
                for player,other,key in ((a,b,'B'),(b,a,'O')):
                    v=pairs[player][key+other+'|'+phase]
                    for j,val in enumerate((1,r,face,legal,dot,bound,credit,wd+nb,total-r)):v[j]+=val
                n+=legal;runs+=total
        for p,stats in data.items():
            if p in rows:
                def trim(c):return {k:v for k,v in c.items() if v}
                rows[p].append([ix,trim(stats),{k:trim(v) for k,v in stages[p].items()},dict(pairs[p])])
    if count!=g['attempts']:raise ValueError('attempt count')
    return rows

def extend(root,index,home,seconds=900):
    root,index,home=map(Path,(root,index,home))
    if (root/'private/server35.flag').exists() or home.resolve().is_relative_to(root.resolve()):raise ValueError('laptop only')
    home.mkdir(exist_ok=True,parents=True)
    path=home/'appearances.sqlite'
    if path.is_symlink() or path.exists() and path.stat().st_nlink!=1:raise ValueError('unsafe')
    t=time.monotonic();done=0;fails=Counter()
    with read(index) as m,read(root/'private/library.db') as c,read(root/'deliveries.sqlite') as raw,closing(sqlite3.connect(path)) as db:
        for r in (m,c,raw):r.execute('begin')
        meta=dict(m.execute('select * from meta'))
        if meta['ready']!='1':raise ValueError('incomplete matrix')
        db.executescript("""
        create table if not exists state(k text primary key,v text);
        create table if not exists played(id text primary key,sha text,checked real);
        create table if not exists card(id text,pid text,detail blob,primary key(id,pid)) without rowid;
        create table if not exists rejected(id text primary key,reason text);
        """)
        if dict(db.execute('select * from state')).get('version',REV)!=REV:raise ValueError('revision')
        correction=identity46.overlays(c,raw)
        changed={x[0] for x in c.execute('select id from revisions')}-set(correction)
        srcids={k:sha for k,sha in raw.execute('select id,sha from records')}
        for k,v in c.execute('select id,sha from additions'):srcids.setdefault(k,v)
        srcids.update({k:v[1] for k,v in correction.items()})
        eligible={g['id']:g for g in m.execute("select id,sha,fmt,gender,team1,team2,attempts from game where hold='' order by day desc,id") if g['id'] not in changed and srcids.get(g['id'])==g['sha']}
        known=dict(db.execute('select id,sha from played'))
        with db:
            db.executemany('insert or replace into state values(?,?)',[('ready','0'),('matrix',meta['sourceSet']),('version',REV)])
            for k,v in list(known.items()):
                if k not in eligible or v!=eligible[k]['sha']:
                    for table in ('played','card'):db.execute('delete from '+table+' where id=?',(k,))
                    known.pop(k)
            db.execute('delete from rejected')
        for k,g in eligible.items():
            if k in known:continue
            if done%100==0 and (shutil.disk_usage(home).free<2*1024**3 or time.monotonic()-t>seconds):
                db.commit();return dict(ready=False,delta=done,prior=len(known))
            try:
                sha,obj=correction[k][1:] if k in correction else archive29.source(c,raw,k)
                if sha!=g['sha']:raise ValueError('matrix mismatch')
                detail=enrich(obj,g)
                if set(detail)!={p for p, in m.execute('select pid from person where id=?',(k,))}:raise ValueError('roster')
            except (KeyError,ValueError,TypeError,IndexError) as exc:
                reason=type(exc).__name__+': '+str(exc)[:80];fails[reason]+=1
                db.execute('insert or replace into rejected values(?,?)',(k,reason));continue
            db.executemany('insert into card values(?,?,?)',((k,p,pack(v)) for p,v in detail.items() if PAT.fullmatch(p)))
            db.execute('insert into played values(?,?,?)',(k,sha,time.time()));done+=1
            if done%200==0:db.commit()
            if done%2000==0:print(done,round(time.monotonic()-t,1),flush=True)
        with db:
            db.execute('create index if not exists byplayer on card(pid,id)')
            db.execute("update state set v='1' where k='ready'")
        return dict(ready=True,delta=done,prior=len(known),failed=dict(fails),eligible=len(eligible),seconds=round(time.monotonic()-t,2),rows=db.execute('select count(*) from card').fetchone()[0])


def handle(pid):
    if not PAT.fullmatch(pid):raise ValueError('identity')
    return hashlib.sha256(('crease:profile:'+pid).encode()).hexdigest()[:18]

def export(root,index,home,path,*,since=None):
    """Distribute derived records, without external IDs, secrets, source bodies or raw attempts."""
    if path.exists() or path.is_symlink():raise FileExistsError(path)
    t=time.monotonic()
    def csv_rows(name):
        with (home/(name+'.csv')).open(encoding='utf-8-sig',newline='') as f:
            yield from csv.DictReader(f)
    registry={r['identifier']:r['unique_name'] or r['name'] for r in csv_rows('people')}
    aliases=defaultdict(set)
    for r in csv_rows('names'):aliases[r['identifier']].add(r['name'])
    for r in csv_rows('people'):aliases[r['identifier']].add(r['name'])
    with read(index) as m,read(root/'private/library.db') as c,read(home/'appearances.sqlite') as a,closing(sqlite3.connect(path)) as db:
        for src in (m,c,a):src.execute('begin')
        meta=dict(m.execute('select * from meta'));state=dict(a.execute('select * from state'))
        if state!={'version':REV,'matrix':meta['sourceSet'],'ready':'1'} or meta['ready']!='1':raise ValueError('unfinished supplement')
        ids=dict(a.execute('select id,sha from played'))
        gmap={r['id']:r for r in c.execute("select id,end,venue,code,country from games")}
        games={}
        for r in m.execute("select * from game where hold=''"):
            k=r['id']
            if k not in ids:continue
            if ids[k]!=r['sha']:raise ValueError('revision mismatch')
            e=gmap[k]
            games[k]=[r['day'],r['available'],r['fmt'],r['gender'],r['scope'],r['league'],r['season'],r['venue'],e['venue'],e['code'],e['end'],e['country']]
        db.executescript("""
            pragma page_size=8192;
            create table data(k text primary key,v text);
            create table book(token text primary key,label text,search text,latest text,team text,body blob) without rowid;
            create table games(id text primary key,body text) without rowid;
            create table directory(token text primary key,name text) without rowid;
        """)
        members=defaultdict(list);labels={};sample=Counter()
        for p,k,team,name,other in m.execute("""select p.pid,p.id,p.team,p.alias,case when p.team=g.team1 then g.team2 else g.team1 end
        from person p join game g using(id)"""):
            if k not in games or not PAT.fullmatch(p):continue
            members[p].append((k,team,other));labels[p]=registry.get(p) or name;aliases[p].add(name)
        for p in members:aliases[p].add(labels[p])
        db.executemany("insert into directory values(?,?)",((handle(p),n) for p,n in labels.items()))
        db.executemany("insert into games values(?,?)",((k,json.dumps(v,ensure_ascii=False)) for k,v in games.items()))
        touched=0
        for p,apps in members.items():
            apps.sort(key=lambda x:(games[x[0]][0],x[0]),reverse=True)
            if since and games[apps[0][0]][0]<since:continue
            evidence={k:unpack(buf) for k,buf in a.execute("select id,detail from card where pid=?",(p,))}
            tags=set(aliases[p]);body=[]
            for k,team,other in apps:
                g=games[k];tags.update([team,g[5],g[9] or ''])
                detail=evidence[k]
                for inn,stats,stages,pairs in detail:
                    for key in list(pairs):
                        uid,phase=key[1:].split('|',1)
                        vals=pairs.pop(key)
                        if uid in members:pairs[key[0]+handle(uid)+'|'+phase]=vals
                    for n in ('pos','l','out','w','catch','stump','runout'):sample[n]+=stats.get(n,0)
                    sample['attempts']+=stats.get('at',0)
                body.append([k,team,other,detail])
            sample['appearances']+=len(body);sample['indexed']+=1
            if p in registry:sample['register']+=1
            search=clean(' | '.join(sorted(tags)))
            db.execute('insert into book values(?,?,?,?,?,?)',(handle(p),labels[p],search,games[apps[0][0]][0],apps[0][1],pack(body)))
            touched+=1
            if touched%2500==0:print('players',touched,flush=True)
        db.executemany('insert into data values(?,?)',[('version',REV),('source',meta['sourceSet']),('updated',datetime.now(timezone.utc).date().isoformat()),('through',max(g[10] for g in games.values()))])
        db.commit()
        db.execute('vacuum')
        if db.execute('pragma quick_check').fetchone()[0]!='ok':raise ValueError('corrupt output')
        return dict(counts=dict(sample),games=len(games),totalPlayers=len(members),seconds=round(time.monotonic()-t,2),
                    bytes=path.stat().st_size,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),source=meta['sourceSet'])

def refresh_laptop(root,role,matrix=None,seconds=12):
    """Use the existing index only. Caller holds the normal laptop worker lock.
    Export, release and provider grants are separate from this local refresh."""
    root=Path(root)
    if role!='Laptop' or (root/'private/server35.flag').exists():return dict(state='Laptop only')
    home=root.parent/'Matchup history'/'Player54'
    matrix=Path(matrix) if matrix else root.parent/'MatchPulse'/'ProfileIndex53'/'evidence.sqlite'
    database=home/'appearances.sqlite'
    for path in (matrix,database):
        if not path.is_file():return dict(state='Existing '+path.name+' required')
        if (path.is_symlink() or path.stat().st_nlink!=1 or path.resolve().is_relative_to(root.resolve())
                or any(x.is_junction() or x.is_symlink() for x in path.parents)):
            raise ValueError('Unsafe profile path')
    with read(matrix) as m,read(database) as a:
        meta=dict(m.execute('select * from meta'));current=dict(a.execute('select * from state'))
        if current.get('version')!=REV:raise ValueError('Incompatible profile version')
    with read(root/'private/library.db') as c,read(root/'deliveries.sqlite') as raw:
        c.execute('begin')
        revisions={r[0] for r in c.execute('select id from revisions')}
        corrections=identity46.overlays(c,raw)
        pins=dict(raw.execute('select id,sha from records'))
        for k,v in c.execute('select id,sha from additions'):pins.setdefault(k,v)
        pins.update({k:v[1] for k,v in corrections.items()})
        pairs=[(k,pins[k]) for k, in c.execute('select id from games')
               if k in pins and (k not in revisions or k in corrections)]
    sig=hashlib.sha256(json.dumps(sorted(pairs)).encode()).hexdigest()
    if meta.get('ready')!='1' or meta.get('sourceSet')!=sig:
        import matrix53_archive
        info=matrix53_archive.index(root,matrix,seconds=seconds)
        if not info['ready']:return dict(state='Index checkpoint',indexed=info['indexed'])
        if info['sourceSet']!=sig:return dict(state='Source advanced during intake')
    if current.get('matrix')==sig and current.get('ready')=='1':
        return dict(state='Current',source=sig,delta=0)
    result=extend(root,matrix,home,seconds)
    return dict(result,state='Profile checkpoint' if not result['ready'] else
                'Review unresolved players' if result.get('failed') else 'Updated locally',source=sig)
