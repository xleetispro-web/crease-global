"""Explicit paired channels. An ignore file that permits status alone is a real hold."""
import contextlib,datetime,json,os,shutil,sqlite3,time
import match71 as cx,sense72,learning78 as learn
import roanuz66 as r,rz_events66 as ev,sync35 as wire,rz_match69 as mx
from roanuz66 import digest,put,get,remove,add,listing,check,day
def directory():
    path=r.core.DATA/'roanuz66'
    check(not path.is_symlink() and not path.is_junction())
    path.mkdir(exist_ok=True)
    return path
def connect():
    p=directory()/'research.sqlite'
    check(not p.is_symlink() and not p.is_junction() and (not p.exists() or p.is_file() and p.stat().st_nlink==1))
    c=sqlite3.connect(p,timeout=6)
    c.execute('pragma trusted_schema=off')
    c.execute('pragma synchronous=FULL')
    r.init(c)
    c.execute('create index if not exists expiry66 on cg_ext_roanuz66(v_end)')
    c.commit()
    return c
def trial_signal(c,t):
    s=r.scope(c);term=get(c,'terms67',{})
    if s.get('rolling68'):
        if (s.get('transfer') and r.allowed(s,t) and r.active_term(s,t)
            and term.get('namespace')==s['namespace'] and term.get('window')==r.WINDOW68
            and term.get('agreement')=='included-rolling68'):
            return int(r.retention(s,t))
        return 0
    if (s.get('transfer') and not s.get('paused') and s.get('keep',0)>t and s.get('included')
        and term.get('namespace')==s['namespace'] and term.get('keep')==s['keep']
        and term.get('agreement')=='included-v67'):
        return int(s['keep'])
    return 0
def enable_trial_channels(cfg,until):
    """Allow only the two signed package names on the original dedicated direct pair.
    Do not rewrite custom rules, other folders or program/firewall settings."""
    if not cfg.get('transfer') or type(until)is not int or until<=time.time():return False
    root=wire.exchange_path(cfg,'roan66').parent
    p=root/'.stignore';marker=root/'.stfolder'
    if not marker.is_dir() or marker.is_symlink() or marker.is_junction():return False
    if not p.is_file() or p.is_symlink() or p.is_junction() or p.stat().st_nlink!=1 or p.stat().st_size>512:return False
    base=['!/disk38-Server.cg35','!/disk38-Laptop.cg35','*']
    updated=base[:2]+['!/roan66.cg35','!/receipt66.cg35','*']
    old=p.read_bytes()
    if old.decode('utf-8-sig').splitlines()==updated:return True
    if old.decode('utf-8-sig').splitlines()!=base:return False
    for channel in ('roan66','receipt66'):
        target=wire.exchange_path(cfg,channel)
        if target.exists():wire._frame(target,channel,cfg)
    # Preserve private prior config outside Exchange. Never expand a customized allowlist.
    back=wire.local()/'direct-before-roanuz67.txt'
    if back.is_symlink() or back.is_junction():return False
    if not back.exists():wire.save(back,old)
    if back.read_bytes()!=old or p.read_bytes()!=old:return False
    wire.save(p,('\n'.join(updated)+'\n').encode('ascii'))
    return p.read_bytes().decode().splitlines()==updated
def route(cfg):
    for k in ('receipt66','roan66'):wire.exchange_path(cfg,k)
    ignore=wire.exchange_path(cfg,'receipt66').parent/'.stignore'
    if ignore.is_file():
        lines=ignore.read_text(encoding='utf-8-sig').splitlines()
        if '*' in lines and any('!/'+k+'.cg35' not in lines[:lines.index('*')] for k in ('receipt66','roan66')):return False
    return True
def drop_expired(cfg,k,t):
    p=wire.exchange_path(cfg,k)
    if p.exists():
        before=p.stat()
        manifest,_=wire._frame(p,k,cfg)
        after=p.stat()
        if manifest['expires']<=t and (before.st_ino,before.st_mtime_ns)==(after.st_ino,after.st_mtime_ns):
            p.unlink()
