"""Sportmonks to archive venue identities and pre-match descriptive summaries.
No network calls, coordinate inference, model fitting or name-only joins.
"""
from collections import Counter, defaultdict
from contextlib import closing
from datetime import date, datetime, timezone
from functools import lru_cache
from pathlib import Path
import hashlib
import json
import os
import re
import sqlite3
import statistics
import tempfile
import unicodedata

import core
import world

VERSION = 'major-venues-1'
FILENAME = 'venue-links.json'
MAX = 2_000_000
FORMAT = {'T20':120,'List A':300,'ODI':300,'Hundred':100,'T10':60}
COUNTRY = {'England':'United Kingdom','Scotland':'United Kingdom',
           'Wales':'United Kingdom','Northern Ireland':'United Kingdom',
           'USA':'United States','Ireland Republic':'Ireland',
           'Netherlands':'The Netherlands','St. Lucia':'Saint Lucia',
           'St. Vincent and the Grenadines':'Saint Vincent and the Grenadines',
           'St. Kitts and Nevis':'Saint Kitts and Nevis'}
# Previously reviewed tuples remain available when the private catalogue is absent.
KNOWN = {98:('a899c2b7','Newlands, Cape Town','South Africa'),12:('241ce892','Manuka Oval, Canberra','Australia'),105:('05ceed33','Boland Park, Paarl','South Africa'),
         14:('783a2b83','Bellerive Oval, Hobart','Australia'),
         116:('4414dcff','Windsor Park, Roseau','Dominica'),46:('9e236baa','Wankhede Stadium, Mumbai','India'),
         64:('672f066b','Eden Gardens, Kolkata','India'),34:('c6e9ea3f',"Lord's",'United Kingdom'),
         11:('291a7a33','Melbourne Cricket Ground','Australia')}


