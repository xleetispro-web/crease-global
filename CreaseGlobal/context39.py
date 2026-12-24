"""Revisioned private context. All network work stays on the existing permissioned channels."""
from datetime import datetime,timezone
import json,math,time,re,sqlite3
from pulse_archive38 import digest

def canonical(f):
    src=f.get('source') or 'Sportmonks'
    if src=='Sportmonks':return src,'fixtures/'+str(f['id'])
    # Secondary adapters must supply an explicit, reconciled link. Never match by a similar title.
    link=f.get('binding39') or {}
    if (src!='Sportradar' or not re.fullmatch('sr:sport_event:[0-9]+',str(link.get('external',''))) or
        link.get('fixture')!=f['id'] or not link.get('scope') or link.get('accepted') is not True or
        not all(f.get(k) and link.get(k)==f[k] for k in ('teams','venue_id','start','format','gender'))):
        raise ValueError('Unresolved fixture binding')
    return src,link['external']

def anchors(f):
    players=sorted((p.get('team_id'),p.get('player_id')) for p in f.get('lineup') or []
        if p.get('substitute') is False and type(p.get('player_id'))==int and type(p.get('team_id'))==int)
    xi=bool(f.get('xi_confirmed') and len(players)==22 and len(set(p for _,p in players))==22 and
        len(set(f.get('team_ids') or []))==2 and all(sum(s==k for s,_ in players)==11 for k in f['team_ids']))
    return dict(toss=f.get('toss') or '',xi=digest(players) if xi else None,
        location=digest([f.get(k) for k in ('source','teams','team_ids','start','venue_id','city','venue','format')]))

def revise(v,old,f,now,claims):
    a=anchors(f);prev=old.get('anchors') or {}
    reset=a['location']!=prev.get('location')
    events=[];marks={} if reset else dict(old.get('marks',{}))
    if reset:events.append('discovery' if not old else 'initial anchor' if not prev else 'rescheduled or relocated')
    for k in ('toss','xi'):
        if reset or a[k]!=prev.get(k):
            if a[k]:
                events.append(k if k not in marks else k+' corrected')
                marks[k]=now
            elif k in marks:
                marks.pop(k);events.append(k+' withdrawn')
    if not reset and old.get('source')!=v['source']:events.append('source changed')
    # Always bind the current live score independently of the contextual research revision.
    state={k:f.get(k) for k in ('score','legal','target','innings','gaps','corrections','batting_team','revised')}
    event=v['revision']
    if events or event!=old.get('revision'):
        events=events or ['material evidence']
        versions=list(old.get('versions') or [])
        versions.append(dict(at=now,id=event,start=f['start'],venue=f.get('venue_id'),
                        weather=digest(v['weather'].get('hours')),xi=a['xi'],cause=events))
        v.update(versions=versions[-24:],serial=old.get('serial',0)+1,available=now,changed=now)
    v.update(anchors=a,marks=marks,stateRevision=digest(state),claims=claims,
             lastCause=events or old.get('lastCause',[]),clock='first receipt',schema=2)
    if f.get('xi_confirmed') and not a['xi']:v['missing'].append('22 mapped lineup slots')
    if f.get('gender') not in ('male','female'):v['missing'].append('division')
    return v

def notify(c,row,old,now):
    """Only mark a newly material fixture. Do not wait for discovery or poll the network here."""
    import intel38 as it
    if not it.enabled(c):return
    fid=row['id'];k='due:'+str(fid)
    if row['status'] not in ('Upcoming','Live'):
        if row['status']=='Completed':
            prior=it.get(c,fid,now)
            if prior:
                it.put(c,'final:'+str(fid),dict(at=now,revision=prior.get('revision'),
                    last=prior.get('available'),status='Closed · settlement uses delivery clocks'),min(prior['expires'],now+72*3600))
        c.execute('delete from cg_ext_intel38 where id in (?,?,?)',(str(fid),k,'rain:'+str(fid)))
        return
    if row['status']=='Upcoming' and not now-86400<=row['start']<=now+172800:return
    a=anchors(row);last=it.get(c,fid,now);prior=last.get('anchors',{})
    if a!=prior or row['status']=='Live' and now-last.get('received',0)>35 or last.get('fixture',{}).get('status')!=row['status']:
        if row['status']=='Upcoming':
            c.execute('update major_watch set prepare=? where id=?',(now,fid))
        it.put(c,k,dict(at=now),now+1800)
        if a['toss'] and a['toss']!=prior.get('toss'):
            stamp=it.get(c,'rain:'+str(fid),now)
            if stamp.get('toss')!=a['toss']:
                it.put(c,'rain:'+str(fid),dict(at=now,toss=a['toss']),now+1800)

