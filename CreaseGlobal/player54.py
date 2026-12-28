"""Signed, read-only member projection. No account information in shared caches."""
from datetime import date,datetime,timezone
from contextlib import closing
from collections import Counter,defaultdict
from functools import lru_cache, wraps
from pathlib import Path
import sqlite3,hashlib,json,zlib,re,threading,stat
import core,open_results40
from atlas54 import clean,handle,unpack

PIN='2b29376bdb1d3534e8aa9a36348025836395b6d148c3772ef3980c7bb8c15dd2'
TOKEN=re.compile('[a-f0-9]{18}')
LOCK=threading.RLock()

def coalesced(cache_size):
    # Lock outside the LRU lookup. Concurrent misses for the same key otherwise
    # inflate the whole game directory or player payload once for every thread.
    def decorate(func):
        cache=lru_cache(cache_size)(func)
        stripes=[threading.RLock() for _ in range(16)]
        @wraps(func)
        def lookup(*key):
            with stripes[hash(key)%len(stripes)]:return cache(*key)
        lookup.cache_info,lookup.cache_clear=cache.cache_info,cache.cache_clear
        return lookup
    return decorate
def links(a,b,cut,fmt,gender,scope,venue=None,partner=None):
    # Customer handles only, no provider crosswalk. Derive strictly from already verified players.
    if a==b or scope not in ('International','Domestic'):return {}
    try:
        value=dict(batter=handle(a),bowler=handle(b),cohort=' / '.join((fmt,gender,scope)),before=date.fromisoformat(cut).isoformat())
        if partner and partner not in (a,b):value['partner']=handle(partner)
        if venue:value['ground']=hashlib.sha256(('ground:'+str(venue)).encode()).hexdigest()[:12]
        return value
    except (ValueError,TypeError):return {}

