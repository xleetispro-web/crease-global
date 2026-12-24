"""Private owner observations and existing licensed sources, no outbound calls.
The feature lifetime is deliberately shorter than the immutable research audit trail.
"""
from collections import defaultdict
from urllib.parse import urlsplit
import json,math,re,time,unicodedata
import activation,core,conditions,contextual,major_context as ctx,major_match as mm
import major_http as net,quality_context as qc,worker

SCHEMA='situation-evidence-1'
digest=conditions.digest
require=activation.check
FLAGS=('ground_dew','wet_ball','wet_outfield','rain_wetness','drying','ball_replaced',
       'cracks','grass','holding_up','uneven_bounce')
ENUMS={'pitch':('dry','damp','flat','slow','spin','seam','balanced'),
       'strip_usage':('fresh','used'),**{k:('low','normal','high') for k in ('turn','movement','grip','pace','bounce')},
       'fitness':('injured','fit','unavailable','available','recovering from injury'),
       'form':('in form','out of form'),
       'technique':('changed stance','changed grip','changed action','shortened run up'),
       'style':('spin','pace','cutters'),
       'intent':('attacking','defensive')}
RANGES={'boundary_short_m':(15,150),'boundary_long_m':(15,150),'ball_age':(0,1200),'strip_id':(1,999)}
PLAYER={'fitness','intent','style','form','technique'}
SHORT={'ground_dew','wet_ball','wet_outfield','rain_wetness','drying','ball_replaced','ball_age','grip','movement','intent'}
SOURCES=('Direct observation','Official report','Commentary','Curator interview','Captain interview',
         'Player interview','End of innings interview','Expert opinion','Former player opinion','News report','Pitch report')
PERMITTED='local-phrases-1'
# These are minimal normalized observation phrases; arbitrary transcripts never enter a predictor.
NAMES={'ground_dew':'ground dew','wet_ball':'wet ball','wet_outfield':'wet outfield',
       'rain_wetness':'rain wetness','drying':'drying','ball_replaced':'ball replaced',
       'cracks':'cracks','grass':'grass','holding_up':'holding up','uneven_bounce':'uneven bounce'}
LEAK=re.compile(r'\b(?:runs?|outs?|dismiss\w*|wickets?|bowled|lbw|caught|stump\w*|edged|edges|six\w*|'
                r'four\w*|boundary|boundaries|slog\w*|smash\w*|shot\w*|scor\w*|wide\w*|no.?ball|dot|'
                r'next|over\w*|delivery|deliveries|result|target|wins?|won|lost|ties?|victory|finished|'
                r'final|innings|chased|falls?|extras?|leg.?bye\w*|runout|dropped|retir\w*|appeal\w*)\b|'
                r'\d\s*[-/.:]\s*\d|[<>{}\x60]|https?:|www\.|[?@]',re.I)
HEX=re.compile('[a-f0-9]{64}')

def _clock(t):return type(t) in (int,float) and math.isfinite(t) and 0<t<4102444800
def _positive(v):return type(v) is int and 0<v<10**15
def _empty(reason):
    return dict(schema=SCHEMA,status=reason,values={},facts=[],opinions=[],weather=[],reports=[],conflicts=[],
                references=[],players=[],player_values={},binding='',version=digest([SCHEMA,reason]),count=0,
                dew_risk='Not estimated',independent=False)
def _identity(f):
    return dict(provider='Sportmonks',fixture=f['id'],venue=f['venue_id'],ground=f['venue'],start=f['start'],
                date=f['date'],teams=f['teams'],team_ids=f['team_ids'],competition=f['league_id'],
                innings=f['innings'],batting=f['batting_team'],target=f['target'],gender=f['gender'],format=f['format'])
