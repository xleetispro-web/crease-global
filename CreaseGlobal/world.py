"""Archive reads use a separate immutable connection. Prefix queries stop before match day."""
import json, csv, sqlite3, zipfile, re, statistics
from functools import lru_cache
from contextlib import closing
from pathlib import Path
from collections import Counter
import history
ROOT=Path(__file__).resolve().parent
FILTERS=('format','gender','competition','scope','country')
def library():
    import core
    return core.DATA/'library.db'
def database():
    path=library()
    uri=path.as_uri()+'?mode=ro' if path.exists() else (ROOT/'world.db').as_uri()+'?immutable=1&mode=ro'
    db=sqlite3.connect(uri,uri=True,timeout=15)
    db.row_factory=sqlite3.Row
    return closing(db)
@lru_cache
def source():
    return zipfile.ZipFile(ROOT/'all_json.zip')
@lru_cache(maxsize=12)
def raw(key):
    if not re.fullmatch(r'[0-9a-zA-Z_]{1,32}',key):raise ValueError('Invalid match')
    try:
        if (ROOT/'deliveries.sqlite').is_file():
            import make_data
            return json.loads(make_data.raw(key))
        return json.loads(source().read(key+'.json'))
    except KeyError:
        if not library().exists():raise ValueError('Unknown match') from None
        import updates
        with database() as db:return updates.raw(db,key)
def game(key):
    with database() as db:
        g=db.execute('select * from games where id=?',(key,)).fetchone()
        if not g:raise ValueError('Unknown match')
        return dict(g)
@lru_cache
def facets():
    with database() as db:
        f={name:[v[0] for v in db.execute('select distinct '+name+' from games order by 1')] for name in FILTERS}
        f.update(dict(db.execute('select count(*) games,sum(attempts) attempts,count(distinct vid) venues,max(end) latest,sum(reason="") candidates from games').fetchone()))
        return f
def search(q):
    args=[];cond=[]
    for name in FILTERS:
        if q.get(name):
            cond.append(name+'=?');args.append(q[name])
    if q.get('term'):
        cond.append("instr(lower(team1||' '||team2||' '||competition||' '||venue||' '||city||' '||date||' '||code||' '||id),lower(?))>0")
        args.append(q['term'].strip())
    if q.get('ready')=='yes':cond.append("reason='' AND date>='2024-01-01'")
    where=' where '+' AND '.join(cond) if cond else ''
    page=q.get('page',0)
    if not 0<=page<=4000:raise ValueError('Invalid page')
    with database() as db:
        total=db.execute('select count(*) from games'+where,args).fetchone()[0]
        items=[dict(r) for r in db.execute('select * from games'+where+' order by date desc,id desc limit 24 offset ?',args+[page*24])]
    for a in items:a['innings']=json.loads(a['innings'])
    return dict(total=total,items=items,page=page,facets=facets())
@lru_cache
def coverage():
    if library().exists() or not (ROOT/'coverage.csv').exists():
        import updates
        with database() as db:return dict(items=updates.coverage(db),facets=facets())
    with open(ROOT/'coverage.csv',encoding='utf-8-sig',newline='') as f:
        return dict(items=list(csv.DictReader(f)),facets=facets())
@lru_cache
def research():
    def read(name):return json.loads((ROOT/name).read_bytes()) if (ROOT/name).exists() else {}
    wickets=[]
    for k,r in read('wicket_review.json').get('groups',{}).items():
        v=r['veto'];scores=v['scores'];method=r['method']
        if method not in scores:continue
        wickets.append([k,method,v['n'],scores[method]['brier'],scores[v['strongest_simple']['brier']]['brier']])
    horizons=read('horizon_review.json').get('groups',{})
    outlook=[[k.replace('_',' '),sum(x['passed'] for x in g.values()),', '.join(a for a,v in g.items() if not v['passed']) or '—'] for k,g in horizons.items()]
    return dict(wickets=wickets,outlook=outlook,science=read('science.json'),engines=read('engine_validation.json'),facets=facets())
