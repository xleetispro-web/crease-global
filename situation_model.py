"""Retrospective next-attempt wicket challenger. Never changes the production forecast."""
from collections import Counter
from datetime import date
from functools import lru_cache
from pathlib import Path
import re,json,math,sqlite3
import engine_rules as er
import engine_global as eg
import world

VERSION='situation-w1'
GROUPS={
 'pressure':['required','chasing','late_required','relative_scoring'],
 'resources':['wickets_left','late_resources','pressure_resources','bowler_used'],
 'partnership':['stand','settled','tempo'],
 'form':['bat_form','bat_pace','bowl_form','bowl_pace'],
 'lineups':['depth','attack','options'],
 'matchup':['individual','direct','pair_pressure'],
 'venue':['venue_prior'],
 'interactions':['form_opposition','ground_individual','prior_pressure','settled_pressure']}
COLUMNS=sum(GROUPS.values(),[])

def cross(x):
    x.update(form_opposition=x['bat_form']*x['bowl_form'],
             ground_individual=x['venue_prior']*x['individual'],
             prior_pressure=x['individual']*x['required'],
             settled_pressure=x['settled']*x['required'])
    return x

def _pid(x):
    return x if isinstance(x,str) and re.fullmatch(r'[a-f0-9]{8}',x) else None

def _clip(x):return min(2,max(-2,x))

@lru_cache(4096)
def _prior(pid,fmt,gender,day):
    with world.database() as db:
        return list(db.execute("""SELECT g.end,s.r,s.b,s.outs,s.conceded,s.legal,s.wkts
          FROM stats s JOIN games g ON s.id=g.id
          WHERE s.pid=? AND g.end<? AND g.reason='' AND g.format=? AND g.gender=?
          AND length(g.end)=10 ORDER BY g.end DESC,s.id DESC LIMIT 10""",(pid,day,fmt,gender)))

@lru_cache(4096)
def _form(pid,fmt,gender,day,rate,pace):
    if not pid:return None
    dt=date.fromisoformat(day)
    vals=[0.]*6
    support=[0,0]
    last=None
    try:rows=_prior(pid,fmt,gender,day)
    except (OSError,sqlite3.Error):return None
    for end,*record in rows:
        age=(dt-date.fromisoformat(end)).days
        if age<=0 or age>730:continue
        if last is None:last=end
        w=2**(-age/180)
        for i,value in enumerate(record):vals[i]+=value*w
        support[0]+=record[1];support[1]+=record[4]
    if last is None:return None
    r,b,d,c,l,w=vals
    return dict(last=last,bat_balls=support[0],bowled=support[1],weighted_bat=round(b,2),weighted_bowl=round(l,2),
        bat_form=_clip((d-rate*b)/(b+120)/rate),bat_pace=_clip((r-pace*b)/(b+90)/pace),
        bowl_form=_clip((w-rate*l)/(l+120)/rate),bowl_pace=_clip((c-pace*l)/(l+90)/pace))

def _squad(m,side):
    squad=m.get(side+'_xi')
    if m.get('xi_confirmed') is True and isinstance(squad,(list,tuple)) and len(squad)==11 and all(map(_pid,squad)) and len(set(squad))==11:return set(squad)

