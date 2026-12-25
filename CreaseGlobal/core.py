import hashlib, json, os, random, re, secrets, sqlite3, time
from pathlib import Path
from contextlib import contextmanager,closing
from functools import lru_cache
import engine_global as engine, world, integrity, vault

ROOT=Path(__file__).resolve().parent
DATA=Path(os.environ.get('CREASE_DATA',ROOT/'private')).resolve()
MODEL=engine.VERSION+'+horizon-1+context-04'
@lru_cache
def archive():
    import gzip
    if (ROOT/'ipl.json.gz').exists():
        with gzip.open(ROOT/'ipl.json.gz') as f:train,sample=json.load(f)
    else:
        import history
        train=[]
        with world.database() as db:
            for r in db.execute("select id from games where code='IPL' and date>='2022-01-01' and date<'2024-01-01' order by date,id"):
                try:parts=history.parse(world.raw(r[0]),r[0])
                except ValueError:continue
                for m in parts:train.extend(m['balls'])
        sample=world.replay('1422119',2)
        sample['name']+=' · 2024-03-22'
    return engine.History(train),sample
digest=lambda s: hashlib.sha256(s.encode()).hexdigest()
dump=lambda x: json.dumps(x,sort_keys=True,allow_nan=False)
def require(ok,message='Invalid request'):
    if not ok: raise ValueError(message)

@contextmanager
def db():
    c=sqlite3.connect(DATA/'crease.db',timeout=12)
    c.row_factory=sqlite3.Row
    try:
        with c: yield c
    finally: c.close()

