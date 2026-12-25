"""MatchPulse. Pure observed prefix, separate from terminal labels and votes."""
import json,math,statistics
from functools import lru_cache
from collections import Counter
import world,engine_rules as rules
from pulse_archive38 import RULE,phase,digest

VERSION='MP1.0'
LABELS=['Fast start sustained','Fast start then slowdown','Controlled start then acceleration',
'Early damage repaired','Early damage persists','Middle collapse','Late surge','Late collapse',
'Controlled chase','High chase in touch','Chase catches up','Chase control lost','High total defended in control',
'Low total defended under pressure','Small chase stabilized','Clock pressure with wickets left',
'One batter carries','Multiple partnerships','Lower order rescue','Bowling squeeze or burst',
'Repeated reversals','Tight final phase','Outsider challenge','Large recovery']
DEFINITIONS=[
'Opening pace at least 120% of par, subsequent pace at least 105% for a full window.',
'Opening pace at least 120%, subsequent pace below 85% for a full window.',
'Opening pace 75–115%, at most one wicket, latest window at least 130% after opening.',
'At least two opening wickets, then a stand worth at least 15% of par and recovered pace.',
'At least two opening wickets, at least four lost, pace below 85% after another full window.',
'At least two wickets in a middle-only window following at most one opening wicket.',
'Late-only window scoring at least 140% of par pace.',
'Late-only window with at least two wickets and below-par pace.',
'Chase at or ahead of target pace, at most three lost beyond opening.',
'High target, within 5% of par behind target pace or better, at most five lost.',
'Chase at least 10% of par behind earlier, now level or ahead of target pace.',
'Previously ahead by 5% of par, now behind by 5% with at least two further wickets.',
'High target, behind by at least 15% of par and five or more lost after halfway.',
'Small target, chasing side at least 5% of par behind with four or more lost after halfway.',
'Small target, two opening wickets, now on pace with a stand worth at least 12% of par.',
'Last two overs, at least three wickets left, required pace above double par.',
'Top batter supplies at least 55% of team score after halfway and at least 20% of par.',
'At least two stands each worth at least 15% of par.',
'Entry position seven or later, at least five wickets down, current stand at least 12% of par.',
'Two wickets or pace below 50% of par in a full window.',
'At least two over-end switches across both 5% par lead bands.',
'In last 10% of scheduled chase, within 4% of par of level pace, target still live.',
'Pre-match team chase record below 35% in 20+ comparable chases, now level or ahead after halfway.',
'Previously behind target pace by at least 15% of par, now level or ahead after halfway.']
def registry():
    return [dict(id='P%02d'%(i+1),label=x,definition=DEFINITIONS[i],version=VERSION,
        axis=('construction','chase / defence','contribution','contest')[0 if i<8 else 1 if i<16 else 2 if i<20 else 3],
        applicable='chase' if 8<=i<16 or i>=20 else 'both innings',
        formats={k:dict(legal=L,opening=p,lateFrom=d+1,window=12 if k=='T20' else 30) for k,(L,p,d,_) in RULE.items()},
        scope='Observed only. Prefix through current attempt. Stop at regulation end, revision or gap.',
        missing='Abstain without defining fields',overlap='Nonexclusive, including nested recoveries. No addition.',
        threshold='Frozen design ratios times development median. Low/high use training quartiles.',
        promoted=False) for i,x in enumerate(LABELS)]