def features(m,balls):
    """Consume only prior attempts in this innings. Absent observations have no residual term."""
    fail=lambda why:dict(status='Unavailable',reason=why,version=VERSION)
    try:
        fmt=er.canonical(m['format']);cfg=er.rules(fmt);gender=m['gender'];day=str(m['date'])[:10]
        cohort=fmt+'/'+gender
        if date.fromisoformat(day).isoformat()<'2024-01-01':return fail('Historical model unavailable then')
        model=eg.models().get(cohort)
        if not model:return fail('No matching cohort')
        limit,unit=cfg[:2]
        if m.get('limit',limit)!=limit or m.get('revised_target') or m.get('interrupted'):return fail('No revised-innings fit')
        if not balls:return fail('No observed attempts')
        target=m.get('target')
        state=eg.state(balls,cfg,target)
        if not state:return fail('Innings finished')
        score,n,lost,stand,_,free,_=state
        if free:return fail('Free hit excluded')
        left=limit-n; need=target-score if target else None
        if need is not None and need<=6:return fail('Near-terminal chase excluded')
        inferred=er.next_pair(balls[-1],n,cfg)
        a,z,b=[_pid(m.get(k,p)) for k,p in zip(('striker_id','non_striker_id','current_bowler_id'),inferred)]
    except (ValueError,TypeError,KeyError,IndexError):
        return fail('Incomplete or inconsistent state')
    x={k:0. for k in COLUMNS}
    excluded={'lineups':'Display only. No historical confirmed-at-time XI labels for fitting.'}
    db=model['stats'];rate=model['rate'];stage=er.phase(n,cfg)
    pace={'T20':1.25,'ODI':.85,'List A':.85,'Hundred':1.25}[fmt]
    # Normalizing constants are feature scales. Signs and magnitudes come from the fit.
    late=n/limit
    pressure=_clip((need/left-pace)/pace) if need else 0.
    stock=(5-lost)/5
    x.update(required=pressure,chasing=int(bool(need)),late_required=late*pressure,
        relative_scoring=_clip((score-pace*n)/(n+18)/pace),wickets_left=stock,
        late_resources=stock*late,pressure_resources=stock*pressure)
    faced=runs=0;work=Counter();seen=set();stand_balls=0
    for t in balls:
        if t.get('bowler_id'):work[t['bowler_id']]+=int(t['legal'])
        seen.update([t.get('batter_id'),t.get('non_striker_id')])
        if a and a==t.get('batter_id'):
            faced+=int(not t.get('wide'));runs+=t.get('bat',0)
        stand_balls=0 if t['wicket'] else stand_balls+int(t['legal'])
    cap=limit//5
    x['stand']=min(2,stand_balls/(limit*.16))
    if a:x.update(settled=min(faced/20,2),tempo=_clip((runs-pace*faced)/(faced+15)/pace))
    else:excluded['settled']='Unknown striker'
    if b:x['bowler_used']=work[b]/cap
    else:excluded['bowler_used']='Unknown bowler'
    def form(pid):return _form(pid,fmt,gender,day,rate,pace)
    striker=form(a);bowler=form(b)
    for rec,role,k in ((striker,'bat','bat_balls'),(bowler,'bowl','bowled')):
        if rec and rec[k]:
            for suffix in ('_form','_pace'):x[role+suffix]=rec[role+suffix]
        else:excluded[role+'_form']='Identity or prior exposure unavailable'
    batting=_squad(m,'batting');bowling=_squad(m,'bowling')
    depth=options=None
    # A missing non-striker on some deliveries is harmless only if all entrants
    # are accounted for. Do not fill an unobserved batting slot from the XI.
    known=seen-{None}
    if (batting and known<=batting and len(known)==lost+2 and all(t.get('batter_id') for t in balls)
        and not balls[-1]['wicket'] and (not a or a in known) and (not z or z in known)):
        remaining=batting-seen-{a,z}
        records=[form(p) for p in sorted(remaining)]
        depth=sum(bool(r and r['weighted_bat']>=30) for r in records)
        x['depth']=sum(r['bat_pace']-r['bat_form'] for r in records if r)/5
    else:excluded['depth']='Need confirmed mapped batting XI and all batting entrants'
    if bowling and all(t.get('bowler_id') for t in balls) and set(work)<=bowling and (not b or b in bowling) and not (batting and batting&bowling):
        candidates=[form(p) for p in sorted(bowling) if work[p]<cap]
        usable=[r for r in candidates if r and r['weighted_bowl']>=24]
        options=len(usable)
        if usable:
            x['options']=options/6
            x['attack']=sum(r['bowl_form']-r['bowl_pace'] for r in usable)/len(usable)
        else:excluded['attack']='No sufficiently sampled bowlers'
    else:excluded['attack']='Complete mapped confirmed fielding XI required'
    prior=er.smooth(db,stage,rate,200)
    bat_key='bat'+str(a);bowl_key='bowl'+str(b);key=f'{a}:{b}'
    bat_n=db.get(bat_key,[0])[0] if a else 0
    bowl_n=db.get(bowl_key,[0])[0] if b else 0
    pooled=(prior+er.smooth(db,bat_key,prior,150)+er.smooth(db,bowl_key,prior,150))/3
    x['individual']=_clip((pooled-prior)/rate)
    direct_n,w=db.get(key,[0,0]) if a and b else (0,0)
    if direct_n>=5:
        x['direct']=_clip((w-direct_n*pooled)/(direct_n+80)/rate)
        x['pair_pressure']=x['direct']*pressure
    else:excluded['direct']='Fewer than five retained attempts or unmapped pair'
    venue='venue:'+str(m.get('venue') or '')
    vn,vw=db.get(venue,(0,0))
    if vn:x['venue_prior']=_clip((vw-vn*rate)/(vn+500)/rate)
    else:excluded['venue']='Unmatched or unsupported ground'
    return dict(status='Ready',version=VERSION,cohort=cohort,date=day,score=score,wickets=lost,legal=n,
        phase=stage,remaining=left,required=need,required_rate=need*unit/left if need else None,
        current_rate=score*unit/n if n else None,unit=unit,stand_runs=stand,stand_balls=stand_balls,
        striker_balls=faced if a else None,depth=depth,bowling_options=options,
        recent_batter=striker,recent_bowler=bowler,venue_n=vn,bat_n=bat_n,bowl_n=bowl_n,
        pair_n=direct_n or None,pair_wickets=w if direct_n else None,
        pair_weight=direct_n/(direct_n+80) if direct_n else None,
        prior_through='2022-12-31',excluded=excluded,x=cross(x))

@lru_cache(1)
def _artifact():
    return json.loads(Path(__file__).with_suffix('.json').read_text(encoding='utf-8'))

def predict(features,baseline_probability):
    f=features
    fail=lambda why:dict(status='Unavailable',version=VERSION,reason=why,wicket=None,
        used=[],excluded=f.get('excluded',{}),effects={},baseline=None,delta=None)
    if f.get('status')!='Ready':return fail(f.get('reason','No state'))
    try:
        art=_artifact()
        if art['version']!=VERSION or art['version']!=f['version'] or f['cohort'] not in art['cohorts']:return fail('No matching fit')
        if f['date']<=art['through']:return fail('Prior to research cutoff')
        p=baseline_probability
        if type(p) not in (float,int) or not 0<p<1:return fail('No eligible baseline')
        effects={k:sum(art['coef'][j]*f['x'][j] for j in cols) for k,cols in GROUPS.items()}
        if not all(math.isfinite(v) for v in effects.values()):return fail('Non-finite input')
        q=er.sigmoid(er.logit(p)+sum(effects.values()))
        return dict(status='Shadow',version=VERSION,reason='Pooled experimental fit. No production promotion.',
                    baseline=p,wicket=q,delta=q-p,used=[k for k,v in effects.items() if v!=0],
                    effects=effects,excluded=f['excluded'],unit='log odds',reference='supplied baseline',
                    validation_reference=art['cohorts'][f['cohort']])
    except (OSError,KeyError,ValueError,TypeError):return fail('Missing or invalid research artifact')