@lru_cache
def gps():return json.loads((ROOT/'coordinates.json').read_bytes())
def metadata(g):
    i=raw(g['id'])['info']
    return dict(gps=gps().get(g['vid']),teams=i['teams'],lineups=i.get('players',{}),toss=i.get('toss',{}),city=g['city'],country=g['country'],
          scope=g['scope'],code=g['code'],gender=g['gender'],date=g['date'],match_id=g['id'],competition=g['competition'])
def replay(key,num):
    g=game(key)
    if g['reason']:raise ValueError('Scorecard only for these playing conditions')
    if num not in (1,2):raise ValueError('Select innings 1 or 2')
    a=history.parse(raw(key),key)[num-1]
    details=metadata(g)
    details['competition']=a['competition']
    a.update(details,name=g['team1']+' vs '+g['team2'],number=num)
    if num==2:a['first']=json.loads(g['innings'])[0]
    return a
def scorecard(key,num):
    g=game(key);obj=raw(key)
    g['innings']=json.loads(g['innings'])
    if not 1<=num<=len(g['innings']):raise ValueError('Unknown innings')
    inn=obj['innings'][num-1]
    rows=[]
    for o in inn.get('overs',[]):
        for d in o['deliveries']:
            e=d.get('extras',{});runs=d['runs'];w=[a for a in d.get('wickets',[]) if a['kind']!='retired hurt']
            rows.append(dict(runs=runs['total'],bat=runs['batter'],extras=runs['extras'],wicket=bool(w),
                batter=d['batter'],bowler=d['bowler'],non_striker=d.get('non_striker'),wide=e.get('wides',0),
                noball=e.get('noballs',0),legal=not(e.get('wides') or e.get('noballs')),non_boundary=runs.get('non_boundary'),
                dismissal=w[0]['kind'] if w else '',player_out=w[0].get('player_out') if w else '',over=o['over']))
    check=[]
    if num==1 and g['date']>='2024-01-01' and (ROOT/'science_replay.py').exists():
        from science_replay import lookup
        for n in (0,20,24,50,60,80,96,150,180,240,360,540):
            if n>=g['innings'][0][3]:break
            item=lookup(key,n)
            if item and item not in check:check.append(item)
    for j,item in enumerate(g['innings']):item.append(bool(obj['innings'][j].get('forfeited')))
    study=None
    if g['format'] in ('Test','First-class') and 1<=num<=4:
        import formats
        study=formats.study(key,num)
    return dict(longform=study,game=g,info=metadata(g),number=num,balls=rows,outcome=obj['info'].get('outcome',{}),
        unit=obj['info']['balls_per_over'],target=inn.get('target'),penalty=inn.get('penalty_runs'),study=check)

def previous(db,g,clause,params,limit=150):
    return [dict(r) for r in db.execute('select * from games where format=? and gender=? and end<? and '+clause+
        ' order by end desc,id desc limit ?',(g['format'],g['gender'],g['date'],*params,limit))]
def division53(g):
    g=dict(g)
    if g.get('scope') in ('International','Domestic'):return g['scope']
    import pulse38
    competition=g.get('competition') or g.get('league')
    if competition in ('Domestic','International'):return competition
    return pulse38.resolve(competition,g.get('format'),g.get('gender'),g.get('date'),tuple(sorted(g.get('teams') or ())))

def scoped53(db,g,clause,params,limit=150):
    """Descriptive team and venue context. Apply the scope before the limit."""
    if not (scope:=division53(g)):return []
    return previous(db,g,'scope=? and ('+clause+')',(scope,*params),limit)
