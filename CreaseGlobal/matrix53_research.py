"""Bounded offline grouped residual challenge. No training in a server process."""
from datetime import datetime,timezone
from collections import Counter,defaultdict
from pathlib import Path
if __name__=='__main__':
    import sys
    sys.path.insert(0,str(Path(__file__).resolve().parent))
import math,hashlib,json,time,statistics
import archive29, engine_rules,history
from matrix53_archive import read
from matrix53 import Book,digest,months24,day,prepare,validate,REV
from pulse_archive38 import RULE

# Fixed before comparison. The December extension remains separate from the previously inspected cohorts.
CUTS=('2026-07-01','2026-09-01','2026-10-15','2026-12-15')
GROUPS=('form','pair','venue','league','team','state','context')
def split(r):
    for k,until in enumerate(CUTS):
        if r['day']<until:
            return ('fit','calibration','selection','test')[k] if r['available']<until else 'crossing'
    return 'extension'
def digest_engine(root):
    return [hashlib.sha256((root/n).read_bytes()).hexdigest() for n in ('engine_models.json.gz','wicket_review.json')]

def evidence(values,when,fixture,a,b):
    """Only previously authorized, timed and entity-bound numeric features. Null values are missing."""
    valid={}
    for k in ('rankBat','rankBowl','pitch','humidity','dewPointSpread','fitness','commentary','xiDepth'):
        rec=values.get(k,{})
        if not rec or not rec.get('evidence') or rec.get('trainingAllowed') is not True:continue
        if rec.get('match')!=fixture['id'] or rec.get('cohort')!=[fixture[t] for t in ('format','gender','scope')]:continue
        if not all(type(t) in (int,float) and math.isfinite(t) for t in (when,rec.get('issued'),rec.get('received'),rec.get('validUntil'),rec.get('value'))):continue
        if not 0<rec['issued']<=rec['received']<=when<rec['validUntil']:continue
        if k.startswith('rank'):
            if fixture['scope']!='International' or rec.get('player')!=(a if k=='rankBat' else b):continue
        elif k in ('humidity','dewPointSpread','pitch'):
            if not fixture.get('vid') or rec.get('venue')!=fixture['vid'] or rec.get('kind') not in ('forecast','observation'):continue
            if type(rec.get('validFrom')) not in (int,float) or not 0<rec['validFrom']<=when:continue
        elif k=='fitness' and rec.get('player')!=a:continue
        elif k=='commentary' and not (rec.get('prefix') and rec['prefix']==fixture.get('prefix')):continue
        elif k=='xiDepth' and rec.get('confirmed') is not True:continue
        valid[k]=rec['value']
    return valid

