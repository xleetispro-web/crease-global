"""Walk-forward competition priors. Parent shrinkage is defined on exposures, never test performance."""
import math,collections as co,json,time
import memory37 as m,archive29 as ar,timeline38 as tl
from memory37 import check
REV='levels39.1'
# Components of each hierarchy level are centred on the broader prior.
WIDTHS={'A':2,'B':6,'C':10,'D':16,'pressure':19,'partnership':22,'state':26,'E':32}
LABELS=['offset','second','league runs','league wicket','league boundary','league dot',
        'league ground runs','league ground wicket','league ground boundary','league ground dot',
        'season runs','season wicket','season boundary','season dot','local season runs','local season wicket',
        'chase by season','dots by need','wickets by season','partnership balls','running','recent loss',
        'batter deviation','bowler deviation','current attack','strike pressure',
        'vote spread','Sixth dissent','prior contact','weather spread','weather by venue','pitch evidence']
def keys(i,league,site,season):
    label=(i,league) if league and league!='-' else None
    return [i,label,(label,site) if site and label else None,(label,season,'year') if season and label else None,
            (label,site,season) if season and site and label else None]
def update(sums,row):
    i,l,v,y,n,r,w,b,d=row
    if not n:return
    for k in keys(i,l,v,y):
        if k is None:continue
        a=sums.setdefault(k,[0]*5)
        a[0]+=n;a[1]+=r;a[2]+=w;a[3]+=b;a[4]+=d
def prior(sums,i,l,v,y):
    roots=[]
    for j,k in enumerate(keys(i,l,v,y)):
        before=[1.,.04,.1,.4]if not j else roots[(0,0,1,1,2)[j]]
        n,*counts=sums.get(k,[0]*5)
        if not n:roots.append(before);continue
        # About two short innings of regularisation, stronger on the narrowest stratum.
        kappa=(80,240,360,360,480)[j]
        roots.append([(a+kappa*b)/(n+kappa) for a,b in zip(counts,before)])
    out=[1.,float(i==2)]
    for k,j in ((1,0),(2,1),(3,1),(4,2)):
        out.extend([(a-b)*scale for a,b,scale in zip(roots[k],roots[j],[2.,20.] if k==4 else [2.,20.,4.,3.])])
    return out
def history(c,g):
    return c.execute("""select l.end,p.inning,l.league,l.site,l.season,p.attempts,p.runs,p.wickets,p.boundaries,p.dots
        from league39 l join phases39 p on p.id=l.id join current37 a on a.id=+l.id
        where l.g=? and l.eligible=1 and p.phase='all' and p.finished=1 order by l.end,l.id,p.inning""",(g,))
def meta(c,row,sums):
    season=c.execute("select season from league39 where id=?",(row['id'],)).fetchone()
    check(season,'Pending competition')
    clock=tl.before(row['day'])
    # Only timestamped, permitted earlier observations on the same surface. Never treat as measured bounce.
    pitch=c.execute("""select count(*) from facts f join permits r on r.id=f.permit
        join books b on b.version=f.version join current37 a on a.id=b.id
        where f.site=? and f.kind='pitch' and f.day=? and f.received<? and f.published<? and f.observed<?
        and (r.until is null or r.until>?)""",(row['site'],row['day'],clock,clock,clock,time.time())).fetchone()[0]
    return dict(league=row['comp'],season=season[0],site=row['site'],before=row['day'],pitch=int(bool(pitch)),
        levels=[prior(sums,i,row['comp'],row['site'],season[0]) for i in range(1,5)])
def snapshots(c,rows):
    sums={};it=iter(history(c,rows[0]['g']));prev=next(it,None)
    for row in sorted(rows,key=lambda r:r['day']):
        while prev and prev[0]<row['day']:
            update(sums,prev[1:]);prev=next(it,None)
        yield row,meta(c,row,sums)
class Prefix:
    def __init__(self):
        self.n=self.dots=self.odd=self.loss=self.strikes=0
        self.bat=co.Counter();self.arm=co.Counter();self.freq=co.Counter();self.overs=co.Counter()
    def add(self,a,z,r,v,w,ok):
        self.dots=min(8,self.dots+1)if not r else 0
        if w:self.n=self.odd=0;self.loss=6
        else:self.n+=int(ok);self.odd+=int(v in (1,3));self.loss=max(0,self.loss-int(ok))
        self.bat[a]+=v;self.arm[z]+=r;self.freq[a]+=1;self.overs[z]+=1
    def vector(self,levels,a,z,x,q,v,pitch):
        need=x[2];t=(self.bat[a]-self.freq[a])/(self.freq[a]+10)if a else 0.
        u=(self.arm[z]-self.overs[z])/(self.overs[z]+12)if z else 0.
        return [*levels,need*levels[10],self.dots*need/6,x[1]*levels[11],math.log1p(self.n)/4,
            self.odd/(self.n+6),self.loss/6,t,u,x[17]*need,t*need,10*(max(q)-min(q)),
            20*(q[5]-sum(q[:5])/5),v[31],x[25],x[26]*levels[6],pitch]
def positions(frames,matrix,meta,view):
    # The position carries the pair inferred at the end of the previous attempt, never the label's batter.
    it=iter(matrix);row=next(it,None)
    for i,frame in enumerate(frames,1):
        prefix=Prefix()
        for j,b in enumerate(frame[4],1):
            if row and (i,j)==tuple(row[:2]):
                _,_,ph,a,z,x,q,y=row
                v=tl.vector(view,a,z,i,x,q)
                yield row,v,prefix.vector(meta['levels'][i-1],a,z,x,q,v,meta['pitch'])
                row=next(it,None)
            prefix.add(b[0],b[2],b[5],b[4],b[8],b[3])
    check(row is None,'Unmatched prefix')