def _gate(c,f,cut,now):
    pin=net.pin(core.DATA)
    if not pin or worker.offline() or not (_clock(cut) and cut<=now<net.deadline()):return ''
    row=c.execute('select pin,enabled,until from major_ctl where k=1').fetchone()
    if not row or row[0]!=pin or not row[1] or row[2]<=now:return ''
    if c.execute('select paused from live_controls').fetchone()[0]:return ''
    if not (ctx._recent(f,cut) and mm.eligible(f,cut) and mm.eligible(f,now) and not f.get('changed')
            and all(_positive(f.get(k)) for k in ('id','league_id','venue_id','innings'))
            and len(f['team_ids'])==len(set(f['team_ids']))==2 and all(map(_positive,f['team_ids']))
            and f['batting_team'] in f['teams'] and f['venue'] not in ('','Unconfirmed','Unknown')
            and len(f['events'])==len(f['delivery_ids']) and len(set(f['delivery_ids']))==len(f['events'])
            and f['innings']==(2 if f['target'] is not None else 1)):return ''
    return digest([SCHEMA,pin,_identity(f)])
def _prefix(f,n):
    return digest([f['delivery_ids'][:n],f['events'][:n]])
def _players(f):
    result={}
    for block in ('lineup','batting','bowling'):
        for p in f.get(block) or []:
            pid,name,team=p.get('player_id'),p.get('player'),p.get('team')
            if not _positive(pid) or not name or team not in f['teams']:continue
            item=dict(player_id=pid,name=name,team_id=f['team_ids'][f['teams'].index(team)])
            if result.setdefault(pid,item)!=item:result[pid]=None
    return [v for v in result.values() if v]
def _phrase(field,v):
    if field in FLAGS:
        require(type(v) is bool)
        return ('' if v else 'no ')+NAMES[field]
    if field in ENUMS:
        require(v in ENUMS[field])
        if field in PLAYER:return v
        return v+' '+('strip' if field=='strip_usage' else field)
    require(field in RANGES)
    a,b=RANGES[field]
    require(type(v) is int and a<=v<=b)
    return field.replace('_m','').replace('_',' ')+' '+str(v)+(' m' if field.endswith('_m') else '')
def _label(x):
    require(type(x) is str and 2<=len(x)<=80 and x==x.strip())
    v=contextual.clean(x)
    require(re.fullmatch(r"[\w .,'’&()\-]+",v) and not re.search(r'[\w-]{26,}|(?:^|\W)AQ\.',x))
    return v
def _safe_excerpt(text,phrase):
    # Closed language. No numbers except a validated dimension, ball age or strip identifier.
    normalized=unicodedata.normalize('NFKC',text).casefold().strip().strip(' .')
    return normalized in (phrase,'observed '+phrase,'confirmed '+phrase,'reported '+phrase)

def _source(q):
    # A local grant never conveys AI, redistribution or training rights. Never fetch a link.
    permission=q.get('permission','')
    url=q.get('url','')
    require(type(permission) is str and type(url) is str)
    if (q['op']=='extract' or q['category'] in ('News report','Pitch report','Official report','Commentary')
        or 'permission' in q and q['category']!='Direct observation' or url):
        require(permission,'A release or permission reference is required for this source.')
    if permission:_label(permission)
    if url:
        path=urlsplit(conditions.link(url)).path
        require(len(url)<=350 and re.fullmatch(r'/[A-Za-z0-9][A-Za-z0-9./_-]*',path)
                and '..' not in path and not re.search(r'[A-Za-z0-9_]{26,}',path)
                and not contextual.UNSAFE.search(path),'Use a public article link without tracking codes or credentials.')
    return dict(permission=permission,url=url)

def _vocabulary():
    values={name:items for name,items in ENUMS.items()}
    values.update({name:(True,False) for name in FLAGS})
    return {_phrase(k,v):(k,v) for k,items in values.items() for v in items}

