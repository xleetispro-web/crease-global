"""Read-only public projection. No user identity, unlock writes, raw provider records or internal evidence."""
from html import escape
import collections,hashlib,json,re,sqlite3,threading,time
from urllib.parse import parse_qs
import beta23,core,discovery,forecast34,major_http,major_live,major_match,public20,situation_state

def text(v):return escape(str(v if v is not None else '')[:180])

def outlook(review):
    parts=[]
    wicket=(review.get('joint') or {}).get('wicket')
    if type(wicket) in (float,int) and 0<=wicket<=1:
        parts.append('Next delivery wicket probability %.1f%%'%(100*wicket))
    for k,label in [('next','Next over'),('5','Next five overs'),('innings','Innings')]:
        v=review.get('rows',{}).get(k,{}).get('value')
        if type(v) in (float,int) and 0<=v<=2000:parts.append(label+' · %.1f runs'%v)
    return '<p>Experimental forecast · no independent accuracy claim</p>'+'<br>'.join(parts) if parts else ''

def local_view(gateway,env,respond):
    """A loopback browser can read the existing guest publication, never the owner projection."""
    import hosting44
    if (env.get('crease.private') is not True or env.get('crease.external') or
        env.get('REMOTE_ADDR')!='127.0.0.1' or env.get('crease.ip')!='127.0.0.1'):
        return respond('403 Forbidden',{})
    p=hosting44.read()['policy']
    hosting44.validate(p)
    import viewer_edge34
    if viewer_edge34.mode(p) and not viewer_edge34.ticket(gateway,p):
        return respond('503 Service Unavailable',{})
    if viewer_edge34.mode(p):p=dict(p,sources34=viewer_edge34.sources(p))
    if (p['online'] and p['guests'] and not p['maintenance'] and time.time()<p['until']
        and hosting44.verified(p) and hosting44.key(p)==hosting44.RUNNING
        and p['primary']==gateway.beta_host):
        return page(dict(env,**{'crease.site':p}),respond)
    if env['PATH_INFO']!='/':return respond('404 Not Found',{})
    return directory(None,respond,local=True)

def directory(host,respond,local=False):
    """No guest grant. Show at most the titles already approved for the public sitemap."""
    import portal40
    routes={}
    if host and not local:
        with core.db() as c:
            o=portal40.get(c,'seo',portal40.DEFAULT)
            if o['index'] and o['canonical']=='https://'+host:routes=portal40.permitted(c,o)
    content=''
    for section in ('Live','Upcoming','Results'):
        content+='<h2>'+section+'</h2>'
        items=[(url,title) for url,(title,group) in routes.items() if group==section and re.fullmatch('/match/[0-9]+',url)]
        content+=''.join('<article><a href="'+url+'">'+text(title)+'</a></article>' for url,title in items[:20]) or '<p>No fixtures shared.</p>'
    return render(content,respond,local)

def legacy(env,respond):
    p=env['crease.site']
    if not p['online'] or p['maintenance'] or not p['guests'] or time.time()>=p['until']:
        return respond('503 Service Unavailable',{})
    with core.db() as c:policy=beta23.policy(c)
    path=env['PATH_INFO']
    content=''
    sections=['Live','Upcoming']+(['Completed'] if p['history'] else [])
    if path=='/':
        if policy['live'] and p['fixtures']:
            for section in sections:
                content+='<h2>'+('Results' if section=='Completed' else section)+'</h2>'
                data=public20.beta(dict(action='matchCentre',filter=section,page=1,fixture=0),live=True)['major']
                if not data.get('enabled') or data.get('status')!='Connected' or not data.get('rows'):
                    content+='<p>No available fixtures.</p>'
                    continue
                for item in data['rows']:
                    title=text(item.get('title'))
                    if p['forecasts'] and policy['experimental'] and section=='Live':
                        title='<a href="/guest/live/'+str(int(item['id']))+'">'+title+'</a>'
                    content+='<article><b>'+title+'</b>'
                    if p['scores']:content+='<p>'+text(item.get('score'))+' '+text(item.get('result'))+'</p>'
                    content+='</article>'
        if p['research'] and p['history'] and policy['experimental']:
            content+='<h2>Historical research</h2>'
            for sample in ('early','late'):
                r=public20.beta(dict(action='reviewCase',sample=sample),experimental=True).get('review')
                if r:content+='<article>Archive replay · '+text(sample)+'<br>'+outlook(r)+'</article>'
        if not content:content='<p>No material cleared for public viewing.</p>'
    elif (m:=re.fullmatch('/guest/live/([1-9][0-9]{0,14})',path)) and p['forecasts'] and p['fixtures'] and policy['experimental'] and policy['live']:
        # A separate, expiring guest publication permission permits this small forecast projection only.
        data=public20.beta(dict(action='matchCentre',filter='Live',page=1,fixture=int(m[1])),
                           live=True,experimental=True,guest=p)
        if data.get('projection'):
            content='<article><h2>'+text(data['title'])+'</h2>'+data['projection']+'</article>'
        else:content='<p>No fresh forecast available.</p>'
    else:return respond('404 Not Found',{})
    return render(content,respond,env.get('crease.private') is True)

