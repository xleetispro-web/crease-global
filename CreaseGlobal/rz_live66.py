"""Commit the score before inference. Only publish complete, still-current prefixes."""
import time,contextlib,sqlite3,math,re
import match71 as cx,evidence79 as evidence
import roanuz66 as r,rz_events66 as ev,rz_match69 as mx
from roanuz66 import digest,put,get,remove,add,listing,check
def score(m,t):
    public={k:m[k] for k in ('id','title','format','gender','teams','venue','start','league','status','received')}
    import reliability78
    public['priority78']=reliability78.priority(m)
    public.update(source66='Roanuz',stamp=m['received'],periods=[],refreshAfter=6)
    if m.get('toss'):public['toss']=m['toss']
    if m.get('result'):public['result']=m['result']
    for n,x in enumerate(m.get('periods',[]),1):
        public['periods'].append(dict(innings=n,team=x['team'],runs=x['runs'],wickets=x['wickets'],overs=float(x['overs'])))
        public.update(innings=n,batting_team=x['team'])
    if m['status']=='Live':
        public['freshUntil']=m['received']+75 if m.get('periods') else 0
        if m.get('phase') not in ('in_play',None):
            public['pause']=m['phase'].replace('_',' ').capitalize() or 'Interval'
    mx.header(m,public)
    return public
def unconfirmed_roles(m,events):
    """The live roles can lag an out. Only check the current innings, by ID."""
    if not events or events[-1]['id']!=m.get('last'):return []
    out={b['dismissed'] for b in events if b.get('wicket') and isinstance(b.get('dismissed'),str)}
    last=events[-1]
    if last.get('wicket') and last.get('dismissed') not in (last['batter'],last['partner']):
        # A run-out can be at either end. Do not guess who survived.
        out.update((last['batter'],last['partner']))
    blocked=[role for role,key in (('striker','striker'),('non_striker','partner'))
             if isinstance(m.get(key),str) and m[key] in out]
    # Rotation arithmetic requires a confirmed regulation allocation. Unknown or
    # alternate innings formats still use the explicit provider roles and dismissals.
    if m.get('periods') and m.get('overs') in ([20,0],[50,0]) and not m.get('reduced'):
        blocked.extend(evidence.roles(m,last,m['periods'][-1]['legal']))
    return list(dict.fromkeys(blocked))

