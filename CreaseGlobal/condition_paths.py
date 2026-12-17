"""Experimental simulation. Preserve the observed event support and all format rules."""
import math
from random import Random
import engine_global as engine
from condition_features import TEMPORARY,WET,interactions

EVENTS=("wicket","extras","boundary","runs")

def marginals(table):
    p=engine.probabilities(table)
    return dict(wicket=p["wicket"],extras=p["extras"],boundary=p["boundary"],
                runs=sum(k[0]*v for k,v in table.items()))

def _solve(a):
    """Partial-pivot solve for at most four moment constraints."""
    n=len(a)
    for j in range(n):
        r=max(range(j,n),key=lambda i:abs(a[i][j]))
        a[j],a[r]=a[r],a[j]
        pivot=a[j][j]
        if abs(pivot)<1e-14:return None
        a[j]=[v/pivot for v in a[j]]
        for i in range(n):
            if i==j:continue
            w=a[i][j]
            a[i]=[v-w*z for v,z in zip(a[i],a[j])]
    return [row[-1] for row in a]

def joint(table,desired):
    """Minimum-relative-entropy tilt on the allowed events, solved by damped Newton."""
    goals={k:desired[k] for k in EVENTS if k in desired}
    if not goals:return None
    keys=list(table)
    p=list(table.values())
    cols=[]
    target=[]
    for name,j in (("wicket",3),("extras",4),("boundary",7),("runs",0)):
        if name not in goals:continue
        x=[float(bool(k[j])) if j else k[j] for k in keys]
        lo,hi=min(x),max(x)
        if lo==hi and goals[name]==lo:continue
        if not lo<goals[name]<hi:return None
        cols.append(x)
        target.append(goals[name])
    for _ in range(24):
        means=[sum(q*v for q,v in zip(p,x)) for x in cols]
        delta=[a-b for a,b in zip(target,means)]
        if not delta or max(map(abs,delta))<1e-8:
            result=engine.normalize(dict(zip(keys,p)))
            actual=marginals(result)
            return result if all(abs(actual[k]-q)<1e-7 for k,q in goals.items()) else None
        cov=[]
        for i,x in enumerate(cols):
            weighted=[q*(v-means[i]) for q,v in zip(p,x)]
            cov.append([sum(q*v for q,v in zip(weighted,y)) for y in cols]+[delta[i]])
        direction=_solve(cov)
        if direction is None:return None
        # Backtrack on log of the partition function centered at the requested mean.
        step=[sum(w*(x-y) for w,x,y in zip(direction,vals,target)) for vals in zip(*cols)]
        scale=min(1.,40/max(1.,max(map(abs,step))))
        for _ in range(20):
            weights=[q*math.exp(scale*v) for q,v in zip(p,step)]
            norm=sum(weights)
            if 0<norm<=1.+1e-14:break
            scale*=.5
        else:return None
        p=[v/norm for v in weights]
    return None

