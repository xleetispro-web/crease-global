"""Bounded experimental journal. No promotion, paired-study credit, network I/O or baseline rewrites."""
from pathlib import Path
from contextlib import suppress
import hashlib,math,json,sqlite3,time,threading
import core,engine_global as eg,major_research as sm,major_match as mm,major_history
import quality_players as people,situation_state as state,situation_model as model,situation_evidence as evidence
from quality_players import digest
VERSION='situation-shadow-1'
FIT=hashlib.sha256(Path(model.__file__).with_suffix('.json').read_bytes()).hexdigest()
def setup(c):
    c.execute("""create table if not exists situation_log(
        id integer primary key,fixture integer,base integer,revision integer,cut real,built real,
        fingerprint text,payload text,previous text,proof text,unique(fixture,base,revision))""")
    c.execute('create index if not exists situation_recent on situation_log(fixture,id)')
    c.execute("""create table if not exists situation_issue(id integer primary key,issued real,proof text)""")
def _last(c,fid):
    return c.execute("""select s.id,s.fixture,s.base,s.revision,s.cut,s.built,s.fingerprint,s.payload,s.previous,s.proof,
        t.issued,t.proof from situation_log s left join situation_issue t on s.id=t.id
        where s.fixture=? order by s.id desc limit 1""",(fid,)).fetchone()
def valid(row):
    if not row or digest(list(row[1:9]))!=row[9] or row[4]>row[5]:raise ValueError('Shadow seal mismatch')
    if row[10]!=None and (row[10]<row[5] or row[11]!=digest([row[0],row[9],row[10]])):raise ValueError('Issue seal mismatch')
    return json.loads(row[7])
def inputs(f,frame,record):
    m,balls,coverage=state.mapped(f,frame,record)
    props=model.features(m,balls)
    result=model.predict(props,record['forecast']['wicket'])
    return m,balls,coverage,props,result
def prepare(m,b):
    return eg.prepare(b,m['format'],m['target'],None,**{k:m.get(k) for k in ('gender','date','competition','venue','team')},prospective=True)
def joint(dist):
    """Mutually exclusive outcomes sum to one. Their marginals can overlap."""
    rows={}
    for (r,a,l,w,e,wide,nb,boundary,ex),mass in dist.items():
        if l and (wide or nb) or wide and nb or r!=a+e or not math.isfinite(mass) or mass<0:raise ValueError('Invalid joint event')
        key=(r,e,l,w,'wide' if wide else 'no ball' if nb else 'other' if e else 'none')
        rows[key]=rows.get(key,0.)+mass
    if not math.isclose(sum(rows.values()),1.,abs_tol=1e-8):raise ValueError('Invalid joint probability')
    p=eg.probabilities(dist)
    p.update(legal=sum(v for k,v in rows.items() if k[2]),wicket_and_runs=sum(v for k,v in rows.items() if k[0] and k[3]))
    return dict(marginals=p,support=[[ *k, v] for k,v in sorted(rows.items())])
def surface(p):
    if not p.get('verified'):return {'status':'Withheld'}
    for block in [p['over'],p['over']['total'],p.get('next_over'),*p['increments'].values(),*p['checkpoints'].values()]:
        if block:block.pop('distribution',None)
    return dict(status='Simulation only',trials=p['trials'],innings=p['innings'],current=p['over'],next=p['next_over'],
                increments=p['increments'],checkpoints=p['checkpoints'])
def runpaths(prepared,m,balls,dist,trials,regime=None):
    obj,st,cfg,pair,fit,old,phases=prepared
    updated=dict(obj,probs=eg.probabilities(dist))
    return surface(eg._simulate((updated,st,cfg,pair,fit,dist,phases),balls,m['format'],m['target'],trials,m['gender'],m['date'],regime))
def project(f,frame,record,ev):
    m,balls,coverage,features,res=inputs(f,frame,record)
    out=dict(linkage=coverage,features=features,model=res,model_hash=FIT,version=VERSION,
        observation_status=ev['status'],conditions=ev['values'],players=ev['player_values'],conflicts=ev['conflicts'],
        evidence=ev['version'],references=[x['proof'] for x in ev['reports']+ev['references']],
        grid=[x['proof'] for x in ev['weather']],facts=ev['facts'],opinions=ev['opinions'],
        excluded='Pitch, wetness, weather, opinions and style have no validated joint coefficients.',
        interpretation='Research only. Timing and upstream independence unverified.')
    # Keep the joint experiment separate from the reviewed run-bin predictor.
    v=prepare(m,balls)
    if isinstance(v,tuple):
        d=v[5];fr=v[1][5]
        if res['status']=='Shadow' and not fr:
            d=eg.adjust(d,fr,res['wicket'])
        else:d=eg.adjust(d,fr,record['forecast']['wicket'])
        if m['target']:d=eg.cap(d,m['target']-frame['score'])
        out['joint']=joint(d)
        out['paths']=runpaths(v,m,balls,d,160)
        import pitch18
        out['pitch']=pitch18.live(f,m,balls,record,v,ev)
        import coord19
        z=record['forecast']
        out['behaviour']=coord19.compare(m,balls,dict(z.get('horizons',{}),ball={'value':z.get('ball')}),
            z['wicket'],frame['id'],z.get('review_id'),ev)
    return out
