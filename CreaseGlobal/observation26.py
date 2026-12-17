"""Checked paired data only. Trial diagnostics never enter this module's store."""
import json,sqlite3,hashlib,re
from contextlib import closing
import providers as p
from providers import require
def digest(x):
    return hashlib.sha256(json.dumps(x,sort_keys=True,allow_nan=False,separators=(',',':')).encode()).hexdigest()
def align(game,sr,sm,pair,now):
    import radar19 as radar
    p.inspect(game)
    by={s['source']:s for s in pair}
    balls=by['sportradar']['balls']
    require(by['sportmonks']['balls']==balls,'disagreement')
    inning=1 if game['target'] is None else 2
    events=[r for r in sr['timeline'] if r['type'] in p.DELIVERY_TYPES and r['inning']==inning]
    ordered=p.paired_order(game,sm)
    require(len(events)==len(ordered)==len(balls),'disagreement')
    result=[]
    slot=1
    conditions=sr.get('sport_event_conditions') or sr['sport_event'].get('sport_event_conditions') or {}
    surface={}
    if isinstance(conditions,dict):
        for group,keys in [('pitch_info',('grass_cover','pitch_moisture','pitch_quality')),('outfield_info',('outfield_conditions',))]:
            for key in keys:
                v=radar._obj(conditions.get(group)).get(key)
                if radar._term(v) and re.fullmatch('[a-z_]{1,40}',v):surface[key]=v
    for i,(s,m,b) in enumerate(zip(events,ordered,balls,strict=True),1):
        a,z,c=s['batting_params'],s['bowling_params'],m['score']
        flag=z.get('extra_runs_type')
        require(c['bye']==(b['extras'] if flag=='bye' else 0) and c['leg_bye']==(b['extras'] if flag=='leg_bye' else 0),'disagreement')
        require(all(c.get(k,b.get('wide',0))==b.get('wide',0) for k in ('wide','wides')),'disagreement')
        ts,updated=p.instant(s['time']),p.instant(m['updated_at'])
        require(p.instant(game['start'])-3600<=ts<=now+2 and updated<=now+2,'disagreement')
        require(p.overs(m['ball'])==slot and b['seq']==i,'disagreement')
        # Source IDs are joined only by approved team/role maps, never by name similarity.
        require(game['sportradar']['batters'][a['striker']['id']]==game['sportmonks']['batters'][str(m['batsman_id'])]==b['batter']
            and game['sportradar']['bowlers'][z['bowler']['id']]==game['sportmonks']['bowlers'][str(m['bowler_id'])]==b['bowler'],'disagreement')
        def code(v,values):return v if type(v)==str and v in values else None
        x,y=z.get('pitch_x'),z.get('pitch_y')
        if not all(type(t)==int and abs(t)<1000000 for t in (x,y)):x=y=None
        require(type(s['id']) in (str,int) and len(str(s['id']))<=100,'event id')
        result.append(dict(seq=i,slot=slot,sr=digest(str(s['id'])),sm=m['id'],event=ts,updated=updated,
            batter=b['batter'],bowler=b['bowler'],runs=b['runs'],bat=b['bat'],extra=flag,extras=b['extras'],wicket=b['wicket'],
            shot=code(a.get('shot_type'),radar.SHOTS),contact=code(a.get('connect'),radar.CONNECT),
            variation=code(z.get('delivery_type'),radar.VARIANTS),px=x,py=y))
        slot+=int(b['legal'])
    require(len({r['sr'] for r in result})==len(result)==len({r['sm'] for r in result}),'duplicate delivery')
    return dict(innings=inning,rows=result,surface=surface,independent_clock=False)

def grant(cfg,now):
    p.validate(cfg,now)
    grant=cfg['observations26']
    require(grant['retention'] is True and grant['model_research'] is True and p.label(grant['written_basis']),'rights')
    expiry=p.instant(grant['delete_by'])
    require(now<expiry<=min(p.instant(cfg['rights'][v]['expires']) for v in p.SOURCES),'expiry')
    return expiry