# Site scopes are checked before and after loading. The cache holds only guest fields.
# A new score, cursor or publication changes the detail key even within the short cache lifetime.
_CACHE=collections.OrderedDict()
_LOCK=threading.RLock()
_ID=r'(?:[1-9][0-9]{0,15}|s[a-f0-9]{20}|c(?:[1-9][0-9]{0,14}|wi_[0-9]{6})|w[a-f0-9]{12})'
_PAGE=12
_PHASES=('Live','Upcoming','Completed')
_PAUSES={'innings_break','rain interrupted','rain_interrupted','innings break','innings interval','tea','tea break','lunch','lunch break','rain','rain delay','interrupted',
         'stumps','drinks','dinner','break','suspended','delayed','bad light','rain interruption'}
def permitted(p,now):
    return (all(p.get(k) is True for k in ('online','guests')) and p.get('maintenance') is False
            and type(p.get('until')) in (int,float) and now<p['until'])

_STRIPES=tuple(threading.RLock() for _ in range(32))
def _shared(key,now,load,ttl):
    import gateway52
    with _LOCK:
        item=_CACHE.get(key)
        if item and item[0]<=now<item[1]:gateway52.count('projectionHit');return item[2]
    # Single flight per stripe. Slow cold archive reads must not block all live snapshots.
    import health47
    stripe=_STRIPES[hash(key)%len(_STRIPES)]
    with health47.timing('Projection wait'):
        stripe.acquire()
    try:
        with _LOCK:
            item=_CACHE.get(key)
            if item and item[0]<=now<item[1]:gateway52.count('projectionHit');return item[2]
        gateway52.count('projectionMiss')
        began=time.monotonic()
        try:data=load()
        finally:health47.cold(began)
        if data is not None:
            with _LOCK:
                if key not in _CACHE or _CACHE[key][0]<=now:
                    _CACHE[key]=(now,now+ttl,data)
                    _CACHE.move_to_end(key)
                if len(_CACHE)>128:_CACHE.popitem(last=False)
        return data
    finally:stripe.release()

def _source(c,now):
    cfg=major_live._ctl(c)
    # A stopped or re-keyed account cannot confer a new right to show an earlier cache.
    if (not cfg or not cfg.get('pin') or cfg['pin']!=major_http.pin(core.DATA)
        or now>=min(cfg['until'],major_http.deadline())):return None
    return cfg

def _display_phase(f):
    status=(f.get('provider_status') or '').casefold()
    return {'postp.':'Postponed','postponed':'Postponed','cancl.':'Cancelled','cancl':'Cancelled',
            'cancelled':'Cancelled','canceled':'Cancelled','nr':'No result','n/r':'No result','no_result':'No result',
            'no result':'No result','no result.':'No result','no-result':'No result',
            'abandoned':'Abandoned','aban.':'Abandoned','abandon':'Abandoned','tied':'Tie','tie':'Tie'}.get(status)

def _card(f,scores):
    card=public20.fields(f,'title format league gender venue start status received')
    card.update(id=str(f['id']),teams=public20.lines(f.get('teams'))[:2])
    phase=(f.get('provider_status') or '').lower()
    label=_display_phase(f)
    if label and (scores or label in ('Cancelled','Postponed')):
        card['displayStatus']=label
    if label=='Postponed':card['status']='Upcoming'
    if label=='Cancelled':card['status']='Completed'
    if phase in _PAUSES or re.fullmatch(r'(stumps?|lunch|tea|rain) day [1-6]',phase):
        card['pause']=phase.capitalize()
    if scores:
        card.update(public20.fields(f,'toss'))
        if card['status']=='Completed' and (f.get('changed') or f.get('gaps') or not (label or f.get('result')) or (f.get('consistent') is False and not label)):
            card['awaiting50']=True
            card['displayStatus']='Result awaiting verification'
        if f['status']!='Upcoming':
            card.update(public20.fields(f,'innings batting_team stamp'))
            card['periods']=public20.rows(f.get('periods'),'innings team runs wickets overs')[:4]
            if f['status']=='Completed' and not card.get('awaiting50'):card.update(public20.fields(f,'result'))
    return card

def _signature(f):
    # Cross-source deduplication needs two unambiguous teams, start, ground, format and division.
    # Merely matching names or dates is insufficient, particularly for double-headers.
    names=sorted(v.casefold().strip() for v in f['teams'])
    venue=(f.get('venue') or '').casefold().strip()
    gender=f.get('gender')
    if gender=='female':names=sorted(re.sub(r' (?:women|w)$','',n) for n in names)
    if venue=='senwes sport park':venue='senwes park'
    if gender=='Unknown' and f.get('league')=='Super Smash' and venue and set(names)<={'auckland aces','canterbury kings','central stags','otago volts','wellington firebirds','northern brave'}:
        gender='male'
    values=[*names,venue,f.get('format'),gender]
    if (len(names)==2 and f.get('start') and all(v and v.casefold() not in
            ('unknown','tbd','unconfirmed','to be announced') for v in values)):
        return (f['start'],*(v.casefold().strip() for v in values))