def server_tick(c,cfg,t):
    s=r.scope(c)
    if not cfg.get('transfer') or cfg.get('role')!='Server':return 'No paired server'
    drop_expired(cfg,'roan66',t)
    if not s or not s.get('transfer'):return 'Transfer not authorized'
    keep=r.retention(s,t)
    if s['paused'] or keep<=t:return 'Paused or retention expired'
    if not route(cfg) and not enable_trial_channels(cfg,trial_signal(c,t)):
        return 'Pair allows status only. Check the dedicated direct connection.'
    out=get(c,'flight')
    try:ack=wire.receive('receipt66',cfg)
    except ValueError:ack=None
    import profiles83
    ctrl=profiles83.control(c,s,ack,t,keep) if trial_signal(c,t) else None
    if ack:
        _,a=ack
        if a.get('ticket') and a.get('ticket')==get(c,'delivered') and a['report']['at']>get(c,'receipt',{}).get('at',0):
            with c:put(c,'receipt',a['report'],min(keep,ack[0]['expires']))
        if out and a.get('ticket')==out['ticket'] and a.get('rows')==len(out['hashes']):
            with c:
                for h in out['hashes']:
                    item=get(c,'batch:'+h)
                    if item:
                        put(c,'ack:'+h,True,item['keep'])
                        remove(c,'batch:'+h);add(c,'acked')
                put(c,'delivered',out['ticket'],min(keep,out['until']));remove(c,'flight')
                lease=min(keep,out['until'],ack[0]['expires'])
                put(c,'receipt',a['report'],lease)
                # Optional context must never undo a verified batch receipt.
                sense72.accept(c,s,a.get('counts72'),t,lease)
                facts=a.get('context69')
                for mid,value in (facts.items() if isinstance(facts,dict) else ()):
                    try:
                        m=get(c,'summary:'+r.key(mid))
                        if not m or not isinstance(value,dict) or value.get('scope')!=mx.cohort(m):continue
                        until=min(lease,value['until'])
                        if until>t:
                            value.pop('library82',None) # Bios only advance under their own sequence.
                            put(c,'facts69:'+mid,dict(value,until=until),until)
                    except (ValueError,TypeError,KeyError):
                        add(c,'invalidContext')
                for mid,value in a.get('duels',{}).items():
                    m=get(c,'summary:'+r.key(mid))
                    if not m or value['keys']!=[m.get('striker'),m.get('bowler')] or m['start']!=value['start']:continue
                    put(c,'duel:'+mid,value,r.bound(s,t))
                    view=get(c,'view:'+m['id'])
                    if view and view.get('summary')==m['revision']:
                        view['data']['duel64']=value['duel'];put(c,'view:'+m['id'],view,r.bound(s,t))
            out=None
    if out and out['until']>t+120 and wire.exchange_path(cfg,'roan66').exists():
        # An old signed app frame cannot be imported after an upgrade. Reissue from pending rows.
        frame,_=wire._frame(wire.exchange_path(cfg,'roan66'),'roan66',cfg)
        if frame['app']==wire.sha((r.core.ROOT/'FILES.sha256').read_bytes()):return 'Waiting for durable laptop receipt'
    parts={};size=0
    for name,b in c.execute("select id,v_body from cg_ext_roanuz66 where id glob 'batch:*' and v_end>? order by v_at,id limit 512",(t+120,)):
        item=r.unpack(b)
        if item['project']!=s['namespace'] or item['training'] and not s['training'] or (item['original'] or item['kind']=='commentary') and not s['commentary']:continue
        n=len(wire.enc(item))
        if size+n>12*1024**2:break
        parts[name[6:]]=item;size+=n
    if not parts:
        profiles83.advertise(cfg,ctrl,t)
        return 'No eligible batch waiting'
    until=min(r.bound(s,t),keep,min(v['keep'] for v in parts.values()))
    ticket=digest(parts)
    # Aggregate telemetry only. Never send auth settings, tokens or raw response logs.
    metrics={k[6:]:n for k,n in c.execute("select id,v_count from cg_ext_roanuz66 where id glob 'count:*'")
             if k[6:] in ('requests','unique','corrections','duplicates','embeddedOverHits','inlineCommentOvers','sharedFixturePages','forecasts','bytes','socketMessages','retries','failures','acked','unverifiedOutcomes','purpose.balls','purpose.match','purpose.winning','purpose.commentary','traffic.live','traffic.history','traffic.discovery','traffic.reference','webhookAccepted','hookFull','duePollsReplaced','hookDuplicates','hookInvalidFull','hookReconcile','subscribeOK','subscribeQueued75','confirmedHooks75','rejectedHooks76','subscriptionFailures','duplicateTransport74','coveredRefresh78','matchChanges','unchanged78','confirmedEnds78','hookApplied78','hookMillis78')}
    health=dict(counts=metrics,observed=t,winning=get(c,'cap:winning','Unverified'),archivePaused82=bool(get(c,'pauseArchive82')))
    # Only non-sensitive server totals travel with an already authorized packet.
    from pathlib import Path
    src=Path(r.core.DATA)/'crease.db'
    try:
        health['disk79']=dict(fileBytes=src.stat().st_size,available=shutil.disk_usage(src.parent).free)
    except OSError:pass
    if s.get('forecast'):
        import evidence79
        health['fixtures79']=evidence79.transfer(c,t)
    health['rank79']=[v for _,v,_,expiry,_ in listing(c,'rankFail79:') if expiry>t] if s.get('rankings') else []
    wire.release('roan66',dict(ticket=ticket,items=parts,usage69=health,control83=ctrl,want72=sense72.needed(c,s,t,queued=True)),cfg,until)
    with c:put(c,'flight',dict(ticket=ticket,hashes=list(parts),until=until),until)
    return 'Encrypted channel staged. Waiting for laptop receipt'