def connect(data):
    path=data/'observations26.db'
    require(not path.is_symlink() and not path.is_junction() and (not path.exists() or path.is_file() and path.stat().st_nlink==1))
    db=sqlite3.connect(path,timeout=2)
    db.execute('pragma secure_delete=ON')
    db.execute('pragma trusted_schema=OFF')
    db.executescript("""
    create table if not exists obs(scope text,fixture text,inning integer,seq integer,slot integer,sr text,sm integer,
      event real,updated real,batter text,bowler text,runs integer,bat integer,extra text,extras integer,wicket integer,
      shot text,contact text,variation text,px integer,py integer,proof text,received real,until real,expires real,
      primary key(scope,fixture,inning,seq,received));
    create index if not exists matchup26 on obs(batter,bowler,received);
    create index if not exists ttl26 on obs(expires);
    create table if not exists surface(scope text,fixture text,inning integer,received real,conditions text,expires real,
      primary key(scope,fixture,inning,received));
    """)
    db.row_factory=sqlite3.Row
    return db

def cleanup(data,now):
    with closing(connect(data)) as db,db:
        for table in ('obs','surface'):db.execute('delete from '+table+' where expires<=?',(now,))

def capture(data,cfg,game,packet,now):
    require(cfg==p.configuration(data/'providers.json') and game in cfg['fixtures'],'rights')
    expires=grant(cfg,now)
    p.approved_credentials(data,cfg)
    cleanup(data,now)
    roster=cfg['observations26']['registry']
    key=(digest(cfg),game['id'],packet['innings'])
    def canonical(label):
        pid=roster[label]
        require(type(pid)==str and re.fullmatch('[0-9a-f]{8}',pid),'canonical identity')
        return pid
    require(len(set(roster.values()))==len(roster),'identity collision')
    with closing(connect(data)) as db,db:
        db.execute('begin immediate')
        prev={r['seq']:r for r in db.execute('select * from obs where scope=? and fixture=? and inning=? and until is null',key)}
        if prev:require(max(r['received'] for r in prev.values())<now,'clock')
        for raw in packet['rows']:
            r=dict(raw,batter=canonical(raw['batter']),bowler=canonical(raw['bowler']))
            proof=digest(r)
            old=prev.get(r['seq'])
            if old and proof==old['proof']:continue
            if old:db.execute('update obs set until=? where scope=? and fixture=? and inning=? and seq=? and until is null',(now,*key,r['seq']))
            db.execute("""insert into obs values(:scope,:fixture,:inning,:seq,:slot,:sr,:sm,:event,:updated,:batter,:bowler,:runs,:bat,:extra,:extras,:wicket,
                        :shot,:contact,:variation,:px,:py,:proof,:now,null,:expires)""",
                r|dict(scope=key[0],fixture=key[1],inning=key[2],proof=proof,now=now,expires=expires))
        db.execute('update obs set until=? where scope=? and fixture=? and inning=? and seq>? and until is null',(now,*key,len(packet['rows'])))
        latest=db.execute('select conditions from surface where scope=? and fixture=? and inning=? order by received desc limit 1',key).fetchone()
        encoded=json.dumps(packet['surface'],sort_keys=True)
        if not latest or latest[0]!=encoded:db.execute('insert into surface values(?,?,?,?,?,?)',(*key,now,encoded,expires))

def features(db,cfg,fixture,inning,cut,now):
    """As-known historical view. Never join later corrections or infer unobserved negatives."""
    grant(cfg,now)
    require(cut<=now)
    key=(digest(cfg),fixture,inning)
    rows=db.execute('''select * from obs where scope=? and fixture=? and inning=? and received<=?
        and (until is null or until>?) and expires>? order by seq''',(*key,cut,cut,now)).fetchall()
    if not rows or any(r['event']>cut or r['updated']>cut or r['seq']!=i for i,r in enumerate(rows,1)):return None
    cond=db.execute('select conditions from surface where scope=? and fixture=? and inning=? and received<=? and expires>? order by received desc limit 1',(*key,cut,now)).fetchone()
    return rows,json.loads(cond[0]) if cond else {}