def _fixtures(c,cfg,scores,history,sources):
    cards={}
    seen=set()
    if cfg:
        for key,status,raw in c.execute("select id,status,summary from major_fixtures where status in ('Live','Upcoming','Completed','Other')"):
            if status=='Completed' and not history:continue
            try:
                f=json.loads(raw)
                if f['id']!=key or f['status']!=status:continue
                if status=='Other' and _display_phase(f) not in ('Cancelled','Postponed'):continue
                item=_card(f,scores)
                signature=_signature(item)
                if signature:seen.add(signature)
                cards[str(key)]=item
            except (ValueError,KeyError,TypeError,AttributeError):continue
    # discovery.read revalidates the source-specific configuration, key binding and cache age.
    # Only the attested site fixture scope publishes schedule facts. No score rights are inferred.
    allowed={discovery.DISPLAY[k] for k in sources if k in discovery.DISPLAY}
    for row in discovery.read(core.DATA):
        if row['source'] not in allowed:continue
        if row['source']=='Sportmonks' and row['provider_id'] in cards:continue
        key='s'+hashlib.sha256((row['source']+'|'+row['provider_id']).encode()).hexdigest()[:20]
        item=dict(id=key,title=row['name'],teams=row['name'].split(' vs ',1),format=row['format'],
                  gender=row['gender'],venue=row['venue'],league=row['competition'],start=row['start'],
                  received=row['synced_at'],status='Upcoming',scheduleOnly=True)
        signature=_signature(item)
        if signature and signature in seen:continue
        if signature:seen.add(signature)
        cards[key]=item
    return cards

_TEAM80={'ind':'india','rsa':'south africa','sa':'south africa','aus':'australia',
    'eng':'england','pak':'pakistan','wi':'west indies','nz':'new zealand','sl':'sri lanka',
    'ban':'bangladesh','afg':'afghanistan','ina':'indonesia','phl':'philippines',
    'str':'adelaide strikers','sta':'melbourne stars','ren':'melbourne renegades',
    'sco':'perth scorchers','hea':'brisbane heat','hur':'hobart hurricanes',
    'six':'sydney sixers','thu':'sydney thunder'}
def _matches80(card,query):
    def words(name):
        return ' '.join(re.findall(r'[^\W_]+',name.casefold()))
    q=words(query)
    if not q:return False
    if q.endswith(' s') and q[:-2].endswith(('women','men')):q=q[:-2]
    gender=card.get('gender')
    labels={'women':'female','w':'female','womens':'female','men':'male','mens':'male'}
    pieces=q.split()
    if pieces[-1] in labels:
        if gender!=labels[pieces[-1]]:return False
        q=' '.join(pieces[:-1])
        if not q:return True
    elif q.endswith('w') and q[:-1] in _TEAM80:
        if gender!='female':return False
        q=q[:-1]
    if q in _TEAM80:
        return any(words(name) in (_TEAM80[q],_TEAM80[q]+' women',_TEAM80[q]+' men') for name in card['teams'])
    return (any(q in words(name) for name in card['teams']) or
            len(q)>=3 and any(q in words(str(card.get(k) or '')) for k in ('league','title','id')) or
            len(q)>=3 and any(q in words(name) for name in card.get('_xi80',())))

def competition87(r):
    if r.get('scope50') in ('Leagues','Domestic','International'):return r['scope50']
    label=r.get('league') or ''
    if re.search(r'\binternational\b|world cup|\btour of\b|\bt20i\b',label,re.I) or r.get('format') in ('T20I','Test','ODI'):return 'International'
    if re.search(r'\bleague\b|big bash|\b(ipl|wpl|psl|bbl|wbbl|cpl)\b',label,re.I):return 'Leagues'
    if re.search(r'\bdomestic\b|ranji|county|sheffield|vijay hazare|mushtaq',label,re.I):return 'Domestic'
    return ''
