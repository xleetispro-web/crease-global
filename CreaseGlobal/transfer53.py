"""Bidirectional, derived CGIM snapshots. Neither a licence nor a model promotion.
Only the laptop builds profiles. No credentials, scripts, free text commentary or raw balls on this wire.
"""
import json, time, re, threading
from pathlib import Path
import core, vault, sync35 as wire, matrix53 as mx, incremental31
from sync35 import check, enc, sha
LOCK=threading.RLock()
FILE='profile53.dpapi'
MAX=12
NAMES=('roster53','profiles53','receipt53')

def grant(cfg,now):
    # An SM research grant alone never implies a right to export derived profiles or display them.
    m=core.DATA/'manager35'
    rule=m/'derived53.dpapi'
    if not cfg.get('transfer') or not rule.is_file() or rule.is_symlink():return
    server=(core.DATA/'server35.flag').is_file()
    if cfg['role']!=('Server' if server else 'Laptop'):return
    sm=incremental31.rights(core.DATA,now)
    if not sm.get('transfer'):return
    p=json.loads(vault.read(rule))
    if not (p.get('version')==mx.REV and p.get('source')==sm['token'] and p.get('permitted') is True and
            p.get('licence')=='Cricsheet ODC-By' and p.get('basis') and now<p['end']<=sm['end']):return
    return dict(scope=sha(enc([mx.REV,p,sha(bytes.fromhex(cfg['key']))])),end=p['end'],ids=sm['ids'],
        display=p.get('display') is True and bool(p.get('displayBasis')),start=sm['start'])

def local():
    p=wire.local()/FILE
    check(not p.is_symlink() and not p.is_junction() and (not p.exists() or p.stat().st_nlink==1))
    return p

def load(g):
    p=local()
    if p.is_file():
        check(p.stat().st_size<=48*1024**2)
        d=json.loads(vault.read(p))
        if d.get('scope')==g['scope']:return d
    return dict(scope=g['scope'],request={},active={},previous={},sent=0,observed=0)

def save(d):
    raw=enc(d)
    check(len(raw)<40*1024**2)
    wire.save(local(),vault.transform(raw,True))

def roster(x,g):
    f=x['fixture']
    check(set(x)=={'fixture','roster','identity'} and set(f)<={'id','format','date','teams','competition','vid','gender','scope'})
    check(len(enc(x))<2500 and int(f['id']) in g['ids'] and mx.identity(f,x['roster'])==x['identity'])
    check(all(isinstance(t,str) and len(t)<=180 for t in [f['competition'],*f['teams']]))
    return str(f['id'])

def request(x):
    # Local only. Exchange I/O happens later on the existing isolated relay clock.
    if not x or not (core.DATA/'manager35/derived53.dpapi').is_file():return
    with LOCK:
        cfg=wire.config()
        g=grant(cfg,time.time())
        if not g or cfg['role']!='Server':return
        k=roster(x,g);d=load(g)
        if d['request'].get(k,{}).get('identity')==x['identity']:return
        if len(d['request'])>=MAX and k not in d['request']:
            old=min(d['request'],key=lambda a:d['request'][a]['fixture']['date'])
            for field in ('active','previous','request'):d[field].pop(old,None)
        for slot in ('previous','active'):d[slot].pop(k,None)
        for name in ('accepted','partial','held','installed'):d.pop(name,None)
        d['request'][k]=x
        d['sent']=0
        save(d)

def checked(v,x,g):
    key=x['identity'];f=x['fixture']
    check(mx.validate(v,key) and v['match']==roster(x,g) and v['cutoff']==f['date'])
    from duel53 import CARD
    check(v.get('windowVersion')==CARD and (not f.get('scope') or v['scope']==f['scope']))
    left,right=(x['roster'][t] for t in f['teams'])
    check(set(v['players'])==set(left+right))
    check(set(v['contacts'])=={a+':'+b for team,other in ((left,right),(right,left)) for a in team for b in other})
    check(set(v['teams'])==set(v['team24'])==set(f['teams']))
    check(v['display'] is False or v['display'] is True and g['display'])
    check(len(enc(v))<1500000)
    return v

def pending_roster(key):
    # A sealed forecast can reference a future descriptive response, never an XI supplied by a viewer.
    if not re.fullmatch('[0-9a-f]{64}',key) or not (core.DATA/'manager35'/FILE).is_file():return
    with LOCK:
        cfg=wire.config();g=grant(cfg,time.time())
        if not g or not g['display'] or cfg['role']!='Server':return
        d=load(g)
        for k,x in d['request'].items():
            if x['identity']==key and roster(x,g)==k:return x

