"""Prefix-only cricket features. Fixed version for offline training, shadow and replay."""
import engine_rules as er
from collections import Counter,defaultdict
from hashlib import sha256
import math
REV='six-2026.12-v1'
NAMES=('Gradient boosting','Bayesian','Sequential','State bootstrap','Context','Sixth Sense AI')
BINS=('0','1','2','3','4','6','other')
RUN={0:0,1:1,2:2,3:3,4:4,6:5}
WPL="Women's Premier League"
def config(fmt):
    return er.rules(fmt) if fmt not in ('Test','First-class') else None
def key(fmt,gender):return fmt+'/'+gender
def events(obj):
    info=obj['info'];ids=info.get('registry',{}).get('people',{})
    for inn in obj['innings']:
        balls=[];legal=0;outs=0;runs=sum(inn.get('penalty_runs',{}).values());gap=0
        for i,o in enumerate(inn.get('overs',())):
            if o['over']!=i or i*info['balls_per_over']!=legal:gap+=1
            for d in o['deliveries']:
                v=d['runs'];e=d.get('extras',{});a=v['batter'];r=v['total'];x=v['extras']
                if not (type(a)==type(r)==type(x)==int and min(a,r,x)>=0 and a+x==r and sum(e.values())==x and
                        all(type(t)==int and t>=0 for t in e.values())):raise ValueError('run mismatch')
                wd=e.get('wides',0);nb=e.get('noballs',0)
                if wd and (a or nb):raise ValueError('conflicting extras')
                out=[t for t in d.get('wickets',()) if t['kind']!='retired hurt']
                w=len(out);ok=not(wd or nb);legal+=ok;outs+=w;runs+=r
                b=d['batter'];z=d['non_striker'];c=d['bowler']
                balls.append(dict(legal=ok,bat=a,runs=r,wide=wd,noball=nb,wicket=w,batter=b,non_striker=z,
                    player_out=out[0]['player_out'] if w else None,dismissal=out[0]['kind'] if w else '',
                    batter_id=ids.get(b),non_striker_id=ids.get(z),bowler_id=ids.get(c),
                    boundary=a in (4,6) and not v.get('non_boundary')))
        yield [inn['team'],runs,outs,legal,bool(inn.get('super_over')),bool(inn.get('declared'))],balls,gap

class State:
    def __init__(self,fmt,inning,target=None):
        self.cfg=config(fmt);self.i=inning;self.target=target
        self.unit=self.cfg[1] if self.cfg else 6
        self.n=self.score=self.lost=self.recent=self.wickets=self.dots=0
        self.seq='---';self.free=False;self.pair=(None,None,None);self.last=[]
    def update(self,b):
        self.n+=b['legal'];self.lost+=b['wicket'];self.score+=b['runs']
        self.free=bool(b.get('noball') or (self.free and not b['legal'])) if self.cfg else False
        self.seq=self.seq[-2:]+er.token(b)
        t=(b['runs'],int(b['wicket']),int(b['runs']==0))
        self.last.append(t);self.recent+=t[0];self.wickets+=t[1];self.dots+=t[2]
        if len(self.last)>12:
            r,w,d=self.last.pop(0);self.recent-=r;self.wickets-=w;self.dots-=d
        self.pair=er.next_pair(b,self.n,self.cfg or (0,6,0,0))
        if b['wicket']:self.pair=(None,None,self.pair[2])
    def features(self):
        n=self.n;score=self.score;w=self.lost;seq=self.seq
        if self.cfg:
            if n>=self.cfg[0] or w>=10 or (self.target and score>=self.target):raise ValueError('closed innings')
            v,phase,_,_=er.features(self.cfg,n,score,w,self.target,seq,self.free)
        else:
            phase='new' if n<120 else 'set' if n<480 else 'long'
            v=(min(19,n//45),n%6,min(w,10),min(10,int(score*4/max(n,1))),self.i,0,int(seq[-1]=='W'),int(seq[-1]=='D'),int(seq[-1]=='B'))
        # Pressure uses only the announced chase and legal balls remaining. Test innings have no synthetic chase.
        rate=v[4]//3 if self.cfg and v[4] else 0
        state=f'{phase}/{self.i}/{w//3}/{rate}'
        momentum=f'{phase}/{self.i}/{min(3,self.recent//6)}/{min(2,self.wickets)}/{self.dots//4}'
        situation=f'{momentum}/{w//3}/{rate}/{seq[-1]}/{int(self.free)}'
        return v,phase,state,momentum,situation
def empty():
    return [defaultdict(lambda:[0,0]) for _ in range(6)]+[defaultdict(lambda:[0]*12),defaultdict(lambda:[0]*10)]
def add(row,y):
    row[0]+=1;row[1]+=y
def targets(balls,u):
    prefix=[(0,0)];n=r=w=0
    for b in balls:
        r+=b['runs'];w+=b['wicket'];n+=b['legal']
        if b['legal']:prefix.append((r,w))
    return prefix,(r,w)
def tail(bounds,stop,u):
    (pref,end)=bounds
    r,w=pref[stop] if stop<len(pref) else end
    a,b=pref[stop+u] if stop+u<len(pref) else end
    return a-r,int(b>w)

def learn(tables,meta,parts):
    group,match,ground,comp,toss=meta
    fmt=group.split('/')[0];cfg=config(fmt)
    bucket=int(sha256(match.encode()).hexdigest()[:4],16)%12
    gradient,roles,seqs,states,context,six,dist,over=tables
    for inning,(summary,balls,_) in enumerate(parts,1):
        s=State(fmt,inning,parts[0][0][1]+1 if cfg and inning==2 else None)
        side=summary[0];ctx=('v'+ground,'c'+comp,'t'+side)
        if toss:ctx+=('z'+str(toss==side)+'/'+str(inning),)
        bounds=targets(balls,s.unit)
        for b in balls:
            v,ph,co,mom,sit=s.features();y=int(b['wicket'])
            add(gradient[''.join(chr(65+j) for j in v)],y)
            a=b['batter_id'];c=b['bowler_id']
            if a:add(roles['a'+a],y)
            if c:add(roles['b'+c],y)
            if a and c:add(roles[a+':'+c],y)
            for length in (1,2,3):add(seqs[ph+s.seq[-length:]],y)
            add(states[co+'#'+str(bucket)],y)
            for label in ctx:add(context[label],y)
            add(six['*'],y);add(six[ph],y);add(six[mom],y);add(six[sit],y)
            idx=RUN.get(b['runs'],6)
            for k in (ph,mom,sit):
                d=dist[k];d[idx]+=1;d[7]+=int(b['boundary']);d[8]+=int(b['runs']==0 and not y)
                d[9]+=int(b['legal']);d[10]+=b['runs'];d[11]+=int(b['runs']==0)
            stop=s.n+s.unit-s.n%s.unit
            if cfg and stop<cfg[0]:
                future,hit=tail(bounds,stop,s.unit)
                for k in (ph,mom):
                    o=over[k];o[0]+=1;o[1]+=future;o[2]+=hit;o[min(6,future//3)+3]+=1
            s.update(b)