@lru_cache(32)
def reference(fmt,gender,scope):
    if fmt not in RULE or gender not in ('female','male'):return
    with world.database() as db:
        vals=[json.loads(r[0])[0][1] for r in db.execute(
            """select innings from games where format=? and gender=? and scope=? and reason=''
               and end<'2024-01-01' and date>='2010-01-01'""",(fmt,gender,scope))]
    if len(vals)<80:return
    vals.sort()
    return dict(n=len(vals),low=vals[len(vals)//4],par=vals[len(vals)//2],high=vals[3*len(vals)//4],
                period='2010–2023',group='/'.join((fmt,gender,scope)))
def population(m):
    if m['date']<'2024-01-01':return
    scope=m.get('scope')
    if not scope and m.get('competition') in ('International','Domestic'):scope=m['competition']
    if scope not in ('International','Domestic'):
        scope=resolve(m['competition'],m['format'],m['gender'],m['date'],tuple(sorted(m.get('teams',()))))
    if scope in ('International','Domestic'):
        expected='/'.join((m['format'],m['gender'],scope))
        ref=reference(m['format'],m['gender'],scope)
        if ref and ref.get('group',expected)==expected:return dict(ref,group=expected)
@lru_cache(128)
def resolve(competition,fmt,gender,date,teams):
    if not competition:return
    with world.database() as db:
        types={x[0] for x in db.execute("select distinct scope from games where competition=? and format=? and gender=? and end<?",
                                  (competition,fmt,gender,date))}
        if not types and len(set(teams))==2:
            cohorts=[{x[0] for x in db.execute("select distinct scope from games where (team1=? or team2=?) and format=? and gender=? and end<? and reason=''",
                (team,team,fmt,gender,date))} for team in teams]
            if cohorts[0]==cohorts[1]:types=cohorts[0]
    if len(types)==1:return types.pop()

def prefix(m,balls,ref,outsider=None):
    fmt=m['format'];L,p,d,quota=RULE[fmt];window=12 if fmt=='T20' else 30
    t=m.get('target');par=ref['par'];pace=par/L
    if (m['number']==2)!=bool(t) or m['number'] not in (1,2):raise ValueError('Target')
    n=r=w=stand=big=last_change=swings=0;recent=[];seen=[];share=Counter();bowl=Counter()
    opened=None;sign=0;low=high=0;high_w=0;trace=[];tags=[];known=True
    for j,b in enumerate(balls):
        if n>=L or w>=10 or t and r>=t:raise ValueError('After stop')
        legal=int(b['legal']);runs=b['runs'];lost=int(b['wicket'])
        if legal not in (0,1) or bool(legal)==bool(b.get('wide') or b.get('noball')) or lost not in (0,1) or runs<0:raise ValueError('Invalid attempt')
        a=b.get('batter_id');z=b.get('non_striker_id');y=b.get('bowler_id')
        known=known and bool(a and z)
        for person in (a,z):
            if person and person not in seen:seen.append(person)
        if a:share[a]+=b['bat']
        if y:bowl[y]+=legal
        n+=legal;r+=runs;w+=lost;stand+=runs
        if lost:
            big+=stand>=.15*par;stand=0
        if legal:recent.append((r,w))
        if not (j==len(balls)-1 or legal and n%6==0):continue
        early=n<=p
        if n==p and legal:opened=(r,w)
        base=recent[n-window-1] if n>window else (0,0)
        rr,ww=r-base[0],w-base[1];full=n>=window
        rate=rr/(pace*window);on=n>=p+window;late=n>=d+window
        exp=n*pace;delta=(r-n*t/L)/par if t else 0
        chase=bool(t and n>=p);large=chase and t-1>=ref['high'];small=chase and t-1<=ref['low']
        close=bool(chase and n>=.9*L and abs(delta)<=.04 and r<t and w<10 and n<L)
        if t and legal and n%6==0:
            new=1 if delta>=.05 else -1 if delta<=-.05 else 0
            if new and sign and sign!=new:swings+=1
            if new:sign=new
        opening,damage=opened or (0,0);fast=opening>=p*pace*1.2
        flags=[on and fast and r-opening>=(n-p)*pace*1.05,on and fast and r-opening<(n-p)*pace*.85,
          on and damage<=1 and .75<=opening/(p*pace)<=1.15 and rate>=1.3,
          on and damage>=2 and stand>=.15*par and r>=.85*exp,on and damage>=2 and w>=4 and r<.85*exp,
          on and n<=d and damage<=1 and ww>=2,late and rate>=1.4,late and ww>=2 and rate<1,
          chase and delta>=0 and w<=3,large and delta>=-.05 and w<=5,
          chase and low<=-.10 and delta>=0,chase and high>=.05 and delta<=-.05 and w>=high_w+2,
          large and n>=L/2 and delta<=-.15 and w>=5,small and n>=L/2 and delta<=-.05 and w>=4,
          small and damage>=2 and delta>=0 and stand>=.12*par,
          chase and L-12<=n<L and w<=7 and t-r>2*pace*(L-n),
          known and n>=L/2 and max(share.values(),default=0)>=max(.55*r,.2*par),
          big+int(stand>=.15*par)>=2,known and w>=5 and a and seen.index(a)>=6 and stand>=.12*par,
          full and (ww>=2 or rate<.5),chase and swings>=2,close,
          chase and n>=L/2 and outsider is True and delta>=0,chase and n>=L/2 and low<=-.15 and delta>=0]
        ids=['P%02d'%(i+1) for i,v in enumerate(flags) if v]
        danger=full and (ww>=2 or rate<.5)
        if ids!=tags or (n==p and damage>=2):
            why='Early wickets' if n==p and damage>=2 else LABELS[int(next((a for a in ids if a not in tags),ids[0])[1:])-1] if ids else 'Mixed'
            trace.append(dict(at=n,score=r,lost=w,reason=why,windowRuns=rr,windowWickets=ww))
        tags=ids
        if delta<low:low=delta
        if delta>high:high=delta;high_w=w
    if not balls:raise ValueError('No prefix')
    # Priority is fixed. No pre-match reputation, intent, or last-ball-only mood.
    active=set(tags);label='Data kam' if n<window else 'Mixed'
    opponent=next(x for x in m['teams'] if x!=m['team'])
    side=m['team']
    if close:label='Kareebi match'
    elif active&{'P13','P14'}:label='Pakad mazboot';side=opponent
    elif danger or active&{'P05','P06','P08','P12','P16'}:label='Dabav badha'
    elif active&{'P04','P11','P15','P19','P24'}:label='Wapsi'
    elif 'P09'in active:label='Pakad mazboot'
    elif 'P02'in active:label='Dabav badha'
    elif active&{'P01','P03','P07'}:label='Tez scoring'
    elif 'P18'in active or opened and damage<=1 and n<=p+window and .75<=opening/(p*pace)<=1.15:label='Sambhali paari'
    a,z,y=rules.next_pair(balls[-1],n,rules.rules(fmt))
    if balls[-1]['wicket']:a=z=None
    bowler_left=quota-bowl[y] if y and bowl[y]<=quota else None
    return dict(tags=tags,label=label,side=side,team=m['team'],opponent=opponent,version=VERSION,
        facts=[f'Partnership {stand}*',f'{min(n,window)} legal balls · {rr} runs · {ww} wkts' if n else 'Legal ball pending'],
        n=n,score=r,w=w,target=t,left=L-n,stand=stand,window=window,recent=rr,lost=ww,priorLow=low,
        switches=swings,lead=delta,rate=rate if full else None,required=6*(t-r)/(L-n) if t and n<L else None,
        history=trace[-6:],reference=ref,phase=phase(fmt,n),pair=[a,z,y],quota=bowler_left,
        share=max(share.values(),default=0)/max(r,1) if known else None,rules='Regulation only · analytic stages',attempt=len(balls))

def joint_query(records,fmt,gender,total=220,lo=100,hi=110):
    den=high=hits=0
    for v in records:
        if v['fmt']!=fmt or v['gender']!=gender:continue
        den+=1;a,b=v['stages']
        if a['end'][0]==total:
            high+=1
            if lo<=b['end'][0]<=hi and b['end'][1]==10:hits+=1
    return dict(eligible=den,exactFirst=high,joint=hits,condition=[total,lo,hi,'all out'])