def generation(now):
    # No packet content in the cache key. New grants, roster changes, revocations and expiry
    # invalidate any prior display projection independently of the score revision.
    m=core.DATA/'manager35'
    def stamp(p):
        try:
            s=p.stat()
            return (s.st_mtime_ns,s.st_size,s.st_ino)
        except FileNotFoundError:return None
    first=stamp(m/'derived53.dpapi')
    if first is None:return None,None
    cfg=wire.config();g=grant(cfg,now)
    if not g or not g['display'] or cfg['role']!='Server':return None,None
    return (g['scope'],first,stamp(m/FILE)),g['end']

def read_matrix(key):
    if not re.fullmatch('[0-9a-f]{64}',key) or not (core.DATA/'manager35'/FILE).is_file():return
    with LOCK:
        cfg=wire.config();g=grant(cfg,time.time())
        if not g or cfg.get('role')!='Server':return
        d=load(g)
        for k,x in d['request'].items():
            if key==x['identity']:
                for slot in ('active','previous'):
                    v=d[slot].get(k)
                    if v and v.get('identity')==key:
                        try:return checked(v,x,g)
                        except (ValueError,KeyError,TypeError):continue
    return None

def publish(cfg,g,name,body,d,now):
    digest=sha(enc(body))
    if d.get(name)==digest and wire.exchange_path(cfg,name).exists() and now-d.get(name+'At',0)<600:return
    wire.release(name,body,cfg,g['end'],g['scope'])
    d[name]=digest;d[name+'At']=now

def receive(cfg,g,name):
    r=wire.receive(name,cfg)
    if not r:return None
    manifest,body=r
    check(manifest.get('scope')==g['scope'] and manifest['expires']==g['end'] and manifest['stamp']>=g['start'])
    return manifest['stamp'],body

def tick(cfg,now,enabled):
    with LOCK:
        g=grant(cfg,now)
        if not g:
            if not (core.DATA/'manager35'/FILE).exists():return {'state':'Held · private profile grant required'}
            p=local()
            if p.exists():p.unlink()
            # Only this protocol's explicitly scoped staging files, never a provider archive.
            if cfg.get('transfer'):
                for name in NAMES:
                    f=wire.exchange_path(cfg,name)
                    if f.exists():f.unlink()
            return {'state':'Held · scoped private derived transfer required'}
        if not enabled:return {'state':'Paused'}
        d=load(g);initial=sha(enc(d));status='Awaiting permitted XI'
        if cfg['role']=='Server':
            if d['request']:
                publish(cfg,g,'roster53',d['request'],d,now)
                status='Awaiting laptop profiles'
                incoming=receive(cfg,g,'profiles53')
                if incoming:
                    ts,b=incoming
                    if d['observed']>ts:return dict(state='Older replay ignored')
                    if b['for']!=sha(enc(d['request'])):return dict(state='Awaiting revised XI',requested=len(d['request']))
                    profiles=b['packets']
                    check(0<len(profiles)<=MAX and set(profiles)<=set(d['request']))
                    digest=sha(enc(b))
                    if d.get('partial')==digest and ts==d['observed']:
                        return dict(state='Some profiles held · corrected packet required',profiles=len(d['active']),held=d['held'])
                    if d.get('accepted')!=digest:
                        check(ts>d['observed'])
                        held=0
                        for k,v in profiles.items():
                            prev=d['active'].get(k)
                            try:
                                checked(v,d['request'][k],g)
                                if prev and prev['identity']==v['identity']:check(v['through']>=prev['through'])
                            except (ValueError,TypeError,KeyError,AttributeError,IndexError):
                                held+=1
                                continue
                            if prev and prev!=v:d['previous'][k]=prev
                            d['active'][k]=v
                        if held:
                            # Only individually valid matrices become visible. No whole-batch acknowledgement.
                            d.update(partial=digest,held=held,observed=ts)
                            d.pop('accepted',None)
                            save(d)
                            return dict(state='Some profiles held · corrected packet required',profiles=len(d['active']),held=held)
                        d.pop('partial',None);d.pop('held',None)
                        d.update(accepted=digest,observed=ts,installed=now)
                        save(d)
                        check(load(g)['accepted']==digest)
                    elif ts>d['observed']:
                        d['observed']=ts
                    publish(cfg,g,'receipt53',dict(digest=digest,at=d['installed']),d,now)
                    status='Verified · descriptive only'
        else:
            incoming=receive(cfg,g,'roster53')
            if incoming:
                ts,r=incoming
                check(0<len(r)<=MAX and all(roster(x,g)==k for k,x in r.items()))
                if ts>d['observed'] and sha(enc(r))!=sha(enc(d['request'])):
                    d.update(request=r,observed=ts)
                    d['active']={k:v for k,v in d['active'].items() if k in r and r[k]['identity']==v['identity']}
                    d.pop('acked',None)
                elif ts>d['observed']:
                    d['observed']=ts
            if d['request']:status='Queued for laptop'
            for k in list(d['active']):
                try:checked(d['active'][k],d['request'][k],g)
                except (ValueError,TypeError,KeyError,AttributeError,IndexError):
                    d['active'].pop(k)
                    d.pop('acked',None)
            if d['active']:
                b={'for':sha(enc(d['request'])),'packets':d['active']}
                status='Awaiting server receipt'
                result=receive(cfg,g,'receipt53')
                if result and result[1]['digest']==sha(enc(b)):
                    check(g['start']<=result[1]['at']<=now+60)
                    d['acked']=result[1]['at'];status='Acknowledged'
                else:
                    d.pop('acked',None)
                    publish(cfg,g,'profiles53',b,d,now)
        if sha(enc(d))!=initial:save(d)
        return dict(state=status,requested=len(d['request']),profiles=len(d['active']),installed=d.get('installed'),acked=d.get('acked'),expires=g['end'])

