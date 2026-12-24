"""Laptop-only, temporary, retrospective comparison for signed and licensed relay records."""
from collections import defaultdict
import hashlib,json,time
import incremental31 as inc,field32,relay38
import licensed_window

def join(x,attempts,mapping,registry,clock_rows,words,grants,now,technical=False):
    # Only current, unambiguous revisions may identify a target clock.
    fid,n=x['id'],x['innings']
    sm=mapping['sportmonks']
    if (sm['fixture'],sm['venue'],mapping['format'],mapping['gender'],mapping['target'],inc.p.instant(mapping['start']))!=(
        fid,x['venue_id'],x['format'],x['gender'],x['target'],x['start']):return {}
    active={}
    for record in clock_rows:
        r=record['data']
        if r['fixture']!=mapping['id'] or r['inning']!=n or r['expires']<=now:continue
        if r['scope']!=record['scope'] or r['expires']!=record['expires']:return {}
        key=(r['seq'],r['received'])
        if key not in active or r.get('until') is not None:active[key]=r
    clocks={};prior=[];advanced={};available=0
    for r in sorted((row for row in active.values() if row.get('until') is None),key=lambda k:k['seq']):
        i=len(clocks)
        if i>=len(attempts) or r['seq']!=i+1:return {}
        did,b,z,bat,runs,legal,w,wide,nb=attempts[i]
        if (r['sm'],r['runs'],r['bat'],r['wicket'],r['extra']=='wide',r['extra']=='no_ball')!=(did,runs,bat,w,wide,nb):return {}
        if not (x['start']<=r['event']<=r['received']<=now) or (i and clocks[i-1]>=r['event']):return {}
        for role,table,pid in [('batter','batters',b),('bowler','bowlers',z)]:
            if not r[role] or registry.get(sm[table].get(str(pid)))!=r[role]:return {}
        clocks[i]=r['event']
        if technical:
            # Retrospective server-time comparison. The target supplies a cutoff only.
            # Its shot, runs, contact and pitch coordinates cannot enter its own model.
            if prior and available<r['event']:
                feat=inc.advanced(prior[-12:])
                if feat:advanced[i]=feat
            if not all(k in r for k in ('updated','shot','contact','variation','px','py')):return {}
            if type(r['updated']) not in (int,float) or not 0<r['updated']<=r['received']:return {}
            available=max(available,r['received'],r['updated'])
            prior.append(r)
    if technical:return advanced
    newest={};conflicts=set()
    for item in words:
        game,innings,did=item['key']
        if game!='sm-'+str(fid) or innings!=n:continue
        row=item['data'];feed=row['feed'];grant=grants.get(feed)
        if not grant or not grant['fit'] or fid not in grant['ids'] or item['scope']!=grant['scope']:continue
        if not grant['start']<=item['received']<=now<grant['end'] or grant['end']!=item['expires']:continue
        k=(feed,str(did))
        if k in newest and newest[k]['proof']!=row['proof']:conflicts.add(k)
        newest[k]=dict(row,delivery=did,scope=item['scope'],received=item['received'],expires=item['expires'])
    return field32.prefix_join([v for k,v in newest.items() if k not in conflicts],x,attempts,clocks,grants,now)

def checked_examples(data,games,cfg,words,clocks,grants,now,technical=False):
    # Match the existing historical comparator. A later laptop receipt never becomes live evidence.
    groups=defaultdict(list);past={}
    def day(pair):return next(iter(pair[1]['rows'].values()))[0]['date']
    for date,items in inc.itertools.groupby(sorted(games.items(),key=day),day):
        batch=dict(items)
        for fid,game in batch.items():
            for n,(x,attempts) in game['rows'].items():
                if x['id']!=fid or x['innings']!=n or x['date']!=date:continue
                group=inc.f.key(x['format'],x['gender'])
                current=inc.sx.current(data,group,date)
                if not current or current[1]['through']>=date:continue
                mapped=[g for g in cfg['fixtures'] if g['sportmonks']['fixture']==fid]
                if len(mapped)!=1:continue
                notes=join(x,attempts,mapped[0],cfg['observations26']['registry'],clocks,words,grants,now,technical)
                if not notes:continue
                priors=inc.ip.profiles({k:v for k,v in past.items() if v['changed']<x['start']})
                version,model,_,_=current
                state=inc.f.State(x['format'],n,x['target'])
                site=inc.sx.context(x['venue'],x['league'],x['batting_team'],n)
                window=[]
                for j,(event,r) in enumerate(zip(x['events'],attempts,strict=True)):
                    if j and not state.free and j in notes:
                        v=state.features()
                        if v[1] in model['dist']:
                            y=inc.sx.adjust(inc.sx.raw(model,v,state,site)[0],model['coeff'])
                            window.append((date,fid,r[6],y,inc.history(priors,x,state),notes[j]))
                    state.update(dict(event,batter_id=str(r[1]) if r[1] else None,bowler_id=str(r[2]) if r[2] else None))
                groups[group,version].extend(window)
        past.update(batch)
    return groups

