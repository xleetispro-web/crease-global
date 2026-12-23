"""Canonical, day-exclusive role histories. Calculated before model labels are visible."""
from collections import Counter
from datetime import date
from pulse_profiles38 import summarize_rate,prior,subject,idref
from pulse_archive38 import digest
def boundary(day):
    d=date.fromisoformat(day)
    try:return d.replace(year=d.year-2).isoformat()
    except ValueError:return d.replace(year=d.year-2,day=28).isoformat()

def form(rows,pid,bowls=False):
    n='deliveries' if bowls else 'balls'
    hit='taken' if bowls else 'outs'
    total='conceded' if bowls else 'runs'
    appearances=[(v,v['players'][pid]) for v in rows if v['players'].get(pid,{}).get(n)]
    series=[];vec=[]
    for length in (3,5,10,20):
        part=appearances[:length];s=Counter()
        for _,r in part:s.update(r)
        series.append(dict(window=length,count=len(part),attempts=s[n],wickets=s[hit],runs=s[total],
            fromDate=part[-1][0]['day'] if part else None,to=part[0][0]['day'] if part else None))
        vec.extend([(s[total]-s[n])/(s[n]+80),20*(s[hit]-.05*s[n])/(s[n]+80)])
    return dict(role='bowling' if bowls else 'batting',series=series,missingAppearances=len(rows)-len(appearances),
        sources=[idref(v) for v,_ in appearances[:20]],vector=vec)

def matchup(rows,a,b,day):
    floor=boundary(day);key=a+':'+b;vec=[];out={}
    for label,recent in [('recent',True),('older',False)]:
        part=[x for x in rows if key in x['pairs'] and (x['day']>=floor)==recent and x['day']<day and x['available']<day]
        s=Counter()
        for x in part:s.update(x['pairs'][key])
        n=s['attempts'];rate=summarize_rate(s['dismissals'],n,.05,80)
        vec.extend([(s['runs']-n)/(n+80),20*(s['dismissals']-.05*n)/(n+80)])
        complete=part and all('legal' in x['pairs'][key] for x in part)
        out[label]=dict(attempts=n,legal=s['legal'] if complete else None,runs=s['runs'],dismissals=s['dismissals'],
            boundaries=s['boundaries'] if complete else None,dots=s['dots'] if complete else None,
            dates=[x['day'] for x in part],uncertainty=rate['interval'],support='small' if n<30 else 'observed',
            sources=[idref(v) for v in part])
    return dict(out,floor=floor,vector=vec)

def snapshot(m,s,get):
    import history39
    a,z,b=s['pair'];day=m['date'];roles={}
    for pid,k in [(a,'batter'),(b,'bowler'),(z,'partner')]:
        if pid:
            data=prior(m,get(subject(m,pid,'person')))
            roles[k]=form(data,pid,k=='bowler')
            if data:roles[k]['window39']=history39.window(data,pid,k,day,m.get('vid'))
    pair=matchup(prior(m,get(subject(m,(a,b),'pair'))),a,b,day) if a and b else None
    v=dict(cutoff=day,roles=roles,pair=pair,weight=0,scope='Same format and division. Limited archive search. Missing appearances are unclassified.')
    v['revision']=digest(v)
    return v