class History:
    def __init__(self,book):
        self.book=book
        self.pending=sorted(book.all.values(),key=lambda x:x['available'],reverse=True)
        self.spots=defaultdict(Counter);self.teams=defaultdict(Counter)
        self.day=''
    def advance(self,day):
        if day<self.day:raise ValueError('Out of sequence')
        self.day=day
        while self.pending and self.pending[-1]['available']<day:
            g=self.pending.pop()
            if g.get('hold'):continue
            for t,o in ((g['team1'],g['team2']),(g['team2'],g['team1'])):
                if g['result'] in (t,o):
                    for k in (('team',t),('league',t,g['league']),('pair',t,o)):
                        self.teams[k]['n']+=1;self.teams[k]['wins']+=int(t==g['result'])
            for i,inn in enumerate(g['detail'],1):
                for stage,stats in inn['phase'].items():
                    for x in ('all',('league',g['league']),('venue',g['venue'])):
                        self.spots[x,stage,i].update(stats)
    def features(self,g,r,prefix,bat,other,context=None,when=None):
        # Prefix ends at the last previously observed attempt. Do not read next-ball participants.
        stage,n,i=r['phase'],r['n'],r['i']
        fmt=g['fmt'];cut=g['day'];lo=months24(cut);L=RULE[fmt][0]
        a,_,b=engine_rules.next_pair(prefix[-1],n,engine_rules.rules(fmt))
        if prefix[-1]['wicket']:a=None
        ref=self.spots['all',stage,i]
        if not ref['attempts']:return
        mean=ref['lost']/ref['attempts'];base=ref['runs']/ref['attempts'];risk=ref['credit']/ref['attempts']
        behind=((r['target']-r['r'])/(L-n)-base) if i==2 and n<L else 0.
        role=[];counts=[]
        for who,is_bat in ((a,True),(b,False)):
            rows=self.book.before(who,cut,g['id']) if who else []
            rows=[v for v in rows if v[0]>=lo]
            counts.append(len(rows))
            k1,k2,k3=('balls','outs','runs') if is_bat else ('attempts','wickets','cost')
            totals=[]
            for parts in (rows,rows[:5]):
                totals.extend(self.form(parts,k1,k2,k3,mean if is_bat else risk,base))
            k1,k2=(stage+'Balls',stage+'Runs') if is_bat else (stage+'Legal',stage+'Cost')
            x=sum(v[-1].get(k1,0) for v in rows);y=sum(v[-1].get(k2,0) for v in rows)
            totals.extend([(y-base*x)/(x+40),float(not rows)])
            role+=totals
        c=self.book.contact(a,b,cut,g['id'])[stage] if a and b else [0]*6
        n0=c[0]
        pair=[(c[4]-n0*risk)*10/(n0+24),(c[1]-n0*base)/(n0+24),
              (c[2]-n0*ref['dots']/ref['attempts'])/(n0+24),math.log1p(n0)/5,float(not n0)]
        effects={}
        for key,value in (('venue',g['venue']),('league',g['league'])):
            v=self.spots[(key,value),stage,i] if value else Counter()
            size=v['attempts']
            effects[key]=[(v['lost']-size*mean)*10/(size+100),(v['runs']-size*base)/(size+100),float(not size)]
        team=[]
        for key in (('team',bat),('team',other),('league',bat,g['league']),('league',other,g['league']),('pair',bat,other)):
            y=self.teams[key];team.append((y['wins']-.5*y['n'])/(y['n']+8))
        state=[float(g['toss']==bat),float(i==2),n/L,r['w']/10,math.tanh(behind),
               role[0]*math.tanh(behind),role[6]*effects['venue'][1],pair[0]*effects['league'][1]]
        fixture=dict(id=g['id'],format=fmt,gender=g['gender'],scope=g['scope'],vid=g['venue'],prefix=r['prefix'])
        ctx=evidence(context or {},when,fixture,a,b)
        cv=[]
        for k,scale in zip(('rankBat','rankBowl','pitch','humidity','dewPointSpread','fitness','commentary','xiDepth'),(100,100,1,100,20,1,1,11)):
            cv.extend([float(k not in ctx),ctx.get(k,0)/scale])
        cv.extend([cv[5]*cv[7],cv[9]*float(i==2),cv[13]*role[0]])
        return dict(form=role,pair=pair,team=team,state=state,context=cv if ctx else [0.]*len(cv),**effects),dict(
            batter24=bool(counts[0]),bowler24=bool(counts[1]),pair=bool(n0),venue=not effects['venue'][-1],
            league=not effects['league'][-1],context=bool(ctx))
    @staticmethod
    def form(rows,n,w,r,risk,base):
        balls=sum(x[-1].get(n,0) for x in rows);runs=sum(x[-1].get(r,0) for x in rows)
        outs=sum(x[-1].get(w,0) for x in rows)
        return [(outs-risk*balls)*10/(balls+60),(runs-base*balls)/(balls+60)]

def vector(r,arm):
    groups=GROUPS if arm=='joint' else (arm,)
    return [1.]+[v for k in groups for v in r['features'][k]]
def fit(rows,arm):
    """Penalized logit residual. Frozen champion is the offset."""
    x=[vector(r,arm) for r in rows];y=[r['y'] for r in rows]
    logits=[engine_rules.logit(r['q']) for r in rows];beta=[0.]*len(x[0])
    cols=[[(j,v) for j,v in enumerate(col)if v] for col in zip(*x)]
    for _ in range(5):
        for k,col in enumerate(cols):
            d=-16*beta[k];info=16
            for j,v in col:
                p=engine_rules.sigmoid(logits[j])
                d+=v*(y[j]-p);info+=v*v*p*(1-p)
            step=min(.5,max(-.5,d/info))
            beta[k]+=step
            for j,v in col:logits[j]+=v*step
    return beta
