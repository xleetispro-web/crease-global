"""Process-local instrumentation. No fixture identifiers, source payloads, authentication data or network I/O."""
import contextlib,contextvars,math,time,threading
from collections import deque
ENGINES=('Gradient boosting','Bayesian','Sequential','State bootstrap','Context')
STAGES=('Provider feed delay','Event ingestion','Feature retrieval',*ENGINES,'Sixth Sense shadow bundle',
        'Ensemble inference','Simulation','Horizons','Rolling horizons','Match forecast',
        'Consistency checks','Internal inference','Outcome reconciliation','Publication delay',
        'Receipt to publication','Customer API service','Customer delivery','End to end')
SCOPES=('live','server','browser','replay','fixture')
WINDOW=2048
_lock=threading.Lock()
_samples={}
_scope=contextvars.ContextVar('timing42_scope',default=None)
@contextlib.contextmanager
def capture(scope):
    token=_scope.set(_scope.get() or scope)
    try:yield
    finally:_scope.reset(token)
def record(stage,milliseconds,scope='live'):
    if (stage not in STAGES or scope not in SCOPES or type(milliseconds)not in (float,int)
            or not 0<=milliseconds<=86400000 or not math.isfinite(milliseconds)):return
    key=stage,scope
    with _lock:
        if key not in _samples:_samples[key]=deque(maxlen=WINDOW)
        _samples[key].append(milliseconds)
def elapsed(stage,start):
    scope=_scope.get()
    if scope:record(stage,(time.perf_counter_ns()-start)*1e-6,scope)
@contextlib.contextmanager
def span(stage,scope=None):
    scope=scope or _scope.get()
    if not scope:
        yield
        return
    start=time.perf_counter_ns()
    yield
    record(stage,(time.perf_counter_ns()-start)*1e-6,scope)
def engine_trace(trace):
    scope=_scope.get()
    if not scope:return
    for name,engine in zip(ENGINES,trace.get('engines',[])):
        if not engine.get('error') and type(engine.get('us'))in (float,int):
            record(name,engine['us']/1000,scope)
    for key,label in (('horizons','Horizons'),('rolling','Rolling horizons'),('match','Match forecast'),('checks','Consistency checks')):
        value=trace.get('us',{}).get(key)
        if type(value)in (float,int):record(label,value/1000,scope)
def percentiles(values):
    values=sorted(values);n=len(values)
    def quantile(p):return round(values[math.ceil(n*p/100)-1],6)if n else None
    return dict(n=n,p50=quantile(50),p95=quantile(95),p99=quantile(99))
def report(scope=None):
    """Nearest-rank ms. The API handler and remote delivery remain distinct."""
    with _lock:
        batches={k:list(v) for k,v in _samples.items()}
    return [dict(stage=k,scope=s,**percentiles(batches.get((k,s),())))
            for k in STAGES for s in [scope or ('server' if k=='Customer API service' else
                     'browser' if k in ('Customer delivery','End to end')else 'live')]]

def group_id(value):
    """Short grouping fingerprints, never identity guesses. Same retention as the underlying shadow."""
    if not value:return None
    import hashlib
    return hashlib.sha256(str(value).encode('utf8')).hexdigest()[:16]

class ErrorBook:
    """Replay only the clock-eligible rows already accepted by major_research.

    The sealed forecast, its execution trace and the next sealed actual remain the
    primary evidence. This derived view is replaced on reconciliation. A single
    episode cannot authorize training or provide independent evaluation credit.
    """
    def __init__(self):
        self.groups={}
    def add(self,axis,key,delta):
        if not key or not math.isfinite(delta):return
        values=self.groups.setdefault(axis,{}).setdefault(key,[0,0.,0.,0.])
        values[0]+=1
        values[1]+=delta
        values[2]+=abs(delta)
        values[3]+=delta*delta
    def wicket(self,record,hit):
        forecast=record['forecast']
        trace=record.get('execution',{})
        delta=forecast['wicket']-hit
        self.add('horizon','next wicket',delta)
        self.add('phase',forecast.get('phase','').split(' · ')[0] if forecast.get('phase')else None,delta)
        self.add('model',trace.get('version'),delta)
        for kind,key in record.get('segments42',{}).items():self.add(kind,key,delta)
        engines=trace.get('engines')or []
        if len(engines)>=2:
            players=engines[1].get('inputs',{}).get('players')or []
            if len(players)==3:
                self.add('striker',group_id(players[0]),delta)
                self.add('bowler',group_id(players[2]),delta)
        evidence=record.get('context',{}).get('present')or []
        for kind in ('pitch','weather'):
            # Evidence presence is a slice, never an estimate of the physical condition or model impact.
            if any(kind in str(x).lower() for x in evidence):self.add('evidence',kind,delta)
    def report(self):
        return dict(scope='Provisional episode only',independent=False,training=False,
            definition='Forecast minus actual. Wicket probability except run and chase horizons.',
            groups={k:{key:dict(n=n,bias=round(total/n,7),mae=round(abs_sum/n,7),mse=round(sq/n,7))
                      for key,(n,total,abs_sum,sq) in rows.items()}for k,rows in self.groups.items()})
def publication(row,start_ns):
    """Called only after a new post-commit witness. Never substitute provider update clocks for event times."""
    scope=_scope.get() or 'live'
    finished=time.time()
    record('Publication delay',(time.perf_counter_ns()-start_ns)/1e6,scope)
    received=row.get('received')
    if type(received)not in (float,int)or not 0<=finished-received<90:return
    record('Receipt to publication',(finished-received)*1000,scope)
    clocks=row.get('event_times')
    if type(clocks)is list and clocks and len(clocks)==len(row.get('events') or []):
        event=clocks[-1]
        if type(event)in (float,int)and 0<=received-event<90:
            record('Provider feed delay',(received-event)*1000,scope)

# Optional real-user measurements. Store no user IDs, messages or client-provided clocks.
# The server times a one-use, post-render acknowledgement. Its return trip is included.
import secrets,hashlib
_pending={}
_publications={}
_key=secrets.token_bytes(32)
def witness(issued,event):
    if type(issued)not in (int,float) or type(event)not in (float,int) or not 0<=issued-event<90:return
    with _lock:
        if len(_publications)>=512:_publications.pop(next(iter(_publications)))
        _publications[issued]=event
def binding(session):
    return hashlib.blake2s(session.encode(),key=_key,digest_size=16).digest()
def offer(session,out):
    detail=(out.get('major')or {}).get('detail')or {}
    doc=detail.get('review')or {}
    issued=doc.get('published');expires=detail.get('valid_until');now=time.time()
    if not (session and detail.get('status')=='Live' and doc.get('replay')is False
        and (detail.get('access')or {}).get('unlocked')is True and not detail.get('interrupted')
        and type(issued)in (int,float)and type(expires)in (int,float)and issued<=now<min(issued+90,expires)):return
    ref=secrets.token_hex(12)
    with _lock:
        while _pending and (len(_pending)>=2048 or now-next(iter(_pending.values()))[1]>=90):
            _pending.pop(next(iter(_pending)))
        _pending[ref]=(binding(session),issued,expires,_publications.get(issued))
    out['deliveryRef']=ref
def acknowledge(session,ref):
    if not session or type(ref)is not str or len(ref)!=24:return
    with _lock:
        row=_pending.get(ref)
        if not row or not secrets.compare_digest(row[0],binding(session)):return
        _,issued,expires,event=_pending.pop(ref)
    now=time.time()
    if issued<=now<min(expires,issued+90):
        record('Customer delivery',(now-issued)*1000,'browser')
        if event is not None:record('End to end',(now-event)*1000,'browser')
