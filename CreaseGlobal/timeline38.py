"""Point-in-time scorebook projections. No invented delivery clocks or imputed conditions."""
import math,datetime as dt,json,sqlite3,collections as co,time,statistics
from functools import lru_cache
import memory37 as m,archive29 as ar
from memory37 import check
REV='timeline38/1'
@lru_cache(50000)
def ordinal(day):return dt.date.fromisoformat(day).toordinal()
def back(day,months):
    a=dt.date.fromisoformat(day)
    y,t=divmod(a.year*12+a.month-1-months,12)
    import calendar
    return dt.date(y,t+1,min(a.day,calendar.monthrange(y,t+1)[1])).toordinal()
def before(day):
    # Earliest possible local midnight if the ground timezone is missing.
    return dt.datetime.fromisoformat(day+'T00:00:00+00:00').timestamp()-50400
def snapshot(c,day,clock=None):
    """Replay uses current corrected historical scores. Strict mode reconstructs the ledger at clock."""
    ordinal(day)
    if clock is None:
        return c.execute("""select b.* from books b join current37 a on a.id=+b.id
          where b.end<? and b.provider='Cricsheet' order by b.end,b.game""",(day,))
    check(type(clock)in (int,float) and 0<clock<=time.time()+1)
    return c.execute("""with ids as (select max(id) rid from revisions where stamp<=? group by game)
        select b.* from ids join revisions r on r.id=ids.rid join books b on b.id=r.after
        where b.end<? and b.received<=? and b.provider='Cricsheet' order by b.end,b.game""",(clock,day,clock))
def clocks(c,game,day,clock=None):
    z=c.execute("""select r.stamp,r.reason,b.* from revisions r left join books b on b.id=r.after
      where r.game=? and r.stamp<=? order by r.id desc limit 1""",(game,clock if clock is not None else time.time())).fetchone()
    if not z or not z['id'] or z['end']>=day:return
    return dict(game=game,start=z['day'],end=z['end'],event=None,publication=None,api_receipt=None,
        ingested=z['received'],available=z['stamp'],corrected=z['stamp']if z['reason']=='correction'else None,version=z['version'])
def evidence(c,day,asof):
    # De-duplicate a delivery and label even if two reports cover the same event.
    tags=co.defaultdict(set)
    for v in c.execute("""select f.* from facts f join books b on b.version=f.version
     join current37 p on p.id=b.id join permits r on r.id=f.permit where f.kind='commentary'
     and b.end<? and f.received<? and coalesce(f.observed,0)<? and coalesce(f.published,0)<?
     and (r.until is null or r.until>?)""",(day,asof,asof,asof,time.time())):
        labels=json.loads(v['features'])
        if not labels.get('conflicts'):
            tags[v['pid'],v['bowler'],v['delivery']].update(labels['literal'])
    out=co.Counter()
    for (a,z,_),words in tags.items():
        for w in words:
            if w.startswith(('variation/','length/','movement/','contact/','shot/')):
                out[a,'bat',w]+=1;out[z,'bowl',w]+=1
    return out
def probability(n,w,mu=.04,prior=100):return (w+prior*mu)/(n+prior)
def classify(rows,role):
    # Two pre-specified non-overlapping epochs. Require replication across games and exposure.
    eligible=[r for r in rows if r[1]]
    if len(eligible)<20:return dict(state='Insufficient',games=len(eligible))
    def stats(seq):
        n=sum(x[1] for x in seq);w=sum(x[2] for x in seq);p=probability(n,w,prior=30)
        se=max(p*(1-p)/(n+30),sum((r[2]-r[1]*p)**2 for r in seq)/(n+30)**2)
        return p,se,n
    old,now=stats(eligible[:-10]),stats(eligible[-10:])
    if min(old[2],now[2])<120:return dict(state='Insufficient',games=len(eligible))
    sign=-1 if role=='bat' else 1
    z=sign*(now[0]-old[0])/math.sqrt(now[1]+old[1])
    halves=[stats(eligible[i:j])for i,j in ((-10,-5),(-5,None))]
    repeat=all((q[0]-old[0])*(now[0]-old[0])>0 for q in halves)
    state=('Improving'if z>0 else 'Declining')if abs(z)>=3 and repeat else 'Unclear'
    if abs(z)<1 and math.sqrt(now[1]+old[1])<.009:state='Stable'
    if len(eligible)>=30:
        p0,p1=stats(eligible[:-20]),stats(eligible[-20:-10])
        def change(x,y):return sign*(y[0]-x[0])/math.sqrt(x[1]+y[1])
        if change(p0,p1)<-3 and change(p1,now)>3:state='Recovering'
        elif abs(change(*halves))>3 and not repeat:state='Inconsistent'
    return dict(state=state,prior=old[0],recent=now[0],z=z,games=len(eligible),break_day=dt.date.fromordinal(eligible[-10][0]).isoformat())
def rolevec(rows,d,mu):
    if not rows:return [0.]*7
    n=w=opp=pos=0.;num=[0.,0.];den=[0.,0.]
    mean=mu;var=.0004;last=rows[0][0]
    for date,k,y,r,ex,slot in rows:
        n+=k;w+=y;opp+=ex;pos+=slot
        # Gaussian filtering of the binomial proportion, with time-dependent process variance.
        var=min(.001,var+max(0,date-last)*.000001);last=date
        gain=var/(var+max(.01,mean*(1-mean))/k)
        mean+=gain*(y/k-mean);var*=1-gain
        for i,h in enumerate((90,730)):
            a=2**((date-d)/h);num[i]+=y*a;den[i]+=k*a
    p=probability(n,w,mu)
    short,long=[probability(a,b,p,60)for a,b in zip(den,num)]
    return [20*(p-mu),20*(w-opp)/(n+160),pos/(n+60),20*(short-p),20*(long-p),
            20*(mean-p)*n/(n+120),20*(short-long)*min(1,den[0]/150)]