def _entries(q):
    # Split only after the permission and time-of-use checks. No full text is stored.
    require(q.get('rights') is True and q.get('safe') is True and q.get('category') in SOURCES)
    source=_source(q)
    data={k:v for k,v in q.items() if k not in ('permission','url')}
    if q['op']=='add':return [data],source
    require(q['op']=='extract' and 'field' not in data and 'value' not in data)
    text=data.get('excerpt')
    require(type(text) is str and text.isprintable() and 0<len(text)<=240)
    phrases=unicodedata.normalize('NFKC',text).casefold().strip().removesuffix('.').split(';')
    require(1<=len(phrases)<=5)
    vocabulary=_vocabulary()
    items=[];seen=set()
    for text in phrases:
        text=' '.join(text.split())
        require(text in vocabulary,'Use complete supported phrases only. Do not submit forecasts or scores.')
        field,value=vocabulary[text]
        require(field not in seen,'Include just one observation per field.')
        seen.add(field)
        items.append(dict(data,field=field,value=value,excerpt=text))
    return items,source

def _make(f,binding,q,now):
    fields={'action','op','fixture','binding','position','anchor','category','publisher','reference','speaker','field',
            'value','player','excerpt','claimed','published','minutes','rights','safe'}
    require(set(q)==fields and q['rights'] is True and q['safe'] is True and q['binding']==binding)
    pos=q['position']
    require(_positive(pos) and pos<=len(f['events']) and q['anchor']==_prefix(f,pos),
            'The source prefix changed. Review the current position.')
    cat=q['category'];field=q['field'];value=q['value']
    if field in ('ball_age','ball_replaced'):require(pos==len(f['events']))
    require(cat in SOURCES and type(field) is str)
    phrase=_phrase(field,value)
    require(type(q['excerpt']) is str and len(q['excerpt'])<=100 and _safe_excerpt(q['excerpt'],phrase),
            'Use only the exact supported observation phrase. No score or other content.')
    pub=_label(q['publisher']);ref=_label(q['reference'])
    speaker=q['speaker']
    if 'interview' in cat or 'opinion' in cat:require(_label(speaker))
    elif speaker:require(_label(speaker))
    else:require(speaker=='')
    require(cat!='End of innings interview' or f['innings']==2,'Use an innings-break interview only in the chase.')
    event,published=q['claimed'],q['published']
    limit=15 if field in SHORT else 180
    require(_clock(event) and _clock(published) and max(f['start']-7200,now-limit*60)<event<=published<=now,
            'Check observation and publication times, including timezone and freshness.')
    require(type(q['minutes']) is int and 1<=q['minutes']<=limit)
    expires=event+q['minutes']*60
    require(expires>now,'The observation already expired.')
    if field in SHORT or cat in ('Commentary','End of innings interview'):require(event>=f['start'])
    pid=q['player']
    player=next((p for p in _players(f) if p['player_id']==pid),None)
    require((_positive(pid) and player is not None) if field in PLAYER else type(pid) is int and pid==0)
    mode=('opinion' if 'opinion' in cat or field=='intent' else 'quotation' if 'interview' in cat else
          'direct observation' if cat=='Direct observation' else 'report')
    # Treat an attributed official statement as a report until feed reconciliation.
    origin=digest([pub,ref])
    clause=digest([binding,field,value,pid,event])
    content=digest([clause,cat,pub,ref,published,speaker,q['excerpt']])
    return dict(schema=SCHEMA,binding=binding,scope=_identity(f),origin=origin,cluster=clause,content=content,
                field=field,value=value,category=cat,kind=mode,publisher=q['publisher'],reference=q['reference'],
                speaker=speaker,player=player,excerpt=q['excerpt'],claimed=event,published=published,
                received=now,expires=expires,position=pos,prefix=_prefix(f,pos),mapping='Exact provider IDs',
                confidence='Owner attested, no independent check',source='Owner',audit_permission=True)