@lru_cache(4)
def _verified(path,stamp,pin):
    with open(path,'rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()==pin

def revision(path,pin):
    st=path.lstat()
    if (not stat.S_ISREG(st.st_mode) or getattr(st,'st_file_attributes',0)&0x400
        or st.st_size>220*1024**2):raise ValueError('snapshot')
    stamp=(st.st_mtime_ns,st.st_ctime_ns,st.st_size,st.st_ino,st.st_dev)
    with LOCK:
        if not _verified(path,stamp,pin):raise ValueError('integrity')
    return str(path),stamp,pin

def connect(rev):
    db=sqlite3.connect(Path(rev[0]).as_uri()+'?mode=ro&immutable=1',uri=True)
    db.execute('pragma trusted_schema=off');db.execute('pragma query_only=on')
    return closing(db)

def years(day,n):
    d=date.fromisoformat(day)
    try:return d.replace(year=d.year-n).isoformat()
    except ValueError:return d.replace(year=d.year-n,day=28).isoformat()
def ratio(a,b,scale=1):
    return round(a*scale/b,2) if b else None

@coalesced(2)
def directory(rev):
    with connect(rev) as c:
        meta=dict(c.execute('select * from data'))
        if meta.get('version')!='atlas54.1':raise ValueError('version')
        games={k:json.loads(v) for k,v in c.execute('select * from games')}
        names=dict(c.execute('select * from directory'))
        return meta,games,names

@coalesced(80)
def read_person(rev,tok):
    with connect(rev) as c:
        row=c.execute('select body from book where token=?',(tok,)).fetchone()
        if not row:return []
        return unpack(row[0])

def cohort(g):return ' / '.join(g[2:5])
def season(g):return g[6] or 'Unspecified'
def league(g):return g[5] or 'Unspecified'
def location(g):return g[8] or 'Unspecified'
def total(rows,innings=None):
    bat=[];bowl=[];counts=Counter();positions=Counter()
    for game,team,opp,detail in rows:
        for ix,s,stages,pairs in sorted(detail,reverse=True):
            counts.update(s)
            if s.get('pos'):bat.append(s);positions[s['pos']]+=1
            if s.get('at'):bowl.append(s)
    if innings:
        bat=bat[:innings];bowl=bowl[:innings]
    a=Counter();b=Counter()
    for x in bat:a.update(x)
    for x in bowl:b.update(x)
    high=max((x.get('r',0) for x in bat),default=None)
    best=max(((x.get('w',0),-x.get('c',0)) for x in bowl),default=None)
    return dict(games=len(rows),fromDay=rows[-1][0][0] if rows else None,through=rows[0][0][0] if rows else None,
        innings=len(bat),bowled=len(bowl),runs=a['r'],balls=a['b'],outs=a['out'],notOut=len(bat)-a['out'],
        average=ratio(a['r'],a['out']),sr=ratio(a['r'],a['b'],100),boundary=ratio(a['bd'],a['b'],100),
        dots=ratio(a['dot'],a['b'],100),dotCount=a['dot'],boundaryCount=a['bd'],high=high,
        fifties=sum(50<=x.get('r',0)<100 for x in bat),hundreds=sum(x.get('r',0)>=100 for x in bat),
        legal=b['l'],cost=b['c'],wickets=b['w'],economy6=ratio(b['c'],b['l'],6),bowlAverage=ratio(b['c'],b['w']),
        bowlSR=ratio(b['l'],b['w']),dotsBowled=b['zd'],boundariesBowled=b['bc'],attempts=b['at'],
        best=('%d/%d'%(best[0],-best[1])) if best else None,extras=b['wd']+b['nb'],
        catches=counts['catch'] if not innings else None,stumpings=counts['stump'] if not innings else None,
        runOutCredits=counts['runout'] if not innings else None,positions=sorted(positions.items()) if not innings else [],
        spells=b['sp'],longest=max((x.get('long',0) for x in bowl),default=0))

def periods(rows,cut):
    last=years(cut,1);prior=years(cut,2)
    seasonKey=(league(rows[0][0]),season(rows[0][0])) if rows else None
    result={'12m':total([r for r in rows if r[0][0]>=last]),'24m':total([r for r in rows if r[0][0]>=prior]),
            'prior':total([r for r in rows if r[0][0]<prior]),'year':total([r for r in rows if r[0][0][:4]==cut[:4]]),
            'season':total([r for r in rows if (league(r[0]),season(r[0]))==seasonKey])}
    for n in (3,5,10,20):
        result[str(n)]=total(rows[:n]);result[str(n)+'i']=total(rows,n)
    return result

def aggregate(rows,names,role,phase,other,ground):
    # Single pass over one player's sparse encounters only.
    groups=defaultdict(Counter);stages=defaultdict(Counter);dates=defaultdict(list)
    venues=defaultdict(Counter);peers=Counter()
    for g,team,opp,detail in rows:
        for ix,s,parts,pairs in detail:
            for stage,p in parts.items():stages[stage].update(p)
            for k,v in pairs.items():
                person,part=k[1:].split('|',1)
                if k[0]!=role or phase and phase!=part:continue
                peers[person]+=v[0]
                if other and person!=other:continue
                stats=dict(zip(('attempts','runs','balls','legal','dots','boundaries','dismissals','bowlerExtras','allExtras'),v))
                groups[person].update(stats);dates[person].append(g[0])
                if other:
                    venues[location(g)].update(stats)
                    if ground:
                        at=hashlib.sha256(('ground:'+str(g[7])).encode()).hexdigest()[:12]==ground
                        venues['Selected ground' if at else 'Other grounds'].update(stats)
    def describe(d):
        return dict(d,dotRate=ratio(d['dots'],d['legal'],100),boundaryRate=ratio(d['boundaries'],d['balls'],100))
    entries=[dict(describe(groups[k]),name=names[k],player=k,last=max(dates[k]),first=min(dates[k])) for k in groups]
    return dict(pairs=sorted(entries,key=lambda v:-v['attempts'])[:20],
        opponents=[[p,names[p],n] for p,n in peers.most_common() if p in names],
        grounds={k:describe(v) for k,v in venues.items()},phases=dict(stages))

def history(r):
    g,team,opp,detail=r
    return dict(day=g[0],end=g[10],team=team,opponent=opp,venue=location(g),league=league(g),season=season(g),
                innings=[dict(number=ix,**s) for ix,s,parts,pairs in detail])

def ranges(rows):
    opts={}
    for field,f in dict(league=lambda r:league(r[0]),season=lambda r:season(r[0]),venue=lambda r:location(r[0]),
                        team=lambda r:r[1],opposition=lambda r:r[2]).items():
        opts[field]=list(dict.fromkeys(f(r) for r in rows))
    return opts

EXTRA_PIN='9a13717343e3af527d65d6784a257f33e6bd823ee387775f17501e68f1a25c72'

@coalesced(1)
def supplement(rev):
    import gzip
    with gzip.open(rev[0],'rb') as f:
        body=f.read(12*1024**2+1)
    if len(body)>12*1024**2:raise ValueError('supplement limit')
    v=json.loads(body)
    if v.get('base')!=PIN or v.get('version')!=1:raise ValueError('snapshot')
    return v

STYLE_PIN='355b9b468f6edf773b0eaf118904d85b935c43dcccd82380d985ca779e16ddb8'

@coalesced(1)
def _styles(rev):
    body=Path(rev[0]).read_bytes()
    if len(body)>256*1024 or hashlib.sha256(body).hexdigest()!=STYLE_PIN:raise ValueError('style evidence')
    return json.loads(body)

def current_style(path,p,asof):
    """Only the current directory may use newly retrieved CC0 style claims."""
    try:
        v=_styles(revision(path,STYLE_PIN))
        if datetime.fromisoformat(v['firstSeen'])>=asof:return
        label,q=v['byPlayer'][p]
        if not re.fullmatch('Q[1-9][0-9]*',q):return
        return dict(style=label,entity=q,seen=v['firstSeen'][:10],weight=0)
    except (ValueError,OSError,KeyError,TypeError):return

def timesensitive(rev):
    # Never cache a licensed disclosure across a rights expiry.
    if not rev:return False
    try:return bool(supplement(rev).get('authorized'))
    except (OSError,ValueError,EOFError,zlib.error):return False

def splits54(rows,ids,extra,cut,p,role="B",other=None,phase=None):
    if not rows:return {}
    g=rows[0][0]
    scope='|'.join(g[2:7] if g[4]=='Domestic' else [*g[2:5],'','12m'])
    # The board is a dated descriptive statistic. Never insert it into earlier match views.
    dated=extra and extra['cut']<=cut
    result={}; segments=defaultdict(list);sources=set()
    import observed54
    now=datetime.now(timezone.utc);asof=datetime.fromisoformat(cut).replace(tzinfo=timezone.utc)
    evidence=(extra or {}).get('authorized',{})
    grants=evidence.get('sources',{})
    result['rankings']=observed54.ranking(evidence.get('players',{}).get(p,[]),grants,p,g[2:5],asof,now)
    if dated and scope in extra['boards']:
        a,b=extra['boards'][scope]
        result['standing']=dict(runs=a.get(p),wickets=b.get(p),date=extra['cut'],
            scope=(league(g)+' · '+season(g)) if g[4]=='Domestic' else 'International · trailing 12 months')
    for row in rows:
        g,t,o,detail=row;k=ids[id(g)]
        if g[2] in ('T20','ODI'):
            for ix,s,stages,pairs in detail:
                if ix in (1,2):
                    # First/second innings statistics refer to the selected role.
                    segments['Innings '+str(ix)].append((g,t,o,[(ix,s,stages,pairs)]))
        if not extra:continue
        reports=evidence.get('matches',{}).get(k,[])
        for field,v in observed54.observed(reports,grants,k,g[7],asof,now).items():
            segments[field+' · '+v].append(row)
        prior=extra['ground'].get(k)
        if prior:
            shift=prior[3]-prior[1]
            segments['Ground · '+('higher scoring' if shift>=.5 else 'lower scoring' if shift<=-.5 else 'near norm')].append(row)
        entry=extra['start'].get(k) if dated else None
        if entry:
            minute,ref=entry;sources.add(ref)
            segments['Local start · '+('day' if minute<1020 else 'evening' if minute<1140 else 'night')].append(row)
    result['conditions']=[];result['pairConditions']=[]
    if other:
        # Reuse only the observed directed batter/bowler pair under the same phase filter.
        for label,group in sorted(segments.items()):
            if label.startswith('Innings '):continue
            stats=Counter();days=[]
            for g,t,o,detail in group:
                seen=False
                for ix,s,stages,pairs in detail:
                    for item,v in pairs.items():
                        key,part=item.split('|',1)
                        if key!=role+other or phase and phase!=part:continue
                        stats.update(dict(zip(('attempts','runs','balls','legal','dots','boundaries','outs','bowlerExtras','allExtras'),v)))
                        seen=True
                if seen:days.append(g[0])
            if days:
                result['pairConditions'].append(dict(stats,label=label,games=len(days),first=min(days),last=max(days)))
    for label,group in sorted(segments.items()):
        # A fielder can appear in both innings. Only count games involving this role.
        field='pos' if role=='B' else 'at'
        group=[row for row in group if any(item[1].get(field) for item in row[3])]
        if not group:continue
        s=total(group)
        result['conditions'].append(dict(label=label,**{k:s[k] for k in
            ('games','fromDay','through','innings','runs','balls','sr','outs','wickets','legal','cost','economy6')}))
    result['credits']=[extra['credits'][ref]['url'] for ref in sorted(sources)]
    return result

def player_rows(games,own,cut):
    # Archive labels change (Bangalore / Bengaluru). Match on the registry ID.
    # Use only labels seen on eligible rows. Never mutate the shared game directory.
    rows=[];ids={};labels={}
    for k,t,o,d in own:
        g=games[k]
        if max(g[0],g[1],g[10])>=cut:continue
        if g[7]:
            label=labels.setdefault(g[7],g[8])
            if label!=g[8]:
                g=list(g);g[8]=label
        rows.append((g,t,o,d));ids[id(g)]=k
    return rows,ids


def _rank(extra,p,group,cutoff,now):
    import observed54
    authorized=(extra or {}).get('authorized',{})
    return observed54.icc_context(authorized.get('players',{}).get(p,[]),authorized.get('sources',{}),
                                  p,group,cutoff,now)

def tempo54(rows,role,cut,ground,asof,selected=None):
    """Descriptive comparisons only. The archive has phase counts and chase
    rate bands, not release speed, delivery variation or batter handedness.
    Use each game as a cluster and match the innings and phase mix.
    """
    import cross54
    bat=role=='B'
    start=years(cut,2)
    recent=years(cut,1)
    records=sorted((r for r in rows if start<=r[0][0] and max(r[0][0],r[0][1],r[0][10])<cut),
                   key=lambda r:r[0][0],reverse=True)
    fields=('r','b','o') if bat else ('c','l','w')
    def split(source,pressure=False):
        out=[]
        for g,_,_,detail in source:
            for ix,_,stages,_ in detail:
                for name,z in stages.items():
                    if pressure:
                        if name!='RR/6 >9':continue
                    elif name not in ('opening','middle','closing') and not name.startswith('red '):continue
                    r,n,w=(z.get(k,0) for k in fields)
                    if n or r or w:out.append((g,ix,name,(n,r,n,n,0,0,w,0,0)))
        return out
    def sample(items):
        balls=sum(v[2] for _,_,_,v in items)
        runs=sum(v[1] for _,_,_,v in items)
        wickets=sum(v[6] for _,_,_,v in items)
        return dict(games=len({id(g) for g,*_ in items}),balls=balls,runs=runs,wickets=wickets,
                    rate=ratio(runs,balls,100 if bat else 6))
    def compare(items,refs):
        row=dict(sample(items),grade='Limited')
        if row['balls']<36 or row['games']<6:return row
        gap=cross54.contrast(items,refs)
        if not gap:return row
        row['comparison']=gap
        high,low,outs=gap['high'],gap['low'],gap['dismissalGap']
        if low>10 and outs<=0:row['grade']='Strong' if bat else 'Poor'
        elif high< -10 and outs>=0:row['grade']='Poor' if bat else 'Strong'
        elif low>=-10 and high<=10 and abs(outs)<=1:row['grade']='Average'
        else:row['grade']='Mixed'
        return row
    sample10=[r for r in records if r[0][0]>=recent][:10]
    # Do not split simultaneous games between a sample and its reference.
    earlier=[r for r in records if sample10 and r[0][0]<sample10[-1][0][0]]
    at=[];away=[]
    for r in records:
        key=r[0][7]
        if ground and key:
            is_here=hashlib.sha256(('ground:'+str(key)).encode()).hexdigest()[:12]==ground
        elif selected:is_here=location(r[0])==selected
        else:continue
        (at if is_here else away).append(r)
    allparts=split(records)
    out=dict(weight=0,form=compare(split(sample10),split(earlier)),
        pressure=compare(split([r for r in records if r[0][0]>=recent],True),
                         split([r for r in records if r[0][0]<recent],True)),
        venue=compare(split(at),split(away)),phase={},style={})
    for part in ('opening','middle','closing'):
        sample_part=sample([v for v in allparts if v[2]==part])
        if sample_part['balls']:out['phase'][part]=sample_part
    if bat:
        try:
            doc=_styles(revision(core.ROOT/'style54.json',STYLE_PIN))
            if datetime.fromisoformat(doc['firstSeen'])<asof:
                groups={'Pace':[],'Spin':[]}
                for g,_,_,innings in records:
                    for ix,_,_,pairs in innings:
                        for key,v in pairs.items():
                            if key[0]!='B':continue
                            uid,phase=key[1:].split('|',1)
                            style,entity=doc['byPlayer'].get(uid,('',''))
                            if not re.fullmatch('Q[1-9][0-9]*',entity):continue
                            grp='Spin' if re.search('spin|break',style) else 'Pace' if re.search('pace|medium|fast',style) else None
                            if grp:groups[grp].append((g,ix,phase,v))
                for label,opposite in [('Pace','Spin'),('Spin','Pace')]:
                    if groups[label]:out['style'][label]=compare(groups[label],groups[opposite])
                out['seen']=doc['firstSeen'][:10]
        except (OSError,KeyError,TypeError,ValueError):pass
    return out


def paired_card(rev,q,group,cut,extra,cutoff,now):
    import cross54
    before=years(cut,1);prior=years(cut,2)
    p=q['player'];peer=q.get('other')
    if not peer or p==peer:return
    a,b=(p,peer) if q.get('role','B')=='B' else (peer,p)
    _,games,names=directory(rev)
    if a not in names or b not in names:return
    # Retain the directory game object for match-cluster comparison across players.
    def eligible(uid):
        rows=[]
        for key,team,opponent,detail in read_person(rev,uid):
            g=games[key]
            if max(g[0],g[1],g[10])>=cut or g[2:4]!=group[:2]:continue
            rows.append((g,team,opponent,detail))
        return rows
    bat,bowl=eligible(a),eligible(b)
    if not bat or not bowl:return
    phase=q.get('phase');ground=q.get('ground')
    def division(rows):return [r for r in rows if r[0][4]==group[2]]
    def card(uid,rows,role,other):
        rows=sorted(rows,key=lambda r:r[0][0],reverse=True)
        form=total([r for r in rows if r[0][0]>=before])
        def compact(series):
            z=total(series)
            return {k:z[k] for k in ('games','balls','runs','wickets','legal','economy6','sr')}
        return dict(player=uid,name=names[uid],form12=form,
                    form5=compact(rows[:5]),form10=compact(rows[:10]),
                    year=compact([r for r in rows if r[0][0][:4]==cut[:4]]),
                    tempo=tempo54(rows,role,cut,ground,cutoff),icc54=_rank(extra,uid,group,cutoff,now),
                    atGround=cross54.other_at_ground(rows,role,other,ground,phase),
                    styleEvidence=current_style(core.ROOT/'style54.json',uid,cutoff))
    details=cross54.build(bat,bowl,a,b,group,cut,before,prior,ground,phase,q.get('currentLeague'))
    hitter=card(a,division(bat),'B',b)
    pitcher=card(b,division(bowl),'O',a)
    similar=None
    if pitcher['styleEvidence']:
        try:
            styles=_styles(revision(core.ROOT/'style54.json',STYLE_PIN))['byPlayer']
            similar=cross54.other_style(division(bat),b,phase,styles,pitcher['styleEvidence'])
        except (OSError,ValueError,KeyError):pass
    return dict(details,batter=hitter,bowler=pitcher,sameStyle=similar)

def present(rev,q,extra_rev=None):
    meta,games,names=directory(rev)
    today=datetime.now(timezone.utc).date().isoformat()
    cut=q.get('before') or today
    if date.fromisoformat(cut).isoformat()!=cut or cut>today or cut<'1800-01-01':raise ValueError('cutoff')
    p=q['player'];rows,ids=player_rows(games,read_person(rev,p),cut)
    if not rows:return dict(unavailable='No covered appearance before this cutoff.')
    group=q.get('cohort') or cohort(rows[0][0]);cohorts=Counter(cohort(r[0]) for r in rows)
    if group not in cohorts:return dict(unavailable='No prior records in this exact format and division.')
    rows=[r for r in rows if cohort(r[0])==group]
    opts=ranges(rows)
    def valid(row):
        g,team,opp,d=row
        return all(not q.get(k) or q[k]==v for k,v in dict(league=league(g),season=season(g),venue=location(g),team=team,opposition=opp).items())
    rows=list(filter(valid,rows))
    page=q.get('page',0)
    if type(page)!=int or not 0<=page<=1000:raise ValueError('page')
    role=q.get('role','B')
    if role not in ('B','O'):raise ValueError('role')
    other=q.get('other');phase=q.get('phase')
    result=aggregate(rows,names,role,phase,other,q.get('ground'))
    result.update(name=names[p],player=p,cohort=group,cohorts=dict(cohorts),options=opts,totals=total(rows),
        latest=dict(team=rows[0][1],season=season(rows[0][0])) if rows else None,periods=periods(rows,cut),recent=[history(r) for r in rows[page*10:page*10+10]],page=page,cutoff=cut,
        refreshed=meta['updated'],through=meta['through'],fresh=(date.fromisoformat(today)-date.fromisoformat(meta['updated'])).days<=7,
        status='Historical evidence',weight=0,rank=None,conditions=[],snapshot=rev[2][:16])
    extra=None
    if extra_rev:
        try:extra=supplement(extra_rev)
        except (OSError,ValueError,EOFError,zlib.error):pass
    result.update(splits54(rows,ids,extra,cut,p,role,other,phase))
    now=datetime.now(timezone.utc)
    cutoff=datetime.fromisoformat(cut).replace(tzinfo=timezone.utc) if q.get('before') else now
    category=group.split(' / ')
    result['icc54']=_rank(extra,p,category,cutoff,now)
    if other:result['cross54']=paired_card(rev,q,category,cut,extra,cutoff,now)
    if rows:
        pool=[r for r in player_rows(games,read_person(rev,p),cut)[0] if cohort(r[0])==group] if q.get('venue') else rows
        if q.get('venue'):
            pool=[r for r in pool if all(not q.get(k) or q[k]==v for k,v in
                     dict(league=league(r[0]),season=season(r[0]),team=r[1],opposition=r[2]).items())]
        result['tempo']=tempo54(pool,role,cut,q.get('ground'),cutoff,q.get('venue'))
    if role=='O':
        style=current_style(core.ROOT/'style54.json',p,cutoff)
        if style:result['styleEvidence']=style
    return result

@coalesced(96)
def cached(rev,key,day,extra=None):
    q=json.loads(key)
    if q['action']=='find54':
        term=clean(q['search'])
        if not 2<=len(term)<=54:raise ValueError('search')
        with connect(rev) as c:
            hits=c.execute("""select token,label,latest,team from book where instr(search,?)>0
              order by (lower(label)=?) desc,(instr(lower(label),?)>0) desc,latest desc,label limit 18""",(term,term,term)).fetchall()
        return dict(results=hits)
    return present(rev,q,extra)

def answer(q,site):
    if not open_results40.permit(site):return
    common={'action','player','before','cohort','league','season','venue','team','opposition','role','other','page','phase','ground','currentLeague'}
    if q.get('action')=='find54':
        if set(q)!={'action','search'}:return
    elif q.get('action')!='profile54' or set(q)-common or not TOKEN.fullmatch(str(q.get('player',''))):return
    if any(not isinstance(v,str) or len(v)>160 for k,v in q.items() if k!='page'):return
    if q.get('other') and (not TOKEN.fullmatch(q['other']) or q['other']==q.get('player')):return
    if q.get('ground') and not re.fullmatch('[a-f0-9]{12}',q['ground']):return
    try:
        rev=revision(core.ROOT/'open54.sqlite',PIN)
        extra=None
        if q['action']=='profile54':
            try:extra=revision(core.ROOT/'context54.json.gz',EXTRA_PIN)
            except (OSError,ValueError):pass
        if timesensitive(extra):return present(rev,q,extra)
        return cached(rev,json.dumps(q,sort_keys=True),datetime.now(timezone.utc).date(),extra)
    except (OSError,ValueError,sqlite3.Error,zlib.error):return dict(unavailable='Player data is currently unavailable.')

# These are cache candidates only. Never use these suggestions to identify
# today's striker, display a lineup, issue a probability, or change a weight.
_pending54={}
_prepared54={}
_retry54={}
_working54={}
def _snapshot_token54():
    # Local metadata for invalidation only. Reads still require the original pinned SHA.
    tokens=[]
    for name in ('open54.sqlite','context54.json.gz','style54.json'):
        try:
            s=(core.ROOT/name).stat()
            tokens.append((s.st_ino,s.st_size,s.st_mtime_ns))
        except OSError:tokens.append(None)
    return tuple(tokens)
_busy54=False
_guard54=threading.Lock()
_stats54=Counter()

def warm_stats():
    with _guard54:
        return dict(_stats54,queued=len(_pending54),running=_busy54)

def warm_pair_requests(f,sides,scope,ground,active=None):
    if f.get('format') not in ('T20','ODI') or f.get('gender') not in ('male','female'):return ()
    if scope not in ('Domestic','International') or len(sides)!=2:return ()
    a,b=sides
    if not a or not b or len(a)>11 or len(b)>11 or len(set((*a,*b)))!=len(a)+len(b):return ()
    if not all(isinstance(s,str) and re.fullmatch('[0-9a-f]{8}',s) for s in (*a,*b)):return ()
    # One opening combination in each direction, or an actual verified pair.
    # No O(22²) fanout and no inferred bowling order in the customer response.
    pairs=[active] if active else [(a[0],b[-1]),(b[0],a[-1])]
    result=[]
    for x,y in pairs:
        if not (x in a and y in b or x in b and y in a):continue
        tag=links(x,y,f['date'],f['format'],f['gender'],scope,ground)
        if tag:
            result.append(dict(action='profile54',player=tag['batter'],other=tag['bowler'],
                  role='B',cohort=tag['cohort'],before=tag['before'],ground=tag.get('ground',''),
                  currentLeague=f.get('league') or f.get('competition') or ''))
    return tuple(result)

def _run_warm():
    global _busy54
    import time,hosting44
    while True:
        with _guard54:
            if not _pending54:
                _busy54=False
                return
            fixture=next(iter(_pending54))
            key,requests=_pending54.pop(fixture)
            _working54[fixture]=key
        ok=True
        for index,q in enumerate(requests):
            try:
                with _guard54:
                    if fixture in _pending54:ok=False;break
                p=hosting44.read()['policy']
                if not open_results40.permit(p):ok=False;break
                if 'preload' in q:
                    # Only immutable local archive rows. Never call a provider or build 121 pair cards.
                    rev=revision(core.ROOT/'open54.sqlite',PIN)
                    directory(rev)
                    loaded=0
                    for token in q['preload']:
                        with _guard54:
                            if fixture in _pending54:ok=False;break
                        loaded+=bool(read_person(rev,token))
                    with _guard54:_stats54['profiles']+=loaded
                    if loaded!=len(q['preload']):ok=False
                    continue
                res=answer(q,p)
                with _guard54:
                    ready=bool(res and res.get('cross54') and not res.get('unavailable'))
                    _stats54['ready' if ready else 'unavailable']+=1
                    if not ready:ok=False
                if index+1<len(requests):time.sleep(.15)
            except Exception:
                with _guard54:_stats54['errors']+=1
                ok=False
                break
        with _guard54:
            _working54.pop(fixture,None)
            if ok:
                _retry54.pop(fixture,None)
                _prepared54[fixture]=key
                if len(_prepared54)>16:_prepared54.pop(next(iter(_prepared54)))
            elif fixture not in _pending54:
                _retry54[fixture]=(key,time.monotonic()+30)
                if len(_retry54)>16:_retry54.pop(next(iter(_retry54)))

def stage_pairs(f,roster,scope,ground,origin,active=None):
    global _busy54
    try:
        if origin not in ('prior','confirmed','current'):return
        if origin=='current' and not active:return
        today=datetime.now(timezone.utc).date()
        if (today-date.fromisoformat(f['date'])).days not in (0,1):return
        sides=tuple(tuple(roster[t]) for t in f['teams'])
        tasks=warm_pair_requests(f,sides,scope,ground,active)
        # The local snapshot can warm a verified subset without a 22-player transfer.
        if origin=='confirmed' and scope in ('Domestic','International') and f.get('xi_confirmed') and len(sides)==2:
            verified=tuple(x for team in sides for x in team)
            if (0<len(verified)<=22 and max(map(len,sides))<=11 and len(set(verified))==len(verified)
                and all(type(x)is str and re.fullmatch('[0-9a-f]{8}',x)for x in verified)):
                tasks=({'preload':tuple(handle(x) for x in verified)},)+tasks
        if not tasks:return
        # A fast-changing pair must not evict the slower roster or trigger a full re-warm.
        fixture=(str(f['id']),origin)
        import time
        key=(origin,f['date'],sides,json.dumps(tasks,sort_keys=True),today,_snapshot_token54())
        with _guard54:
            if _prepared54.get(fixture)==key or _pending54.get(fixture,(None,))[0]==key:return
            if _working54.get(fixture)==key:return
            failed,until=_retry54.get(fixture,(None,0))
            if failed==key and time.monotonic()<until:return
            if len(_pending54)>=4 and fixture not in _pending54:
                _stats54['skipped']+=1
                return
            _pending54[fixture]=(key,tasks)
            if not _busy54:
                threading.Thread(target=_run_warm,daemon=True,name='crease-profile-cache').start()
                _busy54=True
    except Exception:
        with _guard54:_stats54['errors']+=1