def server(stop):
    while not stop.is_set():
        try:
            with contextlib.closing(r.nowdb()) as c:
                if r.scope(c):
                    try:message=server_tick(c,wire.config(),time.time())
                    except Exception as exc:message='Transfer held · '+type(exc).__name__
                    with c:r.state(c,channel=message)
        except Exception:pass
        stop.wait(30)
def archive(c,p,t):
    items=p['items']
    check(0<len(items)<=512 and digest(items)==p['ticket'])
    changed=set()
    with c:
        for h,i in sorted(items.items(),key=lambda x:x[1]['observed']):
            check(i['schema']==66 and i['source']=='Roanuz' and 0<i['observed']<=t+60 and i['keep']>t)
            mid=i['mid'];k=i['kind'];v=i['value'];end=i['keep']
            if i.get('rolling68'):check(end<=i['observed']+r.WINDOW68)
            check(h==digest([i['project'],k,mid,v,i['original']]))
            if get(c,'seen:'+h):continue
            check(k in ('match','over','rankings','closed','commentary','evaluation','issue71'))
            put(c,'seen:'+h,True,end)
            if i['original']:put(c,'raw:'+h,i['original'],end)
            if mid and i.get('training') is True and k in ('over','commentary'):
                rows=v if k=='commentary' else (i.get('original') or {}).get('over',{}).get('balls',[])
                learn.annotate(c,mid,rows,h,i['observed'],end)
            if k in ('evaluation','issue71') and mid:
                # Protect all evaluated fixtures even if the first issue precedes its summary.
                r.key(mid);put(c,'prospective71:'+mid,True,end)
                learn.invalidate(c,mid)
            if k in ('rankings','commentary','evaluation','issue71'):
                if k in ('issue71','evaluation') and mid:put(c,'gradeChange80:'+mid,h,end)
                put(c,k+':'+h,v,end);continue
            changed.add(r.key(mid))
            path='snap:'+mid+':'+k
            if k=='over':path+=':'+r.key(v['innings'])+'_'+str(v['over'])
            old=get(c,path)
            if not old or old['observed']<i['observed']:
                if old:
                    put(c,'prior:'+digest(old),old,old['keep'])
                    learn.invalidate(c,mid)
                put(c,path,{a:b for a,b in i.items() if a!='original'},end)
    return changed