def predict(r,arm,beta):
    return engine_rules.sigmoid(engine_rules.logit(r['q'])+math.sumprod(vector(r,arm),beta))
def metrics(rows,scores):
    if not rows:return None
    n=len(rows);bs=loss=0.;bins=defaultdict(Counter);residuals=defaultdict(list)
    for r,p in zip(rows,scores,strict=True):
        y=r['y'];bs+=(p-y)**2;loss-=math.log(p if y else 1-p)
        b=bins[int(p*100)//2];b['n']+=1;b['expected']+=p;b['actual']+=y
        residuals[r['game']].append((p-y)**2-(r['q']-y)**2)
    delta=sum(map(sum,residuals.values()))/n;games=len(residuals)
    se=math.sqrt(sum((sum(x)-len(x)*delta)**2 for x in residuals.values())*games/(games-1))/n if games>=2 else None
    return dict(n=n,games=games,brier=bs/n,loss=loss/n,ece=sum(abs(b['expected']-b['actual'])for b in bins.values())/n,
        deltaBrier=delta,pairedCluster95=[delta-1.96*se,delta+1.96*se] if games>=30 else None,
        bins2pp={str(k*2):dict(b) for k,b in bins.items()})
def evaluate(parts):
    sizes={k:dict(origins=len(p),games=len({r['game']for r in p})) for k,p in parts.items()}
    result=dict(parts=sizes,decision='Retain champion',weight=0)
    train,cal,sel,test=[parts[k]for k in ('fit','calibration','selection','test')]
    if min([len(train)/350,len(cal)/80,len(sel)/80,len(test)/80])<1 or any(
       len({r['game'] for r in subset})<k for subset,k in ((train,40),(cal,8),(sel,8),(test,8))):
        result['hold']='Too few eligible dates or games for independent split sizes'
        result['testChampion']=metrics(test,[r['q']for r in test])
        return result,{}
    prevalence=(sum(r['y']for r in train)+1)/(len(train)+2)
    fitted={}
    for arm in ('calibrator','form','pair','venue','league','team','state','joint'):
        beta=fit(train,arm)
        diffs=[(predict(r,arm,beta)-r['q'],r['y']-r['q']) for r in cal]
        shrink=max(0,min(1,sum(d*e for d,e in diffs)/(sum(d*d for d,_ in diffs)+1e-10)))
        fitted[arm]=[beta,shrink]
    def compare(rr):
        o={'base':metrics(rr,[prevalence]*len(rr)),'champion':metrics(rr,[r['q'] for r in rr])}
        for arm,(beta,w) in fitted.items():
            raw=[predict(r,arm,beta) for r in rr]
            o[arm]=metrics(rr,[r['q']+w*(x-r['q']) for r,x in zip(rr,raw)])
            if arm=='joint':o['uncalibratedJoint']=metrics(rr,raw)
        return o
    selection=compare(sel)
    best=min(['champion']+list(fitted),key=lambda a:(selection[a]['loss'],selection[a]['brier']))
    result.update(selected=best,selection=selection,test=compare(test),extension=compare(parts['extension']),
       featureCoverage={k:sum(r['mask'][k] for r in test) for k in test[0]['mask']},
       leagues={},fittedArms=len(fitted),calibrationScale={k:v[1] for k,v in fitted.items()})
    leagues=defaultdict(list)
    for r in test:leagues[r['league']].append(r)
    for k,rr in leagues.items():
        result['leagues'][k]={a:v for a,v in compare(rr).items() if a in ('champion',best,'joint')}
    return result,fitted

def rows_for(book,snap,db,source,fmt,gender,scope,versions):
    hist=History(book);parts=defaultdict(list);reasons=Counter();comparison=Counter()
    ids={k:sha for k,sha in snap.execute('select id,sha from active')}
    for g in sorted(book.all.values(),key=lambda x:(x['day'],x['id'])):
        k=g['id']
        if g['day']<'2026-01-01' or k not in ids:continue
        record=snap.execute('select packet from snapshots where ver in (?,?) and id=? and sha=?',(*versions,k,ids[k])).fetchone()
        if not record:reasons['no cached snapshot game']+=1;continue
        packet=archive29.unpack(record[0]);rr=packet['rows'];comparison['cache eligible']+=len(rr)
        comparison['prior abstentions']+=packet['abstained']
        if g['hold'] or g['sha']!=ids[k]:reasons['excluded/revised game origins']+=len(rr);continue
        hist.advance(g['day'])
        sha,obj=archive29.source(db,source,k)
        if sha!=ids[k]:reasons['superseded source origins']+=len(rr);continue
        parts_raw=history.parse(obj,k)
        for r in rr:
            i=r['i'];inc=parts_raw[i-1];prefix=inc['balls'][:r['attempt']]
            if (digest(prefix)!=r['prefix'] or r['day']!=g['day'] or sum(v['legal'] for v in prefix)!=r['n'] or
               sum(v['runs'] for v in prefix)!=r['r'] or r['target']!=inc['target']):raise ValueError('Frozen prefix changed')
            f=hist.features(g,r,prefix,inc['team'],next(z for z in (g['team1'],g['team2']) if z!=inc['team']))
            if not f:reasons['no phase baseline']+=1;continue
            y=int(inc['balls'][r['attempt']]['wicket'])
            if y!=r['labels']['wicket']:raise ValueError('Outcome mismatch')
            group=split(g)
            parts[group].append(dict(features={**f[0],'calibrator':[]},mask=f[1],y=y,q=r['q'],game=k,league=g['league']))
    return parts,dict(reasons),dict(comparison)

def run(root,index,pulse,dest):
    root=Path(root);dest=Path(dest);dest.mkdir(exist_ok=True,parents=True)
    if (root/'private/server35.flag').exists() or dest.resolve().is_relative_to(root.resolve()):raise ValueError('Laptop study only')
    clock=time.perf_counter()
    with read(index) as d,read(pulse) as s,read(root/'private/library.db') as db,read(root/'deliveries.sqlite')as src:
        s.execute('begin');d.execute('begin');db.execute('begin')
        meta=json.loads(s.execute("select info from checkpoints where step='protocol'").fetchone()[0])
        if meta['engine']!=digest_engine(root):raise ValueError('Frozen engine changed')
        ver=meta['revision'];versions=(ver,'next-'+ver)
        summary=dict(version=REV,ledger='Historical replay only',weight=0,decision='Retain champion',
            estimation='2 pp ECE. Match-clustered paired Brier intervals shown for >=30 matches. No multiplicity adjustment.',
            availability='Strictly older than match date using maximum of creation/end and addition or review when known. Archive lacks all revision timestamps.',
            caveat='Incumbent strategy and earlier research had exposure through 2026-12-14. Extension separately descriptive. No independent live labels.',
            boundaries=CUTS,groups={},frozen=ver)
        for fmt,gender,scope in d.execute("select distinct fmt,gender,scope from game where fmt in ('T20','ODI') order by 1 desc,2 desc,3"):
            name='/'.join((fmt,gender,scope));book=Book(d,fmt,gender,scope)
            parts,reasons,counts=rows_for(book,s,db,src,fmt,gender,scope,versions)
            result,models=evaluate(parts)
            result.update(withheld=reasons,counts=counts)
            summary['groups'][name]=result
            if models:
                destfile=Path(index).parent/('shadow-'+name.replace('/','-')+'.json')
                model=dict(version=REV,created=time.time(),sourceSet=book.meta['sourceSet'],weight=0,group=name,beta=models)
                destfile.write_text(json.dumps(model,allow_nan=False),encoding='utf8')
                result['fingerprint']=digest(model)
                result['completedUTC']=datetime.now(timezone.utc).isoformat()
            print(name,counts,reasons,result.get('selected'),result.get('hold'),round(time.perf_counter()-clock,2),flush=True)
            book.people.cache_clear();book.pairs.cache_clear()
        summary['seconds']=time.perf_counter()-clock
        (dest/'evaluation.json').write_text(json.dumps(summary,indent=1,allow_nan=False),encoding='utf8')
if __name__=='__main__':
    import sys
    run(*sys.argv[1:])
