"""MatchFlow local limited-overs playing conditions v1. No pro dependency."""
from copy import deepcopy
import json,uuid,hashlib

class Problem(Exception):
    def __init__(self, message, code=422, **detail):
        self.code=code
        self.body=dict(error=message,**detail)
        super().__init__(message)

def require(ok, message='Not permitted', code=403, **detail):
    if not ok:raise Problem(message,code,**detail)

def valid(ok,msg='Invalid value'):
    require(ok,msg,422)

def num(x,low,high):
    valid(type(x) is int and low<=x<=high,'Expected an integer in %s–%s'%(low,high))
    return x

def choice(x,options):
    valid(isinstance(x,str) and x in options,'Unsupported choice')
    return x

def enc(x):return json.dumps(x,ensure_ascii=False,allow_nan=False,separators=(',',':'),sort_keys=True)
def digest(s):return hashlib.sha256(s.encode()).hexdigest()
def uid():return str(uuid.uuid4())

def rules(d):
    r=dict(overs=10,balls=6,size=11,wide=1,noball=1,free=True,last=False,maximum=10,power=0,tie='tie')
    valid(type(d)==dict and not d.keys()-r.keys(),'Unsupported playing condition')
    r.update(d)
    for k,a,b in [('overs',1,50),('balls',3,10),('size',2,15),('wide',1,5),('noball',1,5),
                  ('maximum',1,50),('power',0,r['overs'])]:num(r[k],a,b)
    r['maximum']=min(r['maximum'],r['overs'])
    valid(all(type(r[k])==bool for k in ('free','last')))
    valid(r['size']*r['maximum']>=r['overs'],'Not enough bowlers')
    choice(r['tie'],['tie','super'])
    return r

def balls(n,b):return f'{n//b}.{n%b}'
def ratio(n,d):return round(n/d,3) if d else None
def emptybat():return dict(runs=0,balls=0,fours=0,sixes=0,status='yet to bat')
def emptybowl():return dict(runs=0,balls=0,wickets=0,maidens=0,oversStarted=0)
def initial():return dict(innings=[],result=None,winner=None,first=None,toss=None)
DISMISS=['bowled','caught','lbw','hit wicket','stumped','run out','obstructing','hit twice']
def begin(s,d,m):
    n=len(s['innings'])
    r=m['rules']
    valid(not s['result'] and n<4 and (not n or s['innings'][-1]['closed']),'Close the current innings first')
    if n==0:
        win=num(d['toss'],0,1)
        decision=choice(d['decision'],['bat','field'])
        s.update(first=win if decision=='bat' else 1-win,toss=[win,decision])
    team=s['first']^(n%2)^(n>=2)
    roster=m['squads'][team]
    opp=m['squads'][1-team]
    a,b=choice(d['striker'],roster),choice(d['partner'],roster)
    valid(a!=b,'Choose two different batters')
    bowl=choice(d['bowler'],opp)
    target=s['innings'][-1]['runs']+1 if n%2 else None
    valid(n<2 or r['tie']=='super','No super over')
    inn=dict(number=n+1,team=team,batting=list(roster),fielding=list(opp),striker=a,partner=b,bowler=bowl,previous=None,
        runs=0,wickets=0,legal=0,target=target,closed=False,free=False,limit=(r['overs'] if n<2 else 1)*r['balls'],
        extras=dict(wide=0,noball=0,bye=0,legbye=0,penalty=0),fow=[],bat={},bowl={},partnerships=[],stand=0,
        standBalls=0,graph=[],overRuns=0,overBowlers=[],totalBalls=0)
    for p in roster:inn['bat'][p]=emptybat()
    for p in (a,b):inn['bat'][p]['status']='batting'
    s['innings'].append(inn)

