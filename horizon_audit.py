"""Read-only settlement of archived multi-horizon calls. See MATCH.md."""
from collections import defaultdict
from datetime import date
import hashlib,json,math,time
from types import SimpleNamespace

from engine_rules import rules,canonical
from engine_global import event
import integrity

BINS=("0","1","2","3","4","6","other")
MODES=("Replay","Live","Synthetic")
INVALID=(ValueError,TypeError,IndexError,KeyError,OverflowError,AttributeError,RecursionError)
WINDOWS=("current","next","2","3","5","6","10","12","15","20","innings")
LIMIT=640

def require(condition):
    if not condition:raise ValueError("Unusable ledger record")

def num(x):
    return type(x) in (int,float) and math.isfinite(x)

def prob(x):
    return num(x) and 0<=x<=1

def initial(c,key,i,first):
    """New records carry a sealed summary. For legacy rows retrieve only the known prefix."""
    if i==0:return (0,0,0)
    clock=first.get("clock")
    if clock is not None:
        return clock["score"],clock["legal"],clock["lost"]
    # Never return suffix events to the scorer. Verify pre-existing prefix against its seal.
    vals=c.execute("""SELECT j.value FROM matches m,json_each(m.balls) AS j
                      WHERE m.id=? AND j.key>=0 AND j.key<? ORDER BY j.key""",(key,i))
    prefix=[json.loads(raw) for (raw,) in vals]
    require(len(prefix)==i)
    digest=hashlib.sha256(json.dumps(prefix,sort_keys=True,allow_nan=False).encode()).hexdigest()
    require(first["prefix"]==digest)
    for b in prefix:event(b)
    return tuple(sum(b[k] for b in prefix) for k in ("runs","legal","wicket"))

class Ledger:
    def __init__(self,c,key,status,meta,cursor,now):
        require(status in MODES and type(cursor) is int and 0<cursor<=LIMIT)
        m=json.loads(meta)
        self.mode=status
        self.fmt=canonical(m["format"])
        self.gender=m.get("gender","Unknown")
        self.date=m.get("date")
        if status!="Synthetic":
            require(self.gender in ("male","female") and date.fromisoformat(self.date)<=date.fromtimestamp(now))
        else:self.gender="Unknown"
        require(not any(m.get(k) for k in ("reason","method","super_over","interrupted","revised","declared")))
        self.id=key
        self.match=m.get("match_id")
        require(self.match is None or isinstance(self.match,str))
        self.team=m.get("team")
        self.target=m["target"]
        require(self.target is None or type(self.target) is int and 0<self.target<=2000)
        require(m.get("number",2 if self.target else 1)==(2 if self.target else 1))
        self.limit,self.unit,*_=rules(self.fmt)
        self.cursor=cursor
        self.identity=(status,self.fmt,self.gender,self.date,self.match)
        self.group=(status,self.fmt,self.gender)
        self.key=self.match or key
        self.chain={}
        self.states={}
        self.at={}
        self.final=None
        self.now=now
        row=c.execute("""SELECT p.pos,p.created,p.result,z.seq FROM predictions p JOIN chain z
                       ON z.kind='predictions' AND z.id=p.id AND z.pos=p.pos
                       WHERE p.id=? ORDER BY p.pos LIMIT 1""",(key,)).fetchone()
        require(row and 0<=row[0]<cursor)
        i,self.started,raw,self.seq=row
        p=json.loads(raw)
        require(p["origin"]==status and p["verified"] is True)
        score,n,lost=initial(c,key,i,p)
        require(all(type(v) is int and v>=0 for v in (score,n,lost)) and n<=i and lost<=i and score<=25*i)
        require(n<self.limit and lost<10 and (not self.target or score<self.target))
        require(num(self.started) and 0<self.started<=now+2)
        if status!="Synthetic":require(date.fromisoformat(self.date)<=date.fromtimestamp(self.started))
        self.first=i
        prev=0.
        seal=0
        for pos,stamp,raw,z in c.execute("""SELECT o.pos,o.created,o.ball,z.seq FROM outcomes o JOIN chain z
               ON z.kind='outcomes' AND z.id=o.id AND z.pos=o.pos
               WHERE o.id=? AND o.pos>=? ORDER BY o.pos""",(key,i)):
            require(pos==i and pos<cursor and not self.final and num(stamp) and prev<=stamp<=now+2 and seal<z)
            b=json.loads(raw)
            r,_,legal,w,_=event(b)
            require(r<=25 and ("seq" not in b or b["seq"]==pos+1))
            self.states[i]=(score,n,lost)
            self.chain[i]=(stamp,z,b)
            prev,seal=stamp,z
            n+=legal
            score+=r
            lost+=w
            if legal:self.at[n]=score
            i+=1
            if n>=self.limit or lost>=10 or self.target is not None and score>=self.target:
                self.final=(score,stamp,z)
        require(i==cursor)

    def valid(self,i,stamp,seq,p):
        require(i in self.chain and num(stamp) and 0<stamp<self.chain[i][0] and seq<self.chain[i][1])
        if i>self.first:
            require(self.chain[i-1][0]<=stamp and self.chain[i-1][1]<seq)
        require(p["origin"]==self.mode and p["verified"] is True)
        if p.get("clock") is not None:
            require(tuple(p["clock"][k] for k in ("score","legal","lost"))==self.states[i])

    def reached(self,k):
        if k in self.at:return self.at[k]
        if self.final:return self.final[0]
        return None

    def labels(self,i):
        score,n,_=self.states[i]
        stop=n+self.unit-n%self.unit
        current=self.reached(stop)
        labels={}
        if current is not None:
            labels["current"]=current-score
            if stop<self.limit:
                following=self.reached(stop+self.unit)
                if following is not None:labels["next"]=following-current
        for name in WINDOWS:
            if not name.isdigit():continue
            k=n+int(name)*self.unit
            if k<=self.limit:
                val=self.reached(k)
                if val is not None:labels[name]=val-score
        if self.final:labels["innings"]=self.final[0]
        return labels

