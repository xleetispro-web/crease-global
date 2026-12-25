"""Separate, append-only experimental journal. The original prediction remains immutable."""
import json,math,time,hashlib,zlib,logging,datetime as dt
from pathlib import Path
from contextlib import closing
from functools import lru_cache
ROOT=Path(__file__).resolve().parent
CANON=lambda x:json.dumps(x,ensure_ascii=True,allow_nan=False,sort_keys=True,separators=(',',':')).encode()
SHA=lambda x:hashlib.sha256(x).hexdigest()
JCOLS='seq,kind,id,innings,pos,revision,condition_version,model_version,cutoff,created,parent,payload,seal'
GENESIS='0'*64
def init(c):
    c.executescript((ROOT/'migration05.sql').read_text(encoding='utf8'))
def _pack(x):return zlib.compress(CANON(x),2)
def _read(raw):return json.loads(zlib.decompress(raw))
def _seal(prev,row):return SHA(CANON([prev,*row[:-1],SHA(row[-1])]))
def record(c,kind,key,inning,pos,rev,version,model,cut,created,payload):
    parent='predictions' if kind=='revision' else 'outcomes'
    anchor=c.execute('select hash from chain where id=? and pos=? and kind=?',(key,pos,parent)).fetchone()
    if not anchor:raise ValueError('Missing score seal')
    last=c.execute('select seq,seal from condition_journal order by seq desc limit 1').fetchone() or (0,GENESIS)
    row=(last[0]+1,kind,key,inning,pos,rev,version,model,float(cut),float(created),anchor[0],_pack(payload))
    c.execute('insert into condition_journal values(?,?,?,?,?,?,?,?,?,?,?,?,?)',(*row,_seal(last[1],row)))
def verify(c):
    if not c.execute("select 1 from sqlite_master where type='table' and name='condition_journal'").fetchone():return None
    n=0;prev=GENESIS
    for row in c.execute('select '+JCOLS+' from condition_journal order by seq'):
        n+=1
        parent='predictions' if row[1]=='revision' else 'outcomes'
        anchor=c.execute('select hash from chain where id=? and pos=? and kind=?',(row[2],row[4],parent)).fetchone()
        if row[0]!=n or not anchor or row[10]!=anchor[0] or _seal(prev,row[:-1])!=row[-1]:
            raise ValueError('Condition journal seal mismatch')
        prev=row[-1]
    return dict(n=n,head=prev)
def _policy(data,now):
    """A separate prior authorization. Changing the allowlist cannot grant retrospective consent."""
    path=data/'condition-study.json'
    try:
        if not path.is_file() or path.is_symlink() or path.stat().st_size>64000:return {}
        cfg=json.loads(path.read_bytes())
        if (cfg.get('owner_approved') is not True or cfg.get('training_and_retention') is not True
            or not isinstance(cfg.get('rights_ref'),str) or not cfg['rights_ref'].strip()
            or not isinstance(cfg.get('sources'),dict) or not isinstance(cfg.get('matches'),list)
            or not all(type(k)==str and k.startswith('live-') for k in cfg['matches'])):return {}
        start,end=[dt.datetime.fromisoformat(cfg[k]) for k in ('start','expires')]
        if any(x.utcoffset() is None for x in (start,end)) or not start.timestamp()<=now<end.timestamp():return {}
        return dict(cfg,token=SHA(CANON(cfg)))
    except (OSError,TypeError,ValueError,KeyError,OverflowError,AttributeError):return {}
def permit(data,key,cut):
    cfg=_policy(data,cut)
    return cfg.get('token') if key in cfg.get('matches',[]) else None
def pair_clock(data,key,sources,arrays,now):
    """Use only a previously approved pair of actual delivery clocks. Never use last-update fields."""
    cfg=_policy(data,now)
    if key not in cfg.get('matches',[]) or len(arrays)!=2 or not all(arrays):return {}
    groups=[cfg['sources'].get(k) for k in sources]
    if not all(isinstance(g,str) and g.strip() for g in groups) or len({g.casefold().strip() for g in groups})!=2:return {}
    if len(arrays[0])!=len(arrays[1]) or len(sources)!=2 or len(set(sources))!=2:return {}
    # Preserve actual paired occurrence times, never an HTTP arrival or edit.
    pairs=list(zip(*arrays))
    rolling=hashlib.sha256()
    chain=[]
    for t in pairs:
        rolling.update(CANON(sorted(zip(sources,t))))
        chain.append(rolling.hexdigest())
    return dict(token=cfg['token'],sources=list(sources),events=pairs,chain=chain,
                times=[min(a,b) if abs(a-b)<=2 else None for a,b in pairs])
