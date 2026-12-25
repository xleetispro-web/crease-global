"""Owner-only release receipts. No fetch on page reads, no authority to install."""
import json,time,re,hashlib
from pathlib import Path
import release31 as rel, vault
from catalog53 import RELEASES
from version44 import VERSION

def valid(s):
    return isinstance(s,str) and bool(re.fullmatch('v[0-9]{1,5}[.][0-9]{1,5}',s))

def stamp(v):
    return int(v) if type(v) in (float,int) and 0<v<4102444800 else None

def record(root,event):
    """Keep the evidence outside replaceable runtime files. One protected local receipt per transition."""
    if not event.get('at') or not event.get('id'):return
    rel.validate(root,event)
    key=hashlib.sha256((event['id']+event['status']+str(event['at'])).encode()).hexdigest()
    store=rel.loc(root,'receipts53')
    store.mkdir(exist_ok=True)
    p=rel.loc(store,key+'.dpapi')
    if p.exists():return
    audit={k:event.get(k) for k in ('status','version','at','edits','notes','direction','previous','tables')}
    audit['machine']=machine(root)
    audit['backupVerified']=bool(event.get('backup_hash'))
    audit['id']=key
    rel.write(p,vault.transform(json.dumps(audit).encode(),True))

def read(root):
    store=rel.loc(root,'receipts53')
    if not store.is_dir():return
    for p in store.glob('*.dpapi'):
        try:
            path=rel.loc(store,p.name)
            if path.stat().st_nlink!=1 or path.stat().st_size>262144:continue
            item=json.loads(vault.read(path))
            if item['id']+'.dpapi'==p.name:yield item
        except (ValueError,OSError,KeyError,TypeError):continue

def machine(root):
    if (root/'private/server35.flag').is_file():return 'Server'
    if (root/'private/manager35/auto').is_file():return 'Laptop'
    return 'Local'

def rows(root,github):
    state=rel.state(root)
    installed=rel.current(root) if (root/'FILES.sha256').is_file() else None
    current='v'+VERSION
    name=machine(root)
    index={e['tag']:dict(e) for e in RELEASES}
    latest=github.get('latest')
    if valid(latest) and latest not in index:
        index[latest]=dict(tag=latest,digest=github.get('digest'),summary=(github.get('notes')or '')[:260],published=github.get('published53'))
    if installed and current not in index and state.get('version')==installed:
        index[current]=dict(tag=current,summary=state.get('notes'),target=installed)
    byhash={v['target']:k for k,v in index.items() if v.get('target')}
    out=[];seen=set();used=set()
    def append(row,checked=False):
        target=row.get('version')
        if not isinstance(target,str) or not re.fullmatch('[a-f0-9]{64}',target):return
        tag=byhash.get(target)
        k=tag or 'Manifest '+target[:10]
        status=row.get('status','Unknown')
        at=stamp(row.get('at'))
        key=target,status,at
        if key in seen:return
        seen.add(key)
        item=dict(index.get(tag,{}))
        if tag:used.add(tag)
        item.update(tag=k,at=at,status=status,installed=at if status=='Healthy' else None,
            machine=row.get('machine',name),target=target,summary=(row.get('notes')or item.get('summary')or 'Details unavailable')[:380],
            verified='Local approval verified' if checked else 'Local audit entry',
            modules=[str(x)[:96] for x in (row.get('edits')or [])[:80]],
            migration=list(row.get('tables') or {}),direction=row.get('direction'),backup=row.get('backupVerified'))
        out.append(item)
    if state:
        try:rel.validate(root,state);checked=True
        except Exception:checked=False
        if checked:capture(root)
        append(state,checked)
    for r in read(root):append(r,True)
    for r in reversed(state.get('history',[])):append(r)
    for k,r in index.items():
        if k in used:continue
        known=bool(r.get('target') and installed==r['target'] and k==current)
        out.append(dict(r,status='Withdrawn' if r.get('retired') else 'Installed' if known else 'Available' if latest==k and github.get('compatible') else 'Published',
            machine=name if known else 'Unknown',verified='Publisher proof indexed' if r.get('target') else 'Metadata only'))
    return sorted(out,key=lambda x:x.get('at') or x.get('published') or 0,reverse=True)

def capture(root):
    try:record(root,rel.state(root))
    except Exception:return False
    return True