def demo(fmt):
    r=random.Random(74)
    balls=[]
    for i in range(96 if fmt=='Hundred' else 116):
        n=r.choice([0,0,0,1,1,1,1,2,4,6])
        w=i in (17,46,63,89)
        if w:n=0
        balls.append(dict(bat=n,runs=n,wicket=w,legal=True,extras=0,
          batter=['R. Shah','A. Roy','N. Gill','S. Rao','V. Das'][sum(b['wicket'] for b in balls)],
          bowler=['T. Woods','J. Lake','K. Dean'][i//(5 if fmt=='Hundred' else 6)%3]))
    return dict(name='Mumbai vs Delhi' if fmt=='T20' else 'London vs Leeds',format=fmt,
        venue='Harbour Oval' if fmt=='T20' else 'North Park',competition=fmt+' sandbox',target=182 if fmt=='T20' else 156,balls=balls)

def register(c,key,m,status,pos):
    balls=m['balls']
    meta={k:m[k] for k in ('name','format','competition','venue','target')}
    meta.update({k:v for k,v in m.items() if k not in ('balls','target','name','format','competition','venue')})
    c.execute('INSERT OR IGNORE INTO matches VALUES(?,?,?,?,?,?)',(key,dump(meta),dump(balls),pos,time.time(),status))

def init():
    DATA.mkdir(parents=True,exist_ok=True)
    for directory in ['imports','inbox','backups','sources','bulletins']: (DATA/directory).mkdir(exist_ok=True)
    with db() as c:
        require(c.execute('pragma user_version').fetchone()[0] in (0,2),'Extract this release to a fresh folder')
        require(c.execute('pragma journal_mode=DELETE').fetchone()[0]=='delete','Check journal mode')
        c.executescript((ROOT/'schema.sql').read_text())
        import sports_news,style50
        style50.init(c)
        sports_news.init(c)
        import condition_ledger,conditions
        conditions.init(c)
        condition_ledger.init(c)
        import live_costs
        live_costs.init(c)
        import news_weather
        news_weather.init(c)
        import beta23
        beta23.init(c)
        import audience40
        audience40.init(c)
        import assistant41
        assistant41.init(c)
        import major_live
        major_live.setup(c)
        integrity.verify(c)
        for table in ('predictions','outcomes','audit','entries','chain'):
            for verb in ('UPDATE','DELETE'):
                c.execute(f"CREATE TRIGGER IF NOT EXISTS protect_{table}_{verb} BEFORE {verb} ON {table} BEGIN SELECT RAISE(ABORT,'append only'); END")
        register(c,'ipl24',dict(world.replay('1422119',2),indexed=True),'Replay',74)
        for fmt,pos in [('T20',78),('Hundred',55)]:register(c,fmt,demo(fmt),'Synthetic',pos)
        if not c.execute("select 1 from users where role='owner'").fetchone():
            key=secrets.token_urlsafe(32)
            vault.write(DATA/'owner.dpapi',key)
            c.execute("insert into users values(?, 'Owner','owner')",(digest(key),))
        for f in sorted((DATA/'imports').glob('*.json')):
            import history
            try:
                innings=history.load(f)
                for i,m in enumerate(innings):
                    register(c,digest(f.read_bytes().hex())[:16]+str(i),m,'Replay',0)
            except Exception as e: print('Import skipped',f.name,type(e).__name__)

def current(c,key):
    row=c.execute('select * from matches where id=?',(key,)).fetchone()
    require(row,'Unknown innings')
    return row,json.loads(row['meta']),json.loads(row['balls'])

def prediction(c,key):
    row,m,balls=current(c,key)
    pos=row['pos']
    if row['status']=='Conflict' or (row['status']=='Live' and (not -2<=time.time()-row['stamp']<=90 or not m.get('gender') or not m.get('date'))):return {}
    p=c.execute('select result from predictions where id=? and pos=?',(key,pos)).fetchone()
    if p:
        stored=json.loads(p[0])
        require(stored.get('prefix')==digest(dump(balls[:pos])),'Input state changed')
        return stored
    if row['status']!='Live' and pos>=len(balls):return {}
    if m['format']=='T10':return {}
    import sports_news,horizons
    news=sports_news.freeze(c,key,m,DATA,time.time()) if row['status']=='Live' else None
    prefix=world.mapped(key,m,balls[:pos]) if news else balls[:pos]
    p=engine.forecast(prefix,m['format'],m['target'],prospective=bool(news),news_offset=news['offset'] if news else 0,**{k:m.get(k) for k in ('date','gender','venue','team','competition')})
    if not integrity.valid(p,m,balls[:pos]):return {}
    if not p.get('verified') or p.get('complete'):return {}
    p['analysis']['Venue']=m['venue']
    p['origin']=row['status']
    if news:
        p['news']=news
        p['identity']={k:prefix[-1].get(k) for k in ('batter_id','bowler_id')} if prefix else {}
    import oversight,match_forecast
    p['clock']=oversight.clock(prefix)
    view={k:m.get(k) for k in ('format','date','gender','name','teams','venue','scope','competition','team','target','number','method','interrupted','revised','super_over','reason') if k in m}
    view['origin']=row['status']
    p['expanded']=horizons.forecast(view,prefix)
    if not m['target']:p['match']=match_forecast.forecast(view,prefix)
    p['review']=oversight.inspect(p,m,prefix)
    if row['status']=='Live':
        from live_validation import additional
        p['supplement']=additional(view,prefix,p)
    if pos==0 and not m['target'] and (m.get('indexed') or row['status']=='Live'):
        import retrain
        p['opening']=retrain.infer(m,DATA)
    p['prefix']=digest(dump(balls[:pos]))
    if row['status']=='Live' and p.get('verified') and not p.get('abstained'):
        try:
            import six29,condition_ledger
            if condition_ledger.permit(DATA,key,time.time()):
                row30=p['expanded'].get('horizons',{}).get('innings') or {}
                if row30.get('status')=='Enabled':
                    import residual30
                    arm30=residual30.estimate(view,prefix,row30.get('value'),p['prefix'])
                    if arm30:p['residual30']=arm30
                # The paired feed carries a regulation target but omits the number field.
                shadow_view=dict(view)
                shadow_view.setdefault('number',2 if m.get('target') is not None else 1)
                p['six29']=six29.forecast(shadow_view,prefix,p['prefix'],True,baseline=p['probs']['wicket'])
                if p['six29'].get('version'):
                    import adaptive30
                    try:p['six29']['adaptive']=adaptive30.receipt(DATA,p['six29'],time.time())
                    except Exception as error:p['six29']['adaptive_error']=type(error).__name__
        except Exception as err:p['six29']={'held':type(err).__name__}
    c.execute('insert into predictions values(?,?,?,?,?)',(key,pos,time.time(),MODEL,dump(p)))
    integrity.append(c,'predictions',key,pos)
    if row['status']=='Live':
        import condition_ledger
        condition_ledger.refresh(c,key,m,balls[:pos],p,DATA)
    return p

def settle(c,key,i,b):
    c.execute('insert into outcomes values(?,?,?,?)',(key,i,time.time(),dump(b)))
    integrity.append(c,'outcomes',key,i)

def hit(b,event):
    if event in ('extras','wicket'):return bool(b[event])
    return str(b['runs'])==event

def ledger(c,user):
    balance=1000
    rows=[]
    for r in c.execute('select e.*,o.ball from entries e left join outcomes o using(id,pos) where user=? order by e.rowid',(user,)):
        x=dict(r)
        b=x.pop('ball')
        x['pnl']=None if not b else round(x['stake']*(x['price']*hit(json.loads(b),x['event'])-1),2)
        balance+=x['pnl'] if b else -x['stake']
        rows.append(x)
    return round(balance,2),rows

def metrics(c,key):
    losses=[]
    for p,b in c.execute("select p.result,o.ball from predictions p join outcomes o using(id,pos) where p.id=?",(key,)):
        losses.append((json.loads(p)['probs']['wicket']-json.loads(b)['wicket'])**2)
    return dict(n=len(losses),brier=round(sum(losses)/len(losses),5) if losses else None)

def action(c,u,q):
    if not c.in_transaction:c.execute('begin immediate')
    op=q.get('op','view')
    key=q.get('id','ipl24')
    who=u['name']
    owner=u['role']=='owner'
    import membership
    tier=membership.check(c,u,q)
    settings=dict(c.execute('select key,value from settings'))
    if op=='open':
        require(owner,'Owner access required')
        item=world.replay(q['game'],q['number'])
        key='arc-'+q['game']+'-'+str(q['number'])
        if key=='arc-1422119-2':key='ipl24'
        register(c,key,dict(item,indexed=True),'Replay',0)
        c.execute('insert into audit values(?,?,?,?)',(time.time(),who,op,key))
        op='view'
    row,m,balls=current(c,key)
    i=row['pos']
    if op!='view':
        require(owner or op=='entry' and settings['viewer_simulator'],'Owner access required')
        if op in ('next','entry'):
            require(q.get('pos')==i and row['status'] in ('Replay','Synthetic') and i<len(balls),'Refresh this replay')
            saved=c.execute('select result from predictions where id=? and pos=?',(key,i)).fetchone()
            if op=='entry':
                event=q.get('event')
                stake=q.get('stake')
                require(event in ['0','1','2','3','4','6','extras','wicket'] and saved)
                require(type(stake)==int and 1<=stake<=min(100,ledger(c,who)[0]),'Check your stake')
                prob=json.loads(saved[0])['probs'][event]
                require(prob>0)
                c.execute('insert into entries values(?,?,?,?,?,?)',(who,key,i,event,stake,round(1/prob,3)))
            else:
                require(saved or not prediction(c,key),'Refresh before advancing')
                settle(c,key,i,balls[i])
                c.execute('update matches set pos=pos+1 where id=?',(key,))
        elif op=='condition':
            require(owner and row['status']=='Live' and -2<=time.time()-row['stamp']<=90 and q.get('pos')==i,'Refresh the current live innings')
            require(not c.execute('select 1 from outcomes where id=? and pos=?',(key,i)).fetchone(),'Attempt already settled')
            import conditions
            if m.get('format')=='T10':
                import formats
                require(not formats.t10_state(balls[:i],m['target'])['complete'],'Innings has ended')
            else:
                require(engine.state(balls[:i],engine.rules(m['format']),m['target']) is not None,'Innings has ended')
            conditions.submit(c,key,m,q,time.time())
        elif op=='news':
            require(row['status']=='Live' and -2<=time.time()-row['stamp']<=90,'Fresh live innings required')
            import sports_news
            sports_news.submit(c,key,q)
        elif op=='add':
            name=q.get('name','')
            require(re.fullmatch('[A-Za-z0-9_-]{2,25}',name))
            token=secrets.token_urlsafe(32)
            c.execute("insert into users values(?,?,'viewer')",(digest(token),name))
        elif op=='access':
            detail_change=membership.change(c,q)
        elif op=='rotate':
            viewer=c.execute("select name from users where name=? and role='viewer'",(q.get('name'),)).fetchone()
            require(viewer,'Unknown viewer')
            token=secrets.token_urlsafe(32)
            c.execute('update users set token=? where name=?',(digest(token),viewer[0]))
        elif op=='revoke':
            c.execute("update users set role='retired',token=? where name=? and role='viewer'",(digest(secrets.token_urlsafe()),q.get('name')))
        elif op=='settings':
            for k in settings:
                require(type(q.get(k))==int and 0<=q[k]<=(1 if k=='viewer_simulator' else 10000000))
                settings[k]=q[k]
                c.execute('update settings set value=? where key=?',(q[k],k))
        elif op=='verify':
            check=integrity.verify(c)
        elif op=='backup':
            path=DATA/'backups'/f'{time.time_ns()}.db'
            draft=path.with_suffix('.pending')
            try:
                with db() as source, closing(sqlite3.connect(draft)) as dest:
                    source.backup(dest)
                    if dest.execute('pragma quick_check').fetchone()[0]!='ok':raise ValueError('Backup verification failed')
                    integrity.verify(dest)
                with draft.open('rb') as stream:backupProof=dict(name=path.name,sha256=hashlib.file_digest(stream,'sha256').hexdigest())
                draft.rename(path)
            finally:
                draft.unlink(missing_ok=True)
        else:raise ValueError('Unknown operation')
        c.execute('insert into audit values(?,?,?,?)',(time.time(),who,op,q.get('name') if op in ('add','revoke','rotate') else detail_change if op=='access' else key))
    if op!='view':row,m,balls=current(c,key)
    i=row['pos']
    p=prediction(c,key)
    saved=c.execute('select model,created from predictions where id=? and pos=?',(key,i)).fetchone()
    if op in ('news','condition') and p:
        import condition_ledger
        condition_ledger.refresh(c,key,m,balls[:i],p,DATA)
    panel=q.get('panel','')
    detail=not panel or panel in ('Intelligence','Sources','Admin')
    history=[] if panel and panel!='Engines' else [list(r) for r in c.execute("select pos,json_extract(result,'$.innings.win') from predictions where id=? order by pos desc limit 20",(key,))]
    result=dict(intel=world.insights(m,balls[:i],key) if detail else {},created=saved[1] if saved else None,trend=history,tier=tier,canEnter=bool(owner or (tier=='Research' and settings['viewer_simulator'])),matches=[] if panel and panel not in ('Switch','Matches') else
        [dict(id=r[0],status=r[1],**json.loads(r[2])) for r in c.execute('select id,status,meta from matches order by stamp desc limit 150')],
      ended=row['status'] in ('Replay','Synthetic') and i>=len(balls),id=key,meta=m,pos=i,balls=balls[:i],status=row['status'],stamp=row['stamp'],forecast=p,model=saved[0] if saved else MODEL,
      owner=owner,account=who,metrics=metrics(c,key) if detail else {},lab=ledger(c,who) if not panel or panel=='Simulator' else None)
    if p and panel in ('Engines','Forecasts') and tier!='Standard':
        from live_validation import additional
        if 'supplement' not in p and row['status']=='Replay':
            p['supplement']=additional(dict(m,origin='Replay'),balls[:i],p)
        if panel=='Forecasts' and p.get('supplement'):
            p['supplement']={'horizons':{k:{n:v.get(n) for n in ('value','low','high','status','reason')}
                for k,v in p['supplement'].get('horizons',{}).items()}}
    if panel in ('Conditions','Forecasts',''):
        import condition_ledger
        result['groundConditions']=condition_ledger.public(c,key,m,i,row['status'],row['stamp'],time.time(),panel=='Conditions')
    if panel=='Intelligence' or not panel:
        import directory
        result['splits']=directory.detail(m,balls[:i],key)
    if panel:
        result['matches']=[{k:r.get(k) for k in ('id','name','competition','format','status')} for r in result['matches']]
        if not detail:
            result['meta']={k:v for k,v in m.items() if k not in ('lineups','gps')}
        if panel not in ('Scorecard','Timeline','Intelligence','Admin'):
            result['score']={k:sum(b[k] for b in balls[:i]) for k in ('legal','runs','wicket')}
            result['balls']=balls[max(0,i-8):i]
        if panel!='Engines' and p:
            z=p.pop('expanded',{})
            if panel=='Forecasts' and z.get('horizons'):
                p['guarded']={k:v['value'] for k,v in z['horizons'].items() if v.get('status')=='Enabled'}
                p['scope']=z['scope']
        if panel not in ('Forecasts','Engines') and p:
            result['forecast']=p={k:v for k,v in p.items() if k in ('verified','innings','probs','analysis','news','trials','over','increments','checkpoints','next_over','match')}
        if panel not in ('Forecasts','Intelligence','Admin') and p:
            p.pop('increments',None);p.pop('checkpoints',None);p.pop('over',None);p.pop('next_over',None)
            p['innings'].pop('distribution',None)
    if p and m.get('indexed') and not m['target']:
        from science_replay import lookup
        p['study']=lookup(m['match_id'],sum(b['legal'] for b in balls[:i]))
    if m['format']=='T10':
        import formats
        result['t10']=formats.t10_state(balls[:i],m['target'])
        result['ended']=result['t10']['complete']
    elif row['status']=='Live':
        result['ended']=engine.state(balls[:i],engine.rules(m['format']),m['target']) is None
    if not panel or panel in ('Sources','Intelligence','Admin'):
        import sports_news
        result['newsBoard']=sports_news.view(c,result,DATA)
        if panel=='Sources' and row['status']=='Live' and tier!='Standard':
            import news_intel,live_validation
            cut=time.time()
            result['newsIntel']=news_intel.snapshot(c,key,m,cut,offset=(p.get('news') or {}).get('offset',0))
            result['newsTrial']=live_validation.view_trial(c,key,i,cut) if p else {}
    if tier=='Standard':
        for k in ('six29','supplement','engines','engine_spread','guarded','expanded','identity','raw_wicket','news','study'):p.pop(k,None)
    if owner and (not panel or panel=='Admin' or op in ('add','verify','backup','settings','revoke','access','rotate')):
        import worker,condition_training
        result['conditionTraining']=condition_training.status(DATA,time.time())
        result.update(backupProof=locals().get('backupProof'),access=membership.list_access(c),usage=worker.usage(c),settings=settings,chain=locals().get('check'),predictionLog=[list(x) for x in c.execute('select id,pos,created,model from predictions order by rowid desc limit 15')],users=[r[0] for r in c.execute("select name from users where role='viewer'")],
        audit=[list(r) for r in c.execute('select * from audit order by rowid desc limit 15')],
        size=(DATA/'crease.db').stat().st_size,token=locals().get('token'))
    return result

