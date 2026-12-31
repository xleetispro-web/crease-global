"""League and ground records. Fit/aggregate on the laptop, score only on accepted live prefixes."""
import sqlite3
import math
import json
import re
import functools
import collections


SITES={
 'c__stadium__seddon_park__0a9a3':('a1d67071','Seddon Park, Hamilton'),
 'c__stadium__molyneux_park__47462':('35f11f32','Molyneux Park, Alexandra'),
 'c__stadium__perth_stadium__c6af4':('ba1305a8','Perth Stadium'),
 'c__stadium__adelaide_oval__fce16':('ca92c7ab','Adelaide Oval'),
 'c__stadium__the_gabba__39aa1':('89068030','Brisbane Cricket Ground')}
LEAGUES={'Super Smash':"Super Smash","Womens Super Smash":"Women's Super Smash",
         "Women's Super Smash":"Women's Super Smash",'Big Bash League':'Big Bash League',
         "Womens Big Bash League":"Women's Big Bash League","Womens Premier League":"Women's Premier League",
         "Women's Big Bash League":"Women's Big Bash League",'Indian Premier League':'Indian Premier League',
         "Women's Premier League":"Women's Premier League",'Pakistan Super League':'Pakistan Super League',
         'Caribbean Premier League':'Caribbean Premier League','SA20':'SA20',
         'International League T20':'International League T20','Syed Mushtaq Ali Trophy':'Syed Mushtaq Ali Trophy',
         'Major League Cricket':'Major League Cricket','Bangladesh Premier League':'Bangladesh Premier League'}
NZ={'Northern Brave':'Northern Districts','Central Stags':'Central Districts',
    'Central Hinds':'Central Districts','Wellington Firebirds':'Wellington','Wellington Blaze':'Wellington',
    'Otago Volts':'Otago','Otago Sparks':'Otago','Canterbury Kings':'Canterbury','Canterbury Magicians':'Canterbury',
    'Auckland Aces':'Auckland','Auckland Hearts':'Auckland'}
def clean(s):
    return re.sub(r',?\s+20\d\d(?:[-/](?:20)?\d\d)?$','',(s or '').replace(chr(8217),"'")).strip()
def league(m):
    name=clean(m.get('league'))
    if m.get('format')!='T20' or name not in LEAGUES:return ''
    group='female' if name.startswith(('Women','Womens')) else 'male'
    return LEAGUES[name] if m.get('gender')==group else ''
def names(m):
    if league(m) not in ('Super Smash',"Women's Super Smash"):return {}
    teams=m.get('teams') or []
    if len(teams)!=2:return {}
    result={}
    for name in teams:
        short=name.removesuffix(' Women') if m.get('gender')=='female' else name
        if (short=='Central Stags' and m.get('gender')!='male') or (short=='Central Hinds' and m.get('gender')!='female'):return {}
        result[name]=NZ.get(short,short)
    return result if len(set(result.values()))==2 and set(result.values())<=set(NZ.values()) else {}
def site(m):
    import rz_match69 as mx
    return mx.SITES.get(m.get('ground'),(None,None))
def inputs(m,row):
    name=league(m)
    if not name:
        # Season suffixes in provider names are not part of the archive model keys.
        raw=clean(m.get('league'))
        if raw and raw!=m.get('league') and m.get('format') in ('T20','ODI'):
            import horizons
            try:
                table=horizons.load(horizons.group(m))['table']
                if 'e'+raw in table and 'e'+m['league'] not in table:return dict(row,competition=raw)
            except (KeyError,ValueError,OSError):pass
        return row
    v=site(m)[1]
    a=names(m)
    out=dict(row,competition=name,scope='Domestic')
    if v:out['venue']=v
    if a:
        out['teams']=[a[n] for n in m['teams']]
        if row.get('team') in a:out['team']=a[row['team']]
    return out
def original(m,w):
    if not w:return w
    a={v:k for k,v in names(m).items()}
    return {k:a.get(v,v) if k in ('team1','team2','chaser') else v for k,v in w.items()} if a else w