def _init(c):
    c.execute("""create table if not exists situation_inputs(
        proof text primary key, fixture integer not null, binding text not null, content text unique not null,
        received real not null, body text not null)""")
    c.execute('create index if not exists situation_lookup on situation_inputs(fixture,binding,received)')
    c.execute("""create table if not exists situation_revocations(
        proof text primary key, revoked real not null, seal text not null)""")

def control(q):
    """Caller must already have enforced owner authorization and CSRF protection."""
    fid=q.get('fixture')
    require(q.get('action')=='situationEvidence' and _positive(fid))
    duplicate=False
    with core.db() as c:
        c.execute('begin immediate')
        _init(c)
        now=time.time()
        if q.get('op')=='revoke':
            require(set(q)=={'action','op','fixture','proof','confirm'} and q['confirm'] is True)
            proof=q['proof']
            require(type(proof) is str and HEX.fullmatch(proof))
            require(c.execute('select 1 from situation_inputs where proof=? and fixture=?',(proof,fid)).fetchone())
            duplicate=not c.execute('insert or ignore into situation_revocations values(?,?,?)',
                                    (proof,now,digest([proof,now]))).rowcount
        else:
            require(q.get('op') in ('add','extract'))
            row=c.execute("select detail from major_fixtures where id=? and status='Live'",(fid,)).fetchone()
            require(row and row[0],'A current, complete live fixture is required.')
            f=ctx._active(c,json.loads(row[0]),now,net.pin(core.DATA))
            binding=_gate(c,f,now,now)
            require(binding and f['id']==fid,'The fixture is stale or unavailable.')
            entries,source=_entries(q)
            items=[_make(f,binding,entry,now) for entry in entries]
            proofs=[];added=0
            count=c.execute('select count(*) from situation_inputs where fixture=? and binding=?',
                            (fid,binding)).fetchone()[0]
            for item in items:
                item.update(source,parser=PERMITTED if q['op']=='extract' else 'owner selection',
                            access='Local audit only',gemini=False,training=False,main_weight=0)
                proof=digest(item)
                saved=c.execute('select proof from situation_inputs where content=?',(item['content'],)).fetchone()
                if saved:proof=saved[0]
                else:
                    require(count+added<192,'Evidence limit reached for this innings.')
                    c.execute('insert into situation_inputs values(?,?,?,?,?,?)',
                              (proof,fid,binding,item['content'],now,conditions.dump(item)))
                    added+=1
                proofs.append(proof)
            duplicate=not added
    refreshed=False
    if not duplicate:
        try:
            import situation
            situation.refresh(fid)
            refreshed=True
        except Exception:pass  # Durable input remains visible to the next background update.
    result=dict(ok=True,fixture=fid,proof=proof,duplicate=duplicate,refresh_requested=refreshed)
    if q['op']!='revoke':
        result.update(proofs=proofs,added=added,gemini=False,training=False,main_weight=0)
    return result

def _read(c,f,binding,cut):
    if not c.execute("select 1 from sqlite_master where type='table' and name='situation_inputs'").fetchone():return []
    rows=c.execute("""select a.proof, a.content, a.received, a.body,r.revoked,r.seal
           from situation_inputs a left join situation_revocations r on a.proof=r.proof
           where a.fixture=? and a.binding=? and a.received<=? order by a.received desc,a.proof limit 193""",
           (f['id'],binding,cut)).fetchall()
    require(len(rows)<=192)
    reports=[]
    players=_players(f)
    prefixes={}
    for proof,content,received,raw,revoked,seal in rows:
        r=json.loads(raw)
        require(proof==digest(r) and content==r['content'] and received==r['received'] and
                r['binding']==binding and r['scope']==_identity(f) and r['audit_permission'] is True
                and r['claimed']<=r['published']<=received<=cut)
        if revoked is not None:
            require(seal==digest([proof,revoked]))
            continue # Revocation is immediate even during retrospective queries.
        n=r['position']
        if n not in prefixes:prefixes[n]=_prefix(f,n)
        if (r['expires']<=cut or n>len(f['events']) or r['prefix']!=prefixes[n]
            or r['player'] and r['player'] not in players):continue
        if r['field'] in ('ball_age','ball_replaced') and n!=len(f['events']):continue
        reports.append(dict(r,proof=proof,status='Pending'))
    return reports