def _select(cards,query,history,now):
    if len(query)>512:raise ValueError()
    q=parse_qs(query,max_num_fields=10,strict_parsing=True)
    if set(q)-{'team','format','Live','Upcoming','Completed','division','league','days','zone','scope'} or any(len(v)!=1 or len(v[0])>100 for v in q.values()):
        raise ValueError()
    team=q.get('team',[''])[0].strip().casefold()
    scope=q.get('scope',[''])[0]
    if scope not in ('','International','Leagues','Domestic'):raise ValueError()
    fmt=q.get('format',[''])[0]
    league=q.get('league',[''])[0]
    category=q.get('division',[''])[0]
    if category not in ('','male','female'):raise ValueError()
    items=[r for r in cards.values() if not r.get('scheduleOnly') or r['start']>now]
    formats=sorted(set(r['format'] for r in items if r.get('format')))
    leagues=sorted({r['league'] for r in items if r.get('league') and len(r['league'])<=100})
    items=[r for r in items if (not league or league==r.get('league')) and (not category or category==r.get('gender'))]
    span=q.get('days',[''])[0]
    if span not in ('','today','tomorrow','7','30'):raise ValueError()
    if span:
        # Browser Intl uses the signed-in IANA preference, including DST and half-hour zones.
        bounds=q.get('zone',[''])[0]
        if not re.fullmatch(r'[0-9]{10}:[0-9]{10}',bounds):raise ValueError()
        lo,hi=map(int,bounds.split(':'))
        days=int(span) if span.isdigit() else 1
        if not (abs(lo-now)<2*86400 and abs(hi-lo-days*86400)<=10800):raise ValueError()
        items=[r for r in items if r['status']!='Upcoming' or (r.get('start') and lo<=r['start']<hi)]
    sections={}
    for phase in _PHASES:
        if phase=='Completed' and not history:continue
        page=q.get(phase,['1'])[0]
        if not re.fullmatch('[1-9][0-9]{0,5}',page):raise ValueError()
        filtered=[r for r in items if r['status']==phase and (not fmt or r.get('format')==fmt)
                  and (not scope or competition87(r)==scope) and (not team or _matches80(r,team))]
        def order(r):
            start=r.get('start') or 0
            # A toss or near start must reach page one even during a full league season.
            near=phase=='Upcoming' and now-3*3600<=start<=now+6*3600
            return (not near,abs(start-now) if near else 0,
                    r.get('priority78',4) if phase!='Completed' else 0,
                    int(phase=='Live' and r.get('format') not in ('T20','ODI','T20I')),
                    -start if phase=='Completed' else start,r['id'])
        filtered.sort(key=order)
        count=len(filtered)
        pages=max(1,(count+_PAGE-1)//_PAGE)
        page=min(int(page),pages)
        sections[phase]=dict(count=count,page=page,pages=pages,items=[{k:v for k,v in item.items() if k!='_xi80'} for item in filtered[(page-1)*_PAGE:page*_PAGE]])
    return dict(sections=sections,formats=formats,leagues=leagues)

def _detail(c,key,status,scores,forecasts,active,now,history=False):
    row=c.execute('select coalesce(detail,summary) from major_fixtures where id=?',(key,)).fetchone()
    if not row:return
    f=json.loads(row[0])
    if f.get('status')!=status or f.get('id')!=key:return
    import match_weather49
    result=match_weather49.attach(c,_card(f,scores),now,f)
    if scores:
        import match60
        result['team60']=match60.roster(f)
        result['_snapshot60']=match60.stamp(f)
    if scores and status=='Live':
        import gateway52
        gateway52.decorate(result,f)
    if scores and f.get('xi_confirmed') is True:
        result['lineup']=public20.rows([x for x in f.get('lineup',[]) if x.get('substitute') is False],'team player')[:22]
    if status in ('Upcoming','Other'):return result
    if scores:
        result['deliveries']=public20.delivery_lines(f)
        if f.get('consistent') and not f.get('changed') and result['deliveries']:
            result['lastOver']=forecast34.current_attempts(f['events'],f.get('legal'),5 if str(f.get('format','')).lower()=='hundred' else 6)
            if status=='Live' and active and not (result.get('pause') or f.get('gaps') or f.get('super_over') or f.get('revised')) and f.get('delivery_ids') and len(f['events'])==len(f['delivery_ids']):
                event=f['events'][-1]
                ids=f['delivery_ids']
                code=lambda group:hashlib.sha256(json.dumps(group,separators=(',',':')).encode()).hexdigest()[:20]
                seq=lambda n:code([f['id'],f.get('innings'),ids[:n],[[b.get(k) for k in ('bat','runs','wicket','legal')] for b in f['events'][:n]]])
                result['event50']=dict(prefix=seq(-1),id=seq(len(ids)),n=len(ids),kind='wicket' if event.get('wicket') else 'boundary' if event.get('bat') in (4,6) else 'delivery',bat=event.get('bat'))
        result['batting']=public20.rows(f.get('batting'),'innings team player runs balls fours sixes')[:48]
        result['bowling']=public20.rows(f.get('bowling'),'innings team player overs runs wickets')[:48]
        # A scoreboard can be more recent than an incomplete or corrected delivery prefix.
        state=situation_state.capture(dict(f,events=[],lineup=[]))
        result['equation']=public20.fields(state,'remaining required target lead')
        result['revised']=state['rules']['revised']
        if result['revised']:
            import chase48
            result['equation']=chase48.read(f) or dict(status='Awaiting revised terms')
            if not active or result.get('pause'):
                result['equation'].pop('rate',None)
                result['equation'].pop('windows',None)
    if status!='Live':return result
    if not forecasts:
        result['reason']='Live forecasts are unavailable for this fixture.'
    elif not active:
        result['reason']='Feed delayed. Waiting for a new score update.'
    elif result.get('pause'):
        result['reason']='Play is paused. Forecasts will resume after the next confirmed delivery.'
    elif f.get('revised') or f.get('rpc_target') or f.get('rpc_overs') or f.get('super_over'):
        result['reason']=('Super over probabilities are unavailable.' if f.get('super_over') else
                          'Official revision. Probabilities await validation for interrupted chases.')
    elif f.get('format') not in ('T20','ODI','List A','Hundred'):
        result['reason']='No validated live forecasts for this format.'
    elif not f.get('events'):
        result['reason']='Ball-by-ball coverage is unavailable for this match right now.'
    elif f.get('changed') or f.get('gaps') or not f.get('consistent'):
        result['reason']='Waiting for the delivery record and scoreboard to agree.'
    elif 'Innings complete' in f.get('diagnostics',[]):
        result['reason']='This innings has ended. Waiting for the match status to update.'
    elif not major_match.eligible(f,now):
        result['reason']='Waiting for a fresh, confirmed delivery.'
    else:
        forecast=forecast34.publication(c,f,now,history)
        if forecast:
            result['forecast']=dict(forecast,reference52=result['revision52'])
            result['lane52']='Forecast published'
        else:result['reason']='Waiting for a checked forecast for this exact score and delivery.'
    return result

from contextlib import contextmanager
_readers=threading.local()
class _ReadHandle:
    """Each public worker owns one handle. Release it when the worker exits."""
    def __init__(self,c):self.db=c
    def __del__(self):
        try:self.db.close()
        except Exception:pass
@contextmanager
def _reader():
    if not threading.current_thread().name.startswith('waitress'):
        with core.db() as c:yield c
        return
    # Only Waitress's fixed pool. Never leave a read transaction open across requests.
    path=core.DATA/'crease.db'
    st=path.stat();stamp=(path,st.st_dev,st.st_ino)
    handle=getattr(_readers,'handle',None)
    c=handle.db if handle else None
    if not c or stamp!=_readers.stamp:
        if c:c.close()
        c=sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=.6)
        c.row_factory=sqlite3.Row
        _readers.handle=_ReadHandle(c);_readers.stamp=stamp
    try:yield c
    finally:c.rollback()