LIMIT={'T20':120,'ODI':300,'List A':300}
def rows(db,fmt,gender,cut):
    """Completed standard games only, no super overs, shortened innings, unresolved outcomes or future days."""
    limit=LIMIT[fmt]
    for g in db.execute("""select id,date,"end",scope,competition,vid,venue,innings,result,team1,team2
         from games where format=? and gender=? and reason='' and date<? and "end"<? and "end">=date order by date,id""",
                        (fmt,gender,cut,cut)):
        try:
            f,b=json.loads(g['innings'])
            if f[4] or b[4] or {f[0],b[0]}!={g['team1'],g['team2']} or f[0]==b[0]:continue
            if not all(0<x[3]<=limit and 0<=x[2]<=10 and x[1]>=0 for x in (f,b)):continue
            if f[3]!=limit and f[2]!=10 or b[3]!=limit and b[2]!=10 and b[1]<=f[1]:continue
            if f[1]==b[1] or g['result']!=(b[0] if b[1]>f[1] else f[0]):continue
            yield (g['date'],g['end'],g['scope'],g['competition'],g['vid'],g['venue'],f[1],int(b[1]>f[1]),g['id'])
        except (ValueError,TypeError,IndexError,KeyError):continue

def add(p,n,y):
    p[0]+=1;p[1]+=n;p[2]+=y
def avg(p):
    return [p[0],round(p[1]/p[0],2),p[2]] if p and p[0] else [0,None,0]
def features(base,l,v):
    # Unitless contrasts, using only earlier completed records. Empty/sparse levels
    # abstain; a count floor is not a production promotion gate.
    def pair(a,b):
        if a[0]<8 or b[0]<8:return (0.,0.)
        return ((a[1]-b[1])/50.,a[2]/a[0]-b[2]/b[0])
    return (*pair(l,base),*pair(v,l))

def fit(samples,columns):
    """Penalized logistic fit. Research only. Fit the league and nested ground effects jointly."""
    if len(samples)<250 or len(set(y for x,y in samples))<2:return
    n=len(columns);w=[0.]*n
    for _ in range(10):
        a=[[0.]*(n+1) for j in range(n)]
        for xx,y in samples:
            x=[xx[i] for i in columns];p=sig(sum(u*v for u,v in zip(x,w)))
            for j,t in enumerate(x):
                if not t:continue
                a[j][-1]+=t*(y-p)
                for k,h in enumerate(x):a[j][k]+=p*(1-p)*t*h
        for j in range(n):
            penalty=1 if j else 0
            a[j][j]+=penalty+1e-9;a[j][-1]-=penalty*w[j]
        for i in range(n):
            v=a[i][i];a[i]=[x/v for x in a[i]]
            for j in range(n):
                if j!=i:
                    mult=a[j][i]
                    a[j]=[x-mult*y for x,y in zip(a[j],a[i])]
        w=[x+row[-1] for x,row in zip(w,a)]
        if max(abs(row[-1]) for row in a)<1e-7:break
    return [round(x,8) for x in w] if all(math.isfinite(x) for x in w) else None
def sig(z):return 1/(1+math.exp(-max(-35,min(35,z))))
def examples(records,stop):
    groups=collections.defaultdict(lambda:[0,0,0])
    pending=collections.deque()
    for date,end,scope,lg,vid,venue,score,y,mid in records:
        while pending and pending[0][0]<date:
            _,s,l,v,n,b=pending.popleft()
            for k in ((s,),(s,l),(s,l,v)):add(groups[k],n,b)
        p,l,v=(avg(groups[k]) for k in ((scope,),(scope,lg),(scope,lg,vid)))
        if end<stop and p[0]>=50 and l[0]>=8:
            yield ((1.,score/100,*features(p,l,v)),y)
        pending.append((end,scope,lg,vid,score,y))
@functools.lru_cache(maxsize=8)
def archive(root,fmt,gender,cut):
    import world
    with world.database() as db:records=list(rows(db,fmt,gender,cut))
    # Freeze fit before 2026, allow descriptive records up to the day before the match.
    samples=list(examples(records,min(cut,'2026-01-01')))
    return records,fit(samples,range(6)),len(samples)
def scope_for(m):
    import match71
    return 'Domestic' if league(m) else ('International' if match71.canonical(m) else '')
