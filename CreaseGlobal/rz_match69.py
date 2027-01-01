"""Projection of a single accepted score. Network work is confined to the collector."""
import datetime as dt,json,math,re,time
import match71 as cx,league76
import roanuz66 as r
from roanuz66 import digest,get,put,listing,day
from rz_events66 import label
# Reviewed stadium IDs. No fuzzy joins across similarly named grounds.
SITES={**league76.SITES,
 'c__stadium__bellerive_oval__a365b':('783a2b83','Bellerive Oval, Hobart'),
 'c__stadium__hagley_oval__d3aba':('7152cefb','Hagley Oval, Christchurch'),
 'c__stadium__melbourne_cricket_ground__1b031':('291a7a33','Melbourne Cricket Ground, Melbourne'),
 'c__stadium__supersport_park_cricket_stadium__45e72':('3dc422fc','SuperSport Park, Centurion'),
 'c__stadium__senwes_park__53594':('80fc5774','Senwes Park, Potchefstroom'),
 'c__stadium__shere_bangla_national_stadium__a20dc':('a167b335','Shere Bangla National Stadium, Mirpur'),
 'c__stadium__boland_park__b4da9':(None,'Boland Park, Paarl')}
def cutoff(t):
    d=dt.date.fromisoformat(day(t))
    try:return d.replace(year=d.year-2).isoformat()
    except ValueError:return d.replace(year=d.year-2,day=28).isoformat()