def _finger(frame,ev,seq):
    import pitch_model
    try:stamp=pitch_model.artifact()[1]
    except Exception:stamp='unavailable'
    import coord19
    return digest([VERSION,FIT,stamp,coord19.VERSION,coord19.model(),frame['id'],ev['version'],seq])
def _current(c,f,now):
    if not mm.eligible(f,now) or f.get('changed') or f.get('revised') or f.get('super_over'):return None
    row=sm._row(c,f['id'])
    if not row or not sm._view(row,now).get('forecast'):return None
    r=sm._valid(row)
    m,body,_=sm._state(f,now)
    if row[3]!=f['innings'] or any(r[k]!=body[k] for k in ('prefix','identity','revision','team','target')):return None
    return row,r
def publish(c,f):
    if c.in_transaction or f.get('status')!='Live':return
    cut=float(time.time())
    got=_current(c,f,cut)
    if not got:return
    row,record=got
    frame=state.capture(f)
    if not frame['complete'] or frame['terminal']:return
    if (record.get('roster') and record['roster']!=digest(people.roster(f))
        and record['roster']!=digest({})):return
    ev=evidence.snapshot(c,f,cut)
    key=_finger(frame,ev,row[0])
    setup(c)
    prev=_last(c,f['id'])
    prevdata=valid(prev) if prev else {}
    if prev and prev[6]==key:return
    if prev and (prev[4]>cut or prev[2]>row[0]):return
    changes=[]
    if prev and prev[2]==row[0]:
        if prevdata['evidence']!=ev['version']:changes.append('Evidence, expiry or permission changed')
        if prevdata['state_id']!=frame['id']:changes.append('Match resources changed')
    else:changes.append('New delivery prefix or confirmed correction')
    t=time.perf_counter()
    x=project(f,frame,record,ev)
    if record.get('review_packet'):
        x['review17']=dict(issued_forecast=record['forecast']['review_id'],
            revision_id=digest([record['forecast']['review_id'],key]),evidence=ev['version'],
            status='Separate shadow only',effect='No weather, pitch or news coefficient in the reviewed estimate.')
    x.update(state_id=frame['id'],input=dict(innings=f['innings'],score=frame['score'],legal=frame['legal'],
             lost=frame['wickets'],target=frame['target'],prefix=record['prefix'],rule=frame['rules'],received=f['received'],
             lineup=frame['lineup_digest'],roles=record.get('roles',{}),base_proof=row[9]),
             changes=changes,added=sorted(set(x['references'])-set(prevdata.get('references',[]))),
             baseline=record['forecast']['wicket'],expires=row[7],ms=round((time.perf_counter()-t)*1000,3))
    data=sm._json(x)
    if len(data)>64000 and 'behaviour' in x:
        x['behaviour']=dict(status='Withheld',reason='Receipt size limit')
        data=sm._json(x)
    if len(data)>64000 and 'pitch' in x:
        x['pitch']=dict(status='Withheld',reason='Receipt size limit')
        data=sm._json(x)
    if len(data)>64000:raise ValueError('Shadow receipt size')
    built=float(time.time())
    if not cut<=built<row[7]:return
    c.execute('begin immediate')
    try:
        tip=_last(c,f['id'])
        if (tip[0] if tip else 0)!=(prev[0] if prev else 0):return
        live=c.execute('select detail,status from major_fixtures where id=?',(f['id'],)).fetchone()
        if not live or not live[0] or live[1]!='Live':return
        actual=json.loads(live[0])
        now=time.time()
        fresh=_current(c,actual,now)
        if not fresh or fresh[0][0]!=row[0] or _finger(state.capture(actual),evidence.snapshot(c,actual,now),row[0])!=key:return
        args=(f['id'],row[0],prev[3]+1 if prev and prev[2]==row[0] else 1,cut,built,key,data,prev[9] if prev else '')
        proof=digest(args)
        i=c.execute('insert into situation_log values(null,?,?,?,?,?,?,?,?,?)',(*args,proof)).lastrowid
        c.commit()
        c.execute('begin immediate')
        issue=float(time.time())
        if (built<=issue<row[7] and _last(c,f['id'])[0]==i and (current:=_current(c,actual,issue))
            and current[0][0]==row[0] and ev['version']==evidence.snapshot(c,actual,issue)['version']):
            c.execute('insert into situation_issue values(?,?,?)',(i,issue,digest([i,proof,issue])))
            c.commit()
            if record.get('review_packet') and (not prev or prev[2]!=row[0]):
                import review17
                review17.deliver(record,row[10],issue,f['id'],frame['id'],enqueue=True)
    finally:
        if c.in_transaction:c.rollback()
def refresh(fid):
    """Post-commit notification from the observation and weather queues."""
    try:
        with core.db() as c:
            r=c.execute("select detail from major_fixtures where id=? and status='Live'",(fid,)).fetchone()
            if r and r[0]:publish(c,json.loads(r[0]))
    except (ValueError,KeyError,TypeError,sqlite3.Error,OSError):return
