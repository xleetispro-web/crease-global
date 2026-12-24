"""Private worker receipts. Only exact integer counters cross the authenticated disk status channel."""
import time,sqlite3
from contextlib import closing
import core

FIELDS=('received','processed','training','new','last_ok','due','ack','rejected')
STATES=('No new records','Processed','Training completed','Awaiting evidence','Failed','Paused')
STAGES=('Idle','Paused','league','signals','research','errors','facts')
KEYS={'wm48','stage48','studies48','review48','votes48'}|{'w%d_%s'%(i,k) for i in range(1,19) for k in (*FIELDS,'state')}

def counters():
    if (core.DATA/'server35.flag').exists() or not (core.DATA/'memory37.db').is_file():return {}
    import memory37
    try:
        with closing(memory37.open_db(True)) as c:
            c.execute('pragma busy_timeout=150')
            c.execute('begin')
            mark=memory37.state(c,'master39',{})
            if not mark.get('at'):return {}
            count,at=c.execute('select count(*),max(finished) from experiment39 where finished is not null').fetchone()
            vals=dict(wm48=int(mark['at']),stage48=STAGES.index(mark['stage']),studies48=count,review48=int(at or 0))
            last=c.execute('select decision from experiment39 order by finished desc limit 1').fetchone()
            vals['votes48']=int(bool(last and last[0]=='Retain champion'))
            for w in c.execute('select * from worker39 order by i'):
                base='w%d_'%w['i']
                for k in FIELDS:vals[base+k]=int(w[k] or 0)
                vals[base+'state']=STATES.index(w['status'])
            return vals if valid(vals) else {}
    except (ValueError,IndexError,KeyError,TypeError,OverflowError,sqlite3.Error,OSError):
        return {}

def valid(vals):
    return set(vals)==KEYS and all(type(v)==int and 0<=v<2**53 for v in vals.values()) and (
        vals['stage48']<len(STAGES) and vals['votes48']<=1 and
        all(vals['w%d_state'%i]<len(STATES) for i in range(1,19)))

def projection(peer,now):
    if not peer or peer.get('role')!='Laptop':return {}
    data={k:peer[k] for k in KEYS if k in peer}
    if not valid(data) or not 0<data['wm48']<=peer.get('at',0)+3 or peer['at']>now+5:return {}
    import control39,network39
    lag=now-data['wm48'];late=lag>1800
    entries=[]
    for i in range(1,19):
        stem='w%d_'%i
        status=STATES[data[stem+'state']]
        fields={k:data[stem+k] for k in FIELDS}
        entries.append(dict(fields,i=i,units=control39.UNITS.get(i,'attempts'),status=status,
             missing=network39.WAIT.get(i) if not fields['last_ok'] else None,
             error='Check laptop worker log' if status=='Failed' else None))
    return dict(master=dict(at=data['wm48'],stage='Laptop · '+STAGES[data['stage48']],age=lag,stale=late,
                received=peer['at'],reviews=data['studies48'],reviewAt=data['review48'],
                decision='Retained champion' if data['votes48'] else 'Check laptop evaluation'),
                workers=entries)

def remote():
    if not (core.DATA/'server35.flag').exists():return {}
    try:
        import relay38
        return projection(relay38.report().get('peer'),time.time())
    except (OSError,sqlite3.Error,KeyError,ValueError,TypeError):return {}