def cohort(m):return digest([m.get(k) for k in ('ground','format','gender','start','ids','tour','league','venue')])
def ground(c,m,t):
    """Laptop-only. Store aggregates, never export game records or licensed source text."""
    import world
    vid=SITES.get(m.get('ground'),(None,))[0]
    cap={'T20':120,'ODI':300,'T10':60,'Test':None}
    fmt=m['format']
    if fmt not in cap or not m.get('ground'):return
    hi=min(day(t),day(m['start']));lo=cutoff(m['start'])
    from learning78 import scope
    circuit=scope(m)
    international=circuit=='International'
    domestic=circuit=='Domestic'
    if not (international or domestic):return
    key='ground78:'+digest([m['ground'],m['gender'],fmt,hi,lo,international,domestic])
    cached=get(c,key)
    if cached and t<cached['until']:return cached
    sample=[];fingerprints=set();excluded=0
    if vid:
        with world.database() as db:
            for g in db.execute('select id,date,innings,reason,result,scope from games where vid=? and format=? and gender=? and date>=? and date<? and "end"<? order by date,id',(vid,fmt,m['gender'],lo,hi,hi)):
                if international and g['scope']!='International' or domestic and g['scope']!='Domestic':continue
                inn=json.loads(g['innings'])
                if not inn:continue
                f=inn[0];fingerprints.add((g['date'],f[1],f[2],f[3]))
                if len(inn)<2 or f[4] or g['reason'] not in (('Multi-day','') if fmt=='Test' else ('',)):
                    excluded+=1;continue
                if (cap[fmt] and (f[3]>cap[fmt] or f[3]!=cap[fmt] and f[2]!=10)) or (fmt=='Test' and f[2]!=10 and not f[5]):
                    excluded+=1;continue
                sample.append((g['date'],f[1],f[2]))
    n=len(sample);end=t+3600
    for prefix in ('eligible:','recent:'):
        for _,item,_,expires,_ in listing(c,prefix):
            if expires<=t or not lo<=item['day']<hi or item['group']!=fmt+'/'+m['gender']:continue
            row=get(c,'snap:'+item['mid']+':match')
            if not row or row['keep']<=t:continue
            v=row['value']
            if v.get('ground')!=m['ground'] or v['status']!='Completed' or v.get('reduced') or v.get('target',{}).get('dl_applied'):continue
            if scope(v)!=circuit or row['observed']>t:continue
            f=v['periods'][0];fp=(item['day'],f['runs'],f['wickets'],f['legal'])
            if fp in fingerprints or not f['done'] or f['legal']!=cap[fmt] and f['wickets']!=10:continue
            fingerprints.add(fp);sample.append((item['day'],f['runs'],f['wickets']));end=min(end,expires,row['keep'])
    if sample:
        sample.sort()
        result=dict(n=len(sample),international71=international,domestic76=domestic,avg=round(sum(x[1] for x in sample)/len(sample),1),first=sample[0][0],last=sample[-1][0],
            start=lo,before=hi,archive=n,extra=len(sample)-n,excluded=excluded,until=end,format=fmt,gender=m['gender'])
        if len(sample)>=8:
            scores=sorted(x[1] for x in sample)
            result.update(wickets71=round(sum(x[2] for x in sample)/len(sample),1),
                          typical71=[scores[(len(scores)-1)//4],scores[3*(len(scores)-1)//4]])
        put(c,key,result,end)
        return result
def associations(c,m,t):
    fmt={'T20':'t20','ODI':'oneday','Test':'test'}.get(m['format'])
    ranks={};dates={}
    if not fmt:return ranks
    for _,ds,_,ttl,_ in listing(c,'rankings:'):
        if not ttl>t or ds['format']!=fmt or ds['gender']!=m['gender']:continue
        at=r.epoch(ds['release_date'])
        if at>min(m['start'],t) or at<=dates.get(ds['role'],0):continue
        dates[ds['role']]=at
        # A later release replaces this discipline even for a player who dropped out.
        for cell in ranks.values():cell.pop(ds['role'],None)
        for row in ds['ranks']:
            p=row['player']['key']
            if p not in m['people']:continue
            cell=ranks.setdefault(p,{})
            if at>cell.get(ds['role'],{}).get('at',0):cell[ds['role']]=dict(rank=row['rank'],at=at,until=ttl)
    return {p:cell for p,cell in ranks.items() if cell}
def context(c,m,t):
    a=ground(c,m,t);ranks=associations(c,m,t)
    more=cx.contextual(c,m,t)
    try:
        pattern=league76.profile(m,t)
        if pattern:more['pattern76']=pattern
    except (OSError,ValueError,KeyError,TypeError,ArithmeticError,AttributeError,league76.sqlite3.Error):
        r.add(c,'patternUnavailable76')
    try:
        entry=get(c,'historyFlow81:'+m['mid'],{})
        if (entry.get('scope')==cohort(m) and entry.get('before')==day(t)
            and entry.get('table') and len(r.enc(entry['table']))<=24000):
            more['patterns81']=entry['table']
    except (OSError,ValueError,KeyError,TypeError,ArithmeticError,AttributeError,league76.sqlite3.Error):
        r.add(c,'flowUnavailable81')
    if a or ranks or any(more.values()):return dict(scope=cohort(m),ground=a,ranks=ranks,**more)
def identity(m):
    return digest({k:v for k,v in m.items() if k not in ('revision','received')})
def outlook(m,forecast,t):
    if not forecast or m['format'] not in ('T20','ODI') or m.get('reduced') or m.get('status')!='Live' or m.get('phase')!='in_play':return
    w=forecast.get('win') or {}
    if not forecast.get('id') or not forecast.get('reference52') or not forecast['published']<=t<min(forecast['expires'],m['received']+75):return
    meta=dict(revision=forecast['reference52'],issued=forecast['published'],expires=forecast['expires'],source='Crease')
    if w.get('chaser') in m['teams'] and len(m['periods'])==2 and type(w.get('reach')) in (int,float) and 0<=w['reach']<=1:
        return dict(meta,kind='reach',team=w['chaser'],reach=w['reach'])
    p=[w.get(k) for k in ('win1','win2','tie')]
    if (len(m['periods'])==1 and {w.get('team1'),w.get('team2')}==set(m['teams'])
        and all(type(x) in (int,float) and 0<=x<=1 for x in p) and abs(sum(p)-1)<1e-7):
        if forecast.get('sensitivity72') in ('split','wide'):meta['sensitivity72']=forecast['sensitivity72']
        return dict(meta,kind='regulation',teams=[w['team1'],w['team2']],prob=p)
def header(m,public):
    if m.get('dayNumber'):public['matchDay69']=m['dayNumber']
    if m.get('resultStatus') in ('cancelled','abandoned','postponed'):
        public['result']=m['resultStatus'].capitalize();return
    if m.get('status')!='Live' or not m.get('periods') or public.get('pause'):return
    cur=m['periods'][-1]
    if cur.get('done') or m.get('current')!=cur['innings']:return
    target=m.get('target') or {}
    if len(m['periods'])==2 and isinstance(target.get('runs'),int) and target['runs']>0:
        public['need69']=max(0,target['runs']-cur['runs'])
    if m['format'] not in ('T20','ODI','T10','List A'):return
    overs=m.get('overs')
    n=target.get('balls') if len(m['periods'])==2 else None
    if not n and not m.get('reduced') and isinstance(overs,list) and len(overs)==2 and all(type(i)is int for i in overs) and 0<=overs[1]<6:
        n=overs[0]*6+overs[1]
    if type(n)is int and 0<n<=600 and n>=cur['legal'] and len(m['periods'])<=2:
        public['allocation69']=dict(remaining=n-cur['legal'],revised=bool(m.get('reduced') or target.get('dl_applied')))
        if public.get('need69'):public['equation']=dict(required=public['need69'],remaining=n-cur['legal'])
def store_over(c,s,mid,p,raw,t):
    # Compact per-over display copy. No provider HTML, links, keys or identity credentials.
    if not s.get('rolling68') or not s.get('display') or not s.get('commentary') or not s.get('transfer'):return
    index={b['id']:b for b in p['balls']}
    text={}
    for b in raw:
        if b.get('key') in index and b.get('comment') and isinstance(b['comment'],str):
            text[b['key']]=' '.join(re.sub(r'<[^>]*>|[\x00-\x1f]',' ',b['comment']).split())[:480]
    k='notes69:'+mid+':'+p['innings']+'_'+str(p['over'])
    if text:
        prior=get(c,k,{})
        signature=digest(p['balls'])
        if prior.get('signature')!=signature or prior.get('text')!=text:
            put(c,k,dict(signature=signature,text=text,available=t),r.bound(s,t))
            put(c,'bump69',True)
    elif get(c,k):
        r.remove(c,k);put(c,'bump69',True)
def notes(c,m,s,t,offset=0):
    if not s.get('commentary') or not s.get('display') or not m.get('periods'):return []
    mid=m['mid'];pending=[];skip=offset;used=0
    # One page is three overs. Index directly rather than scanning backwards through the database.
    for per in reversed(m['periods']):
        n=(per['legal']+5)//6
        if skip>=n:skip-=n;continue
        for num in range(n-skip,0,-1):
            suffix=mid+':'+per['innings']+'_'+str(num)
            p=get(c,'over:'+suffix);info=get(c,'notes69:'+suffix)
            if not p or sum(b['legal']for b in p['balls'])!=min(6,per['legal']-(num-1)*6):return pending
            if num==n and per['innings']==m.get('current') and m.get('last') and (not p['balls'] or p['balls'][-1]['id']!=m['last']):return pending
            words=info['text'] if s.get('rolling68') and info and info.get('available',0)<=t and info['signature']==digest(p['balls']) else {}
            for pos,b in reversed(list(enumerate(p['balls']))):
                names=m['people'];x=names.get(b['bowler'],{}).get('name');y=names.get(b['batter'],{}).get('name')
                legal=sum(int(i['legal']) for i in p['balls'][:pos+1])
                pending.append(dict(tag=digest([mid,per['innings'],b['id']])[:20],over=str(num-1)+'.'+str(legal),
                    team=per['team'],runs=b['runs'],wide=b['wide'],nb=b['noball'],out=b['wicket'],boundary=b['boundary'],
                    revision83=digest([b,words.get(b['id'])])[:20],available83=info.get('available') if words else None,
                    bowler83=digest(['rz',b['bowler']])[:18],innings83=per['innings'],
                    batter87=y,bowler87=x,extra87=b.get('extras'),bat87=b.get('bat'),
                    kind87=b.get('kind'),dismissed87=names.get(b.get('dismissed'),{}).get('name'),
                    source87=b.get('updated') or b.get('entry'),legal87=b['legal'],
                    words=words.get(b['id']) or ' to '.join(v for v in (x,y) if v) or 'Delivery',hasText=b['id'] in words))
            used+=1
            if used>=3:return pending
        skip=0
    return pending

def public_card(m,card,context,t):
    people=m['people'];ids={p:digest(['rz',p])[:18] for p in people}
    players=[];stats=card.get('players',{})
    # A named substitute can bat/bowl before the provider amends its roster.
    # Only a unique, innings-specific affiliation may fill that gap.
    import player84
    extra=player84.participants(m,card)
    members=player84.roster(m,card)
    for i,side in enumerate(m.get('squad') or m.get('xi') or [[],[]]):
        selected=m['xi'][i] if m.get('xi') else []
        roles=card.get('roles',{}).get('ab'[i],{})
        more=[*roles.get('reserves74',[]),*roles.get('ruled74',[]),*extra[i]]
        other=set((m.get('xi') or [[],[]])[1-i]+(m.get('squad') or [[],[]])[1-i])
        side=list(dict.fromkeys([*selected,*side,*(p for p in more if p not in other)]))
        for p in side:
            side84=members.get(p)
            if p not in people or side84 is None or (side84!=i and not (side84==-1 and i==0)):continue
            v=people[p];style=v.get('style')
            if isinstance(style,dict):style=' · '.join(label(style.get(k)).replace('_',' ') for k in ('arm','pace','bowling_type') if style.get(k))
            if isinstance(style,list):style=' / '.join(label(z) for z in style)
            rank=[dict(role=k,rank=x['rank'],asof=day(x['at'])) for k,x in context.get('ranks',{}).get(p,{}).items() if x['until']>t]
            badges=[dict(fmt=a['fmt'],role=a['role'],rank=a['rank'],asof=day(a['at'])) for a in context.get('icc',{}).get(p,[]) if a['until']>t]
            past=[dict(fmt=a['fmt'],role=a['role'],rank=a['rank'],asof=day(a['at'])) for a in context.get('dated86',{}).get(p,[]) if a['until']>t]
            profile=context.get('profile') or {}
            forms=profile.get('forms',{}).get(p) if profile.get('until',0)>t else None
            values=v.get('role') or []
            skills=[k for k in ('keeper','all_rounder','batsman','batter','bowler')
                    if isinstance(values,list) and k in values]
            players.append(dict(id=ids[p],side=side84,name=v['name'],hand=label(v.get('bat')),style=label(style),
                roles74=skills,sub74=p not in selected and p in roles.get('reserves74',[]),
                out74=p not in selected and p in roles.get('ruled74',[]),
                rank=rank,icc71=badges,prior86=past,form71=forms,selected71=(p in selected if selected else None),captain=p==roles.get('captain'),keeper=p==roles.get('keeper')))
    names={k:v['name'] for k,v in people.items()}
    sheets=[]
    for per in m['periods']:
        inn=per['innings'];info=card.get('innings',{}).get(inn,{})
        sheet=dict(team=per['team'],bat=[],bowl=[],falls=[],extras=info.get('extras',{}),partnerships=[])
        falls={}
        for role,dest in (('batting','bat'),('bowling','bowl')):
            order=info.get(role+'_order',[])
            for p in dict.fromkeys([*order,*stats]):
                if p not in names:continue
                for index,sc in stats.get(p,{}).items():
                    numbers=sc.get(role,{})
                    if numbers.get('innings')!=inn:continue
                    out=numbers.get('dismissal') or {}
                    line={k:v for k,v in numbers.items() if k in ('runs','balls','fours','sixes','wickets','strike_rate','economy','maiden_overs','dot_balls')}
                    if out.get('kind'):
                        line['out']=out['kind'].replace('_',' ')+(' · '+names[out['bowler']] if out.get('bowler') in names else '')
                        if out.get('wicket_number') and 'team_runs' in out:falls[out['wicket_number']]=dict(n=out['wicket_number'],name=names[p],score=out['team_runs'])
                    sheet[dest].append(dict(line,name=names[p],id=ids[p]));break
        sheet['falls']=[falls[k] for k in sorted(falls)]
        for z in info.get('partnerships',[]):
            sheet['partnerships'].append(dict(names=[names[p] for p in z['players']],score=z['score'],
                ids74=[ids[p] for p in z['players']],closed74=z.get('closed') is True))
        sheets.append(sheet)
    return dict(players=players,sheets=sheets,confirmed=bool(m.get('xi')))
def decorate(c,s,m,x,t):
    rev=identity(m);x['scoreRevision69']=rev
    ctx=get(c,'facts69:'+m['mid'],{})
    if ctx.get('scope')!=cohort(m) or ctx.get('until',0)<=t:ctx={}
    g=ctx.get('ground')
    pattern=ctx.get('pattern76')
    if pattern and s.get('forecast') and s.get('transfer') and pattern['before']<=min(day(m['start']),day(t)):
        x['pattern76']=dict(league76.public(pattern,m),until=ctx['until'])
    if s.get('forecast') and s.get('transfer') and x.get('flow81') and ctx.get('patterns81'):
        try:
            match=league76.public_flow(m,x,ctx['patterns81'],t)
            if match:x['similar81']=dict(match,until=ctx['until'])
        except (ValueError,TypeError,KeyError,AttributeError,IndexError):
            pass
    if g and t<g['until']:x['ground69']=g
    raw=get(c,'card:'+m['mid'],{})
    card=raw.get('value',{}) if raw.get('revision')==rev and raw.get('expires',0)>t else {}
    x['sheet69']=public_card(cx.roster(c,m,t),card,ctx,t)
    x['news71']=cx.news(m,t,c)
    profile=ctx.get('profile') or {}
    if profile.get('until',0)>t:
        x['history71']=dict(since=profile['since'],before=profile['before'],scope=profile['scope'])
    if card.get('weather'):x['weatherNote69']=dict(text=card['weather'],received=raw['observed'])
    x['notes69']=notes(c,m,s,t)
    x['older69']=bool(x['notes69'] and sum((p['legal']+5)//6 for p in m['periods'])>3)
    roles=x.get('currentRoles66')
    if roles:
        active={k:digest(['rz',m[v]])[:18] for k,v in [('striker','striker'),('non_striker','partner'),('bowler','bowler')] if k in roles and m.get(v)}
        x['active69']=active
        if 'history71' in x and 'striker' in active and 'bowler' in active:
            pair=profile.get('pairs',{}).get(digest([m['striker'],m['bowler']]))
            if pair:
                x['direct71']=pair
                edge=profile.get('edges74',{}).get(digest([m['striker'],m['bowler']]))
                if edge and edge.get('scope') in pair:x['comparison74']=edge
        duel=get(c,'duel:'+m['mid'],{})
        if 'striker' in active and 'bowler' in active and duel.get('keys')==[m.get('striker'),m.get('bowler')] and duel.get('start')==m['start'] and s.get('transfer'):
            x['duel64']=duel['duel']
    title=home(c,m,s,t) if m['status']=='Upcoming' else outlook(m,x.get('forecast'),t)
    if title:x['outlook69']=title
    if s.get('forecast'):
        cx.performance(c,m,x,t)
        if m['status']=='Upcoming' and not title:
            x['preHold71']='Pre-match outlook held. Waiting for supported live evidence.'
    import match_weather49
    import insight61
    import profiles83
    x=match_weather49.attach(c,x,t,m)
    profiles83.enrich(c,s,m,x,t)
    return insight61.attach(x,t)
def precompute(c,key):
    import match_forecast
    j=get(c,key);s=r.scope(c);m=get(c,'summary:'+j['mid']);t=time.time()
    with c:r.remove(c,key)
    if not m or m['revision']!=j['revision'] or m['status']!='Upcoming' or m['start']<=t or not s.get('forecast') or not r.allowed(s,t):return
    a=match_forecast.forecast(cx.outcome_inputs(m,dict(m,origin='Live',date=day(m['start']),target=None)),[])
    a=cx.restore(m,a)
    now=time.time()
    if r.scope(c)!=s or get(c,'summary:'+j['mid'],{}).get('revision')!=j['revision'] or now>=m['start']:return
    end=min(r.bound(s,t),m['start'])
    with c:
        put(c,'before69:'+m['mid'],dict(value=a,revision=j['revision'],issued=now,expires=end),end)
        if a.get('status')=='Enabled':
            put(c,'preAudit69:'+j['revision'],dict(issued=now,model=a['version'],kind='regulation',projection=a),r.bound(s,t))
def home(c,m,s,t):
    if not s.get('forecast'):return
    if m['status']=='Upcoming':
        a=get(c,'before69:'+m['mid'],{});v=a.get('value',{})
        if v.get('status')=='Enabled' and a['issued']<=t<a['expires'] and a['revision']==identity(m):
            return dict(revision=a['revision'],issued=a['issued'],expires=a['expires'],source='Crease',kind='regulation',
                        teams=[v['team1'],v['team2']],prob=[v['win1'],v['win2'],v['tie']])
        return
    if m['status']!='Live':return
    view=get(c,'view:'+m['id'])
    if not view or view['summary']!=identity(m) or view['rev']!=get(c,'complete:'+m['mid']):return
    a=view.get('forecast') or {}
    if a.get('reference52')==view['rev']:return outlook(m,a,t)
def provider_check(c,s,m,t):
    # One diagnostic series per project, never a second model. No scheduled viewer requests.
    if (s.get('forecast') and s.get('included') and m['group']=='MG100' and m['format'] in ('ODI','T20')
        and (m['status']=='Live' and m.get('phase')=='in_play' or m['status']=='Completed' and 0<=t-m['start']<86400)
        and not get(c,'oddsCheck69:'+s['pin'])):
        r.enqueue(c,'winning',[m['mid']],t,3)
        put(c,'oddsCheck69:'+s['pin'],True,r.bound(s,t))
def series(d):
    a,b=d.get('y_team1_probability'),d.get('y_team2_probability')
    if not isinstance(a,list) or not isinstance(b,list) or not a or len(a)!=len(b) or len(a)>10000:return
    values=[*a,*b]
    if not all(type(x) in (float,int) and 0<=x<=100 for x in values):return
    scale=100 if max(values)>1 else 1
    if not all(abs(x+y-scale)<=(.1 if scale==100 else .001) for x,y in zip(a,b)):return
    return dict(scale=scale,points=len(a),last=[a[-1]/scale,b[-1]/scale],origin='Roanuz MG100',
        display=False,reason='Tie, interruption and regulation definition unconfirmed')