class Exposure:
    """Forecast-origin observation scenarios. No simulated state becomes a new report."""
    def __init__(self,features,correction,prepared,adjusted,direct):
        self.x=features
        self.correction=correction
        self.n=prepared[1][1]
        self.limit,self.unit=prepared[2][:2]
        self.a,_,self.b=prepared[3]
        self.boundary=self.n+self.unit-self.n%self.unit
        self.targets=tuple(k for k in EVENTS if k in adjusted)
        self.rng=Random(51041)  # Independent of the fixed delivery sampler stream.
        self.inputs={k[10:]:v for k,v in features.items() if k.startswith("condition/")}
        self.ctx={k[8:]:v for k,v in features.items() if k.startswith("context/")}
        self.missing={k:v for k,v in features.items() if k.startswith("missing/")}
        self.terms={name for k in self.targets for name in correction.used[k]}
        flags=sorted(WET.intersection(self.inputs))
        transient=TEMPORARY.intersection(self.terms)
        self.anchor=flags[0] if len(flags)==1 and flags[0] in direct and transient else None
        rates=correction.partition.get("persistence",{}).get(self.anchor) if self.anchor else None
        if (rates and rates["n"]>=60 and 0<rates["wet"]<1 and 0<rates["dry"]<1):
            self.rates=rates
            mode="Estimated transitions"
        else:
            self.rates=None
            mode="Duration sensitivity only" if transient else "No wetness effect fitted"
        self.mode=mode
        self.states={}
        self.changes=self.retained=self.altered=self.unknown=0
        self.corrected=self.unsupported=0

    def wait(self):
        q=self.rates["wet" if self.value else "dry"]
        return 1+int(math.log1p(-self.rng.random())/math.log(q))

    def start(self):
        self.value=self.inputs.get(self.anchor)
        self.change=0
        if self.rates:self.next=self.n+self.wait()
        elif self.mode=="Duration sensitivity only":
            # Transparent sensitivity envelope. No empirical transition probability is claimed.
            self.next=self.rng.randint(self.n+1,self.limit)
        else:self.next=self.limit

    def regime(self,n,a,b):
        """At most one transition per legal delivery. Wides do not age the ball."""
        if n>=self.next:
            self.changes+=1
            if self.rates:
                self.value=1.-self.value
                self.change=1 if self.value!=self.inputs[self.anchor] else 2
                self.next=n+self.wait()
            else:
                self.next=self.limit
                self.change=3
        if self.change==3:self.unknown+=1
        elif self.change:self.altered+=1
        else:self.retained+=1
        # Position-specific inputs cease when their delivery unit ends.
        return self.change,n<self.boundary,bool(a and a==self.a),bool(b and (b==self.b or self.b is None))

    def variant(self,s,regime):
        key=s,regime
        if key in self.states:return self.states[key]
        change,same_unit,same_batter,same_bowler=regime
        raw=self.inputs.copy()
        context=self.ctx.copy()
        missing=self.missing.copy()
        remove=set()
        if not same_unit:remove.update(("style","ball_age"))
        if change:remove.update(("severity","grip"))
        if change==3:remove.update(WET)
        elif change==1:raw[self.anchor]=1.-raw[self.anchor]
        for k in tuple(raw):
            field=k.split("/")[0]
            if field in remove:
                del raw[k]
                missing["missing/"+field]=1.
        for k in tuple(context):
            if (k.startswith("phase/") or
                    k.startswith(("bat_","pair_")) and not same_batter or
                    k.startswith(("bowl_","pair_","spell")) and not (same_bowler and same_unit)):
                del context[k]
        context["phase/"+s]=1.
        f={**missing,**{"context/"+k:v for k,v in context.items()},**interactions(raw,context)}
        self.states[key]=f
        return f

    def future(self,table,s,regime):
        f=self.variant(s,regime)
        base=marginals(table)
        desired={}
        for k in self.targets:
            v=self.correction.estimate(f,k,base[k],register=False)
            if v is not None:desired[k]=v
        outcome=joint(table,desired)
        if outcome is not None:
            self.corrected+=1
            return outcome
        self.unsupported+=1
        return table

    def diagnostics(self):
        return dict(mode=self.mode,field=self.anchor if self.rates else None,
                    transition_pairs=self.rates["n"] if self.rates else None,
                    retained_attempts=self.retained,changed_attempts=self.altered,
                    unknown_attempts=self.unknown,transitions=self.changes,
                    adjusted_tables=self.corrected,baseline_tables=self.unsupported)

def forecast(m,balls,p,prepared,features,correction,adjusted,direct):
    original,status,cfg,pair,model,law,phases=prepared
    table=joint(law,adjusted)
    if table is None:return None
    paths=Exposure(features,correction,prepared,adjusted,direct)
    shadow=dict(original,probs=engine.probabilities(table))
    args=shadow,status,cfg,pair,model,table,phases
    trials=p.get("trials",1000)
    if type(trials) is not int or not 1<=trials<=100000:return None
    result=engine._simulate(args,balls,m["format"],m.get("target"),trials,m["gender"],m["date"],paths)
    if not result.get("verified"):return None
    answer={k:result[k] for k in ("probs","over","next_over","increments","innings","checkpoints","trials")}
    return dict(answer,mean_runs=marginals(table)["runs"],persistence=paths.diagnostics())

