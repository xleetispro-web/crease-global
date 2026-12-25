"""As-of profile contract. Only canonical roles, exact teams and older evidence."""
from collections import Counter,defaultdict
from functools import lru_cache
import math,threading,queue,time
import world,make_data,engine_global,archive29
from pulse_archive38 import RULE,digest,clean,summarize,phase

WINDOW=12
def subject(m,identifier,role):
    key=(m['format'],m['gender'],m['date'],str(m.get('match_id','')),role,identifier)
    # Live and customer contexts carry this additional cache dimension.
    return key+(m['_profile_scope'],) if m.get('_profile_scope') else key
def prior(m,rows):
    return sorted((x for x in rows if x['available']<m['date'] and x['end']<m['date'] and x['fmt']==m['format']
                 and x['gender']==m['gender'] and x['id']!=str(m.get('match_id',''))
                 and (not m.get('_profile_scope') or x.get('scope')==m['_profile_scope'])),
                 key=lambda x:(x['available'],x['id']),reverse=True)
def summarize_rate(x,n,base,k):
    q=(x+base*k)/(n+k)
    se=1.96*math.sqrt(q*(1-q)/(n+k+1))
    return dict(num=x,den=n,raw=x/n if n else None,prior=base,adjusted=q if n else None,
                interval=[max(0,q-se),min(1,q+se)] if n else None)
def idref(v):
    return dict(game=v['id'],date=v['day'],revision=v['revision'],available=v['available'],sha=v['sha'])
@lru_cache(32)
def base(fmt,gender,stage):
    weights=engine_global.models()[fmt+'/'+gender]['events'][stage]
    vals=[(e,n) for e,n in weights if e[2]]
    return sum(n*e[3] for e,n in vals)/sum(n for _,n in vals)