def inspect(c,f,now,ev=None,allow=True):
    frame=state.capture(f)
    view=dict(state=frame,status='Waiting for a fresh internally checked forecast',history=[])
    if not c.execute("select 1 from sqlite_master where name='situation_log'").fetchone():return view
    prev=_last(c,f['id'])
    if not prev:return view
    out=valid(prev)
    view['history']=[dict(base=a,revision=b,issued=d,changes=json.loads(e)['changes']) for a,b,d,e in
        c.execute('select s.base,s.revision,t.issued,s.payload from situation_log s join situation_issue t using(id) where s.fixture=? order by s.id desc limit 6',(f['id'],))]
    if not allow or not prev[10] or not prev[10]<=now<out['expires']:return view
    current=_current(c,f,now)
    if not current or current[0][0]!=prev[2]:return view
    if not ev:ev=evidence.snapshot(c,f,now)
    if _finger(frame,ev,prev[2])!=prev[6]:return view
    view.update(status='Experimental',revision=prev[3],issued=prev[10],expires=out['expires'],result=out)
    return view

class Stress:
    """Owner-defined hypothetical relative event weights. No fitted physical effect is implied."""
    def __init__(self,used,cfg,values):
        import random
        self.used=used;self.set=cfg[1];self.values=values
        self.random=random.Random(204216);self.n=0;self.changed=0;self.wet=0;self.last=0
    def start(self):
        self.n+=1
        self.first=self.used+self.values['onset']
        self.end=self.first+self.values['duration']
        self.possible=self.random.random()*100<self.values['chance']
    def regime(self,used,a,b):
        wet=self.possible and self.first<=used<self.end
        self.changed+=1;self.wet+=int(wet);self.last=max(self.last,used)
        return wet
    def future(self,table,s,regime):
        dry=1+self.values['pitch']/100
        damp=1+self.values['wet']/100 if regime else 1
        pair=1+self.values['combined']/100 if regime else 1
        return eg.normalize({k:v*(dry if k[3] else 1)*(damp if k[7] else 1)*(pair if k[3] else 1) for k,v in table.items()})
    def initial(self,dist):
        chance=self.values['chance']/100 if self.values['onset']==0 else 0
        dry=self.future(dist,None,False);wet=self.future(dist,None,True)
        self.tables=(eg.sampler(dry),eg.sampler(wet))
        return {k:(1-chance)*v+chance*wet[k] for k,v in dry.items()}
    def first_table(self):
        return self.tables[int(self.possible and self.used==self.first)]

SCENARIO=threading.Lock()
def experiment(m,balls,values):
    p=prepare(m,balls)
    if not isinstance(p,tuple):raise ValueError('No simulation support')
    path=Stress(p[1][1],p[2],values)
    normal=runpaths(p,m,balls,p[5],320)
    dist=path.initial(p[5])
    alt=runpaths(p,m,balls,dist,320,path)
    if normal['status']=='Withheld' or alt['status']=='Withheld':raise ValueError('Review withheld')
    def pack(b,d):
        return dict(wicket=eg.probabilities(d)['wicket'],boundary=eg.probabilities(d)['boundary'],
            current=b['current']['total']['mean'],next=b['next']['mean'] if b['next'] else None,
            innings=b['innings']['mean'],chase=b['innings']['win'],**{k:v['mean'] for k,v in b['increments'].items() if int(k)<=12})
    return dict(reference=pack(normal,p[5]),scenario=pack(alt,dist),assumptions=values,trials=320,
                wet_steps=path.wet,steps=path.changed,last=path.last,scope='Uncalibrated owner scenario. Never published or scored.')
def scenario(q):
    import activation,major_live,ai_health
    check=activation.check
    check(set(q)=={'action','fixture','state','values'} and type(q['fixture']) is int and q['fixture']>=0)
    a=q['values'];ranges={'pitch':(-50,50),'wet':(-50,50),'combined':(-50,50),'chance':(0,100),'onset':(0,300),'duration':(1,300)}
    check(type(a) is dict and set(a)==set(ranges) and all(type(a[k]) is int and x<=a[k]<=y for k,(x,y) in ranges.items()))
    check(SCENARIO.acquire(False))
    try:
        if q['fixture']:
            with core.db() as c:
                fid=q['fixture'];now=time.time()
                check(major_live._view(c,now)[0]=='Connected')
                row=c.execute('select detail from major_fixtures where id=? and status=?',(fid,'Live')).fetchone()
                check(row and row[0])
                f=json.loads(row[0]);frame=state.capture(f)
                got=_current(c,f,now)
                check(got and frame['id']==q['state'])
                m,b,_=state.mapped(f,frame,got[1])
                out=experiment(m,b,a)
                check(time.time()<got[0][7] and c.execute('select received from major_fixtures where id=?',(fid,)).fetchone()[0]==f['received'])
                out['expires']=got[0][7]
        else:
            check(q['state']=='replay')
            m=ai_health.world.replay(ai_health.KEY,1);b=m.pop('balls')[:ai_health.POS]
            out=experiment(m,b,a)
        return {'stress':out}
    finally:SCENARIO.release()