def _choose(out):
    groups=defaultdict(list)
    for r in out['reports']:
        if r['kind']=='opinion':
            r['status']='Opinion only'
            continue
        key=r['field'],(r['player'] or {}).get('player_id')
        groups[key].append(r)
    for (field,pid),reports in groups.items():
        origins={};chosen=[];seen=set()
        for r in sorted(reports,key=lambda x:(x['claimed'],x['received']),reverse=True):
            if r['origin'] in origins and origins[r['origin']]>r['claimed']:
                r['status']='Superseded'
                continue
            origins[r['origin']]=r['claimed']
            if r['cluster'] in seen:r['status']='Duplicate';continue
            seen.add(r['cluster']);chosen.append(r)
        if len({x['value'] for x in chosen})>1:
            out['conflicts'].append(field+('@'+str(pid) if pid else ''))
            for x in chosen:x['status']='Conflict'
            continue
        # Repeated descriptions and syndications cannot increase weight or confidence.
        for x in chosen[1:]:x['status']='Same observation'
        item=chosen[0]
        item['status']='Experimental'
        values=out['player_values'].setdefault(str(pid),{}) if pid else out['values']
        values[field]=item['value']
    v=out['values']
    if v.get('boundary_short_m',0)>v.get('boundary_long_m',151):
        for k in ('boundary_short_m','boundary_long_m'):
            del v[k]
            out['conflicts'].append(k)
            for r in out['reports']:
                if r['field']==k:r['status']='Conflict'
    if v.get('ball_replaced') is True:
        for r in out['reports']:
            if r['field']=='wet_ball' and r['status']=='Experimental':
                r['status']='Unknown after replacement';v.pop('wet_ball',None)
    out['conflicts'].sort()

def _weather(c,f,cut):
    rows=qc._weather(c,f,cut)
    if not rows:return []
    station=ctx.site(f)
    loc,account=ctx._location(station,net.pin(core.DATA))
    attempted,raw,proof,error=c.execute('select attempted,sample,proof,error from weather_location where location=? and scope=?',
                                       (loc,account)).fetchone()
    if error or digest([loc,account,attempted,raw,error])!=proof:return []
    sample=json.loads(raw)
    grid=sample.get('grid')
    if (not grid or len(grid)!=2 or not all(type(v) in (int,float) for v in grid)
        or not abs(grid[0]-station['lat'])<=.5 or not abs(grid[1]-station['lon'])<=.5):return []
    for row in rows:
        require(row['proof']==proof)
        block=next(b for b in sample['blocks'] if b['kind']==row['kind'] and b['valid']==row['valid'])
        vals=row['values']
        if 'dew_c' in vals and 'air_c' in vals:vals['spread_c']=round(vals['air_c']-vals['dew_c'],3)
        rain=block['values'].get('liquid_rain_mm')
        if type(rain) in (float,int) and 0<=rain<=1000:vals['liquid_rain_mm']=rain
        row.update(units={k:ctx.met.UNITS[k] for k in vals},grid=grid,station=station,
                   issued=block.get('issued'),available=row['received'],model='Open-Meteo default grid',
                   uncertainty='Grid estimate. Local uncertainty unknown.',dew_risk='Not estimated')
    return rows