def resolve82(c,pid,t):
    """Recompute a link from still authorized evidence after a revision."""
    items=[x for _,x,_,lease,_ in listing(c,'map82:'+r.key(pid)+':') if lease>t]
    slot='link:'+pid
    if not items:remove(c,slot);return
    expiry=min(x['end'] for x in items)
    if len({x.get('permanent')for x in items})!=1 or any(x.get('conflict') for x in items):
        put(c,slot,dict(conflict=True,reason='Conflicting exact role sequences',end=expiry),expiry)
    else:
        best=min(items,key=lambda x:x['asof'])
        put(c,slot,dict(best,checked82=True,end=expiry),expiry)

def retract82(c,mid,t):
    source='basis82:'+mid
    for pid in get(c,source,[]):
        remove(c,'map82:'+pid+':'+mid)
        resolve82(c,pid,t)
    remove(c,source)

def record82(c,m,mapped,match_id,end):
    t=time.time();mid=r.key(m['mid'])
    for pid,ref in mapped.items():
        old=get(c,'link:'+pid)
        if old and not old.get('checked82') and old.get('match')!=match_id:
            lease=c.execute('select v_end from cg_ext_roanuz66 where id=?',('link:'+pid,)).fetchone()[0]
            if lease>t:put(c,'map82:'+pid+':@prior',dict(old,end=lease),lease)
        put(c,'map82:'+r.key(pid)+':'+mid,dict(permanent=ref,match=match_id,source=mid,
            asof=day(m['start']),end=end,method='both innings, roles and all outcomes'),end)
        resolve82(c,pid,t)
    put(c,'basis82:'+mid,list(mapped),end)

def links(c,m,seq,match_id,end):
    # An exact match of both innings, all attempts and role sequences is stronger than a name match.
    import world,archive29,features29,make_data
    with world.database() as db,make_data.database() as frozen:
        _,raw=archive29.source(db,frozen,match_id)
    check(raw['info']['gender']==m['gender'] and day(m['start'])==raw['info']['dates'][0])
    mapped={};reverse={}
    for (_,b,_),bb in zip(features29.events(raw),seq.values(),strict=True):
        for given,seen in zip(b,bb,strict=True):
            check(all(seen[k]==given[k] for k in ('legal','wicket','bat','runs')))
            for provider,local in [('batter','batter_id'),('bowler','bowler_id'),('partner','non_striker_id')]:
                pid=seen[provider];ref=given[local]
                check(ref and mapped.setdefault(pid,ref)==ref and reverse.setdefault(ref,pid)==pid)
    check(len(mapped)>=6)
    record82(c,m,mapped,match_id,end)
def duplicate(m,seq):
    import world
    lo,hi=[day(m['start']+d*86400) for d in (-1,1)]
    totals=[[x['runs'],x['wickets'],x['legal']] for x in m['periods']]
    with world.database() as src:
        import league76
        aliases=league76.names(m)
        teams={aliases.get(team,team) for team in m['teams']}
        choices=[];possible=False
        for g in src.execute('select id,date,innings,team1,team2 from games where date between ? and ? and format=? and gender=?',(lo,hi,m['format'],m['gender'])):
            archive=[x[1:4] for x in json.loads(g['innings'])]
            same=teams=={g['team1'],g['team2']}
            if same and archive==totals and g['date']==day(m['start']):choices.append(str(g['id']))
            possible|=same or archive==totals
        if len(choices)==1:return 'Archive overlap · '+choices[0]
    return 'Possible archive revision' if possible else ''