def pairvec(rows,cut,mu):
    if not rows:return [0.]*4
    n=w=recent=t=y=runs=0
    for date,a,b,r,dot in rows:
        n+=a;w+=b
        if date>=cut:recent+=a;t+=b;runs+=r
        else:y+=b
    p=probability(n,w,mu,60);before=probability(n-recent,y,mu,60)
    return [20*(p-mu),20*(t-recent*before)/(recent+60),min(recent,60)/60,(runs-1.2*recent)/(recent+60)]
def venuevec(rows,d,cut,month):
    def avg(seq):
        n=s=w=0
        for k,a,b,r in seq:n+=a;w+=b;s+=r
        return (s-1.2*n)/(n+480),20*(w-.04*n)/(n+480)
    a,b=avg(rows);u,v=avg(x for x in rows if x[0]>=cut)
    h,j=avg(x for x in rows if dt.date.fromordinal(x[0]).month==month)
    return [u-a,v-b,h-a,j-b]
class Rolling:
    def __init__(self,wanted=None):
        self.roles=co.defaultdict(list);self.pairs=co.defaultdict(list);self.sites=co.defaultdict(list)
        self.sums=co.defaultdict(lambda:[0,0]);self.wanted=wanted;self.last=0
    def rate(self,k):
        n,w=self.sums.get(k,(0,0));return probability(n,w)
    def add(self,book):
        d=ordinal(book['end']);check(d>=self.last,'Out of sequence');self.last=d
        temp=co.defaultdict(lambda:[0,0,0,0.,0.])
        for inn,(team,total,legal,outs,balls) in enumerate(m.decoded(book),1):
            self.sites[book['site'],inn].append((d,legal,outs,total))
            pos={};against=co.defaultdict(lambda:[0,0,0,0])
            for a,p,z,ok,v,r,wd,nb,kind,victim,bound in balls:
                for who in (a,p):pos.setdefault(who,len(pos)+1)
                a1=temp[a,'bat'];a1[0]+=1;a1[1]+=int(victim==a);a1[2]+=v;a1[4]+=min(11,pos[a])/11
                z1=temp[z,'bowl'];z1[0]+=1;z1[1]+=int(kind in m.CREDIT);z1[2]+=v+wd+nb
                t=against[a,z];t[0]+=1;t[1]+=int(kind in m.CREDIT and victim==a);t[2]+=v;t[3]+=int(r==0)
            for (a,z),t in against.items():
                temp[a,'bat'][3]+=self.rate((z,'bowl'))*t[0]
                temp[z,'bowl'][3]+=self.rate((a,'bat'))*t[0]
                if self.wanted is None or (a,z)in self.wanted:self.pairs[a,z].append((d,*t))
        for k,t in temp.items():
            self.roles[k].append((d,*t))
            for key in (k,'all',book['comp']):
                if k[1]=='bat' and key!=k:continue
                s=self.sums[key];s[0]+=t[0];s[1]+=t[1]
    def view(self,book,players,pairs,innings,tech):
        day=book['day'];d=ordinal(day);check(self.last<d,'Future game')
        mu=self.rate('all');cut=back(day,24)
        result={'comp':20*(self.rate(book['comp'])-mu),'bat':{},'bowl':{},'duels':{},'ground':{},'tech':{}}
        for p in players:
            if not p:continue
            for k in ('bat','bowl'):
                result[k][p]=rolevec(self.roles.get((p,k),[]),d,mu)
                if tech:result['tech'][p+k]=[sum(v for (a,r,w),v in tech.items()if a==p and r==k and w.startswith(t))for t in ('contact/','variation/','length/','shot/','movement/')]
        for a,z in pairs:
            if a and z:result['duels'][a+'/'+z]=pairvec(self.pairs.get((a,z),[]),cut,mu)
        for i in innings:
            result['ground'][str(i)]=venuevec(self.sites.get((book['site'],i),[]) if book['site']else [],d,cut,int(day[5:7]))
        return result
def vector(view,a,z,inn,x,q):
    bat=view['bat'].get(a,[0.]*7);arm=view['bowl'].get(z,[0.]*7)
    pair=view['duels'].get((a or '')+'/'+(z or ''),[0.]*4);s=view['ground'][str(inn)]
    at=view['tech'].get((a or '')+'bat',[0]*5);zt=view['tech'].get((z or '')+'bowl',[0]*5)
    recent=bat[3]+arm[3]
    return [*bat[:3],*arm[:2],view['comp'],*bat[3:],*arm[3:],*pair,*s,
        (bat[3]-arm[3])*pair[2],x[16]*bat[3],recent*s[0],x[1]*s[1],(q[5]-sum(q)/6)*20,
        (max(q)-min(q))*10,x[25]*s[0],x[4]*math.log1p(zt[1]),math.log1p(at[0])*s[0],
        math.log1p(at[0]),math.log1p(zt[1]+zt[2]+zt[4]),math.log1p(at[3]),x[20]*recent]
