"""Read-only, date-bounded pitch descriptions. No model weight or network operation here."""
from collections import defaultdict
from contextlib import closing
from datetime import date,timedelta,datetime,timezone
from functools import lru_cache
import sqlite3,math,re,json,statistics
import core,quality_venues

VERSION='profile-18.1'
DB=core.ROOT/'pitch-profiles.sqlite'
FORMATS={'T20','ODI','List A','Hundred','Test','First-class'}
FIELDS=('attempts','legal','runs','dots','boundaries','wickets')

def div(a,b):return round(a/b,6) if b else None

def summary(rows):
    # id, end, attempts, legal, runs, dots, boundaries, wickets, [innings score]
    x={k:sum(r[i] for r in rows) for i,k in enumerate(FIELDS,2)}
    n=x['attempts']; grouped=defaultdict(lambda:[0,0])
    for r in rows:
        t=grouped[r[0]]
        t[0]+=r[4];t[1]+=r[3]
    days=[r[1] for r in rows]
    support=len(grouped)
    x.update(matches=support,first=min(days,default=None),last=max(days,default=None),
             rpo=div(6*x['runs'],x['legal']),dot=div(x['dots'],n),boundary=div(x['boundaries'],n),
             wicket=div(x['wickets'],n),sparse=support<10,rpo_ci95=None)
    if support>=20 and x['legal']:
        # Delta-method SE for a ratio of totals clustered by match.
        rate=6*x['runs']/x['legal']
        se=math.sqrt(support/(support-1)*sum((6*r-rate*b)**2 for r,b in grouped.values()))/x['legal']
        x['rpo_ci95']=[round(rate-1.96*se,3),round(rate+1.96*se,3)]
    return x

def distribution(rows):
    scores=[r[8] for r in rows]
    q=statistics.quantiles(scores,n=10,method='inclusive') if len(scores)>=10 else None
    return dict(summary(rows),mean=round(statistics.fmean(scores),2) if scores else None,
                median=statistics.median(scores) if scores else None,p10=round(q[0],1) if q else None,
                p90=round(q[-1],1) if q else None)

def player_data(c,pid,fmt,gender,cut,vid,reason):
    seq=c.execute('''select g.day,g.end,g.vid,r,b,bounds,outs,conceded,legal,wkts,dots,s.attempts
        from stats s join games g using(id) where pid=? and fmt=? and gender=? and g.end<? and reason=?
        order by g.end,g.id''',(pid,fmt,gender,cut,reason)).fetchall()
    def totals(rr):
        keys=('runs','faced','boundaries','outs','conceded','legal','wkts','dots','attempts')
        x={k:sum(r[i] for r in rr) for i,k in enumerate(keys,3)}
        return dict(x,matches=len(rr),first=rr[0][1] if rr else None,last=rr[-1][1] if rr else None,
                    strike_rate=div(100*x['runs'],x['faced']),economy_per_six=div(6*x['conceded'],x['legal']))
    years=defaultdict(list)
    for r in seq:years[r[0][:4]].append(r)
    return dict(id=pid,years=[dict(year=k,**totals(v)) for k,v in sorted(years.items())],
                venue=totals([r for r in seq if r[2]==vid]),all=totals(seq))

def contrasts(c,vid,fmt,gender,cut):
    result={}
    labels=('competition','batting','bowling','batters','bowlers')
    seq=c.execute("""select x.competition,x.batting,x.bowling,x.batters,x.bowlers from games g
           join contrasts x using(id) where g.vid=? and g.fmt=? and g.gender=? and g.end<?""",
           (vid,fmt,gender,cut)).fetchall()
    for i,k in enumerate(labels):
        vals=[r[i] for r in seq if r[i] is not None]
        result[k]=dict(matches=len(vals),mean=round(statistics.fmean(vals),4) if vals else None)
    return result