def materialize(c,mid,t):
    pre='snap:'+mid+':';summary=get(c,pre+'match');closed=get(c,pre+'closed')
    retract82(c,mid,t)
    learn.invalidate(c,mid)
    if not summary or summary['keep']<=t:return
    m=summary['value'];end=summary['keep']
    if m['status']!='Completed':return
    if not closed or closed['value']['revision']!=digest(m):return
    pages=[item for _,item,*_ in listing(c,pre+'over:')]
    end=min(end,closed['keep'],*(p['keep'] for p in pages))
    if end<=t:return
    seq=ev.reconcile(m,[p['value'] for p in pages])
    if digest(seq)!=closed['value']['sha']:return
    total=sum(map(len,seq.values()))
    reason='';stamp=digest([day(m['start']),m['format'],m['gender'],[[p[k] for k in ('runs','wickets','legal')] for p in m['periods']]])
    recent=summary['studyStart']-m['start']<7*86400
    rolling=all(x.get('rolling68') for x in [summary,closed,*pages])
    if not all(x['training'] for x in [summary,closed,*pages]):reason='Training not granted'
    elif m['start']>closed['observed'] or m['start']>t:reason='Future match'
    elif cx.listed(m) or get(c,'prospective71:'+mid):reason='Prospective cohort protected'
    elif recent and not rolling:reason='Prospective cohort protected'
    elif not ev.standard(m) or len(seq)!=2:reason='Unsupported match structure'
    elif get(c,'game:'+stamp,mid)!=mid:reason='Possible duplicate match'
    else:reason=duplicate(m,seq)
    if reason.startswith('Archive overlap'):
        try:links(c,m,seq,reason.split(' · ')[1],end)
        except (KeyError,TypeError,ValueError,sqlite3.Error):reason='Overlapping match · identity review'
    if not reason:
        import engine_train
        if not engine_train.eligible(ev.rows(m,seq)):reason='Incomplete regulation match'
    if reason:
        put(c,'hold:'+mid,reason,end);return
    remove(c,'hold:'+mid)
    put(c,'game:'+stamp,mid,end)
    # Closed recent games are isolated from historical metrics and prospective serving.
    put(c,('recent:' if recent else 'eligible:')+mid,dict(group=m['format']+'/'+m['gender'],day=day(m['start']),sha=digest(seq),
        mid=mid,cut=day(summary['studyStart'])),end,total)
    observed=max(v['observed'] for v in (summary,closed,*pages))
    check(observed<=t+60)
    data=learn.profile(m,seq,observed)
    annotations=learn.notes(c,mid,seq,min(t,observed))
    data.update(commented=sum(bool(x.get('evidence'))for x in annotations.values()),
                explicit=sum(bool(x.get('reported'))for x in annotations.values()),
                mentioned=sum(bool(x.get('mentions'))for x in annotations.values()))
    put(c,'pattern78:'+mid,data,end)
    names=[]
    def retain(c,k,v,until):
        names.append(k)
        put(c,k,v,until)
    scope=learn.scope(m)
    # Provider identities are permanent within this licensed archive. No name-only joins.
    for a,pid in enumerate(m['ids']):retain(c,'team:'+pid+':'+mid,dict(name=m['teams'][a],day=day(m['start'])),end)
    if m['ground']:retain(c,'venue:'+r.key(m['ground'])+':'+mid,m['venue'],end)
    for pid,person in m['people'].items():
        sides=[m['ids'][n] for n,v in enumerate(m['squad']) if pid in v]
        retain(c,'player:'+r.key(pid)+':'+mid,dict(person,teams=sides,day=day(m['start']),format=m['format'],gender=m['gender']),end)
    for inning,bb in seq.items():
        for pid in {v[k] for v in bb for k in ('batter','bowler')}:
            bat=[v for v in bb if v['batter']==pid]
            bowl=[v for v in bb if v['bowler']==pid]
            key='form:'+digest([m['format'],m['gender'],pid])+':'+mid+':'+inning
            retain(c,key,dict(start=m['start'],available=observed,scope=scope,ground=m['ground'],tour=m['tour'],match=mid,
                runs=sum(x['bat'] for x in bat),balls=sum(not x['wide'] for x in bat),
                wickets=sum(x['wicket'] and x['kind'] not in ('run_out','retired_hurt') for x in bowl),
                legal=sum(x['legal'] for x in bowl),faced=len(bat),bowled=len(bowl)),end)
        for pair in {(b['batter'],b['bowler']) for b in bb}:
            sample=[x for x in bb if (x['batter'],x['bowler'])==pair]
            value=dict(start=m['start'],available=observed,scope=scope,tour=m['tour'],ground=m['ground'],runs=sum(x['bat'] for x in sample),
                balls=sum(x['legal'] for x in sample),dismissals=sum(x['dismissed']==pair[0] and x['kind'] not in ('run_out','retired_hurt') for x in sample))
            retain(c,'pair:'+digest([m['format'],m['gender'],*pair])+':'+mid+':'+inning,value,end)
    put(c,'derived78:'+mid,dict(keys=names,game='game:'+stamp),end)