def prepare_step(cfg):
    if cfg.get('role')!='Laptop' or (core.DATA/'server35.flag').exists():return {'state':'Laptop only'}
    now=time.time()
    with LOCK:
        g=grant(cfg,now)
        if not g:return {'state':'No profile transfer grant'}
        d=load(g)
        if not d['request']:return {'state':'Waiting for XI'}
    import matrix53_archive as store
    path=core.ROOT.parent/'MatchPulse'/'ProfileIndex53'/'evidence.sqlite'
    check(not path.parent.is_symlink() and not path.parent.is_junction())
    info=store.index(core.ROOT,path,seconds=12)
    if not info['ready']:return dict(state='Index checkpoint',indexed=info['indexed'])
    prepared={};held=0
    with store.read(path) as db:
        source=info['sourceSet']
        for k,x in d['request'].items():
            if d['active'].get(k,{}).get('sourceSet')==source:
                try:
                    checked(d['active'][k],x,g)
                    continue
                except (ValueError,TypeError,KeyError,AttributeError,IndexError):pass
            try:prepared[k]=checked(mx.prepare(db,x['fixture'],x['roster'],display=g['display']),x,g)
            except (ValueError,KeyError,TypeError):held+=1
    with LOCK:
        check(grant(cfg,time.time())==g)
        latest=load(g)
        if sha(enc(latest['request']))!=sha(enc(d['request'])):return {'state':'XI changed · retry'}
        if prepared:
            latest['active'].update(prepared)
            save(latest)
    return dict(state='Derived profiles · no promotion',built=len(prepared),withheld=held)


def options():
    """Only non-sensitive scope state leaves this machine."""
    out=dict(ready=False,enabled=False,display=False,until=None)
    if not (core.DATA/'manager35/pair.dpapi').is_file():return out
    try:
        now=time.time()
        cfg=wire.config()
        sm=incremental31.rights(core.DATA,now)
        active=grant(cfg,now)
        out.update(ready=bool(cfg.get('transfer') and sm.get('transfer')),enabled=bool(active),
                   role=cfg.get('role'),display=bool(active and active['display']),until=sm.get('end'))
    except Exception:out['error']='Profile configuration unavailable'
    return out

def configure(q):
    """Requires owner reauthentication by desk dispatcher. Never edits upstream entitlements."""
    with LOCK:
        p=wire.local()/'derived53.dpapi'
        check(not p.is_symlink() and not p.is_junction() and (not p.exists() or p.stat().st_nlink==1))
        check(type(q.get('enabled')) is bool)
        if not q['enabled']:
            if p.exists():p.unlink()
            return dict(enabled=False)
        sm=incremental31.rights(core.DATA,time.time())
        check(options()['ready'] and sm.get('transfer') and q.get('private') is True)
        basis=q.get('basis')
        check(type(basis) is str and re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9._ /-]{5,127}',basis))
        public=q.get('displayBasis','')
        check(type(public) is str and (not public or re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9._ /-]{5,127}',public)))
        check(bool(public)==(q.get('display') is True))
        rule=dict(source=sm['token'],permitted=True,version=mx.REV,end=sm['end'],basis=basis,
                  licence='Cricsheet ODC-By',display=bool(public),displayBasis=public)
        wire.save(p,vault.transform(enc(rule),True))
        return dict(enabled=True,display=bool(public),until=sm['end'])