def scheduled_match46(p,calendar,now):
    """Resolve a shared calendar URL only within an active provider publication.
    Use a unique exact team pair, format, division and start. Never promote by clock.
    """
    if not (p.get('fixtures') is True and p.get('scores') is True and
            'sportmonks' in p.get('sources34',()) and calendar.get('scheduleOnly') and
            calendar.get('start') and not calendar.get('dateOnly')):return
    norm=lambda values:sorted(s.strip().casefold() for s in values)
    teams=norm(calendar['teams'])
    if len(set(teams))!=2:return
    def matches(x):
        return (x.get('status') in ('Upcoming','Live') and str(x.get('id','')).isdigit()
            and x.get('start')==calendar['start'] and x.get('format')==calendar['format']
            and x.get('gender')==calendar['gender'] and norm(x.get('teams',()))==teams)
    with _reader() as c:
        c.execute('begin')
        cfg=_source(c,now)
        if not cfg or not cfg.get('enabled'):return
        hits=[str(i) for i,s in c.execute("select id,summary from major_fixtures where start=? and status in ('Upcoming','Live')",(calendar['start'],))
              if (f:=json.loads(s)).get('id')==i and matches(f)]
    if len(hits)!=1:return
    packet=read(p,hits[0],'',now)
    if packet and str(packet['match'].get('id'))==hits[0] and matches(packet['match']):return packet

def read(p,key,query,now):
    if key and query.startswith(('notes69=','player82=','curve87=')):
        import rz_live66
        return rz_live66.public(p,key,query,now,None)
    # Filtering a live calendar must use the same licensed source as its first page.
    # The archive remains an explicit opt-in. Check display policy before pagination.
    if not key and query and not query.startswith('archive=1'):
        import rz_live66
        try:
            packet=rz_live66.public(p,None,query,now,None)
        except (sqlite3.Error,KeyError,TypeError,ValueError,AttributeError,OSError):
            packet=None
        if packet is not None:return packet
        return _existing66(p,key,query,now)
    baseline=_existing66(p,key,query,now)
    try:
        import rz_live66
        return rz_live66.public(p,key,query,now,baseline)
    except (sqlite3.Error,KeyError,TypeError,ValueError,AttributeError,OSError):
        return baseline