def summarize(records,m,cut,model=None,nfit=0):
    name=league(m) or clean(m.get('league'))
    if not name:return
    fmt=m['format'];scope=scope_for(m);vid=site(m)[0]
    # Only join a previously unlisted stadium when its full archive name is unambiguous.
    candidates={row[2] for row in records if row[3]==name}
    if not scope and len(candidates)==1:scope=next(iter(candidates))
    if not scope:return
    prior=[row for row in records if row[2]==scope and row[0]<cut and row[1]<cut]
    if not vid and m.get('venue') and not site(m)[1]:
        ids={row[4] for row in prior if row[5]==m['venue'] and row[4]}
        if len(ids)==1:vid=next(iter(ids))
    groups=[[0,0,0]for _ in range(4)];bins={};last=None
    unit=10 if fmt=='T20' else 20
    for date,end,s,lg,v,venue,n,y,_ in prior:
        add(groups[0],n,y)
        if vid and v==vid:add(groups[2],n,y)
        if lg!=name:continue
        last=end if not last else max(end,last)
        add(groups[1],n,y)
        if vid and v==vid:add(groups[3],n,y)
        band=str((n+1)//unit*unit);b=bins.setdefault(band,[0,0,0,0])
        b[0]+=1;b[1]+=y
        if vid and v==vid:b[2]+=1;b[3]+=y
    base,l,g,v=map(avg,groups)
    if not (l[0] or g[0]):return
    out=dict(name=name,scope=scope,format=fmt,gender=m['gender'],before=cut,last=last,league=l,ground=g,home=v,unit=unit,bins=bins)
    if l[0]>=8 and model and cut>='2026-01-01':
        x=features(base,l,v)
        out['research']=dict(league=sum(a*b for a,b in zip(x[:2],model[2:4])),
             venue=sum(a*b for a,b in zip(x[2:],model[4:])),fit=nfit)
    return out
def profile(m,t):
    import world,roanuz66 as r
    fmt=m.get('format');gender=m.get('gender')
    if fmt not in LIMIT or not m.get('league') or gender not in ('male','female'):return
    cut=min(r.day(m['start']),r.day(t))
    group=archive((str(world.ROOT),str(world.library())),fmt,gender,cut)
    return summarize(group[0],m,cut,*group[1:])

def public(p,m):
    out={k:p[k] for k in ('name','scope','format','gender','before','last','league','ground','home')}
    target=(m.get('target')or {}).get('runs')
    if (not m.get('reduced') and not (m.get('target')or {}).get('dl_applied') and type(target)is int and target>0 and len(m.get('periods',[]))==2):
        u=p['unit'];b=target//u*u
        if str(b) in p['bins']:out['band']=[b,b+u-1,*p['bins'][str(b)]]
    return out
def shadow(profile,visitor):
    w=visitor.get('win') or {};p=w.get('reach')
    fit=profile.get('research')
    if not fit or not w.get('chaser') or not isinstance(p,(int,float)) or not 0<p<1:return
    z=math.log(p/(1-p));a=fit['league'];b=fit['venue']
    return dict(base=p,leagueOnly=sig(z+a),venueOnly=sig(z+b),both=sig(z+a+b),fit=fit['fit'],
            before=profile['before'],weight=0,version='league-ground-76',status='Shadow')

# Pattern memory v1. Only the laptop builds immutable seasons from audited
# Cricsheet books. No provider payload or licensed row is written to this cache.
def flow_key(phase,ordinal,wickets,remaining,required,series):
    dots=sum(legal and not total for legal,total,bound,out in series)
    boundaries=sum(bound for legal,total,bound,out in series)
    lost=sum(out for legal,total,bound,out in series)
    kind='wicket' if lost else 'burst' if boundaries>=2 else 'squeeze' if dots>=3 else 'boundary' if boundaries else 'rotation'
    pressure='bat' if required is None else ('high' if required*6>10*remaining else 'mid' if required>remaining else 'low')
    return '/'.join([str(ordinal),phase,str(min(wickets//3,2)),pressure,kind])

def phase_flow(cap,n):
    return 'early' if n<(36 if cap==120 else 60) else 'late' if cap-n<=(30 if cap==120 else 60) else 'middle'

def past_flow(frames,cap):
    """Disjoint over starts. The key is frozen before reading the following over."""
    pairs=[]
    if len(frames)!=2:return []
    for order,(_,score,count,loss,balls) in enumerate(frames,1):
        legal=runs=out=0;prev=None;part=[]
        for row in balls:
            ok,total,bound,gone=row[3],row[5],row[10],bool(row[8])
            part.append((ok,total,bound,gone))
            legal+=ok;runs+=total;out+=gone
            if not ok or legal%6:continue
            if prev:
                pairs.append([prev,int(any(x[2] for x in part)),int(any(x[3] for x in part)),sum(x[1]for x in part)])
            need=frames[0][1]+1-runs if order==2 else None
            prev=flow_key(phase_flow(cap,legal),order,out,cap-legal,need,part)
            part=[]
        if (legal,runs,out)!=(count,score,loss) or legal>cap:return []
    return pairs

def permanent_flow(db,root,group,cap,eligible):
    """Append only changed year partitions. Retain immutable older corrections."""
    import memory37 as mm,gzip,os,tempfile,hashlib
    if group not in ('T20/male','T20/female','ODI/male','ODI/female','List A/male','List A/female'):return {}
    years=collections.defaultdict(list)
    for row in db.execute("""select b.game,b.version,b.id,b.end,b.hash from books b join current37 a on a.id=b.id
        where b.provider='Cricsheet' and b.g=? order by b.end,b.game""",(group,)):
        if row['game'] in eligible and row['end']==eligible[row['game']][1]:
            years[row['end'][:4]].append(tuple(row))
    root.mkdir(parents=True,exist_ok=True)
    if root.is_symlink() or root.is_junction():raise ValueError('Unsafe pattern memory directory')
    for year,items in years.items():
        stamp=mm.ident(['flow-v1',group,cap,items])
        file=root/(group.replace('/','-')+'-'+year+'-'+stamp+'.gz')
        if file.is_symlink():raise ValueError('Unsafe pattern memory file')
        if file.exists():
            raw=gzip.decompress(file.read_bytes())
            if raw[:64]!=hashlib.sha256(raw[64:]).hexdigest().encode():raise ValueError('Damaged pattern index')
            payload=json.loads(raw[64:])
            if payload.get('stamp')!=stamp:raise ValueError('Pattern revision mismatch')
            data=payload['data']
        else:
            data={}
            for game,version,idx,_,_hash in items:
                row=db.execute('select body,hash from books where id=? and version=?',(idx,version)).fetchone()
                if not row:raise ValueError('Pattern revision moved')
                frames=mm.decoded(row)
                if len(frames)!=2 or frames[0][1]!=eligible[game][6] or int(frames[1][1]>frames[0][1])!=eligible[game][7]:continue
                data[game]=past_flow(frames,cap)
            raw=json.dumps(dict(stamp=stamp,data=data),separators=(',',':')).encode()
            with tempfile.NamedTemporaryFile(dir=root,delete=False)as f:
                f.write(gzip.compress(hashlib.sha256(raw).hexdigest().encode()+raw,compresslevel=3,mtime=0))
            try:os.replace(f.name,file)
            finally:
                if os.path.exists(f.name):os.unlink(f.name)
        for game,patterns in data.items():
            if game in eligible:yield eligible[game],patterns

def flow_tables(m,t,folder=None):
    import world,roanuz66 as r,memory37 as mm,contextlib
    fmt=m.get('format');gender=m.get('gender')
    if fmt not in LIMIT or gender not in ('male','female'):return
    source=mm.core.DATA/'memory37.db'
    if not source.is_file() or (mm.core.DATA/'server35.flag').exists():return
    cut=min(r.day(m['start']),r.day(t))
    with contextlib.closing(mm.open_db(True)) as db:
        revision=db.execute('select max(id) from revisions').fetchone()[0]
    return _tables81(fmt,gender,cut,revision,folder,tuple(m.get(k) for k in ('league','tour','ground','venue','start')),tuple(m.get('ids') or []),tuple(m.get('teams') or []))

@functools.lru_cache(maxsize=24)
def _tables81(fmt,gender,cut,revision,folder,fields,ids,teams):
    import world,roanuz66 as r,memory37 as mm,contextlib
    m=dict(zip(('league','tour','ground','venue','start'),fields),format=fmt,gender=gender,ids=ids,teams=teams)
    records=archive((str(world.ROOT),str(world.library())),fmt,gender,cut)[0]
    name=league(m) or clean(m.get('league'))
    scope=scope_for(m)
    if not scope and '--icc--tour-' in (m.get('tour') or ''):scope='International'
    if not scope and name:
        observed={v[2] for v in records if v[3]==name}
        if len(observed)==1:scope=next(iter(observed))
    if scope not in ('International','Domestic'):return
    site_id=site(m)[0]
    if not site_id and m.get('venue') and not site(m)[1]:
        seen={v[4] for v in records if v[2]==scope and v[5]==m['venue'] and v[4]}
        if len(seen)==1:site_id=next(iter(seen))
    allowed={v[8]:v for v in records if v[1]<cut}
    buckets=collections.defaultdict(lambda:collections.defaultdict(lambda:[0]*5))
    with contextlib.closing(mm.open_db(True)) as db:
        for v,pairs in permanent_flow(db,folder or mm.core.DATA/'patterns81',fmt+'/'+gender,LIMIT[fmt],allowed):
            if v[2]!=scope:continue
            same=bool(name and v[3]==name)
            here=bool(site_id and v[4]==site_id)
            levels=(['scope'] if scope=='International' else [])+(['league'] if same else [])+(['venue'] if here else [])+(['home'] if here and same else [])
            seen=set()
            for key,boundary,out,total in pairs:
                for level in levels:
                    d=buckets[level][key]
                    d[0]+=int(key not in seen);d[1]+=1;d[2]+=boundary;d[3]+=out;d[4]+=total
                seen.add(key)
    # One best supported comparison per state, never sum overlapping samples.
    chosen={}
    for level in ('home','league','venue','scope'):
        for key,value in buckets[level].items():
            if value[0]>=8 and key not in chosen:chosen[key]=[level,*value]
    if chosen:return dict(before=cut,format=fmt,gender=gender,scope=scope,reference=r.digest([m.get(k) for k in ('tour','ground','league','start')]),samples=chosen)

def live_flow(m,bb,rev):
    """Only compute using the current, reconciled innings prefix. Illegal balls do not use up a legal ball."""
    if not bb or not m.get('periods') or m.get('last')!=bb[-1]['id']:return
    cur=m['periods'][-1]
    if cur['innings']!=m.get('current') or cur['done']:return
    seq=[];legal=0
    for b in reversed(bb):
        # reconcile() partitions entire pages by innings. Normalized balls have no innings field.
        if legal==6 and b['legal']:break
        if b.get('innings',cur['innings'])!=cur['innings']:return
        seq.append(b);legal+=int(b['legal'])
    if legal!=6:return
    seq.reverse()
    series=[(x['legal'],x['runs'],bool(x.get('boundary')),bool(x['wicket'])) for x in seq]
    out=dict(rev=rev,innings=len(m['periods']),runs=sum(z[1]for z in series),
             dots=sum(bool(z[0])and z[1]==0 for z in series),wickets=sum(z[3] for z in series),
             boundaries=sum(z[2] for z in series),extras=sum(x['extras']for x in seq))
    if m.get('striker') and m.get('bowler'):
        faced=[b for b in seq if b.get('batter')==m['striker'] and b.get('bowler')==m['bowler'] and b['legal']]
        if faced:
            out['pair']=dict(balls=len(faced),bat=sum(b['bat'] for b in faced),dots=sum(not b['runs'] for b in faced))
    cap=LIMIT.get(m.get('format'))
    if (cap and len(m['periods'])<=2 and not m.get('reduced') and m.get('overs')==[cap//6,0]
        and cap-cur['legal']>=6 and not (m.get('target') or {}).get('dl_applied')):
        need=(m.get('target') or {}).get('runs') if out['innings']==2 else None
        if out['innings']==1 or (type(need)is int and need>cur['runs'] and (m.get('target')or{}).get('balls',cap)==cap):
            out['key']=flow_key(phase_flow(cap,cur['legal']),out['innings'],cur['wickets'],cap-cur['legal'],need-cur['runs'] if need else None,series)
    return out

def public_flow(m,x,table,t):
    flow=x.get('flow81')
    if not flow or not flow.get('key') or not table:return
    if not x.get('revision52') or flow.get('rev')!=x['revision52'] or x['innings']!=flow.get('innings'):return
    import roanuz66 as r
    if (table['before']>min(r.day(m['start']),r.day(t))
        or table['format']!=m['format'] or table['gender']!=m['gender']):return
    if table['reference']!=r.digest([m.get(k)for k in ('tour','ground','league','start')]):return
    a=table['samples'].get(flow['key'])
    if not a or len(a)!=6:return
    scope,games,n,boundary,wickets,total=a
    if scope not in ('home','league','venue','scope') or not all(type(z)is int and z>=0 for z in a[1:]):return
    if 8<=games<=n and max(boundary,wickets)<=n:
        return dict(level=scope,scope=table['scope'],games=games,n=n,boundary=boundary,wickets=wickets,before=table['before'])