def _licensed(c,f,cut,now,out):
    import news_intel
    key='live-major-%d-%d'%(f['id'],f['innings'])
    permission=qc._enabled(c,key,cut)
    if not permission or permission!=qc._enabled(c,key,now):return
    try:out['weather']=_weather(c,f,cut)
    except Exception:out['weather_status']='Weather cache rejected'
    news=news_intel.snapshot(c,key,mm.metadata(f),cut)
    if news['overflow'] or news['suppressed']:return
    refs=[]
    for r in news['reports']:
        if r['proof'] not in news['refs'] or r['status']!='Corroborated':continue
        if (not r.get('rss_proof') or r['classifier']!='Owner after Gemini'
                or LEAK.search(contextual.clean(r['summary'])) or r['processed']>cut):
            out['news_status']='Unresolved provenance or possible outcome leakage'
            return
        packet=c.execute("select packet from nw_extract where json_extract(packet,'$.proof')=? limit 1",
                         (r['rss_proof'],)).fetchone()
        require(packet)
        extract=json.loads(packet[0])
        refs.append(dict(proof=r['proof'],source=r['publisher'],origin=r['rss_proof'],category=r['category'],
                         claim=r['claim'],received=r['received'],published=r['published'],processed=r['processed'],
                         expires=r['expires'],kind=r['kind'],speaker=r.get('speaker'),claimed=None,
                         classifier=extract.get('model'),source_schema=r['schema'],scope=_identity(f),
                         reference=r['rss_proof'],mapping='Exact fixture, side label only for player claims',
                         confidence='Reviewed and corroborated. Exact event time unknown.'))
    if not refs or len(refs)>48:return
    out.update(references=refs,facts=sorted(news['features']),opinions=sorted(news['opinions']))
    # Do not count matching owner and reviewed sources as separate physical inputs.
    for name,tags in (('pitch',{'pitch_'+x:x for x in ENUMS['pitch']}),('ground_dew',{'weather_dew':True})):
        present=[x for x in out['facts'] if x in tags]
        if not present or name not in out['values'] and name not in out['conflicts']:continue
        out['facts']=[x for x in out['facts'] if x not in tags]
        if name in out['values'] and any(tags[x]!=out['values'][name] for x in present):
            del out['values'][name]
            out['conflicts'].append(name)
            for r in out['reports']:
                if r['field']==name and r['status']=='Experimental':r['status']='Conflict'

def snapshot(c,f,cut):
    """Read-only. Use the complete, non-truncated Major fixture, with the actual calculation cutoff."""
    try:
        now=time.time()
        binding=_gate(c,f,cut,now)
        if not binding:return _empty('Unavailable or stale')
        out=_empty('No eligible observations')
        out.update(binding=binding,count=len(f['events']),anchor=_prefix(f,len(f['events'])),
                   players=_players(f),reports=_read(c,f,binding,cut))
        out.update(phrases={group:sorted(k for k,(field,_) in _vocabulary().items() if (field in PLAYER)==personal)
                            for group,personal in (('player',True),('ground',False))})
        _choose(out)
        try:_licensed(c,f,cut,now,out)
        except Exception:out['news_status']='Licensed input unavailable'
        if out['reports'] or out['weather'] or out['references']:out['status']='Research only'
        try:
            import pitch_text
            ps=pitch_text.snapshot(c,f,cut,ev=out)
            out.update(pitch_text_version=ps['version'],pitch_count=len(ps['reports']))
        except Exception:out['pitch_text_version']='unavailable'
        import coord19
        out['display_grid_revision']=digest([(w['proof'],w['valid']) for w in coord19.weather(c,f,cut)])
        import pitch23
        out['cut24']=cut
        out['version']=digest([SCHEMA,binding,pitch23.grid_rain(out),out['pitch_text_version'],out['display_grid_revision'],[(r['proof'],r['status']) for r in out['reports']],
            out['values'],out['player_values'],out['conflicts'],out['facts'],out['opinions'],
            [r['proof'] for r in out['references']],[(w['proof'],w['kind'],w['valid']) for w in out['weather']]])
        json.dumps(out,allow_nan=False)
        return out
    except Exception:return _empty('Evidence withheld after integrity check')