def visible78(v,m,scope,until,now):
    if until and until<=now or not day(v['start'])<day(m['start']):return False
    if v.get('available',0)>min(now,m.get('received') or now):return False
    if v.get('scope'):return v['scope']==scope
    return bool(m.get('tour') and v.get('tour')==m['tour'])
def form(c,m,pid,role):
    now=time.time();scope=learn.scope(m)
    values=sorted((v for _,v,_,until,_ in listing(c,'form:'+digest([m['format'],m['gender'],pid])+':')
        if v[role] and visible78(v,m,scope,until,now)),key=lambda x:-x['start'])
    def stats(items):
        return dict(n=len({v['match'] for v in items}),**{k:sum(v[k] for v in items) for k in ('runs','balls','wickets','legal')})
    selected={str(n):stats(values[:n]) for n in (3,5,10,20)}
    for months in (12,24):
        selected[str(months)+'m']=stats([x for x in values if m['start']-x['start']<=months*365.25*7200])
    selected['year']=stats([x for x in values if day(x['start'])[:4]==day(m['start'])[:4]])
    selected['season']=stats([x for x in values if m.get('tour') and x.get('tour')==m['tour']])
    selected['venue']=stats([x for x in values if m.get('ground') and x.get('ground')==m['ground']])
    selected['all']=stats(values)
    return selected
def duel(c,m):
    keys=[m.get('striker'),m.get('bowler')]
    if not all(keys):return
    now=time.time();scope=learn.scope(m)
    records=[z for _,z,_,until,_ in listing(c,'pair:'+digest([m['format'],m['gender'],*keys])+':') if visible78(z,m,scope,until,now)]
    forms=[form(c,m,p,k) for p,k in zip(keys,('faced','bowled'))]
    if not records and not any(v['all']['n'] for v in forms):return
    def stats(items):return {k:sum(z[k] for z in items) for k in ('runs','balls','dismissals')}
    allrows=stats(records)
    d=dict(overall=allrows,scope=m['format']+' · '+(scope if scope in ('Domestic','International') else 'Same competition'),through=day(max((z['start'] for z in records),default=m['start']-86400)),label='Limited data',
        why='Verified provider IDs. Descriptive sample only, no validated advantage.',
        year24=stats([x for x in records if m['start']-x['start']<=730*86400]),
        venue=stats([x for x in records if m['ground'] and x['ground']==m['ground']]),
        league=stats([x for x in records if m['tour'] and x['tour']==m['tour']]))
    d['selected24']=d['year24']
    d['recent66']=[v['5'] for v in forms]
    d['windows69']=[{k:v[k] for k in ('5','10','20','year','24m')} for v in forms]
    return dict(start=m['start'],keys=keys,duel=d)
def laptop(cfg):
    try:
        return _laptop82(cfg)
    finally:
        if cfg.get('role')=='Laptop' and not (r.core.DATA/'server35.flag').exists():
            try:
                import history82,profiles83
                source=profiles83.read('roan66',cfg) if cfg.get('transfer') and route(cfg) else None
                signal=source[1] if source else {}
                if not (signal.get('usage69',{}).get('archivePaused82') or (signal.get('control83') or {}).get('paused')):
                    history82.refresh(r.core.ROOT,seconds=7)
                    if source and signal.get('control83'):
                        with contextlib.closing(connect()) as c:profiles83.pump(c,cfg,source,time.time())
            except (ValueError,TypeError,KeyError,AttributeError,OSError,sqlite3.Error) as exc:
                print('Archive projection deferred',type(exc).__name__)