def _hash(x):
    return hashlib.sha256(json.dumps(x,sort_keys=True,ensure_ascii=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()


def _label(x):
    if type(x)!=str or not 0<len(x)<=120 or not x.isprintable():
        return ''
    y=' '.join(unicodedata.normalize('NFC',x).replace('’',"'").casefold().split())
    return '' if y in ('unknown','unconfirmed','tbd','n/a','-') else y


def _tuple(vid,v,city,cid):
    v,c=_label(v),_label(city)
    if type(vid)==type(cid)==int and 0<vid<2**53 and 0<cid<2**53 and v and c:
        return _hash([VERSION,vid,v,c,cid])


def _candidates(rows,archive):
    """Resolve complete location tuples, excluding collisions in either direction."""
    idx=defaultdict(list)
    for vid,name,city,country in archive:
        if not re.fullmatch('[a-f0-9]{8}',vid or ''):continue
        title=_label(name)
        if not title or not _label(country):continue
        base,*suffix=[x.strip() for x in title.split(',')]
        for key in {base,title}:
            idx[country,key].append((vid,name,_label(city),set(suffix)))
    grouped=defaultdict(set)
    ids=Counter()
    nations=defaultdict(set)
    pending=[]
    for row in rows:
        if type(row)!=dict:continue
        pk,v,c,cid,co=(row.get(x) for x in ('id','name','city','country_id','country'))
        if type(pk)==int:ids[pk]+=1
        sig=_tuple(pk,v,c,cid)
        if not sig or not _label(co):continue
        country=COUNTRY.get(co,co)
        nations[cid].add(co)
        places={_label(part.strip()) for part in c.split(',')}-{''}
        options=set()
        for vid,name,local,suffix in idx.get((country,_label(v)),()):
            # A city must explicitly appear in the registry city or the archive
            # venue label. Field numbers and unrecognised suffixes stay distinct.
            if not ((places & suffix) or local in places):continue
            if _label(name)!=_label(v) and not suffix.issubset(places|{_label(country)}):continue
            options.add((vid,name,country))
            grouped[vid].add(sig)
        if len(options)==1:pending.append((pk,cid,sig,options.pop()))
    return {sig:list(item) for pk,cid,sig,item in pending
            if ids[pk]==len(nations[cid])==len(grouped[item[0]])==1}


def install(rows,data):
    """Create a private, non-overwriting derived index from owner-supplied venue rows."""
    if type(rows)!=list or not 0<len(rows)<=8000:raise ValueError('Invalid venue catalogue')
    folder=Path(data)
    if not folder.is_dir() or folder.is_symlink() or folder.is_junction():
        raise ValueError('Invalid private directory')
    # Only the immutable archive supplies labels and IDs for this version.
    with closing(sqlite3.connect((world.ROOT/'world.db').as_uri()+'?immutable=1&mode=ro',uri=True)) as db:
        links=_candidates(rows,db.execute("select distinct vid,venue,city,country from games"))
    if not links:raise ValueError('No unambiguous archive identities')
    doc=dict(version=VERSION,links=links,proof=_hash([VERSION,links]))
    raw=json.dumps(doc,sort_keys=True,separators=(',',':')).encode()
    if len(raw)>MAX:raise ValueError('Oversized venue index')
    path=folder/FILENAME
    if os.path.lexists(path):
        if (path.is_symlink() or path.is_junction() or not path.is_file() or path.stat().st_size!=len(raw)
                or path.read_bytes()!=raw):
            raise ValueError('Existing venue index retained')
    else:
        with tempfile.NamedTemporaryFile(dir=folder,delete=False,suffix='.pending') as fp:
            tmp=Path(fp.name)
            fp.write(raw)
            fp.flush()
            os.fsync(fp.fileno())
        try:
            # Windows rename refuses existing destinations. Unix link provides
            # the same no-replacement guarantee if a second installer races us.
            if os.name=='nt':os.rename(tmp,path)
            else:os.link(tmp,path)
        finally:
            tmp.unlink(missing_ok=True)
    _read.cache_clear()
    return dict(total=len(rows),matched=len(links),unresolved=len(rows)-len(links),bytes=len(raw))


@lru_cache(maxsize=4)
def _read(path,modified,size,inode):
    if not 0<size<=MAX:raise ValueError()
    doc=json.loads(path.read_bytes())
    links=doc['links']
    if (doc['version']!=VERSION or type(links)!=dict or not links
        or doc['proof']!=_hash([VERSION,links])):raise ValueError()
    seen=set()
    for sig,item in links.items():
        if (not re.fullmatch('[a-f0-9]{64}',sig) or type(item)!=list or len(item)!=3
                or not re.fullmatch('[a-f0-9]{8}',item[0]) or item[0] in seen
                or not _label(item[1]) or not _label(item[2])):raise ValueError()
        seen.add(item[0])
    return links


def resolve(f):
    """The ID, stadium, location and country ID must all match a unique tuple."""
    error=dict(status='unresolved',venue=None,vid=None,reason='Unconfirmed venue identity')
    if not isinstance(f,dict) or f.get('source','Sportmonks')!='Sportmonks':return error
    pk=f.get('venue_id')
    sig=_tuple(pk,f.get('venue'),f.get('city'),f.get('country_id'))
    if not sig:return error
    try:
        path=core.DATA/FILENAME
        if path.is_symlink() or path.is_junction():return error
        if path.exists():
            st=path.stat()
            item=_read(path,st.st_mtime_ns,st.st_size,st.st_ino).get(sig)
            if pk==98:
                import major_context
                if not major_context.site(f) or (item and item[0]!=KNOWN[98][0]):return error
                item=KNOWN[98]
        else:
            import major_context
            item=KNOWN.get(pk) if major_context.site(f) else None
        if not item:return error
        vid,name,country=item
        if f.get('country') and COUNTRY.get(f['country'],f['country'])!=country:return error
        return dict(status='matched',venue=name,vid=vid,country=country,reason='')
    except (OSError,KeyError,TypeError,ValueError,RecursionError):
        return dict(error,reason='Venue index could not be verified')


def _distribution(values):
    if not values:return None
    avg=round(statistics.fmean(values),2)
    med=round(statistics.median(values),2)
    quartiles=statistics.quantiles(values,n=4,method='inclusive') if len(values)>=4 else None
    return dict(n=len(values),mean=avg,median=med,
                q25=round(quartiles[0],2) if quartiles else None,
                q75=round(quartiles[2],2) if quartiles else None)


def _innings(i,teams):
    return (type(i)==list and len(i)==6 and i[0] in teams and i[4] is False
            and type(i[5])==bool and all(type(x)==int for x in i[1:4])
            and 0<=i[1]<=2000 and 0<=i[2]<=10 and 0<i[3]<=5000)


def _data(row,limit,cut):
    if not (row['date']<=row['end']<cut and date.fromisoformat(row['end']).isoformat()==row['end']
            and date.fromisoformat(row['date']).isoformat()==row['date']):return
    frames=json.loads(row['innings'])
    teams=(row['team1'],row['team2'])
    if not 2<=len(frames)<=4 or teams[0]==teams[1]:return
    a,b=frames[:2]
    if not _innings(a,teams) or not _innings(b,teams) or a[0]==b[0]:return
    if limit is None:
        if row['result'] not in (*teams,'draw','tie') or (a[2]!=10 and not a[5]):return
        return a,b,None
    if (len(frames)!=2 or a[5] or b[5] or a[3]>limit or b[3]>limit
            or row['date']!=row['end'] or (a[3]<limit and a[2]!=10)
            or (b[3]<limit and b[2]!=10 and b[1]<=a[1])):return
    winner='tie' if a[1]==b[1] else a[0] if a[1]>b[1] else b[0]
    if row['result']!=winner:return
    phases=json.loads(row['phases'])
    if (type(phases)!=list or len(phases)!=6 or not all(type(x)==int and x>=0 for x in phases)
            or sum(phases[::2])!=a[1]+b[1] or sum(phases[1::2])!=a[3]+b[3]):return
    return a,b,phases


def _aggregate(db,vid,country,fmt,gender,cut):
    unit=5 if fmt=='Hundred' else 6
    limit=FORMAT.get(fmt)
    sql="""select id,date,end,team1,team2,result,toss,innings,phases from games where
        vid=? and format=? and gender=? and end<? and country=? and reason=?
        order by end desc,id desc"""
    rows=db.execute(sql,(vid,fmt,gender,cut,country,'' if limit else 'Multi-day'))
    totals=[];paces=[];last=[];phase=[0]*6;years={};seconds=[]
    tosses=toss_wins=chases=ties=flags=declared=0
    for row in rows:
        try:item=_data(row,limit,cut)
        except (ValueError,TypeError,IndexError,KeyError,RecursionError):item=None
        if not item:
            flags+=1
            continue
        a,b,parts=item
        totals.append(a[1]);paces.append(a[1]*unit/a[3]);last.append(row['end'])
        y=years.setdefault(row['date'][:4],[[],[]])
        y[0].append(a[1])
        if parts:
            seconds.append(b[1]);y[1].append(b[1])
        declared+=int(a[5])
        if parts:
            chases+=int(a[1]<b[1]);ties+=int(a[1]==b[1])
            if row['toss'] in (a[0],b[0]) and a[1]!=b[1]:
                tosses+=1
                toss_wins+=int(row['toss']==row['result'])
            for k,value in enumerate(parts):phase[k]+=value
    return dict(n=len(totals),sparse=len(totals)<10,first_total=_distribution(totals),
                second_total=_distribution(seconds) if seconds else None,
                calendar=[dict(year=k,games=len(v[0]),first=_distribution(v[0]),
                      second=_distribution(v[1]) if v[1] else None) for k,v in sorted(years.items(),reverse=True)[:10]],
                first_pace=_distribution(paces),unit=unit,latest=last[0] if last else None,
                earliest=last[-1] if last else None,declared=declared,invalid=flags,
                chases=chases if limit else None,ties=ties if limit else None,
                toss=tosses,toss_wins=toss_wins,last_five=totals[:5],
                phases={k:dict(balls=balls,runs=runs,pace=round(runs*unit/balls,2) if balls else None)
                    for k,runs,balls in zip(('powerplay','middle','death'),phase[::2],phase[1::2])} if limit else {})


def _load(vid,country,fmt,gender,cut):
    with world.database() as db:return _aggregate(db,vid,country,fmt,gender,cut)


@lru_cache(maxsize=192)
def _frozen(path,vid,country,fmt,gender,cut):
    return _load(vid,country,fmt,gender,cut)


def summary(f):
    """Historical evidence only. No scoring for the current fixture or adjacent cohorts."""
    found=resolve(f)
    empty=dict(found,n=0,summary=None,chases=None,sparse=True)
    if found['status']!='matched':return empty
    fmt=f.get('format');gender=f.get('gender');cut=f.get('date')
    try:
        if (not isinstance(fmt,str) or (fmt not in FORMAT and fmt not in ('Test','First-class'))
                or gender not in ('male','female') or type(cut)!=str or date.fromisoformat(cut).isoformat()!=cut
                or ('start' in f and (type(f['start']) not in (int,float)
                   or datetime.fromtimestamp(f['start'],timezone.utc).date().isoformat()!=cut))):
            raise ValueError()
    except (ValueError,OverflowError,OSError):
        return dict(empty,reason='Unknown format, gender or fixture date')
    args=(found['vid'],found['country'],fmt,gender,cut)
    try:
        import copy
        stats=_load(*args) if world.library().exists() else copy.deepcopy(_frozen(world.ROOT,*args))
    except (OSError,sqlite3.Error):
        return dict(empty,reason='Archive unavailable')
    result=dict(found,**stats,summary=None)
    if not stats['n']:return dict(result,reason='No qualifying earlier match in this format and gender')
    s=stats['first_total'];p=stats['first_pace'];n=stats['n']
    label=f"{found['venue']} · {n} earlier {gender} {fmt} matches through {stats['latest']}"
    if stats['sparse']:label+=' · sparse sample'
    label+=f". First innings mean {s['mean']:.1f}, median {s['median']:g}"
    if s['q25'] is not None:label+=f", middle 50% {s['q25']:g}–{s['q75']:g}"
    label+=f". Median pace {p['median']:.2f} runs per {stats['unit']} legal balls."
    if fmt in FORMAT:
        label+=f" Successful chases {stats['chases']}/{n}, ties {stats['ties']}."
        rates=' / '.join(str(v['pace']) if v['pace'] is not None else '—' for v in stats['phases'].values())
        label+=f" Both innings, early / middle / late pace {rates}."
    else:label+=f" Completed first innings, including {stats['declared']} declarations."
    return dict(result,summary=label)