def state(c,key,m,cut):
    import conditions,sports_news
    snap=conditions.snapshot(c,key,m,cut)
    import core
    news=sports_news.freeze(c,key,m,core.DATA,cut)
    snap['news']=news['features']
    snap['news_refs']=news['refs']
    import live_validation
    intel=live_validation.signals(c,key,m,cut,news.get('offset',0))
    snap['intel']=intel
    snap['version']=SHA(CANON([snap['version'],snap['news'],snap['news_refs'],intel.get('version')]))
    return snap
def _model(data,cut,key):
    import condition_training
    model=condition_training.load(data,cut)
    if model:
        rule=permit(data,key,cut)
        if not rule or model.get('operational') is not False or set(model.get('authorizations',[]))!={rule}:model=None
    return model,('none' if not model else str(model.get('version','candidate'))+'-'+SHA(CANON(model))[:16])
def _last(c,key,pos,limit=1):
    return list(c.execute('select revision,created,condition_version,model_version,payload,cutoff from condition_journal where id=? and pos=? and kind=? order by revision desc limit ?',(key,pos,'revision',limit)))
def _changes(before,after):
    out=[]
    for name in ('values','forecast'):
        old=before.get(name,{}) or {};new=after.get(name,{}) or {}
        for k in sorted(set(old)|set(new)):
            if old.get(k)!=new.get(k):out.append(('forecast.' if name=='forecast' else '')+k)
    for name in ('conflicts','news'):
        if before.get(name,[])!=after.get(name,[]):out.append(name)
    return out
def revise(c,key,m,balls,p,data,cut=None):
    """Called by serialized ingestion or a reviewed owner action. A cached page cannot create revisions."""
    import condition_engine,world
    cut=time.time() if cut is None else cut
    row=c.execute('select pos,status,stamp from matches where id=?',(key,)).fetchone()
    if not row or row[1]!='Live' or not -2<=cut-row[2]<=90 or row[0]!=len(balls) or not p or p.get('origin')!='Live' or not p.get('verified'):return
    pos=row[0]
    if c.execute('select 1 from outcomes where id=? and pos=?',(key,pos)).fetchone():return
    original=c.execute('select created,model from predictions where id=? and pos=?',(key,pos)).fetchone()
    if not original or cut<original[0]:return
    snap=state(c,key,m,cut)
    model,label=_model(data,cut,key)
    descriptor=original[1]+'|'+label
    previous=_last(c,key,pos)
    rev=1;prior={}
    if previous:
        n,stamp,version,variant,raw,_=previous[0]
        if stamp>cut or (version,variant)==(snap['version'],descriptor):return
        prior=_read(raw);rev=n+1
    payload=dict(snapshot=snap,study=permit(data,key,cut),legal=p['clock']['legal'])
    mapped=world.mapped(key,m,balls)
    f=condition_engine.features(m,mapped,p,snap)
    base=condition_engine.targets(p,m,mapped)
    import live_validation
    payload['trial']=live_validation.news_trial(c,m,p,snap,base,payload['study'],cut)
    candidate=condition_engine.predict(m,mapped,p,snap,f,model)
    active=candidate.get('status')=='Shadow'
    if active and payload.get('study') and model:
        try:
            import condition_training
            diagnostics=condition_training.freeze_fields(m,f,base,candidate,model)
            if diagnostics:payload['field_pairs']=diagnostics
        except Exception as exc:
            logging.warning('Conditional field comparisons unavailable (%s)',type(exc).__name__)
    shadow=candidate.get('targets') or {} if active else {}
    changed=_changes(prior.get('snapshot',{}),snap)
    prior_shadow=prior.get('shadow',{})
    numeric=[k for k in sorted(set(shadow)|set(prior_shadow)) if k in shadow and k in prior_shadow and shadow[k]!=prior_shadow[k]]
    if not previous:reason='Initial evidence check'
    elif label!=prior.get('variant'):reason='Experimental model availability changed'
    elif changed:reason='Condition inputs changed'
    else:reason='Source or freshness updated'
    if previous and active and not prior_shadow:reason+=' · shadow estimate now available'
    elif previous and not active and prior_shadow:reason+=' · shadow estimate withdrawn'
    elif previous and numeric:reason+=' · experimental values revised'
    elif previous:reason+=' · no numerical change'
    payload.update(features=f,base=base,shadow=shadow,variant=label,reason=reason,changed=changed,numeric=numeric,
        used=candidate.get('used',[]) if active else [],status='Shadow' if shadow else 'Unavailable',
        detail=str(candidate.get('reason') or 'Research only')[:500],calibration=candidate.get('calibration'),
        support=candidate.get('support'),prefix=p.get('prefix'))
    if payload['study']:
        try:
            import prospective54
            payload['receipt54']=prospective54.freeze(key,m,balls,p,cut,row[2],rev,
                p.get('identity'),snap['version'])
        except Exception as exc:
            payload['receipt54Error']=type(exc).__name__
        try:
            import gating44
            challenger=gating44.shadow(c,data,m,mapped,p,f,cut,snap,base,shadow,label)
            if challenger:
                payload['gating44']=challenger
        except Exception as exc:
            logging.warning('Shadow held (%s)',type(exc).__name__)
    created=time.time()
    if created<cut or created-row[2]>90:return
    record(c,'revision',key,2 if m['target'] else 1,pos,rev,snap['version'],descriptor,cut,created,payload)
    return rev