def _laptop82(cfg):
    check(cfg.get('role')=='Laptop' and cfg.get('transfer') and not (r.core.DATA/'server35.flag').exists())
    t=time.time()
    if not wire.exchange_path(cfg,'roan66').exists() and not (r.core.DATA/'roanuz66').exists():return
    with contextlib.closing(connect()) as c:
        with c:c.execute("delete from cg_ext_roanuz66 where v_end>0 and v_end<=?",(t,))
        drop_expired(cfg,'receipt66',t)
        try:m=wire.receive('roan66',cfg) if route(cfg) else None
        except ValueError:m=None
        if m and m[1].get('profileOnly83'):m=None
        if m:
            manifest,p=m
            previous=None
            if get(c,'imported')==p['ticket']:
                # A resubmitted ticket may be identical across app versions. Do not
                # trust an old receipt. Revalidate seen rows and rebuild it below.
                try:previous=wire.receive('receipt66',cfg)
                except ValueError:pass
            if previous and previous[1].get('ticket')==p['ticket'] and previous[1].get('rows')==len(p['items']):
                status=get(c,'work',{})
                if channels_ready():run_learning(c)
                if status!=get(c,'work',{}) or get(c,'lastReport')!=get(c,'work',{}):
                    entry=previous[1];entry['report'].update(at=t,fits71=learn.fits(c,t),**get(c,'work',{}))
                    wire.release('receipt66',entry,cfg,min(manifest['expires'],previous[0]['expires']))
                    with c:put(c,'lastReport',get(c,'work',{}),manifest['expires'])
                return
            with c:
                # Save pending IDs before archive commit, so an interrupted import can resume.
                for item in p['items'].values():
                    if item['mid']:put(c,'todo:'+r.key(item['mid']),True,item['keep'])
            archive(c,p,t)
            if p.get('usage69'):
                with c:put(c,'usage69',p['usage69'],manifest['expires'])
            pairs={};extras={}
            for name,*_ in list(listing(c,'todo:')):
                mid=name[5:]
                try:
                    with c:
                        materialize(c,mid,t)
                        match=get(c,'snap:'+mid+':match')
                        if match and match['value']['status']=='Live' and (d:=duel(c,match['value'])):pairs[mid]=d
                        remove(c,name)
                except (KeyError,ValueError,TypeError,IndexError):
                    with c:put(c,'hold:'+mid,'Incomplete or unresolved identity',manifest['expires']);remove(c,name)
            # Current and near-term context can ride a normal encrypted receipt, including after upgrade.
            if p['items'] and any(i.get('schema')==66 for i in p['items'].values()):
                with c:
                    candidates=[]
                    for packed,e in c.execute("select v_body,v_end from cg_ext_roanuz66 where id glob 'snap:*:match' and v_end>?",(t,)):
                        entry=r.unpack(packed)['value']
                        if entry['status']=='Live' or abs(entry['start']-t)<2*86400:candidates.append((entry,e))
                    # Profile generation runs after the index refresh, independently of this ticket.
                    for match,until in sorted(candidates,key=lambda pair:(pair[0]['status']!='Live',abs(pair[0]['start']-t)))[:32]:
                        try:
                            info=mx.context(c,match,t)
                            if info:extras[match['mid']]=dict(info,until=until)
                            # The raw receipt only carries short-lived match context.
                        except (sqlite3.Error,OSError,AttributeError,ValueError,KeyError,TypeError):continue
            # Commit + independent readback precede the acknowledgement.
            with contextlib.closing(connect()) as checkdb:
                check(all(get(checkdb,'seen:'+h) for h in p['items']))
            status=get(c,'work',{})
            verified=sum(bool(x.get('permanent')) for _,x,*_ in listing(c,'link:'))
            fits=learn.fits(c,t)
            scores=[]
            if p['items']:
                try:
                    import ledger80
                    scores=ledger80.refresh(c,t)
                except (ValueError,TypeError,KeyError,IndexError,ArithmeticError,OSError,sqlite3.Error):
                    # Keep the acknowledgement available. Never turn an audit failure into a score.
                    scores=[]
            report=dict(at=t,verified=verified,scores80=scores,fits71=fits,path=str(directory()),bytes=(directory()/'research.sqlite').stat().st_size,free=shutil.disk_usage(directory()).free,
                eligible=c.execute("select coalesce(sum(v_count),0) from cg_ext_roanuz66 where id glob 'eligible:*'").fetchone()[0],**status)
            try:
                import career82
                report['archive82']=career82.report(r.core.ROOT)
                bad=[k[5:] for k,v,_,ttl,_ in listing(c,'link:') if ttl>t and v.get('conflict')]
                report['review82']=dict(conflicts=len(bad),names=bad[:15])
            except (OSError,sqlite3.Error,ValueError,KeyError):pass
            wire.release('receipt66',dict(ticket=p['ticket'],rows=len(p['items']),report=report,duels=pairs,context69=extras,counts72=sense72.export(p.get('want72') or [],t)),cfg,manifest['expires'])
            with c:put(c,'imported',p['ticket'],manifest['expires'])
        if channels_ready():
            run_learning(c)
            # The first receipt is durable even if the model job is interrupted.
            # Refresh only this ticket, and never carry a report past its input lease.
            if m and time.time()<manifest['expires']:
                update=get(c,'work',{})
                if update!=status:
                    previous=wire.receive('receipt66',cfg)
                    if previous and previous[1].get('ticket')==p['ticket']:
                        entry=previous[1];entry['report'].update(at=time.time(),fits71=learn.fits(c,time.time()),**update)
                        wire.release('receipt66',entry,cfg,min(manifest['expires'],previous[0]['expires']))
                        with c:put(c,'lastReport',update,manifest['expires'])
        if m and route(cfg) and manifest['expires']>time.time():
            try:prepare_patterns81(c,time.time())
            except (OSError,sqlite3.Error,ValueError,TypeError,IndexError,ArithmeticError,AttributeError,KeyError):
                pass