def finish(s,m,why):
    i=s['innings'][-1]
    i.update(closed=True,reason=why)
    if not i['target']:return
    if i['runs']==i['target']-1:
        if i['number']==2 and m['rules']['tie']=='super':return
        s['result']='Tie'
    else:
        won=i['runs']>=i['target']
        s['winner']=i['team'] if won else 1-i['team']
        s['result']=('Chase completed' if won else 'Defended by %d runs'%(i['target']-1-i['runs']))
        if i['number']>2:s['result']+=' · Super Over'

def stand(i):
    i['partnerships'].append([i['striker'],i['partner'],i['stand'],i['standBalls']])
    i.update(stand=0,standBalls=0)

def deliver(s,i,d,m):
    r=m['rules'];bpo=r['balls']
    a,b=i['striker'],i['partner']
    valid(a and (b or r['last']),'Choose the new batter')
    bow=choice(d.get('bowler',i['bowler']),i['fielding'])
    valid(not i['bowler'] or bow==i['bowler'],'Change bowler before the delivery')
    valid(bow!=i['previous'],'A bowler cannot bowl consecutive overs')
    bowl=i['bowl'].setdefault(bow,emptybowl())
    if bow not in i['overBowlers']:
        valid(bowl['oversStarted']<r['maximum'],'Bowling limit reached')
        bowl['oversStarted']+=1
        i['overBowlers'].append(bow)
    i['bowler']=bow
    kind=choice(d.get('extra',''),['','wide','noball','bye','legbye'])
    no=kind=='noball';wide=kind=='wide'
    bat=num(d.get('runs',0),0,24)
    plus=num(d.get('plus',0),0,24)
    by=choice(d.get('by',''),['','bye','legbye'])
    if kind in ('bye','legbye'):
        valid(not by)
        by=kind
    valid(not (bat and (wide or by)) and (not plus or wide or by) and
          (not by or (plus and (no or kind==by))),'Select compatible bat runs and extras')
    penalty=num(d.get('penalty',0),0,10)
    valid(penalty%5==0,'Penalty must be a multiple of five')
    w=choice(d.get('wicket',''),['']+DISMISS)
    valid(w or not any(k in d for k in ('out','fielder','assist','crossed')),'Dismissal details without a wicket')
    if d.get('fielder'):choice(d['fielder'],i['fielding'])
    if d.get('assist'):valid(w=='run out' and d['assist']!=d.get('fielder'),'Check the run out assist')
    dead=d.get('out',a) if w else None
    if w:
        valid(dead and dead in (a,b) and (dead==a or w in ('run out','obstructing')),'Dismissed player must be at the crease')
        if no or i['free']:valid(w in ('run out','obstructing','hit twice'),'Illegal dismissal on no-ball or free hit')
        if wide:valid(w in ('run out','obstructing','stumped','hit wicket'),'Illegal wide dismissal')
        valid((not bat and not plus) or w in ('run out','obstructing'),'Runs not valid for dismissal')
        if w in ('caught','stumped','run out'):choice(d.get('fielder'),i['fielding'])
        if d.get('assist'):choice(d['assist'],i['fielding'])
    bonus=(r['wide'] if wide else r['noball'] if no else 0)
    total=bat+plus+bonus+penalty
    if i['target'] and w:valid(i['runs']+total<i['target'],'Winning run ends the match before dismissal')
    faced=i['bat'][a]
    boundary=d.get('boundary',bat in (4,6))
    valid(isinstance(boundary,bool) and (not boundary or bat in (4,6)))
    faced['runs']+=bat;faced['balls']+=int(not wide)
    faced['fours']+=int(boundary and bat==4);faced['sixes']+=int(boundary and bat==6)
    if by:i['extras'][by]+=plus
    i['extras']['penalty']+=penalty
    if wide:i['extras']['wide']+=bonus+plus
    if no:i['extras']['noball']+=bonus
    cost=bat+bonus+(plus if wide else 0)
    bowl['runs']+=cost;i['overRuns']+=cost
    legal=not(no or wide)
    bowl['balls']+=int(legal)
    i['runs']+=total;i['legal']+=int(legal);i['totalBalls']+=1
    i['stand']+=total;i['standBalls']+=int(legal)
    i['free']=r['free'] if no else (i['free'] if wide else False)
    label={'wide':'Wd','noball':'Nb','bye':'B','legbye':'Lb','':''}[kind]+(by[:1].upper() if by and no else '')
    mark=label+(str(total) if total or not label else '')
    if w:
        stand(i)
        facedOut=i['bat'][dead];facedOut['status']=w
        if w not in ('run out','obstructing'):bowl['wickets']+=1
        i['wickets']+=1
        i['fow'].append([dead,i['runs'],i['legal'],w,bow,d.get('fielder'),d.get('assist')])
        mark=('W' if not total else mark+' W')
    swap=(bat+plus)%2
    if d.get('crossed'):
        valid(w=='run out' and d['crossed'] is True,'Crossing only on run out')
        swap^=1
    if swap:a,b=b,a
    if w:
        if a==dead:a=None
        else:b=None
    if legal and i['legal']%bpo==0:
        if i['overRuns']==0 and len(i['overBowlers'])==1:bowl['maidens']+=1
        i.update(previous=bow,bowler=None,overRuns=0,overBowlers=[])
        a,b=b,a
    i.update(striker=a,partner=b)
    i['graph'].append([i['legal'],i['runs'],i['wickets']])
    cap=min(2,r['size']-1) if i['number']>2 else r['size']-int(not r['last'])
    if i['target'] and i['runs']>=i['target']:finish(s,m,'Target reached')
    elif i['wickets']>=cap:finish(s,m,'All out')
    elif i['legal']>=i['limit']:finish(s,m,'Overs complete')
    elif r['last'] and not a and b and i['wickets']==r['size']-1:i.update(striker=b,partner=None)
    return mark