def refresh(c,key,m,balls,p,data):
    # Experimental failures must never drop a live score, rollback its settlement or replace an official prediction.
    try:return revise(c,key,m,balls,p,data)
    except Exception as exc:
        logging.warning('Conditions unavailable (%s)',type(exc).__name__)
        return None
def close_delivery(c,key,m,pos,received,clock):
    """Precommitted rule. Only the last eligible pre-event revision is usable. No post-hoc best revision."""
    event=None
    if clock and pos<len(clock['times']):event=clock['times'][pos]
    official=c.execute('select created from predictions where id=? and pos=?',(key,pos)).fetchone()
    valid=bool(official and event and official[0]<event<=received and 0<=received-event<=90)
    selected=None
    if valid:
        selected=c.execute("""select revision,condition_version,model_version,created,payload from condition_journal
            where kind='revision' and id=? and pos=? and created<? and cutoff<? order by revision desc limit 1""",
            (key,pos,event,event)).fetchone()
    if selected and _read(selected[4]).get('study')!=clock.get('token'):selected=None
    decision='Eligible' if selected else ('Unavailable event clock' if event is None else 'No eligible authorized pre-event revision')
    record(c,'settlement',key,2 if m['target'] else 1,pos,selected[0] if selected else 0,
        selected[1] if selected else '-',selected[2] if selected else '-',received,received,
        dict(event=event,received=received,settled_at=time.time(),decision=decision,
               pair54=dict(study=clock.get('token') if clock else None,
                           chain=clock['chain'][pos] if clock and pos<len(clock.get('chain',[])) else None,
                           events=clock['events'][pos] if clock and pos<len(clock.get('events',[])) else None),
               sources=clock.get('sources',[]) if clock else []))
def _clean_field(r):
    return {k:r.get(k) for k in ('proof','source','family','mode','kind','speaker','summary','ref','status','observed','issued','valid','received','expires','uncertainty','values')}
def public(c,key,m,pos,status,stamp,now,full=False):
    """Shared read-only projection. Never issue a forecast on a Telegram read or page refresh."""
    blank=dict(status='Unavailable',used=[],reason='No eligible pre-delivery conditions for this historical position.',
               values={},forecast={},records=[],conflicts=[],stale=0,history=[],shadow={},base={},sources={})
    if status not in ('Live','Conflict'):return blank
    if status=='Conflict' or not -2<=now-stamp<=90:
        return dict(blank,reason='Feed stale or disputed. Forecast suspended.')
    snap=state(c,key,m,now)
    records=snap.get('records') or []
    recent=_last(c,key,pos,8 if full else 1)
    blank.update(values=snap['values'],forecast=snap.get('forecast',{}),sources=snap.get('sources',{}),
        stale=len(snap.get('stale',[])),conflicts=snap.get('conflicts',[]),version=snap['version'],
        records=[_clean_field(r) for r in sorted(records,key=lambda x:not x.get('selected'))[:40]] if full else [],
        latest=max((r['received'] for r in records),default=None))
    intel=snap.get('intel') or {}
    blank['newsSignals']=dict(facts=len(intel.get('facts',[])),opinions=len(intel.get('opinions',[])),used=False)
    if not recent:
        return dict(blank,reason='Current observations only. No eligible forecast at this position.')
    revision,created,version,model,raw,cut=recent[0]
    item=_read(raw)
    if full:
        for r,t,v,variant,b,when in recent:
            x=_read(b)
            blank['history'].append(dict(revision=r,created=t,cutoff=when,reason=x['reason'],changed=x['changed'],numeric=x['numeric'],
                evidence=[_clean_field(z) for z in x['snapshot']['records'][:4]]))
    blank.update(revision=revision,created=created,cutoff=cut,base=item['base'],changed=item['changed'],numeric=item['numeric'])
    if item.get('shadow'):
        import core
        current,variant=_model(core.DATA,now,key)
        if not current or variant!=item.get('variant'):return dict(blank,reason='Experimental model expired or changed. A fresh review is required.')
    if version!=snap['version']:
        return dict(blank,reason='Evidence changed since the last review. Awaiting a fresh check.')
    if item.get('trial',{}).get('predictions'):
        import live_validation
        trial=live_validation.view_trial(c,key,pos,now)
        if trial:
            pick=trial['outputs'].get(trial['selected'])
            blank['newsSignals']['used']=bool(pick and pick!=trial['base'])
    return dict(blank,status=item['status'],used=item['used'],reason=item['reason'],detail=item['detail'],
        calibration=item.get('calibration'),shadow=item['shadow'])