def prepare_patterns81(c,t):
    """Run only on the laptop, after the durable receipt. No provider requests."""
    import league76, memory37
    if not (r.core.DATA/'memory37.db').is_file() or (r.core.DATA/'server35.flag').exists():return
    with contextlib.closing(memory37.open_db(True)) as mem:
        marker=mem.execute('select max(id) from revisions').fetchone()[0]
    active=[]
    for blob,end in c.execute("select v_body,v_end from cg_ext_roanuz66 where id glob 'snap:*:match' and v_end>?",(t,)):
        v=r.unpack(blob)
        if not isinstance(v,dict):continue
        match=v.get('value')
        if not isinstance(match,dict) or match.get('status') not in ('Live','Upcoming') or match.get('format') not in league76.LIMIT:continue
        if not match.get('mid') or not match.get('start') or match['start']>t+172800:continue
        active.append((match,end))
    began=time.monotonic()
    for match,until in sorted(active,key=lambda z:(z[0]['status']!='Live',z[0]['start'])):
        if time.monotonic()-began>20:break
        key='historyFlow81:'+r.key(match['mid'])
        fingerprint=r.digest(['flow-v1',marker,mx.cohort(match),r.day(t)])
        if get(c,key,{}).get('fingerprint')==fingerprint:continue
        try:
            value=league76.flow_tables(match,t)
            if until<=time.time():continue
            with c:put(c,key,dict(fingerprint=fingerprint,scope=mx.cohort(match),before=r.day(t),table=value),until)
        except (OSError,sqlite3.Error,ValueError,TypeError,IndexError,ArithmeticError,AttributeError,KeyError):
            continue

def channels_ready():
    import channels44
    return channels44.training_ready()
def run_learning(c):
    import rz_train66
    learn.refresh(c,time.time())
    rz_train66.cycle(c)
