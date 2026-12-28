"""Read only the locally reviewed, pinned projection. No publisher text, URLs or keys are returned."""
from datetime import datetime,timezone
import re

CATEGORIES=('Batting','Bowling','All-rounder')
SURFACE=('Dry','Grass cover','Damp','Hard','Used','Fresh')
def iso(v):
    if not isinstance(v,str):raise ValueError()
    s=datetime.fromisoformat(v)
    if s.utcoffset() is None:raise ValueError()
    return s.astimezone(timezone.utc)

def allowed(row,grants,purpose,kind,asof,now):
    """Both event and first-observed clocks must precede the requested UTC cutoff."""
    try:
        g=grants[row['source']]
        pub=iso(row['published']);seen=iso(row['seen'])
        if not (pub<=seen<asof<=now and seen<=now):return False
        if not (row['confirmed'] is True and row['type']==kind and g['kind']==kind):return False
        if not (g['retain'] is True and g[purpose] is True and iso(g['from'])<=seen and now<iso(g['until'])):return False
        return bool(g['reference'] and re.fullmatch('[a-f0-9]{64}',row['receipt']))
    except (KeyError,ValueError,TypeError,OverflowError):return False

def ranking(rows,grants,tok,group,asof,now,purpose='display'):
    if group[2]!='International' or group[0] not in ('T20','ODI','Test'):return []
    result=[]
    for category in CATEGORIES:
        timeline={}
        for row in rows:
            if not allowed(row,grants,purpose,'ICC',asof,now):continue
            if (row.get('player')!=tok or row.get('category')!=category or row.get('format')!=group[0]
                    or row.get('gender')!=group[1] or row.get('scope')!='International'):continue
            rank=row.get('rank');rating=row.get('rating')
            if row.get('unranked') is True:
                if rank is not None or rating is not None:continue
            elif type(rank)!=int or rank<1 or type(rating) not in (float,int) or not 0<=rating<=1000:continue
            pub=iso(row['published'])
            timeline.setdefault(pub,set()).add((rank,rating))
        trace=[]
        for pub in sorted(timeline,reverse=True):
            if len(timeline[pub])!=1:break
            rank,rating=next(iter(timeline[pub]))
            trace.append(dict(day=pub.date().isoformat(),rank=rank,rating=rating))
        if trace:
            first=trace[0];previous=trace[1] if len(trace)>1 else None
            diff=previous['rank']-first['rank'] if previous and first['rank'] and previous['rank'] else None
            result.append(dict(first,category=category,change=diff,trend=trace[:12]))
    return result

def observed(rows,grants,game,venue,asof,now,purpose='display'):
    if not venue:return {}
    out={}
    for field,values in [('Pitch',SURFACE),('Light',('Day','Day/night','Night'))]:
        options={r.get('value') for r in rows if allowed(r,grants,purpose,field,asof,now)
          and r.get('match')==game and r.get('venue')==venue and r.get('value') in values}
        if len(options)==1:out[field]=next(iter(options))
    return out


# ICC categories are international. A counterpart is a labelled display context,
# never an assertion that a domestic result was played under international rules.
ICC_FORMAT={'T20':'T20','T20I':'T20','ODI':'ODI','List A':'ODI','Test':'Test','First-class':'Test'}
def icc_context(rows,grants,tok,group,asof,now):
    """A dated, display-only projection. Keep missing, explicitly unranked and stale distinct."""
    fmt,gender,scope=group
    target=ICC_FORMAT.get(fmt)
    label='ICC '+('T20I' if target=='T20' else target)+' ranking' if target else 'ICC ranking'
    counterpart=bool(target and (scope=='Domestic' or fmt in ('List A','First-class')))
    result=dict(label=label,counterpart=counterpart,weight=0,categories=[],
                status='Not eligible' if not target else 'Unavailable')
    if not target or gender not in ('male','female') or scope not in ('Domestic','International'):
        return result
    # 28 days is a conservative UI freshness window, not a licensing period.
    for category in CATEGORIES:
        history={}
        for row in rows:
            if not allowed(row,grants,'display','ICC',asof,now):continue
            if (row.get('player')!=tok or row.get('category')!=category or row.get('gender')!=gender or
                row.get('format') not in (('T20','T20I') if target=='T20' else (target,)) or
                row.get('scope')!='International'):continue
            rank,rating=row.get('rank'),row.get('rating')
            if row.get('eligible') is False or row.get('unranked') is True:
                if rank is not None or rating is not None:continue
                status='Not eligible' if row.get('eligible') is False else 'Unranked'
            else:
                if type(rank)!=int or rank<1 or (rating is not None and (type(rating) not in (float,int) or not 0<=rating<=1000)):continue
                status='Ranked'
            pub=iso(row['published'])
            history.setdefault(pub,set()).add((rank,rating,status))
        trace=[];conflict=False
        for pub in sorted(history,reverse=True):
            if len(history[pub])!=1:
                conflict=True
                break
            rank,rating,status=next(iter(history[pub]))
            trace.append(dict(day=pub.date().isoformat(),rank=rank,rating=rating,status=status))
        cat=dict(category=category,status='Conflicting' if conflict else 'Unavailable',day=None,rank=None,
                 rating=None,change=None,trend=trace[:12])
        if trace:
            cat.update(trace[0])
            if len(trace)>1 and cat['rank'] and trace[1]['rank']:
                cat['change']=trace[1]['rank']-cat['rank']
            days=(asof.date()-max(history).date()).days
            cat.update(ageDays=days,freshDays=28)
            if days>28:cat['status']='Stale'
        result['categories'].append(cat)
    for status in ('Ranked','Conflicting','Stale','Unranked','Not eligible'):
        if any(v['status']==status for v in result['categories']):
            result['status']=status
            break
    return result