def grid_interval(c,f,now,normal):
    import intel38 as it,meteo_live as met,major_context as ctx,major_http as net,core
    if not it.enabled(c):return normal
    request=it.get(c,'rain:'+str(f['id']),now)
    if not request:return normal
    key,scope=ctx._location(ctx.site(f),net.pin(core.DATA))
    attempt,s,error=met._stored(c,key,scope)
    if not error and s and s.get('received',0)>=request['at']:
        c.execute('delete from cg_ext_intel38 where id=?',('rain:'+str(f['id']),))
        return normal
    return min(normal,120)

def authorized(c,now):
    import intel38 as it
    return it.enabled(c) and it.access(c,now)
def research_games(c,now):
    import intel38 as it
    import news_weather as nw
    cfg=nw._config()
    auth=authorized(c,now)
    if not auth or not cfg.get('enabled') or not cfg.get('major'):return []
    games=[]
    for body, in c.execute("select v_body from cg_ext_intel38 where id glob '[0-9]*' and v_end>?",(now,)):
        v=json.loads(body);f=v['fixture']
        if v['stale'] or v['scope']!=digest(['private38',*auth]) or v['source']!='Sportmonks':continue
        if not f.get('teams') or len(f['teams'])!=2 or f['gender'] not in ('male','female') or f['venue'] in ('Unknown','Unconfirmed','',None):continue
        # First team is an entity anchor only. It never establishes the batting side.
        games.append(('ctx39-'+str(f['id']),dict(name=' vs '.join(f['teams']),venue=f['venue'],team=f['teams'][0],
            date=datetime.fromtimestamp(f['start'],timezone.utc).date().isoformat(),gender=f['gender'],format=f['format'],
            competition=f['league'],contextWindow39=True,start=f['start'],match_id=f['id'],venue_id=f['venue_id'])))
    return games
def allowed_item(c,s,now):
    import rss_live as rss,conditions
    from major_context import _games
    import news_weather as nw
    if not 0<nw._config().get('major_since',0)<=s['received']<=now:return False
    key=s['key']
    if not re.fullmatch(r'ctx39-[1-9][0-9]{0,14}',key):return False
    m=dict(research_games(c,now)).get(key)
    if not m or conditions.identity(key,m)!=conditions.identity(key,s['meta']):return False
    fid=m['match_id']
    r=c.execute("select summary from major_fixtures where id=? and status in ('Upcoming','Live')",(fid,)).fetchone()
    if not r:return False
    f=json.loads(r[0])
    if m['start']!=f['start'] or m['venue_id']!=f['venue_id'] or m['name']!=' vs '.join(f['teams']):return False
    return [i for i,md in _games(c,f) if rss._matches(dict(md,start=f['start'],contextWindow39=True),s)]==[fid]

def extracted(c,f,now):
    """Use only currently authorized, unexpired, sealed extractions. Retain no article in this view."""
    import rss_live as rss,conditions,news_weather as nw
    if not c.execute("select 1 from sqlite_master where name='nw_extract'").fetchone():return []
    cfg=nw._config()
    if not cfg.get('enabled') or not cfg.get('major'):return []
    fid=f['id'];keys=('ctx39-'+str(fid),'live-major-'+str(fid)+'-1','live-major-'+str(fid)+'-2')
    result=[];seen=set()
    for body,seal in c.execute("""select packet,seal from nw_extract where fixture in (?,?,?)
                    and processed between ? and ? order by processed desc limit 40""",(*keys,now-86400,now)):
        v=json.loads(body);m=v['identity']
        if (not 0<cfg.get('major_since',0)<=v['received'] or conditions.digest(v)!=seal or m['venue']!=f['venue'] or m.get('fixture')!=' vs '.join(f['teams']) or
            m.get('gender')!=f['gender'] or m.get('date')!=f.get('date') or m.get('start',f['start'])!=f['start'] or
            not v['published']<=v['received']<=v['processed']<=now<v['published']+86400 or not rss.valid(v['proof'],now)):continue
        cluster=rss._sig(v['title'])
        if cluster in seen:continue
        seen.add(cluster)
        for x in v['claims']:
            if not nw._eligible(x):continue
            result.append(dict(entity=fid,kind=x['kind'],field=x['category'],value=x['claim'],url=v['url'],
                publisher=v['source'],published=v['published'],received=v['received'],available=v['processed'],
                expires=v['published']+86400,model=v['model'],proof=v['proof'],quality='reported',weight=0))
    for r in result:
        if any(j['field']==r['field'] and j['value']!=r['value'] for j in result):r['quality']='conflicting reports'
    return result