def profiles(m,s,get,xi=()):
    a,z,y=s['pair'];phase=s['phase'];cards=[]
    features=[];target=m.get('target');par=s['reference']['par']
    risk=base(m['format'],m['gender'],'death' if phase=='late' else 'powerplay' if phase=='early' else 'middle')
    for pid,role in ((a,'batter'),(y,'bowler'),(z,'partner')):
        bowling=role=='bowler'
        rows=prior(m,get(subject(m,pid,'person')))[:WINDOW] if pid else []
        stats=Counter();short=Counter();examples=[];aliases=[];opp=Counter()
        for j,v in enumerate(rows):
            st=v['players'].get(pid,{})
            stats.update(st)
            if j<3:short.update(st)
            if v['names'].get(pid):aliases.append(v['names'][pid])
            if role=='batter' and y:opp.update(v['pairs'].get(a+':'+y,{}))
            metric='taken' if bowling else 'runs'
            if st.get(metric,0):examples.append((st[metric],v['day'],v['id']))
        k1,k2=('taken','deliveries') if bowling else ('outs','balls')
        trait='Bowler wickets / attempts' if bowling else 'Striker outs / balls faced'
        est=summarize_rate(stats[k1],stats[k2],risk,80)
        n=est['den'];v=(est['adjusted']-risk) if n else 0
        features.append(round(20*v,6))
        status='Supported' if len(rows)>=5 and n>=100 else 'Tentative' if n else 'Insufficient evidence'
        if role=='batter':
            pair=summarize_rate(opp['dismissals'],opp['attempts'],risk,80)
            pair_feature=20*(pair['adjusted']-risk) if pair['den'] else 0
        else:pair=None
        cards.append(dict(role=role,id=pid,aliases=sorted(set(aliases)),mapping='canonical' if pid else 'unresolved',
           status=status,trait=trait,estimate=est,summary=(f"{n} attempts mein {stats[k1]} bowler wickets." if bowling else
                f"{n} balls par {stats['runs']} runs, {stats['boundaries']} boundaries.") if n else 'Is role ka data kam hai.',
           matches=len(rows),spells=sum(bool(r['players'].get(pid,{}).get(k2)) for r in rows),stats=dict(stats),recent=dict(short),
           effective=n,matchup=pair,notable=max(examples,default=None),sources=[idref(x) for x in rows],eligible=bool(n)))
    features.append(round(pair_feature,6))
    for team in (s['team'],s['opponent']):
        rows=prior(m,get(subject(m,team,'team')))[:40]
        role='chase' if bool(target)==(team==s['team']) else 'defense'
        def band(score):return 0 if score<=s['reference']['low'] else 2 if score>=s['reference']['high'] else 1
        selected=[v for v in rows if v['teams'][int(role=='chase')]==team and
                  (not target or band(v['stages'][0]['end'][0])==band(target-1))]
        wins=sum(v['regulation']==role for v in selected);n=len(selected)
        est=summarize_rate(wins,n,.5,20)
        stages=[v['stages'][v['teams'].index(team)] for v in rows]
        early=RULE[m['format']][1]//6
        broken=[u for u in stages if len(u['series'])>early and u['series'][early][1]>=2]
        recover=sum(u['end'][0]>=par for u in broken)
        features.append((est['adjusted']-.5)*2 if n else 0.)
        cards.append(dict(role=role,id=team,mapping='exact' if rows else 'unresolved',matches=len(rows),effective=n,
            status='Supported' if n>=20 else 'Tentative' if n else 'Insufficient evidence',
            trait='Regulation '+role+' wins'+(' · same target band' if target else ' · all targets'),
            summary=f'{n} comparable games mein {wins} jeet.' if n else 'Comparable games kam hain.',
            estimate=est,stats=dict(earlyDamage=len(broken),recoveredToPar=recover,
                topThreeRuns=sum(t['top'] for t in stages),total=sum(t['end'][0] for t in stages),lateRuns=sum(t['late'] for t in stages)),
            sources=[idref(x) for x in rows],examples=[idref(x) for x in selected[:3]],eligible=bool(n)))
    # A roster label without confirmed canonical IDs is not lineup evidence.
    lineup=sorted(set(xi)) if len(set(xi))==11 and all(xi) else []
    available=[]
    for pid in lineup:
        rows=prior(m,get(subject(m,pid,'person')))[:WINDOW]
        runs=sum(r['players'].get(pid,{}).get('runs',0) for r in rows)
        balls=sum(r['players'].get(pid,{}).get('balls',0) for r in rows)
        if balls>=30:available.append(runs/balls)
    features.append(sum(available)/len(available) if len(available)>=7 else 0.)
    examples=[];n=s['n']//6
    if n:
        i=int(bool(target))
        for v in prior(m,get(subject(m,s['team'],'team')))[:40]:
            series=v['stages'][i]['series']
            if v['teams'][i]!=s['team'] or n>=len(series):continue
            if target and band(v['stages'][0]['end'][0])!=band(target-1):continue
            r,w=series[n]
            if abs(r-s['score'])>.12*par or abs(w-s['w'])>2:continue
            final=v['stages'][i]['end']
            examples.append(dict(id=v['id'],day=v['day'],over=n,r=r,w=w,opponent=v['teams'][1-i],
                runs=final[0],lost=final[1],outcome=v['regulation']))
    return dict(cards=cards,values=features,version='prior-38.1',cutoff=m['date'],format=m['format'],competition=m['competition'],
        analogs=dict(n=len(examples),examples=examples[:3],rule='Same batting side, innings and format. Nearest completed over, within 12% of par and two wickets. Same target band in chases.'),
        cohort=m['gender'],lineup=digest(lineup) if lineup else None,depth=len(available),state=s['attempt'],
        period='Latest 12 player appearances / 40 team games strictly before cutoff. Recent = latest 3.',
        limitations='No style, pitch or availability assumptions. Rate intervals are approximate. No opposition or lineup adjustment to raw wins.')