def detail(c,s,mid,t):
    m=get(c,'fixture:'+mid)
    if not m or r.bound(s,m['received'])<=t or m['status']=='Completed' and t-m['start']>7*86400:return
    card=score(m,t)
    if m['status'] in ('Live','Upcoming'):card['lane52']='Score updates'
    if m['status']=='Live':
        mark=get(c,'timing83:'+m['mid'],{})
        if mark.get('revision')==mx.identity(m) and mark['received']<=mark['applied']<=t:
            card['timing83']=dict(received=mark['received'],applied=mark['applied'])
    if m.get('xi'):
        card['team60']=dict(confirmed=True,players=[dict(team=m['teams'][i],player=m['people'][pid]['name'],substitute=False)
            for i,side in enumerate(m['xi']) for pid in side])
    if card.get('freshUntil',0)>t and not card.get('pause'):
        x=get(c,'view:'+mid)
        withheld=None
        if x and x['rev']==get(c,'complete:'+m['mid']) and x['summary']==mx.identity(m) and x['summary']==get(c,'summary:'+m['mid'],{}).get('revision'):
            card.update(x['data'])
            withheld=x.get('withheldRoles')
            if (s['forecast'] and x.get('forecast') and x['forecast']['expires']>t
                    and x['forecast'].get('reference52')==x['rev']==card.get('revision52')):
                card.update(forecast=x['forecast'],lane52='Forecast published')
        if m.get('phase')=='in_play' and m.get('current')==m['periods'][-1]['innings'] and not m['periods'][-1]['done']:
            roles={'striker':m.get('striker'),'non_striker':m.get('partner'),'bowler':m.get('bowler')}
            side=int(m['current'][0]=='b')
            known={k:m['people'][pid]['name'] for k,pid in roles.items()
                if isinstance(pid,str) and pid in m['people'] and list(roles.values()).count(pid)==1
                and (not m.get('xi') or pid in m['xi'][1-side if k=='bowler' else side])}
            if known:card['currentRoles66']=known
        if (not card.get('last52') or withheld is None) and m.get('last') and m.get('current')==m['periods'][-1]['innings']:
            # A last-ball fact is independent of model eligibility. Never infer the next striker from it.
            stored=get(c,'card:'+m['mid'],{})
            rev=m.get('revision') or digest({k:v for k,v in m.items() if k!='received'})
            if stored.get('revision')==rev and stored.get('expires',0)>t:
                events=[b for b in stored['value']['related'] if b['innings']==m['current']]
                if events and events[-1]['id']==m['last'] and events[-1]['entry']<=m['received']:
                    b=events[-1];people=m['people']
                    if withheld is None:withheld=unconfirmed_roles(m,events)
                    if not card.get('last52') and b['batter'] in people and b['bowler'] in people:
                        card['last52']=dict(batter=people[b['batter']]['name'],bowler=people[b['bowler']]['name'],
                            **{k:b[k] for k in ('wicket','runs','extras','wide','noball')})
        # Never promote the previous over's bowler to the next over.
        current=card.get('currentRoles66',{})
        last=card.get('last52') or {}
        if withheld is None and last.get('wicket'):withheld=['striker','non_striker']
        if withheld:
            for role in withheld:current.pop(role,None)
            card.pop('crease64',None)
            if 'striker' not in current or 'bowler' not in current:card.pop('duel64',None)
        legal=m['periods'][-1]['legal']
        if legal and not legal%6 and current.get('bowler') and (not last or
                last.get('bowler')==current['bowler'] and not last.get('wide') and not last.get('noball')):
            current.pop('bowler',None)
            card.pop('crease64',None);card.pop('duel64',None)
        if not (s.get('commentary') and s.get('display') and current.get('striker') and current.get('bowler')):
            card.pop('pairNow',None)
        if card.get('flow81') and not (s.get('forecast') and current.get('striker') and current.get('bowler')):
            card['flow81'].pop('pair',None)
        if not s.get('forecast'):card.pop('flow81',None)
        if not card.get('forecast'):
            card['reason']=('Test match · live score only. No validated Test forecast.' if m['format']=='Test'
                else 'Scorecard coverage only. No ball-by-ball forecast.' if m.get('group')!='MG100'
                else 'Waiting for a supported, reconciled forecast.')
    try:
        card=mx.decorate(c,s,m,card,t)
        if s.get('commentary') and card.get('notes69'):
            card['publication87']=get(c,'complete:'+m['mid'])
    except (KeyError,TypeError,AttributeError,ValueError,sqlite3.Error):pass
    return dict(match=card)
def overview72(c,s,t):
    h=get(c,'health',{});live=delayed=future=0;issued=[]
    for _,m,_,expiry,_ in listing(c,'fixture:'):
        if expiry<=t:continue
        if m.get('status')=='Upcoming' and m['start']>t:future+=1
        if m.get('status')!='Live':continue
        if m.get('received',0)+75<=t:delayed+=1;continue
        live+=1
        view=get(c,'view:'+m['id'],{})
        a=view.get('forecast') or {}
        if (s.get('forecast') and m.get('phase')=='in_play' and a.get('expires',0)>t
                and view.get('summary')==mx.identity(m) and view.get('rev')==get(c,'complete:'+m['mid'])):
            issued.append(a['published'])
    account=get(c,'account',{})
    problem=('Paused' if s.get('paused') else 'Collection inactive' if not r.allowed(s,t) or not r.active_term(s,t) else
        'Allowance exhausted' if r.remaining(s,account,t)==0 else 'Provider backoff' if account.get('retry',0)>t else
        r.match_hold73(c) or ('Stale' if delayed and not live else h.get('reason') or ''))
    good=not problem and bool(h.get('lastSuccess') or h.get('pushAt'))
    return dict(source='Roanuz',state=problem or ('Connected' if good else 'Waiting for first delivery'),
        current=good,last=max(h.get('lastSuccess') or 0,h.get('pushAt') or 0),issue=h.get('reason') or None,
        live=live,stale=delayed,upcoming=future,issued=max(issued,default=None),predictions=len(issued))