def form(db,g,pid,role):
    if not pid or not (scope:=division53(g)):return []
    field='s.b>0 or s.outs>0' if role=='bat' else 's.attempts>0'
    rows=db.execute('select s.*,g.vid from stats s join games g using(id) where s.pid=? and g.format=? and g.gender=? and g.end<? and g.scope=? and g.reason=\'\' and ('+field+') order by g.end desc,g.id desc limit 50',(pid,g['format'],g['gender'],g['date'],scope)).fetchall()
    out=[]
    for n in (5,10,20,50):
        if out and len(rows)<=out[-1]['n']:break
        totals=Counter()
        for r in rows[:n]:totals.update({k:r[k] for k in r.keys() if type(r[k]) is int})
        if not totals:break
        out.append(dict(totals,n=min(n,len(rows)),venue=sum(r['vid']==g['vid'] for r in rows[:n])))
    return out
@lru_cache(maxsize=64)
def profiles(key,a,b):
    g=game(key)
    with database() as db:
        bat=form(db,g,a,'bat');bowl=form(db,g,b,'bowl')
        both=db.execute("""select g.id from games g join stats s using(id) join stats t using(id)
           where s.pid=? and t.pid=? and s.b>0 and t.attempts>0 and g.format=? and g.gender=? and g.end<? and g.scope=? and g.reason=''
           order by g.end desc,g.id desc limit 20""",(a,b,g['format'],g['gender'],g['date'],g['scope'])).fetchall()
    events=runs=outs=0
    for row in both:
        obj=raw(row[0]);p=obj['info']['registry']['people']
        if (obj.get('meta',{}).get('created') or '9999')>=g['date']:continue
        for inn in obj['innings']:
            if inn.get('super_over'):continue
            for o in inn.get('overs',[]):
                for d in o['deliveries']:
                    if p.get(d['batter'])==a and p.get(d['bowler'])==b:
                        events+=1;runs+=d['runs']['batter']
                        outs+=sum(w['player_out']==d['batter'] and w['kind'] in {'bowled','caught','caught and bowled','lbw','stumped','hit wicket'} for w in d.get('wickets',[]))
    return dict(bat=bat,bowl=bowl,pair=dict(matches=len(both),events=events,runs=runs,outs=outs))
@lru_cache(maxsize=64)
def context(key):
    g=game(key)
    compact=(ROOT/'deliveries.sqlite').exists()
    with database() as db:
        prev=previous(db,g,"vid=? and reason=''",(g['vid'],),5 if compact else 500) if g['venue']!='Unknown' else []
        teams={}
        for team in [g['team1'],g['team2']]:
            rows=scoped53(db,g,'(team1=? or team2=?)',(team,team),10)
            teams[team]=[('W' if r['result']==team else 'L' if r['result'] in [r['team1'],r['team2']] else '–') for r in rows]
        comp=[] if compact else previous(db,g,"competition=? and reason=''",(g['competition'],),100)
    if compact:
        import make_data
        def summary(k,label):
            v=make_data.summary(k,label,g['format'],g['gender'],g['date']) or {}
            if not library().exists():return v
            column={'competition':'competition','venue':'vid'}[k]
            with database() as db:
                for r in db.execute('select * from games join additions using(id) where games.'+column+
                       "=? and format=? and gender=? and end<? and reason=''",(label,g['format'],g['gender'],g['date'])):
                    pair=json.loads(r['innings']);score=pair[0][1]
                    v['low']=min(v.get('low',score),score)
                    v['high']=max(v.get('high',score),score)
                    toss=bool(r['toss']) and r['result'] in (r['team1'],r['team2'])
                    delta=dict(games=1,total=score,chases=int(pair[1][1]>score),toss=int(toss),won=int(toss and r['toss']==r['result']))
                    delta.update(zip(('ppr','ppb','mr','mb','dr','db'),json.loads(r['phases'])))
                    for field,item in delta.items():v[field]=v.get(field,0)+item
            return v
        v=summary('venue',g['vid']) if g['venue']!='Unknown' else {}
        z=summary('competition',g['competition'])
        return dict(teams=teams,n=v.get('games',0),chases=v.get('chases',0),toss=v.get('toss',0),won=v.get('won',0),
            minimum=v.get('low'),maximum=v.get('high'),average=v['total']/v['games'] if v else None,
            rates=[6*v[r]/v[b] if v.get(b) else None for r,b in [('ppr','ppb'),('mr','mb'),('dr','db')]],
            last=[json.loads(r['innings'])[0][1] for r in prev[:5]],competition=z.get('games',0),
            compMean=z['total']/z['games'] if z else None)
    scores=[json.loads(r['innings']) for r in prev]
    totals=[s[0][1] for s in scores]
    chases=sum(s[1][1]>s[0][1] for s in scores)
    toss=[r for r in prev if r['toss'] and r['result'] in (r['team1'],r['team2'])]
    rates=[sum(v) for v in zip(*(json.loads(r['phases']) for r in prev))]
    return dict(teams=teams,n=len(prev),chases=chases,toss=len(toss),won=sum(r['toss']==r['result'] for r in toss),
        minimum=min(totals,default=None),maximum=max(totals,default=None),average=statistics.mean(totals) if totals else None,
        rates=[6*r/b if b else None for r,b in zip(rates[::2],rates[1::2])],last=totals[:5],competition=len(comp),
        compMean=statistics.mean(json.loads(r['innings'])[0][1] for r in comp) if comp else None)