class Book:
    """Indexed private evidence. Only dates, IDs and a small bounded packet cache in memory."""
    def __init__(self,db):
        self.db=db;self.ids=defaultdict(list)
        for row in db.execute("""select packet from source join active using(id,sha) where reason='' and ver='pulse-1' order by available,id"""):
            v=archive29.unpack(row[0]);group=(v['fmt'],v['gender'])
            for role,ids in (('person',v['players']),('team',v['teams'])):
                for k in ids:self.ids[group+(role,k)].append((v['available'],v['id']))
    @lru_cache(1600)
    def packet(self,id):
        row=self.db.execute("select packet from source join active using(id,sha) where id=? and ver='pulse-1'",(id,)).fetchone()
        return archive29.unpack(row[0])
    def __call__(self,key):
        fmt,gender,day,exclude,kind,identifier=key
        import bisect
        rows=self.ids[fmt,gender,kind,identifier]
        j=bisect.bisect_left(rows,(day,''))
        return [self.packet(x) for _,x in rows[max(0,j-(41 if kind=='team' else WINDOW+1)):j] if x!=exclude]

# Server warm-up is limited to selected subjects. No archive rebuild on the service.
_packets={};_packet_lock=threading.Lock()
def packet(game,db,raw):
    if world.library().exists() and db.execute('select 1 from revisions where id=?',(game,)).fetchone():return
    with _packet_lock:
        if game in _packets:return _packets[game]
    g=db.execute('select * from games where id=?',(game,)).fetchone()
    if not g or g['reason'] or g['format'] not in RULE:return
    sha,obj=archive29.source(db,raw,game)
    checked,_=clean(g,obj)
    if not checked:return
    value=summarize(g,obj,checked,sha,matchups=True)
    with _packet_lock:
        if len(_packets)>=200:_packets.pop(next(iter(_packets)))
        _packets[game]=value
    return value
def fetch(key):
    fmt,gender,day,exclude,kind,identifier,*scope=key
    if scope and scope not in (['Domestic'],['International']):return []
    with world.database() as db:
        if kind in ('person','pair'):
            ids=[r[0] for r in (db.execute('select id from stats where pid=? intersect select id from stats where pid=?',identifier)
                        if kind=='pair' else db.execute('select id from stats where pid=?',(identifier,)))]
            if not ids:return []
            clause='id in ('+','.join('?'*len(ids))+')';limit=64 if kind=='pair' else 32
        else:
            clause='(team1=? or team2=?)';ids=[identifier,identifier];limit=48
        if scope:clause='scope=? and '+clause;ids=[scope[0],*ids]
        games=db.execute("select id from games where reason='' and format=? and gender=? and end<? and id<>? and "+clause+
                       ' order by end desc,id desc limit ?',(fmt,gender,day,exclude,*ids,limit)).fetchall()
    result=[]
    with world.database() as db,make_data.database() as raw:
        for row in games:
            try:
                x=packet(row[0],db,raw)
                if x and x['available']<day and (not scope or scope[0]==x['scope']):result.append(x)
            except (KeyError,ValueError,IndexError,TypeError):continue
            if threading.current_thread().name=='pulse-priors':time.sleep(.012)
    return result
from collections import OrderedDict
_pending=queue.Queue(48);_lock=threading.Lock();_busy=set();_cache=OrderedDict();_thread=None
def _runner():
    while True:
        key=_pending.get()
        try:rows=fetch(key)
        except Exception:rows=None
        with _lock:
            if rows is not None:
                _cache[key]=(time.monotonic()+900,rows)
                if len(_cache)>48:_cache.popitem(last=False)
            _busy.discard(key)
        _pending.task_done()
def warm(key):
    global _thread
    with _lock:
        if key in _cache and time.monotonic()<_cache[key][0]:return _cache[key][1]
        if key not in _busy and not _pending.full():
            _busy.add(key);_pending.put_nowait(key)
            if not _thread or not _thread.is_alive():
                _thread=threading.Thread(target=_runner,daemon=True,name='pulse-priors');_thread.start()
    return []
