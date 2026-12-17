"""Read-only owner library and bounded hypothesis sensitivity. Never an engine vote."""
from contextlib import closing
from datetime import date
from functools import lru_cache
import json,sqlite3,time
import pitch18,pitch_profiles as pp,pitch_model as pm,paths19,engine_global as eg
from conditions import digest

VERSION='strip-envelope-2'
class Surface:
    """Hold a run perturbation by legal slot across each path. Preserve dismissal mass."""
    def __init__(self,n,beta,drying):
        self.n=n
        self.drying=drying
        self.tables=[pitch18.Paths(beta*(1-j/3)) for j in range(4)]
        self.transitions=0
        self.starts=0
    def start(self):
        self.starts+=1
    def regime(self,used,a,b):
        self.transitions+=1
        return min(3,(used-self.n)//6) if self.drying else 0
    def future(self,table,s,regime):
        return self.tables[regime].future(table) if regime!=3 else table

def grid_rain(ev):
    cut=ev.get('cut24')
    if not isinstance(cut,(int,float)):return False
    for w in ev.get('weather',[]):
        if w.get('kind')!='estimate' or not w.get('proof') or w.get('model')!='Open-Meteo default grid':continue
        if not all(type(w.get(k)) in (float,int) and 0<=cut-w[k]<=1800 for k in ('available','valid')):continue
        rain=w.get('values',{}).get('liquid_rain_mm')
        if type(rain) in (float,int) and 0<rain<=1000:return True
    return False

def hypothesis(ev):
    x=ev.get('values',{})
    if ev.get('conflicts'):return None
    if x.get('drying') or x.get('rain_wetness') or x.get('pitch')=='damp' or x.get('wet_ball'):
        return 'transient'
    if x.get('pitch')=='dry' or x.get('strip_usage')=='used':return 'persistent'
    if not x.get('pitch') and grid_rain(ev):return 'grid rain scenario'
    return None

def stress(m,b,v,wicket,vid,ev,trials=48):
    import situation
    typ=hypothesis(ev)
    def hold(reason):return dict(status='Withheld',reason=reason)
    if not typ:return hold('No supported direct condition or fresh grid rain, or conflicting evidence')
    if m.get('format')!='T20' or m.get('target')!=None or m.get('number')!=1 or any(
            m.get(k) for k in ('interrupted','revised','super_over','reason','method','revised_target')):
        return hold('Requires a full first-innings T20')
    if not isinstance(v,tuple) or v[1][5] or not 5<=v[1][1]<=90 or m.get('limit',120)!=120:
        return hold('Need 30 remaining legal slots and an eligible prefix')
    if m['date']<=pm.artifact()[0]['through']:return hold('Before research cutoff')
    p=pp.profile(vid,'T20',m['gender'],m['date'])
    g=p.get('ground',{})
    ci=g.get('rpo_ci95')
    if not ci or not ci[1]>ci[0]:return hold('Need a nonzero match-clustered venue interval')
    # Symmetric sensitivity only. No direction or physical effect inferred.
    scale=(ci[1]-ci[0])/2
    n=v[1][1]
    d=eg.adjust(v[5],False,wicket)
    signs=(-1,0,1)
    slopes=paths19.slopes(d,[s*scale*(120-n)/6 for s in signs],120-n)
    rows=[]
    for i,s in enumerate(signs):
        path=Surface(n,slopes[i] if s else 0,typ in ('transient','grid rain scenario'))
        start=path.future(d,None,0)
        result=situation.runpaths(v,m,b,start,trials,path)
        if result['status']!='Simulation only' or path.starts!=trials:return hold('Unsupported paths')
        rows.append(dict(sign=s,next=result['next']['mean'],five=result['increments']['5']['mean'],
                         total=result['innings']['mean'],transitions=path.transitions,
                         wicket=eg.probabilities(start)['wicket']))
    return dict(status='Sensitivity only',version=VERSION,mode=typ,weight=0,vid=vid,
                evidence=ev['version'],fingerprint=digest([VERSION,vid,m['date'],b,ev['version'],ci,trials]),
                scale=round(scale,4),matches=g['matches'],cut=p['cutoff_exclusive'],rows=rows,trials=trials,
                assumption='Symmetric stress using half the historical RPO interval as initial scale. No estimated weather effect or directional prediction.')

@lru_cache(1)
def study():
    import world
    m=world.replay('1512842',1)
    b=m.pop('balls')[:8]
    v=eg.prepare(b,'T20',None,None,*[m[k] for k in ('gender','date','competition','venue','team')])
    wicket=eg.probabilities(v[5])['wicket']
    return [stress(m,b,v,wicket,'4f19260e',dict(values=x,version=digest(x)),120)
            for x in (dict(pitch='dry',strip_usage='used'),dict(pitch='damp',drying=True))]

@lru_cache(2)
def catalogue(path,size,stamp):
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro&immutable=1',uri=True)) as c:
        if c.execute('pragma user_version').fetchone()[0]!=1801:raise ValueError('Profile version')
        return c.execute('select vid,max(venue),max(country),count(*),max(end) from games group by vid order by max(venue)').fetchall()

def report(q):
    if set(q)-{'op','query','vid','day','format','gender','experiment'} or q.get('op')!='pitch':raise ValueError()
    text=q.get('query','')
    vid=q.get('vid','')
    day=q.get('day') or date.today().isoformat()
    fmt=q.get('format','T20')
    gender=q.get('gender','male')
    if not (type(text)==str and len(text)<=80 and type(vid)==str and len(vid)<=8 and type(day)==str
        and type(fmt)==str and fmt in pp.FORMATS and gender in ('male','female')
        and type(q.get('experiment',False))==bool and date.fromisoformat(day)<=date.today()):raise ValueError()
    science=json.loads(pp.DB.with_name('pitch_science.json').read_bytes())
    out=dict(version=VERSION,model=pm.VERSION,through=pm.artifact()[0]['through'],science=science,
             study26=json.loads(pp.DB.with_name('study26.json').read_bytes()),
             formats=sorted(pp.FORMATS),day=day,grounds=[],profile={},observations=[],count=0)
    if not pp.DB.is_file() or pp.DB.is_symlink():
        out['reason']='Separate pitch index unavailable'
        return out
    st=pp.DB.stat()
    cat=catalogue(pp.DB,st.st_size,st.st_mtime_ns)
    out['count']=len(cat)
    hits=[row for row in cat if text.strip().casefold() in ' '.join(str(z) for z in row[:3]).casefold()]
    out.update(grounds=hits[:30],matches=len(hits))
    if vid and any(x[0]==vid for x in cat):out['profile']=pp.profile(vid,fmt,gender,day)
    if q.get('experiment'):
        try:out['experiment']=study()
        except (sqlite3.Error,KeyError,TypeError,ValueError,OSError,ArithmeticError):out['reason']='Historical replay unavailable'
    import core,situation_evidence as se,atmos25
    with core.db() as c:
        if c.execute("select 1 from sqlite_master where name='major_fixtures'").fetchone():
            now=time.time()
            import major_context as mc
            out['upcoming']=[]
            for raw, in mc.upcoming25(c,now):
                try:
                    pending=json.loads(raw)
                    mc._fixture25(c,pending,now,mc.net.pin(core.DATA))
                    out['upcoming'].append(dict(title=pending['title'],venue=pending['venue'],atmos=atmos25.display(c,pending,now,{})))
                except Exception:continue
            for raw, in c.execute("select detail from major_fixtures where status='Live' and detail is not null order by received desc limit 12"):
                f=json.loads(raw)
                if not 0<=now-f['received']<90:continue
                e=se.snapshot(c,f,now)
                branch={}
                if e.get('binding'):
                    import situation
                    branch=situation.inspect(c,f,now,e).get('result',{}).get('pitch',{}).get('strip_sensitivity',{})
                out['observations'].append(dict(id=f['id'],venue=f['venue'],at=f['received'],fields=e['values'],atmos=atmos25.display(c,f,now,e['values']),
                    conflicts=e['conflicts'],weather=len(e['weather']),mode=hypothesis(e),version=e['version'][:16],branch=branch))
    return out