def _existing66(p,key,query,now):
    """Bounded public projection. Never invoke the intake queue, inference, or owner intelligence."""
    import connections62
    p=connections62.effective(p,now=now)
    scores=p.get('scores') is True
    forecasts=scores and p.get('forecasts') is True
    history=p.get('history') is True
    if p.get('fixtures') is not True or (key and key[0] in ('c','w')) or query.startswith('archive=1&') or query=='archive=1':
        import open_results40 as publication
        if publication.permit(p):
            request='' if query=='archive=1' else query.removeprefix('archive=1&')
            # Keep fixture lists short-lived. Share archived detail for 15 seconds. Keep session state,
            # provider data and the final expiry/authority check out of the cache.
            if len(request)>512:raise ValueError()
            ttl=15 if key and key.startswith('c') and not request else 1
            bucket=('open44',str(core.DATA),key,request,int(now//ttl))
            packet=_shared(bucket,now,lambda:publication.read(key,request,now),ttl)
            if packet:
                if key and key.startswith('w') and not query and p.get('scores') is True:
                    try:
                        live=scheduled_match46(p,packet['match'],now)
                        if live:return live
                    except (sqlite3.Error,KeyError,TypeError,ValueError,AttributeError):
                        pass
                if key and key.startswith('w') and packet.get('match'):
                    import match60
                    item=packet['match']
                    import insight61
                    return dict(packet,match=insight61.attach(match60.attach(item,match60.stamp(item),now),now))
                return dict(packet)
            return
        if p.get('fixtures') is True:return
        return dict(unavailable=True)
    if key and key[0] in ('c','w'):return
    with _reader() as c:
        c.execute('pragma query_only=on')
        c.execute('pragma busy_timeout=600')
        c.execute('begin')
        sources=tuple(sorted(p['sources34']))
        cfg=_source(c,now) if 'sportmonks' in sources else None
        # A separate schedule or enrichment failure cannot cancel a recent, successful score sweep.
        active=bool(cfg and cfg['enabled'] and cfg['last_live'] and -2<=now-cfg['last_live']<90)
        scope=(str(core.DATA),scores,history,sources,(cfg or {}).get('pin'),p['until'])
        import gateway52
        settings=gateway52.policy(c)
        if not key or key.startswith('s'):
            generation=((cfg or {}).get('last_live'), c.execute(
                'select max(received),count(*) from major_fixtures').fetchone()[:]) if cfg else None
            cards=_shared(('list',scope,generation),now,lambda:_fixtures(c,cfg,scores,history,sources),3)
            if not key:
                if scores and cfg and cfg.get('enabled') and settings['fast'] and gateway52.tick(c):
                    cards=cards.copy()
                    for name, in c.execute("select id from cg_ext_style50 where id glob 'fast52:*' and v_stamp>?",(now-settings['fresh'],)):
                        token=name.split(':')[1]
                        fast=gateway52.preview(c,token,cfg,now)
                        if fast:cards[token]=fast
                return _select(cards,query,history,now)
            card=cards.get(key)
            if not card or card['start']<=now:return
        elif cfg and int(key)<2**53:
            k=int(key)
            if scores and settings['fast']:
                fast=gateway52.preview(c,k,cfg,now)
                if fast:return dict(match=fast)
            witness=c.execute("""select f.status,f.received,x.seq,x.eligible,p.issued,json_extract(f.summary,'$.detail_receipt'),json_extract(f.summary,'$.rpc_target'),
                 json_extract(f.summary,'$.rpc_overs'),json_extract(f.summary,'$.corrections'),
                 json_extract(f.summary,'$.provider_status'),json_extract(f.summary,'$.score')
                 from major_fixtures f left join sm_cursor x on x.fixture=f.id
                 left join sm_publication p on p.seq=x.seq where f.id=?""",(k,)).fetchone()
            if witness and witness[0]=='Other':
                item=_fixtures(c,cfg,scores,history,sources).get(key)
                if item and (history or item['status']!='Completed'):return dict(match=item)
                return
            if not witness or witness[0] not in _PHASES or (witness[0]=='Completed' and not history):return
            active=bool(active and not cfg.get('last_error') and (witness[0]!='Live' or
                major_match.witnessed(cfg['last_live'],witness[1],witness[5] if witness[3] else None,now)))
            version=until=None
            if history and forecasts and active:
                import transfer53
                try:version,until=transfer53.generation(now)
                except Exception:version='unavailable'
            ttl=min(settings['ttl'],max(0,until-now)) if until else settings['ttl']
            card=_shared((k,scope,forecasts,active,tuple(witness),version),now,
                         lambda:_detail(c,k,witness[0],scores,forecasts,active,now,history),ttl)
            if card and (card.get('forecast') or {}).get('pulse') and card['forecast']['pulse'].get('matrix53'):
                try:allowed=bool(version and version!='unavailable' and version==transfer53.generation(time.time())[0])
                except Exception:allowed=False
                if not allowed:
                    forecast=card['forecast'];pulse=forecast['pulse'].copy()
                    pulse.pop('matrix53',None)
                    card=dict(card,forecast=dict(forecast,pulse=pulse))
            if not card:return
        else:return
        card=card.copy()
        sig=card.pop('_snapshot60',None)
        # The open archive has a separate publication ticket. It never grants
        # provider history, model display, profile endpoints, transfer or training.
        if scores and sig:
            import match60,open_results40
            if open_results40.permit(p):card=match60.attach(card,sig,now)
        if scores and key and key.isdigit() and card.get('status') in ('Upcoming','Live'):
            import style50
            try:card['news50']=style50.reports(c,key,now)
            except (sqlite3.Error,TypeError,KeyError,ValueError):pass
        if card.get('weather49') and now>=card['weather49'].get('until',0):card.pop('weather49')
        if card.get('status')=='Live' and scores:
            card['freshUntil']=min(cfg['last_live']+settings['fresh'],card['received']+settings['fresh']) if active else 0
            if not active or card.get('pause'):
                card.pop('crease64',None)
                card.pop('duel64',None)
            if active and cfg.get('next_live') and now<cfg['next_live']:
                # Return a cadence, not an absolute wake-up shared by thousands of browsers.
                card['refreshAfter']=max(5,min(15,cfg['next_live']-cfg['last_live']))
            if card.get('forecast'):
                card['forecast']=dict(card['forecast'],expires=min(card['forecast']['expires'],card['freshUntil'],p['until']))
        if card.get('forecast') and card['forecast']['expires']<=time.time():
            card.pop('forecast')
            card['reason']='Feed delayed. Waiting for a new delivery.'
        pulse=(card.get('forecast') or {}).get('pulse') or {}
        if 'localPair54' in pulse:
            import open_results40
            if not history or not forecasts or not open_results40.permit(p):
                clean=pulse.copy()
                clean.pop('localPair54',None)
                card['forecast']=dict(card['forecast'],pulse=clean)
        if scores and key and key.isdigit():
            import insight61
            import open_results40
            if history or open_results40.permit(p):card=insight61.attach(card,now)
        return dict(match=card)

def guest_index(env,respond,p,path):
    # Guest permission never implies fixture indexing or publishing customer/private paths.
    import portal40
    host=p.get('primary','')
    allowed=False
    if host and host==env.get('HTTP_HOST') and re.fullmatch('[a-z0-9.-]+',host):
        with _reader() as c:
            seo=portal40.get(c,'seo',portal40.DEFAULT)
            allowed=seo.get('index') is True and seo.get('canonical')=='https://'+host
    env['crease.index']=allowed
    if path=='/':return
    if path=='/robots.txt':
        text='User-agent: *\nDisallow: /\n'
        if allowed:text+='Allow: /$\nSitemap: https://'+host+'/sitemap.xml\n'
        return respond('200 OK',text.encode(),'text/plain')
    entry='<url><loc>https://'+host+'/</loc></url>' if allowed else ''
    return respond('200 OK',('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'+entry+'</urlset>').encode(),'application/xml')

def roanuz_public71(c,p,t,*,member=False):
    """Anonymous forecast permission for this host, bound to the Roanuz project only."""
    import connections62,rz_live66
    ticket=connections62.ticket(p)
    legacy=ticket.get('connection62')
    # Keep private/customer-only audiences private. The Sportmonks project
    # deadline is not the Roanuz deadline. Never set global forecast flags.
    if legacy is not None:
        if not isinstance(legacy,dict) or legacy.get('host')!=p.get('primary'):return False
        if legacy.get('kind')!='public65' and not (member and legacy.get('kind')=='liveModel'):return False
    try:
        s=rz_live66.grant(c,p,t)
        return bool(p.get('primary') and s and s.get('forecast') is True and s.get('display') is True
                    and (not s.get('keep') or s['keep']>t))
    except (sqlite3.Error,ValueError,TypeError,AttributeError,KeyError,OSError):
        return False

def rz_id71(value):
    return bool(re.fullmatch(r'8[0-9]{14}',str(value)))

def rz_card71(card):
    return card.get('source66')=='Roanuz' and rz_id71(card.get('id'))

def filter_forecasts71(p,out,at):
    """Filter on exit, including mixed-source pages. Never mutate cached objects."""
    import connections62
    regular=not connections62.ticket(p).get('connection62') or connections62.public_forecasts(p)
    rz=None
    def allowed(card):
        nonlocal rz
        if card.get('source66')!='Roanuz':return regular
        if not rz_card71(card):return False
        if rz is None:
            with _reader() as c:rz=roanuz_public71(c,p,at)
        return rz
    def visible(card):
        if not (card.get('forecast') or card.get('outlook69') or card.get('edition83') or card.get('pattern83')) or allowed(card):return card
        safe=dict(card,locked=True)
        safe.pop('forecast',None);safe.pop('outlook69',None)
        for k in ('edition83','history83','pattern83'):safe.pop(k,None)
        return safe
    if out.get('match') and not out.get('openData'):out=dict(out,match=visible(out['match']))
    if out.get('sections'):
        out=dict(out,sections={k:dict(v,items=[visible(item) for item in v['items']]) for k,v in out['sections'].items()})
    return out

def page(env,respond):
    import health47
    health47.sample()
    import connections62
    p=connections62.effective(env['crease.site'])
    now=time.time()
    if not permitted(p,now):return respond('503 Service Unavailable',{})
    if env['PATH_INFO'] in ('/','/robots.txt','/sitemap.xml') and env.get('crease.external'):
        result=guest_index(env,respond,p,env['PATH_INFO'])
        if env['PATH_INFO']!='/':return result
    if 'sources34' not in p:return legacy(env,respond)
    path=env['PATH_INFO']
    if path=='/' or re.fullmatch(r'/guest/(?:live|match)/'+_ID,path):
        import members44
        return render('',respond,env.get('crease.private') is True,True,bool(members44.grant(p)))
    route=re.fullmatch(r'/guest/feed(?:/('+_ID+'))?',path)
    if not route:return respond('404 Not Found',{})
    try:
        with health47.timing('Guest detail' if route[1] else 'Guest list'):
            out=read(p,route[1],env.get('QUERY_STRING',''),now)
    except (TypeError,ValueError,KeyError,AttributeError):return respond('400 Bad Request',{})
    except (sqlite3.Error,OSError):return respond('503 Service Unavailable',{})
    if out is None:return respond('404 Not Found',{})
    at=time.time()
    if not permitted(p,at):return respond('503 Service Unavailable',{})
    if out.get('openData') or p.get('domains',{}).get(p.get('primary'),{}).get('viewer34'):
        import hosting44,open_results40
        current=connections62.effective(hosting44.read()['policy'])
        if not connections62.same(p,current):return respond('503 Service Unavailable',{})
        if (not permitted(current,at) or (out.get('openData') and not open_results40.permit(current))
            or current.get('primary')!=p.get('primary')
            or current['domains'][current['primary']]['viewer34']!=p['domains'][p['primary']]['viewer34']):
            return respond('503 Service Unavailable',{})
    if not out.get('unavailable'):
        out['mode']='open' if out.get('openData') else 'provider'
        if p.get('fixtures') and p.get('domains'):
            import open_results40
            out['archiveAvailable']=open_results40.permit(p)
    import style50
    # Paid forecast eligibility is evaluated by the member endpoint only.
    out=filter_forecasts71(p,out,at)
    if (out.get('match') or {}).get('forecast'):
        with _reader() as c:
            if not style50.policy(c)['reviewer']:
                card=out['match']
                out=dict(out,match=dict(card,forecast=dict(card['forecast'],insight50=None)))
    return respond('200 OK',dict(out,now=at,until=p['until'],stream=p.get('stream') is True and not out.get('openData'),
       calendarStream=bool(not route[1] and not env.get('QUERY_STRING') and p.get('stream') is True and out.get('openData') and not p.get('fixtures'))))

def render(content,respond,local,interactive=False,members=False):
    link='' if local else '<span>Free match centre</span>'
    from version44 import VERSION
    script=f'<script src="/view34.js?v={VERSION}" defer></script>' if interactive else ''
    body=content or '<p role="status">Loading live matches, upcoming fixtures and recent results…</p><noscript>Enable JavaScript to see scores and forecasts.</noscript>'
    html='''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>Cricket match centre · Crease Global</title>
<meta name="description" content="Follow live cricket scores, upcoming fixtures, recent results and delivery forecasts for supported matches.">
<meta name="theme-color" content="#050607">
<link rel="stylesheet" href="/publicbase41.css"><link rel="stylesheet" href="/view34.css?v='''+VERSION+'''">'''+script+'''</head>
<body><a class="skip" href="#matches">Skip to matches</a>
<header><div class="wrap top"><a class="brand" href="/">
<i class="mark87" aria-hidden="true"></i><strong>CREASE</strong><span>GLOBAL</span></a><div class="links47"><a href="/">Matches</a><a href="/?archive=1">Archive</a></div><a class="home" href="/">Match centre</a></div></header>
<main id="matches" class="wrap" tabindex="-1">
<div id="notice" role="status" hidden></div><div id="filters" hidden></div>
<div id="board">'''+body+'''</div></main>
<footer class="wrap"><span>Crease Global · Cricket forecasts are estimates, never guarantees.</span>'''+link+'''</footer></body></html>'''
    import playdb
    if playdb.show_link(core.DATA/'play.db'):
        html=html.replace('<div class="links47">','<a class="playEntry" href="/play">🏏 Play</a><div class="links47">')
    if members and not local:html=html.replace('<a class="home" href="/">Match centre</a>','<a class="home" href="/account">My account</a>')
    return respond('200 OK',html.encode(),'text/html')