def context26(data,game,inning,rows,cut):
    # Only the approved Major match at exactly this prefix can supply grid or
    # owner evidence. Never reuse a later forecast for an earlier attempt.
    import core,situation_evidence
    if data.resolve()!=core.DATA.resolve():return {}
    with core.db() as c:
        result=c.execute("select detail from major_fixtures where id=? and status='Live'",(game['sportmonks']['fixture'],)).fetchone()
        if not result or not result[0]:return {}
        f=json.loads(result[0])
        if (f['innings']!=inning or f['venue_id']!=game['sportmonks']['venue'] or f['start']!=p.instant(game['start'])
            or f['received']>cut or len(f['events'])!=len(rows) or f['target']!=game['target']):return {}
        for e,r in zip(f['events'],rows):
            if any(e[k]!=r[k] for k in ('runs','bat','extras','wicket')) or e['legal']!=(r['extra'] not in ('wide','no_ball')):return {}
        ev=situation_evidence.snapshot(c,f,cut)
        if not ev.get('binding') or ev.get('conflicts'):return {}
        grid=next((x for x in ev['weather'] if x['kind']=='estimate' and x['available']<=cut and 0<=cut-x['valid']<=1800),None)
        return dict(version=ev['version'],reports={k:v for k,v in ev['values'].items() if k in ('pitch','ground_dew','wet_ball','drying')},
                    grid=grid['values'] if grid else {})

def research_view(data,fixture,cut,now):
    import behaviour19 as bh
    from datetime import datetime,timezone
    cfg=p.configuration(data/'providers.json')
    grant(cfg,now)
    p.approved_credentials(data,cfg)
    game=next(g for g in cfg['fixtures'] if g['id']==fixture)
    inning=1 if game['target'] is None else 2
    with closing(connect(data)) as db:
        state=features(db,cfg,fixture,inning,cut,now)
    if not state or game['format']!='T20':return None
    rows,surface=state
    m={k:game[k] for k in ('format','gender','target','venue','competition')}
    m.update(number=inning,date=datetime.fromtimestamp(p.instant(game['start']),timezone.utc).date().isoformat())
    b=[]
    for r in rows:
        b.append(dict(runs=r['runs'],bat=r['bat'],extras=r['extras'],wicket=bool(r['wicket']),
            legal=r['extra'] not in ('wide','no_ball'),batter_id=r['batter'],bowler_id=r['bowler'],
            wide=r['extras'] if r['extra']=='wide' else 0,noball=r['extras'] if r['extra']=='no_ball' else 0))
    obs,support,x=bh.inputs(m,b,bh._model()[0])
    reason=bh.hold(obs,'T20')
    if reason:return dict(reason=reason,weight=0)
    recent=window(rows,obs['striker'],obs['bowler'])
    # No regression coefficients for these covariates until a lawful sample exists.
    n=recent['contacts']
    context=context26(data,game,inning,rows,cut)
    gap=context.get('grid',{}).get('spread_c')
    return dict(context=context,cut=cut,attempts=len(b),surface=surface,observations=recent,resources=obs,
        historical=support,player_inputs=x,weight=0,independent_clock=False,
        interaction=dict(gap_miss=gap*recent['misses']/n if n and gap is not None else None,
                         miss_pressure=recent['misses']/n*x['required'] if n else None,
                         edge_venue=recent['edges']/n*x['venue'] if n and support['ground'] else None),
        uncertainty={k:bh._interval(recent[k],n) for k in ('edges','misses')})

def window(rows,striker,bowler):
    faced=[r for r in rows if r['batter']==striker and r['extra']!='wide'][-12:]
    contacts=[r['contact'] for r in faced if r['contact']]
    shots=[r['shot'] for r in faced if r['shot']]
    recent=[r['variation'] for r in rows if r['bowler']==bowler and r['variation']][-12:]
    return dict(faced=len(faced),contacts=len(contacts),edges=sum(x in ('inside_edge','outside_edge') for x in contacts),
        misses=contacts.count('play_miss'),shots=len(shots),defensive=shots.count('defensive'),variations=len(recent),
        slower=recent.count('slower'),changes=sum(x!=y for x,y in zip(recent,recent[1:])),weight=0)
