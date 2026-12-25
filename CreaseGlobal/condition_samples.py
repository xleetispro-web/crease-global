"""Prospective paired examples from sealed records. Never reconstruct unavailable evidence."""
from collections import defaultdict,Counter
import datetime as dt
import json,math
import condition_ledger as journal
from horizon_audit import Ledger,INVALID
from engine_global import event

DAY=86400
TARGETS=('current','next','6','10','12','innings')
def _identity(m):
    # Group both innings on one date. Omit an ambiguous double-header rather than leak across splits.
    teams=m['name'].split(' vs ')
    if len(set(teams))!=2 or m.get('team') not in teams:raise ValueError('Team identity')
    return journal.SHA(journal.CANON([m['date'],m['competition'],m['format'],m['gender'],m['venue'],sorted(teams)]))
def _actual(game,pos):
    b=game.chain[pos][2]
    r,_,_,w,_=event(b)
    row=dict(runs=r,wicket=int(w),boundary=int(b['bat'] in (4,6) and not b.get('non_boundary')),extras=int(bool(b['extras'])))
    row.update({k:v for k,v in game.labels(pos).items() if k in TARGETS})
    if game.final and game.target:row['chase']=int(game.final[0]>=game.target)
    return row
def _eligible(c,key,meta,cursor,now):
    if c.execute("select 1 from audit where action in ('suspended','study_clock_dispute') and substr(detail,1,length(?)+1)=?||' ' and detail!=?||' Missing, malformed or stale sources' limit 1",(key,key,key)).fetchone():return None
    ledger=Ledger(c,key,'Live',meta,cursor,now)
    if not ledger.final or ledger.final[1]>now-2*DAY:return None
    return ledger
def _one(c,key,g,m,game,token,until,settled_at,winner,counts):
    rows=[]
    for pos,revision,seq,created,blob in c.execute("""select pos,revision,seq,created,payload from condition_journal
                     where id=? and kind='settlement' and revision>0 order by pos""",(key,)):
        if pos not in g.chain:continue
        marker=journal._read(blob)
        event_stamp=marker['event']
        result=c.execute("""select r.seq,r.created,r.cutoff,r.payload,p.created,p.result,z.seq
            from condition_journal r join predictions p using(id,pos)
            join chain z on z.id=p.id and z.pos=p.pos and z.kind='predictions'
            where r.kind='revision' and r.id=? and r.pos=? and revision=?""",(key,pos,revision)).fetchone()
        if not result:raise ValueError('Missing selected revision')
        index,built,cut,raw,start,original,anchor=result
        payload=journal._read(raw);p=json.loads(original)
        g.valid(pos,start,anchor,p)
        if not (index<seq and start<=cut<=built<event_stamp<=created<=g.chain[pos][0]<=settled_at
                and 0<=created-event_stamp<=90 and payload['prefix']==p['prefix'] and payload['study']==token):
            counts['excluded_clock_or_consent']+=1;continue
        day=dt.date.fromisoformat(m['date'])
        if abs((dt.datetime.fromtimestamp(event_stamp,dt.timezone.utc).date()-day).days)>1:
            counts['date_mismatch']+=1;continue
        if pos>g.first and g.chain[pos-1][0]>cut:continue
        snap=payload['snapshot']
        if any(x['received']>cut or any(x.get(k) is not None and x[k]>cut for k in ('issued','observed')) for x in snap['records']):
            raise ValueError('Evidence cutoff')
        actual=_actual(g,pos)
        if winner is not None:actual['match']=winner
        direct={r['proof'] for r in snap['records'] if r.get('kind')=='observed'}
        observations={k:v for k,v in snap.get('sources',{}).items() if k in ('ground_dew','wet_surface','wet_ball') and v in direct}
        rows.append(dict(game=game,day=m['date'],format=m['format'],gender=m['gender'],innings=2 if g.target else 1,
                    pos=pos,cutoff=cut,event=event_stamp,settled_at=settled_at,features=payload['features'],actual=actual,
                    base=payload['base'],shadow=payload['shadow'],legal=payload['legal'],observation=observations,
                    authorized=True,authorization=token,use_until=until,revision=revision,shadow_version=payload.get('variant'),model=payload.get('variant')))
    return rows
def collect(c,data,now,max_rows=30000):
    """Input c is the read-only verified weekly snapshot. Bounded and never split a game at the row limit."""
    cfg=journal._policy(data,now)
    if not cfg:return [],{'blocked':'No active training and retention approval'}
    until=dt.datetime.fromisoformat(cfg['expires']).timestamp()
    counts=Counter();games=defaultdict(list)
    for key,meta,cursor in c.execute("""select id,meta,pos from matches where status in ('Live','Conflict') and id like 'live-%'
                and exists(select 1 from condition_journal r where r.id=matches.id and kind='settlement')
                order by stamp desc"""):
        try:
            m=json.loads(meta)
            if key not in cfg['matches']:continue
            games[_identity(m)].append((key,m,meta,cursor))
        except INVALID:counts['bad_identity']+=1
    rows=[]
    for game,parts in games.items():
        if len(set(bool(x[1].get('target')) for x in parts))!=len(parts):
            counts['ambiguous']+=1;continue
        try:
            grouped=[]
            for key,m,meta,cursor in parts:
                g=_eligible(c,key,meta,cursor,now)
                if g:grouped.append((key,m,g))
            if not grouped:counts['pending_or_incomplete']+=1;continue
            winner=None
            # A first-innings label requires a unique completed regulation chase and an exact target.
            if len(grouped)==2:
                (k1,m1,g1),(k2,m2,g2)=sorted(grouped,key=lambda x:bool(x[2].target))
                if (g1.final[0]+1!=g2.target or g1.team==g2.team or g1.final[1]>=g2.started):
                    counts['ambiguous']+=1;continue
                vict=g2.team if g2.final[0]>=g2.target else (None if g2.final[0]==g2.target-1 else g1.team)
                winner=int(vict==m1['name'].split(' vs ')[0])
            settled_at=max(g.final[1] for k,m,g in grouped)
            batch=[]
            for k,m,g in grouped:
                batch.extend(_one(c,k,g,m,game,cfg['token'],until,settled_at,winner if not g.target else None,counts))
            if len(rows)+len(batch)>max_rows:counts['capped']=1;break
            rows.extend(batch)
            counts['games_with_pairs' if batch else 'no_eligible_revision']+=1
        except INVALID:counts['invalid_evidence']+=1
    counts['rows']=len(rows)
    return rows,dict(counts)
def refresh(data,c,now):
    import condition_training
    rows,audit=collect(c,data,now)
    report=condition_training.refresh(data,rows,now)
    return dict(audit=audit,study=report)