def reviewed_people(key,m):
    # Use an explicit, owner-reviewed fixture registry. Do not join by surname.
    import core
    file=core.DATA/'rosters.json'
    if not file.exists():return {}
    try:
        if file.stat().st_size>128000 or file.is_symlink():return {}
        row=json.loads(file.read_bytes())[key]
        if row['verified'] is not True or row['name']!=m['name'] or row['date']!=m['date']:return {}
        if any(row.get(k) and row[k]!=m.get(k) for k in ('format','gender')):return {}
        people=row['people']
        if len(people)>60 or len(set(people.values()))!=len(people) or any(not re.fullmatch('[0-9a-f]{8}',pid) for pid in people.values()):return {}
        return people
    except (KeyError,ValueError,OSError,TypeError,AttributeError):return {}

def map_reviewed(people,balls):
    if not people or not balls:return balls
    b=balls[-1]
    ids={k+'_id':people[b[k]] for k in ('batter','bowler','non_striker') if b.get(k) in people}
    if not ids or any(b.get(k) not in (None,v) for k,v in ids.items()):return balls
    return balls[:-1]+[dict(b,**ids)]

def mapped(key,m,balls):
    return map_reviewed(reviewed_people(key,m),balls)
def insights(m,balls,key=''):
    if not m.get('indexed'):
        if not key.startswith('live-') or not m.get('date') or not m.get('gender'):return {}
        balls=mapped(key,m,balls)
        g=dict(m,vid=None)
        data={'teams':{}}
        with database() as db:
            for name in m['name'].split(' vs '):
                rows=scoped53(db,g,'(team1=? or team2=?)',(name,name),10)
                data['teams'][name]=[('W' if r['result']==name else 'L' if r['result'] in [r['team1'],r['team2']] else '–') for r in rows]
            if balls:
                a,b=balls[-1].get('batter_id'),balls[-1].get('bowler_id')
                data.update(bat=form(db,g,a,'bat'),bowl=form(db,g,b,'bowl'))
        return data
    key=m['match_id'];out=dict(context(key))
    if balls:
        b=balls[-1]
        out.update(profiles(key,b.get('batter_id'),b.get('bowler_id')))
    return out

def coverage_page(q):
    rows=coverage()['items']
    term=q.get('term','').strip().casefold()
    if term:
        rows=[r for r in rows if term in ' '.join([r['competition'],r['code'],r['format'],'Women' if r['gender']=='female' else 'Men']).casefold()]
    page=q.get('page',0)
    if not 0<=page<=4000:raise ValueError('Invalid page')
    f=facets()
    return dict(total=len(rows),items=rows[page*60:(page+1)*60],page=page,facets={k:v for k,v in f.items() if k not in FILTERS})