def _query(c,vid,fmt,gender,cut,event,pids):
    meta=dict(c.execute('select name,value from meta'))
    if meta.get('ready')!=VERSION:raise ValueError('Incomplete profile index')
    if c.execute('pragma user_version').fetchone()[0]!=1801:raise ValueError('Unexpected profile schema')
    ref={n:h for h,n in (line.split() for line in (core.ROOT/'DATA.sha256').read_text().splitlines())}
    if not all(meta[k]==ref[k] for k in ('world.db','deliveries.sqlite')):raise ValueError('Archive mismatch')
    reason='Multi-day' if fmt in ('First-class','Test') else ''
    out=dict(version=VERSION,vid=vid,format=fmt,gender=gender,cutoff_exclusive=cut,competition_name=event,
             unit='Team runs per six legal balls. Dot, boundary and wicket rates per attempt.',
             players=[player_data(c,p,fmt,gender,cut,vid,reason) for p in pids],
             unavailable=['strip ID','day/night','verified bowling styles','soil and physical measurements'],
             source='Cricsheet',source_sha256=meta['deliveries.sqlite'])
    where='g.fmt=? and g.gender=? and g.end<? and g.reason=?'
    params=(fmt,gender,cut,reason)
    info=c.execute('''select venue,city,country,region,continent from games
                where vid=? and end<? order by end desc,id desc limit 1''',(vid,cut)).fetchone()
    if not info:return dict(out,status='unavailable',reason='No verified earlier ground record')
    venue,city,country,region,continent=info
    out.update(venue=venue,city=city,country=country,region=region,continent=continent)
    fields='g.id,g.end,i.n,i.legal,i.runs,i.dots,i.boundaries,i.wickets'
    local=c.execute('select '+fields+''',i.score,i.inn,g.competition,g.season,g.result,i.batting,g.day
                   from games g join innings i using(id) where g.vid=? and '''+where+''' order by g.end,g.id,i.inn''',(vid,*params)).fetchall()
    others=c.execute('select '+fields+''',g.country from games g join innings i using(id) where
                    g.region=? and g.vid<>? and '''+where,(region,vid,*params)).fetchall()
    dates=(date.fromisoformat(cut)-timedelta(days=730)).isoformat()
    out.update(ground=summary(local),regional=summary(others),national=summary([r for r in others if r[8]==country]),
        recent=summary([r for r in local if r[1]>=dates]),older=summary([r for r in local if r[1]<dates]),
        competition=summary([r for r in local if event and r[10]==event]),seasons=[],innings={},phases={},
        examples=[r[0] for r in local if r[9]==1][-5:],
        contrasts=contrasts(c,vid,fmt,gender,cut) if not reason else {})
    byseason=defaultdict(list)
    for row in local:byseason[row[11]].append(row)
    for name,rows in sorted(byseason.items(),key=lambda t:t[1][-1][1],reverse=True)[:8]:
        out['seasons'].append(dict(season=name,**summary(rows)))
    for i in range(1,5 if reason else 3):
        rows=[r for r in local if r[9]==i]
        out['innings'][str(i)]=distribution(rows)
    if not reason:
        out['chasing']=dict(won=sum(r[12]==r[13] for r in local if r[9]==2),first_won=sum(r[12]==r[13] for r in local if r[9]==1),
                           ties=sum(r[12]=='tie' for r in local if r[9]==2))
        values=c.execute('select '+fields+',i.phase from games g join phases i using(id) where g.vid=? and '+where,
                         (vid,*params)).fetchall()
        for phase in ('opening','middle','death'):
            out['phases'][phase]=summary([r for r in values if r[8]==phase])
    n=out['ground']['matches']
    out['scope']='Multi-day innings including declarations' if reason else 'Eligible regulation games'
    out['note']='Venue scores mix team quality, tactics, eras and pitch effects. A regional pool cannot confirm this strip.'
    if n<10:
        for key in ('national','regional'):
            if out[key]['matches']>=10:
                out['fallback']=key
                break
        else:out['fallback']='none'
    else:out['fallback']='ground'
    return dict(out,status='available' if local or others else 'unavailable',
        reason='No earlier regulation cohort' if not local and not others else 'Fewer than 10 earlier ground matches' if n<10 else '')

@lru_cache(maxsize=192)
def _cached(path,stamp,vid,fmt,gender,cut,event,pids):
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro&immutable=1',uri=True)) as c:
        return json.dumps(_query(c,vid,fmt,gender,cut,event,pids),allow_nan=False,separators=(',',':'))

def profile(vid,fmt,gender,day,competition='',players=()):
    try:
        pids=tuple(dict.fromkeys(p for p in players if isinstance(p,str) and re.fullmatch('[a-f0-9]{8}',p)))[:4]
        if (not isinstance(vid,str) or not re.fullmatch('[a-f0-9]{8}',vid) or fmt not in FORMATS or
            gender not in ('male','female') or date.fromisoformat(day).isoformat()!=day or day<'1900-01-01'):
            return dict(status='unavailable',reason='Unverified ground, category, format or date')
        if DB.is_symlink() or not DB.is_file():return dict(status='unavailable',reason='Separate profile index unavailable')
        st=DB.stat()
        return json.loads(_cached(DB,(st.st_size,st.st_mtime_ns,st.st_ino),vid,fmt,gender,day,competition or '',pids))
    except (OSError,ValueError,KeyError,TypeError,sqlite3.Error,OverflowError):
        return dict(status='unavailable',reason='Archive, index or input could not be verified')

def fixture(f,players=()):
    try:
        link=quality_venues.resolve(f)
        if link['status']!='matched':return dict(status='unavailable',reason=link['reason'])
        if 'start' in f and datetime.fromtimestamp(f['start'],timezone.utc).date().isoformat()!=f['date']:
            return dict(status='unavailable',reason='Fixture date mismatch')
        p=profile(link['vid'],f.get('format'),f.get('gender'),f.get('date'),f.get('league',''),players)
        if p.get('country') and p['country']!=link['country']:return dict(status='unavailable',reason='Location conflict')
        return p
    except (TypeError,ValueError,KeyError,OSError,OverflowError):
        return dict(status='unavailable',reason='Invalid fixture')