FIELDS={
 'start':'toss decision striker partner bowler','ball':'runs extra plus by wicket out fielder assist crossed penalty boundary bowler',
 'replace':'striker partner bowler','retire':'player how','swap':'','pause':'','resume':'','end':'','abandon':'',
 'adjust':'target limit source','sub':'player replacement','finish':'','absent':'player'}
def event(t,d,key=None):
    choice(t,FIELDS)
    valid(isinstance(d,dict) and not d.keys()-set(FIELDS[t].split()),'Unsupported scoring details')
    valid(all(v is None or type(v) in (int,bool) or (type(v)==str and len(v)<=120) for v in d.values()))
    return dict(id=key or uid(),type=t,data=d)
def apply(s,m,e):
    t,d=e['type'],e['data']
    if t=='finish':
        valid(bool(s['result']),'The result is not decided')
        return
    valid(not s['result'],'Match has ended')
    if t=='resume':
        valid(s.get('paused'));s['paused']=False;return
    if t=='abandon':
        s.update(result='No result',paused=False)
        if s['innings']:s['innings'][-1]['closed']=True
        return
    valid(not s.get('paused'),'Resume scoring first')
    if t=='pause':s['paused']=True;return
    if t=='start':begin(s,d,m);return
    valid(s['innings'] and not s['innings'][-1]['closed'],'Start the next innings')
    i=s['innings'][-1];r=m['rules'];a,b=i['striker'],i['partner']
    if t=='ball':
        valid(b or r['last'] and i['wickets']==r['size']-1,'Choose the missing batter')
        context=[i['number'],a,b,d.get('bowler',i['bowler'])]
        require(e.get('context',context)==context,'Roles changed during replay',409,expected=e.get('context'),actual=context)
        n=i['legal'];before=i['runs']
        e.update(context=context,over=n//r['balls']+1,slot=n%r['balls']+1)
        e['chip']=deliver(s,i,d,m)
        e.update(legal=i['legal']-n,score=i['runs'],delta=i['runs']-before)
    elif t=='swap':
        valid(a and b);i.update(striker=b,partner=a)
    elif t=='replace':
        valid(d)
        for k in ('striker','partner'):
            if k in d:
                p=choice(d[k],i['batting'])
                valid(not i[k] or i[k]==p,'Retire or swap the current batter first')
                valid(p==i[k] or i['bat'][p]['status'] in ('yet to bat','retired hurt'))
                i[k]=p;i['bat'][p]['status']='batting'
        valid(not i['striker'] or i['striker']!=i['partner'])
        if 'bowler' in d:
            p=choice(d['bowler'],i['fielding'])
            valid(i['previous']!=p,'Consecutive overs are not allowed')
            i['bowler']=p
    elif t=='retire':
        p=choice(d['player'],[a,b]);how=choice(d['how'],['retired hurt','retired out'])
        stand(i);i['bat'][p]['status']=how
        i['striker' if a==p else 'partner']=None
        if how=='retired out':
            i['fow'].append([p,i['runs'],i['legal'],how,None,None,None]);i['wickets']+=1
            if i['wickets']>=r['size']-int(not r['last']):finish(s,m,'All out')
            elif r['last'] and i['wickets']==r['size']-1 and not i['striker']:i.update(striker=i['partner'],partner=None)
    elif t=='absent':
        p=choice(d['player'],i['batting'])
        valid(i['bat'][p]['status']=='yet to bat');i['bat'][p]['status']='absent'
    elif t=='sub':
        p=choice(d['player'],i['fielding'])
        new=choice(d['replacement'],m.get('bench',[[],[]])[1-i['team']])
        valid(new not in i['fielding'] and p!=i['bowler'])
        i['fielding'][i['fielding'].index(p)]=new
    elif t=='adjust':
        valid(isinstance(d['source'],str) and len(d['source'].strip())>=6,'Enter the officials’ reference')
        i['limit']=num(d['limit'],i['legal']+1,r['overs']*r['balls'])
        if i['target']:i['target']=num(d['target'],i['runs']+1,5000)
        i['adjusted']=d['source']
    elif t=='end':finish(s,m,'Innings closed by scorer')
    else:raise Problem('Unknown event')

def replay(m,events,state=None):
    s=state or initial()
    for e in events:
        try:apply(s,m,e)
        except (KeyError,TypeError,IndexError) as ex:raise Problem('Missing or invalid scoring details',422,at=e['id']) from ex
        except Problem as ex:
            ex.body['at']=e['id'];raise
    return s

EDITS=('edit','insert','void','over','undo','redo','batch')
def revise(m,events,t,d):
    ids={e['id']:j for j,e in enumerate(events)}
    def locate(k):
        valid(k in ids,'Select a recorded event')
        return ids[k]
    if t=='batch':
        valid(type(d.get('actions'))==list and 1<=len(d['actions'])<=64)
        for op in d['actions']:
            choice(op['type'],['edit','void','insert'])
            revise(m,events,op['type'],op['data'])
        return
    j=locate(d['id']);old=events[j]
    if t=='void':events.pop(j)
    elif t=='edit':events[j]=event(old['type'],d['value'],old['id'])
    elif t=='insert':
        events.insert(j+int(choice(d['where'],['before','after'])=='after'),event(d.get('type','ball'),d['value']))
    elif t=='over':
        valid(old['type']=='ball' and type(d['rows'])==list and 1<=len(d['rows'])<=60)
        def same(e):return e['type']=='ball' and e.get('over')==old['over'] and e['context'][0]==old['context'][0]
        indexes=[j for j,e in enumerate(events) if same(e)]
        valid(indexes==list(range(indexes[0],indexes[-1]+1)),'Use batch review when the over contains role changes')
        rows=[event('ball',z) for z in d['rows']]
        legal=[z['data'].get('extra') not in ('wide','noball') for z in rows]
        valid(sum(legal)==m['rules']['balls'] and legal[-1],'Enter one complete over')
        events[indexes[0]:indexes[-1]+1]=rows
    else:raise Problem('Unknown correction')
