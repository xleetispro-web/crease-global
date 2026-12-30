"""Private sixth wicket vote from paired aggregate evidence only. Never installs or selects a production model."""
import math,re,time,datetime
import features29 as f,roanuz66 as r,engine_rules as er
from roanuz66 import check,put,get
GROUPS=('T20/female','T20/male','ODI/female','ODI/male')
def needed(c,s,t,*,queued=False):
    if not s.get('forecast') or not s.get('transfer'):return []
    # The request list is frozen when the outgoing ticket is staged. Its reply
    # can take a 15-minute laptop cycle, and the following ticket one more.
    # Renew early on an existing ticket only. Never extend the evidence lease.
    lead=(15*60+60)*(2 if queued else 1)
    return [g for g in GROUPS if not c.execute("select 1 from cg_ext_roanuz66 where id=? and v_end>?",
        ('sixEvidence72:'+g,t+lead)).fetchone()]

def validate(item,group,t):
    check(group in GROUPS and item['group']==group and item['protocol']==f.REV)
    check(set(item)=={'group','protocol','version','through','built','rate','counts','pair'})
    check(re.fullmatch('[a-f0-9]{64}',item['version']) and 0<item['built']<=t)
    datetime.date.fromisoformat(item['through'])
    check(0<item['rate']<1 and len(item['pair'])==2 and all(math.isfinite(x) for x in item['pair']))
    table=item['counts']
    check(isinstance(table,dict) and 0<len(table)<=20000 and '*' in table)
    for k,(n,w) in table.items():
        check(re.fullmatch('[a-zA-Z0-9*/_-]{1,64}',k) and type(n)is int and type(w)is int and 0<=w<=n<=10**8)
    check(len(r.enc(item))<=1024**2)

def export(groups,t):
    import six29
    out={}
    if not (r.core.DATA/'six29.db').is_file():return out
    for g in GROUPS:
        if g not in groups:continue
        try:
            current=six29.current(r.core.DATA,g,r.day(t))
            if not current:continue
            version,m,_,built=current
            # No code, identities, raw data, source text, or promotion capability.
            entry=dict(group=g,protocol=f.REV,version=version,through=m['through'],built=built,
                       counts=m['six'],rate=m['rate'],pair=m['coeff'][5])
            validate(entry,g,t)
            out[g]=entry
        except Exception:continue
    return out

def accept(c,s,entries,t,lease):
    if not s.get('forecast') or not s.get('transfer') or not isinstance(entries,dict) or lease<=t:return
    for group in GROUPS:
        if group not in entries:continue
        try:
            row=entries[group];validate(row,group,t)
            until=min(lease,t+3600)
            put(c,'sixEvidence72:'+group,dict(row,until=until,project=s['namespace']),until)
            r.add(c,'sixEvidenceReceipts')
        except Exception:r.add(c,'invalidSixEvidence')

def estimate(c,s,meta,bb,t):
    import six29
    group=f.key(meta['format'],meta['gender'])
    row=get(c,'sixEvidence72:'+group) if group in GROUPS and s.get('forecast') and s.get('transfer') else None
    if not row or row['until']<=t or row['project']!=s['namespace'] or row['protocol']!=f.REV:
        return dict(held='Waiting for current paired evidence')
    if row['built']>t or row['through']>=meta['date']:return dict(held='Evidence date incompatible')
    state=f.State(meta['format'],meta['number'],meta.get('target'))
    for b in bb:state.update(b)
    if state.free:return dict(held='Free hit')
    _,ph,_,mom,sit=state.features()
    tab=row['counts']
    if ph not in tab:return dict(held='No phase sample')
    base=six29.rate(tab,ph,row['rate'],200)
    level=six29.rate(tab,mom,base,160)
    raw=six29.rate(tab,sit,level,96)
    a,b=row['pair']
    value=er.sigmoid(a+b*er.logit(raw))
    check(0<=value<=1)
    return dict(version=row['version'],wicket=value,weight=0,via='paired counts')