def grant(c,p,t):
    try:s=r.scope(c)
    except sqlite3.OperationalError:return
    if (s and s['display'] and s['host']==p.get('primary') and r.active_term(s,t) and r.allowed(s,t)
        and r.bound(s,t)>t and p.get('guests') is True and p.get('online') is True and p.get('maintenance') is False and p.get('until',0)>t):
        return s
def trajectory87(c,m,publication):
    # No provider reads. Return only per-over totals for a fully reconciled publication.
    hold=dict(hold87='Waiting for a complete, reconciled delivery sequence.')
    try:
        if not m.get('periods') or sum(p['legal'] for p in m['periods'])>3600:return hold
        pages=[]
        for p in m['periods']:
            for i in range(1,(p['legal']+5)//6+1):
                page=get(c,'over:'+m['mid']+':'+p['innings']+'_'+str(i))
                if not page or page['over']!=i or page['innings']!=p['innings']:return hold
                pages.append(page)
        seq=ev.reconcile(m,pages)
        if publication!=digest([mx.identity(m),seq]):return hold
        if m.get('last') and m.get('current'):
            last=seq.get(m['current'])
            if not last or last[-1]['id']!=m['last']:return hold
        lines=[]
        for p in m['periods']:
            balls=seq[p['innings']]
            legal=runs=wickets=stand=0
            points=[]
            for i,b in enumerate(balls):
                legal+=int(b['legal'])
                runs+=b['runs']
                wickets+=int(b['wicket'])
                stand+=b['runs']
                if b['wicket']:stand=0
                if b['legal'] and legal%6==0 or i==len(balls)-1:
                    points.append([legal,runs,wickets,stand])
            lines.append(dict(team=p['team'],points=points))
        return dict(curve87=lines,revision87=mx.identity(m))
    except (KeyError,ValueError,TypeError,IndexError):
        return hold

def public(p,mid,query,t,old):
    import guest44 as g
    if query.startswith('archive=1') or mid and not (mid.startswith('8') and len(mid)==15 and mid.isdigit()):return old
    if mid and (old or {}).get('match'):return old
    with g._reader() as c:
        s=grant(c,p,t)
        if not s:return old
        if mid:
            if query:
                person=re.fullmatch(r'player82=([0-9a-f]{18})',query)
                if person:
                    import player84
                    if not g.roanuz_public71(c,p,t):return
                    import profiles83
                    profiles83.viewed(mid,t)
                    return player84.shared86(c,s,mid,person[1],t,g._shared)
                curve=re.fullmatch(r'curve87=1&at=([0-9a-f]{64})',query)
                if curve:
                    if not s.get('commentary'):return old
                    m=get(c,'fixture:'+mid)
                    if not m or r.bound(s,m['received'])<=t or m['start']<t-7*86400:return old
                    if mx.identity(m)!=curve[1]:return dict(expired69=True)
                    publication=get(c,'complete:'+m['mid'])
                    if not publication:return dict(hold87='Waiting for a reconciled publication.')
                    end=min(r.bound(s,m['received']),p['until'],t+90)
                    packet=g._shared(('curve87',str(r.core.DATA),mid,s['saved'],curve[1],
                        publication),t,lambda:trajectory87(c,m,publication),5)
                    return dict(packet,curveUntil87=end,publication87=publication)
                chunk=re.fullmatch(r'notes69=([1-9][0-9]{0,3})&at=([0-9a-f]{64})',query)
                if not chunk or not s.get('commentary'):return old
                m=get(c,'fixture:'+mid)
                if not m or r.bound(s,m['received'])<=t or m['start']<t-7*86400:return old
                if mx.identity(m)!=chunk[2]:return dict(expired69=True)
                offset=int(chunk[1])
                return dict(rows69=mx.notes(c,m,s,t,offset),older69=offset+3<sum((p['legal']+5)//6 for p in m.get('periods',[])))
            marker=c.execute("select v_at from cg_ext_roanuz66 where id in (?,?) order by v_at desc",('view:'+mid,'fixture:'+mid)).fetchall()
            packet=g._shared(('rz66-page',str(r.core.DATA),mid,s['saved'],tuple(v[0] for v in marker),int(t)),t,
                lambda:detail(c,s,mid,t),1)
            if packet:
                import profiles83
                profiles83.viewed(mid,t)
                card=dict(packet['match'])
                if card.get('forecast') and card['forecast']['expires']<=t:card.pop('forecast')
                return dict(match=card)
            return old
        def load():
            cards={}
            for _,v,_,e,_ in listing(c,'fixture:'):
                if e<=t:continue
                row=score(v,t)
                # Index only the same confirmed XI names available on the public match page.
                if v.get('xi'):
                    names=[v['people'][p]['name'] for side in v['xi'] for p in side if p in v.get('people',{})]
                    if s.get('forecast') and s.get('transfer') and g.roanuz_public71(c,p,t):
                        alias=get(c,'aliases82:'+v['mid'],{})
                        if alias.get('scope')==mx.cohort(v) and alias.get('until',0)>t:
                            for side in v['xi']:
                                for pid in side:names.extend(alias['by'].get(r.digest(['rz',pid])[:18],[]))
                    row['_xi80']=tuple(names)
                if row.get('status')=='Upcoming' or row.get('freshUntil',0)>t and not row.get('pause'):
                    win=mx.home(c,v,s,t)
                    if win:row['outlook69']=win
                cards[v['id']]=row
            return cards
        items=g._shared(('rz66',str(r.core.DATA),s['saved'],bool(s.get('forecast')),g.roanuz_public71(c,p,t),int(t)),t,load,1)
        if not items:return old
        # Merge current snapshots before pagination, never publish held provider fields.
        pool={}
        if p.get('fixtures') and 'sportmonks' in p.get('sources34',[]):
            cfg=g._source(c,t)
            pool=g._shared(('rz66-sm',str(r.core.DATA),p.get('primary'),bool(p.get('scores')),bool(p.get('history')),
                tuple(sorted(p['sources34'])),(cfg or {}).get('pin'),int(t)),t,
                lambda:g._fixtures(c,cfg,p.get('scores') is True,p.get('history') is True,tuple(sorted(p['sources34']))),1).copy()
        seen={g._signature(v):k for k,v in pool.items() if g._signature(v)}
        for k,v in items.items():
            if k in pool:continue
            twin=seen.get(g._signature(v))
            if twin:
                original=pool[twin]
                if original['status']=='Completed' and v['status']!='Completed':continue
                if v['status']=='Upcoming' and original['status']!='Upcoming':continue
                if original.get('periods') and not v['periods']:continue
                if original.get('periods') and v['status']=='Live' and v.get('freshUntil',0)<=t and original.get('freshUntil',0)>t:continue
                del pool[twin];seen.pop(g._signature(v),None)
            pool[k]=v
        return g._select(pool,query,True,t)
def model(m,seq,revision,c=None,s=None):
    import core,review17,forecast34,oversight,six29
    last=ev.rows(m,seq)[-1];bb=last.pop('balls')
    trace={};mark=time.perf_counter()
    model_row=cx.outcome_inputs(m,last)
    result,probe=review17.run(model_row,bb,True,trace)
    if not result:return dict(held=trace.get('hold') or 'Outside model support',trace=trace)
    a,b=result;now=time.time()
    cur=m['periods'][-1];bank=0;legal=cur['legal'];left=6*m['overs'][0]-legal
    for e in reversed(bb):
        if e['legal']:
            if legal==cur['legal']-cur['legal']%6:break
            legal-=1
        bank+=e['runs']
    rows=dict(a['expanded']['horizons'])
    for k,row in b['horizons'].items():
        if row.get('status')=='Enabled' and oversight.check_row(k,row,cur['runs'],last['target']):rows[k]=row
    stamp=digest([revision,core.MODEL,a['wicket_method'],a['expanded']['version']])
    state=dict(id=revision,innings=last['number'],format=m['format'],batting=last['team'],teams=m['teams'],score=cur['runs'],
        wickets=cur['wickets'],current=bank,remaining=left,legal=cur['legal'],unit=6,target=last['target'])
    doc=dict(state=state,rows=rows,generated_at=now,published=now,expires=min(now+65,m['received']+75),
        forecast_id=stamp,cutoff=m['received'],match=cx.restore(m,a.get('match')),version=review17.VERSION,
        joint=dict(wicket=a['probs']['wicket']),proof=dict(model=dict(version=core.MODEL),selected=dict(method=a['wicket_method'])))
    visitor=forecast34.targets(doc,len(bb))
    visitor['reference52']=revision
    if last['target'] and visitor.get('win'):
        import reliability78
        if reliability78.sensitivity(model_row,bb,visitor['win']):visitor['sensitivity78']=True
    effect=(a.get('match') or {}).get('venue76')
    if visitor.get('win') and not last['target'] and effect and effect.get('team')==model_row.get('team'):
        visitor['venue76']=dict(team=last['team'],points=effect['points'])
    alert=(doc.get('match') or {}).get('sensitivity72')
    if visitor.get('win') and not last['target'] and alert in ('split','wide'):visitor['sensitivity72']=alert
    research=cx.shadow72(model_row,bb,cur,rows.get('chase') or {})
    # Research uses the same accepted prefix as the published forecast. Never substitute for a held win.
    pattern=None
    if c is not None and s and s.get('forecast') and s.get('transfer') and last.get('target'):
        try:
            import league76
            facts=get(c,'facts69:'+m['mid'],{})
            p=facts.get('pattern76')
            if p and facts.get('scope')==mx.cohort(m) and facts.get('until',0)>now and p['before']<=min(r.day(now),r.day(m['start'])):
                pattern=league76.shadow(p,visitor)
        except (KeyError,ValueError,TypeError,ArithmeticError,sqlite3.Error):pass
    votes=[{k:v.get(k) for k in ('name','wicket','weight','version')} for v in a['engines']]
    for vote in votes:vote['version']=vote.get('version') or core.MODEL
    try:
        sixth=six29.forecast(last,bb,revision,True)
        if sixth.get('probabilities'):
            votes.append(dict(name='Sixth Sense',wicket=sixth['probabilities'][5],weight=0,version=sixth['version']))
        elif not sixth and c is not None and not (core.DATA/'six29.db').exists():
            import sense72
            sixth=sense72.estimate(c,s,last,bb,time.time())
            if 'wicket' in sixth:votes.append(dict(sixth,name='Sixth Sense'))
        elif not sixth:sixth=dict(held='No eligible local cohort or model policy hold')
    except Exception as exc:sixth=dict(held=type(exc).__name__)
    # A private, per-issue numerical receipt. Never recompute per guest or
    # mistake a wicket voter's name for the ridge and cohort horizon models.
    proof={}
    for group in (a['expanded'],b):
        for name,row in group['horizons'].items():
            if name not in ('ball','current','next','2','3','5','6','10','12','15','innings','chase'):continue
            alpha=row.get('prior_weight',0.)
            proof[name]=dict(model=group.get('version'),names=group.get('names'),status=row.get('status'),
                values=row.get('candidates'),output=row.get('value'),reason=row.get('reason'),prior=alpha,
                weights=[(1-alpha)*w for w in row.get('weights') or []])
    if not last['target']:
        prob=doc.get('match') or {}
        proof['first']={k:prob.get(k)for k in ('method','version','win1','win2','tie','status','reason')}
    return dict(horizons80=proof,view=visitor,generated79=doc['generated_at'],shadow72=research,pattern76=pattern,feature='rz-prefix-66',version=core.MODEL,votes=votes,method=a['wicket_method'],us=trace.get('us'),
        sixth=(sixth or {}).get('held') or ('Shadow' if len(votes)>5 else 'Unavailable'),
        elapsedMs=(time.perf_counter()-mark)*1000)
def record(c,s,m,seq,rev,t):
    mid=m['mid'];k='pending:'+mid;pending=get(c,k)
    if not pending or pending['rev']==rev:return
    bb=seq.get(pending['inn'],[]);n=pending['n']
    if len(bb)==n and digest(bb)==pending['prefix']:return
    remove(c,k)
    if len(bb)<=n or digest(bb[:n])!=pending['prefix']:
        add(c,'withdrawn');return
    e=bb[n];p=get(c,'audit:'+pending['rev'])
    if not p:return
    # An entry clock is not an independent occurrence clock, even when it follows publication.
    if not get(c,'targetIndex72'):
        for _,v,_,end,_ in listing(c,'result:'):
            if end>t:put(c,'target72:'+digest([v['mid'],v['innings'],v['delivery']]),True,end)
        put(c,'targetIndex72',True)
    index='target72:'+digest([mid,pending['inn'],e['id']])
    if get(c,index):
        add(c,'duplicateTargets');return
    item=dict(mid=mid,format=m['format'],innings=pending['inn'],attempt=n+1,model=p.get('version'),published=p['published'],target='next attempt',delivery=e['id'],hash=digest(e),revision=pending['rev'],received=t,entry=e['entry'],wicket=e['wicket'],
              runs=e['runs'],timing='Unverified',independent=False,excluded=True)
    if e['entry']<=p['published']:item['reason']='Late publication or ambiguous provider clock'
    else:item['reason']='No independent occurrence timestamp'
    import reliability78
    item.update(occurred=None,providerUpdated=e.get('updated'),comparison=reliability78.timing(item))
    cx.link80(c,item,t)
    put(c,index,True,r.bound(s,t))
    put(c,'result:'+pending['rev'],item,r.bound(s,t));add(c,'unverifiedOutcomes')
    from rz_collector66 import bundle
    bundle(c,s,'evaluation',dict(prediction=p,outcome=item),t,mid)
def pair_line(m,bb):
    # The caller reconciles the complete innings before this projection.
    events=[b for b in bb if b['batter']==m['striker'] and b['bowler']==m['bowler']]
    return dict(runs=sum(b['bat'] for b in events),legal=sum(int(b['legal']) for b in events),
        dots=sum(b['legal'] and b['runs']==0 for b in events),attempts=len(events),
        boundaries=sum(int(b.get('boundary',False)) for b in events))
def infer(c,mid):
    t=time.time();s=r.scope(c);m=get(c,'summary:'+mid)
    rev=get(c,'complete:'+mid)
    if not m or not rev or not r.allowed(s,t):
        with r.LOCK,c:
            c.execute('begin immediate')
            if get(c,'complete:'+mid)==rev:remove(c,'infer:'+mid)
        return
    seq=ev.reconcile(m,[p for _,p,*_ in listing(c,'over:'+mid+':')])
    check(rev==digest([m['revision'],seq]))
    with c:record(c,s,m,seq,rev,t)
    response=None;data={};published=get(c,'audit:'+rev)
    if ev.live_ready(m,seq) and t<m['received']+75:
        inn=m['current'];bb=seq[inn];cur=m['periods'][-1]
        a,b,z=[m['people'][m[k]]['name'] for k in ('striker','bowler','partner')]
        x=dict(striker=a,bowler=b,non_striker=z,revision=rev,innings=len(seq),legal=cur['legal'],unit=6,stand=None,
            remaining=m['overs'][0]*6-cur['legal'],score=cur['runs'],wickets=cur['wickets'],attempt=len(bb),
            rate=round(cur['runs']*6/cur['legal'],2) if cur['legal'] else None)
        last=bb[-1]
        delivery={k:last[k] for k in ('wicket','runs','extras','wide','noball')}
        delivery.update(batter=m['people'][last['batter']]['name'],bowler=m['people'][last['bowler']]['name'])
        data=dict(crease64=x,last52=dict(delivery,attempt=len(bb),legalCount=cur['legal']),revision52=rev)
        if s.get('display') and s.get('commentary'):data['pairNow']=pair_line(m,bb)
        pair=get(c,'duel:'+mid)
        if pair and pair['keys']==[m['striker'],m['bowler']] and pair['start']==m['start']:data['duel64']=pair['duel']
        if not published:
            try:response=model(m,seq,rev,c,s)
            except Exception as exc:response=dict(held=type(exc).__name__)
    with r.LOCK,c:
        c.execute('begin immediate')
        if rev!=get(c,'complete:'+mid) or s!=r.scope(c) or m['revision']!=get(c,'summary:'+mid,{}).get('revision'):return
        if (s.get('forecast') and m['status']=='Live' and m.get('phase')=='in_play'
                and m.get('current') in seq and time.time()<m['received']+75):
            try:
                flow=mx.league76.live_flow(m,seq[m['current']],rev)
                if flow:data.update(flow81=flow,revision52=rev)
            except (TypeError,ValueError,KeyError,IndexError,ArithmeticError):
                pass
        now=time.time();out=dict(data=data,rev=rev,summary=m['revision'],
            withheldRoles=unconfirmed_roles(m,seq.get(m.get('current'),[])))
        if published and data.get('crease64') and published['view']['expires']>now and s.get('forecast') and r.allowed(s,now):
            # Returning to an identical revision may reuse its original still-valid view only.
            out['forecast']=published['view']
        if response and response.get('view') and response['view']['expires']>now and r.allowed(s,now):
            visitor=out['forecast']=response['view']
            visitor['published']=now;visitor['expires']=min(visitor['expires'],s['end'] or visitor['expires'])
            context=dict(rev=rev,inn=inn,n=len(bb),prefix=digest(bb))
            put(c,'audit:'+rev,dict(response,**context,published=now,source='Roanuz',mid=mid,
                receipt79=evidence.issue(m,out['withheldRoles']),scoreRevision=m['revision'],cutoff=m['received'],lastDelivery=m.get('last'),gender=m['gender'],
                format=m['format'],timing='not independently verified',state=dict(runs=cur['runs'],wickets=cur['wickets'],
                legal=cur['legal'],target=m.get('target'),remaining=x['remaining'],ordinal=len(seq))),r.bound(s,now))
            # Export the original issue independently of settlement. Never reconstruct a missing prediction.
            if s.get('transfer') and s.get('forecast'):
                from rz_collector66 import bundle
                bundle(c,s,'issue71',get(c,'audit:'+rev),now,mid)
            # A second scorecard revision before the next attempt must not replace the
            # first published estimate when both were based on the same delivery prefix.
            prior=get(c,'pending:'+mid,{})
            if any(prior.get(key)!=context[key] for key in ('inn','n','prefix')):
                put(c,'pending:'+mid,context,r.bound(s,now))
            put(c,'publication69:'+mid+':'+rev,dict(context,format=m['format'],model=response['version'],published=now,
                observed=m['received'],horizons=[k for k in ('win','runs','wicket','over','windows','inningsTotal') if k in visitor],
                outcome='regulation incl tie' if len(seq)==1 else 'reach target in regulation'),r.bound(s,now))
            add(c,'forecasts');r.state(c,lastInference=now,inferenceMs=response['elapsedMs'],sixth=response['sixth'],model=response['version'])
        elif response:r.state(c,inferenceHold=response.get('held') or 'Stale state')
        if s.get('forecast') and m['format'] in ('T20','ODI','Test'):
            reason=evidence.gap(m,seq,now,(response or {}).get('held'))
            cx.account(c,m,seq,now,s,rev,out.get('forecast'),reason)
        put(c,'view:'+m['id'],out,r.bound(s,now));remove(c,'infer:'+mid)
def run(stop):
    while not stop.is_set():
        delay=1
        r.INFERENCE_DUE80.clear()
        try:
            with contextlib.closing(r.nowdb()) as c:
                row=c.execute("select id from cg_ext_roanuz66 where id glob 'infer:*' order by v_at limit 1").fetchone()
                if not row:
                    job=c.execute("select id from cg_ext_roanuz66 where id glob 'pre69:*' and v_end>? order by v_at limit 1",(time.time(),)).fetchone()
                    if job:mx.precompute(c,job[0]);delay=.1
                if row:
                    expected=get(c,row[0])
                    try:infer(c,row[0][6:]);delay=.05
                    except (ValueError,KeyError,TypeError,IndexError) as exc:
                        # A newer delivery can arrive while the failed worker was running.
                        # Never drop its pending publication when clearing an older job.
                        with r.LOCK,c:
                            c.execute('begin immediate')
                            if get(c,row[0])==expected:
                                remove(c,row[0])
                                if expected and expected.get('rev'):
                                    from time import time as clock80
                                    now=clock80();scope=r.scope(c)
                                    if scope and r.allowed(scope,now):
                                        put(c,'withheld71:'+expected['rev'],dict(mid=row[0][6:],observed=now,
                                            reason='Worker failure: '+type(exc).__name__),r.bound(scope,now))
                            r.state(c,inferenceHold=type(exc).__name__);add(c,'invalidInputs')
                elif not r.scope(c):delay=10
        except Exception:delay=5
        if delay==1:
            if r.INFERENCE_DUE80.wait(1):stop.wait(.04)
        else:stop.wait(delay)