def record(table,entry,name,metric,loss,covered=None):
    if not num(loss) or not 0<=loss<=10000:return
    key=(*entry.group,name,metric)
    row=table[key]
    row[0]+=1
    row[1].add(entry.key)
    row[2]+=loss
    if covered is not None:
        row[3]+=int(covered)
        row[4]+=1

def score_row(table,entry,i,p,second):
    b=entry.chain[i][2]
    labels=entry.labels(i)
    def runs(name,actual,row,field="mean"):
        if not isinstance(row,dict):return
        v=row.get(field)
        lo,hi=row.get("low"),row.get("high")
        if not (num(v) and 0<=v<=10000):return
        coverage=None
        if lo is not None or hi is not None:
            if not (num(lo) and num(hi) and 0<=lo<=hi):return
            coverage=lo<=actual<=hi
        record(table,entry,name,"MAE",abs(v-actual),coverage)
    def brier(name,dist,fields,y):
        if not isinstance(dist,dict):return
        if not all(prob(dist.get(k)) for k in fields) or not math.isclose(sum(dist[k] for k in fields),1.):return
        record(table,entry,name,"Brier",sum((dist[k]-(k==y))**2 for k in fields))
    def binary(name,q,y):
        if prob(q):record(table,entry,name,"Brier",(q-int(y))**2)
    actual=str(b["runs"])
    if actual not in BINS:actual="other"
    sim=p.get("probs",{})
    ext=p.get("expanded",{}).get("horizons",{})
    active={k:v for k,v in ext.items() if isinstance(v,dict) and v.get("status")=="Enabled"}
    brier("Simulation ball",sim,BINS,actual)
    binary("Wicket",sim.get("wicket"),b["wicket"])
    brier("ball",active.get("ball",{}).get("value"),BINS,actual)
    for key,y in labels.items():
        runs(key,y,active.get(key),"value")
        sample=p.get({"current":"over","next":"next_over","innings":"innings"}.get(key)) if not key.isdigit() else p.get("increments",{}).get(key)
        runs("Simulation "+key,y,sample)
    _,n,_=entry.states[i]
    for key,row in p.get("checkpoints",{}).items():
        if not key.isdigit() or not n<int(key)*entry.unit<=entry.limit:continue
        point=entry.reached(int(key)*entry.unit)
        if point is not None:runs("Checkpoint "+key,point,row)
    if not entry.final:return
    total=entry.final[0]
    if entry.target:
        won=total>=entry.target
        binary("chase",active.get("chase",{}).get("value"),won)
        binary("Simulation chase",p.get("innings",{}).get("win"),won)
        outcome="win" if won else "tie" if total==entry.target-1 else "loss"
        brier("Regulation result",p.get("innings"),("win","tie","loss"),outcome)
        return
    match=p.get("match") or {}
    runs("First innings total",total,match.get("score_interval"))
    if (match.get("status")!="Enabled" or not entry.match or len(second)!=1):return
    chase=second[0]
    if (not chase.final or chase.target!=total+1 or not entry.team or not chase.team
            or entry.team==chase.team or {match.get("team1"),match.get("team2")}!={entry.team,chase.team}
            or chase.started<=entry.final[1] or chase.seq<=entry.final[2]):return
    if chase.final[0]==total:y="tie"
    else:
        winner=entry.team if total>chase.final[0] else chase.team
        y="win1" if match["team1"]==winner else "win2"
    brier("Match result",match,("win1","win2","tie"),y)

def metrics(c):
    """Read a consistent ledger snapshot. Empty on failed global integrity."""
    now=time.time()
    table=defaultdict(lambda:[0,set(),0.,0,0])
    owned=not c.in_transaction
    if owned:c.execute("BEGIN")
    try:
        try:integrity.verify(c)
        except INVALID:return []
        # A prior suspension indicates disputed observations. Require a clean new identity.
        blocked={str(row[0]).split(" ",1)[0] for row in c.execute(
            "select detail from audit where user='feed' and action='suspended'")}
        second=defaultdict(list)
        for row in c.execute("""SELECT id,status,meta,pos FROM matches
                WHERE status IN ('Live','Replay','Synthetic') AND pos>0 AND json_valid(meta)
                ORDER BY json_extract(meta,'$.target') IS NULL, id"""):
            if row[0] in blocked:continue
            try:entry=Ledger(c,*row,now)
            except INVALID:continue
            if entry.target and entry.match:
                second[entry.identity].append(SimpleNamespace(team=entry.team,target=entry.target,final=entry.final,
                    started=entry.started,seq=entry.seq))
            for pos,created,raw,seq in c.execute("""SELECT p.pos,p.created,p.result,z.seq FROM predictions p JOIN chain z
                     ON z.kind='predictions' AND z.id=p.id AND z.pos=p.pos
                     WHERE p.id=? AND p.pos<? ORDER BY p.pos""",(entry.id,entry.cursor)):
                try:
                    p=json.loads(raw)
                    entry.valid(pos,created,seq,p)
                    score_row(table,entry,pos,p,second.get(entry.identity,()))
                except INVALID:continue
    finally:
        if owned:c.rollback()
    return [dict(origin=o,format=f,gender=g,horizon=h,n=n,games=len(games),metric=m,
                 loss=value/n,coverage=covered/intervals if intervals else None)
            for (o,f,g,h,m),(n,games,value,covered,intervals) in sorted(table.items())]