def relay_mapping(data,now):
    # Same authorization as incremental31.paired. That reader needs a local
    # provider DB. Here the only clock source is the checked relay inbox.
    try:
        cfg=inc.p.configuration(data/'providers.json')
        inc.obs.grant(cfg,now)
        if cfg['observations26'].get('private_transfer') is not True:return {}
        inc.p.approved_credentials(data,cfg)
        return cfg
    except Exception:
        return {}

def primary(data,last,model_version='',receive=True):
    # The primary feed has its own lease, receipts and evaluation. It must not
    # depend on permission for commentary, a second vendor or external clocks.
    now=time.time()
    if (data/'server35.flag').exists():return dict(state='Laptop only')
    sm=inc.rights(data,now)
    if not sm.get('transfer'):
        return dict(state='Hold: scoped retention, private transfer and internal training required')
    if not receive:return dict(state='Waiting for a healthy primary relay')
    if not (data/'research31.db').exists():return dict(state='Awaiting settled cards',games=0,rows=0)
    bank=inc.authorized(inc.buffer(data,{},sm,now),sm,now)
    if not bank:return dict(state='Awaiting 48h-stable closed cards',games=0,rows=0)
    key=hashlib.sha256(json.dumps(['primary-v1',sm['token'],inc.signature(bank,sm,now),model_version]).encode()).hexdigest()
    if key==last.get('input') and now<last.get('until',0):return last
    result=inc.rebuild(data,bank,sm,now,{})
    if time.time()>=sm['end'] or sm!=inc.rights(data,time.time()):return dict(state='Scope changed')
    again=inc.authorized(inc.buffer(data,{},sm,time.time()),sm,time.time())
    if inc.signature(bank,sm,now)!=inc.signature(again,sm,time.time()):return dict(state='Correction pending')
    groups=[item for item in result['groups'] if item['provider']=='Sportmonks']
    n=sum(len(seq) for game in bank.values() for _,seq in game['rows'].values())
    fitted=any(item.get('trained',0)>0 and item.get('test',0)>0 for item in groups)
    return dict(state='Shadow evaluated' if fitted else 'Collecting eligible chronological folds',
        until=sm['end'],input=key,games=len(bank),rows=n,groups=groups,checked=time.time(),
        evaluated_at=time.time() if fitted else None)

def run(data,last,model_version='',receive=True,technical=False):
    now=time.time()
    sm=inc.rights(data,now)
    cfg=relay_mapping(data,now)
    grants=field32.grants(data,now)
    scopes=licensed_window.limits(sm if sm.get('transfer') else {},cfg,grants,inc,now)
    if not scopes or not receive:
        licensed_window.window(data,scopes,now)
        if technical:return dict(state='Waiting for aligned advanced data rights and receipt')
        return dict(state='Waiting for aligned training and clock permissions')
    streams=(('sr','obs'),) if technical else (('words','commentary'),('sr','obs'))
    packets=((src,r) for src,kind in streams for r in relay38.as_of(src,now,kind))
    words,clocks=licensed_window.window(data,scopes,now,packets)
    if technical:words=[]
    receipts=dict(received=len(words),clocks=len(clocks),
                  last_receipt=max((r['available'] for r in words+clocks),default=None))
    if technical and not clocks:return dict(state='Awaiting aligned advanced observations',**receipts)
    if not technical and (not words or not clocks):return dict(state='Awaiting eligible commentary and event clocks',**receipts)
    games=inc.authorized(inc.buffer(data,{},sm,now),sm,now)
    if not games:return dict(state='Awaiting settled matches',**receipts)
    # A replacement, revocation or expiry changes the digest. Only counts are retained.
    key=hashlib.sha256(json.dumps([technical,model_version,inc.signature(games,sm,now),sorted(r['proof'] for r in words+clocks)]).encode()).hexdigest()
    if last.get('input')==key and now<last.get('until',0):return last
    until=min(sm['end'],*(r['until'] for r in words+clocks))
    groups=checked_examples(data,games,cfg,words,clocks,grants,now,technical)
    result=[]
    for (g,v),rows in groups.items():
        if time.time()>=until:return dict(state='Expired')
        metrics=inc.compare(rows,True)
        result.append(dict(group=g,trained=metrics.get('trained',0),blend=metrics.get('blend',0),
                           **{k:metrics[k]for k in ('eligible','used','test','games','decision','engines')}))
    if time.time()>=until:return dict(state='Expired')
    if inc.rights(data,time.time())!=sm or relay_mapping(data,time.time())!=cfg:return dict(state='Permission changed')
    if inc.signature(inc.buffer(data,{},sm,time.time()),sm,time.time())!=inc.signature(games,sm,now):return dict(state='Correction pending')
    evaluated=any(row['trained'] and row['test'] and row['engines'] for row in result)
    return dict(state='Retrospective only' if evaluated else
                ('Collecting aligned examples' if any(row['eligible'] for row in result) else 'No eligible historical alignment'),
                evaluated_at=time.time() if evaluated else None,
                input=key,until=until,groups=result,**receipts)