def coverage(c,rows,now):
    ids={x[0] for x in c.execute("""select id from major_fixtures where status='Live'
         or status='Upcoming' and start between ? and ?""",(now-86400,now+172800))}
    active={r['fixture']['id']:r for r in rows if r['fixture']['id'] in ids}
    def count(test):return sum(bool(test(v)) for v in active.values())
    seen=0;due=0
    for key,raw in c.execute("""select id,summary from major_fixtures where status='Live'
         or status='Upcoming' and start between ? and ?""",(now-86400,now+172800)):
        try:f=json.loads(raw)
        except (ValueError,TypeError):continue
        if f.get('toss'):
            seen+=1
            r=active.get(key,{})
            if r.get('anchors',{}).get('toss')!=f['toss'] or not r.get('marks',{}).get('toss'):due+=1
    total=seen-due
    return dict(accessible=len(ids),initialized=len(active),news=sum(len(v.get('claims',[])) for v in active.values()),tossSeen=seen,postToss=total,
        xiReady=count(lambda v:v.get('marks',{}).get('xi')),stale=count(lambda v:v.get('stale')),
        tossDue=due,missingXI=len(ids)-count(lambda v:v.get('marks',{}).get('xi')),
        grid=count(lambda v:v['weather'].get('hours') and v['weather'].get('expires',0)>now),
        missingEvidence=count(lambda v:v['missing']),waitingToss=len(ids)-seen,
        overdue=len(ids)-len(active)+count(lambda v:v.get('due') and now>v['due']+180),
        pending=sorted(ids-active.keys()),held=sorted({str(v['fixture']['league'])+' · '+str(v['fixture']['format'])
                for v in active.values() if v['fixture']['format'] not in ('T20','ODI')}))

def features(v,cut,weather,roles):
    """No raw text. Separate measured inputs from prospective feature slots."""
    fields={};state={}
    if weather:
        rows=weather.get('hours',[])
        valid=max(cut,v['effective'])
        near=min(rows,key=lambda r:abs(r['valid']-valid),default=None)
        if near and abs(near['valid']-valid)<=3600 and (weather['issued'] is None or weather['issued']<=cut):
            fields['grid']={k:x for k,x in near.items() if type(x) in (float,int) and math.isfinite(x)}
            state['grid']='Model estimate only. No learned effect.'
    news=[x for x in v.get('claims',[]) if x['available']<=cut<x['expires'] and x['quality']=='reported']
    if news:
        fields['headlines']=[[x['field'],x['value'],x['kind'],x['proof']] for x in news]
        state['headlines']='Attribution only. Await corroboration.'
    if roles:
        x=roles['snapshot']
        if x.get('pair'):
            fields['encounters']=x['pair']['vector']
            state['encounters']='Bounded archive. Full-history comparison runs on laptop.'
    return fields,state

def aligned(published,hit,issued,event):
    if not issued or not event or issued>=event or hit not in (0,1):return
    x=published.get('execution',{}).get('pulse38') or {}
    packet=x.get('dossier')
    if not packet or x.get('state')!=published.get('state_id') or x.get('id')!=published['forecast'].get('review_id'):return
    if not (packet['available']<=x['cutoff']<=x['built']<=issued and x.get('seal')==digest({k:v for k,v in x.items() if k!='seal'})):return
    return dict(forecast=x['id'],ref=packet['ref'],feature=packet.get('vectorDigest'),publication=issued,
        occurrence=event,actual=hit,loss=(published['forecast']['wicket']-hit)**2,independent=False)

