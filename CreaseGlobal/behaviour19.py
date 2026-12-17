"""Sealed next-attempt team-run challenger. Prefix-only state, no activation or network."""
import hashlib,json,math,sqlite3
from datetime import date
from functools import lru_cache
from pathlib import Path
import engine_global as eg,engine_rules as er,horizons as hz,pitch_model as pm,situation_model as sm

VERSION='behaviour-runs-1'
BINS=hz.BINS
THROUGH='2026-04-30'
GATES=dict(min_games=200,min_brier_gain=.003,cluster_upper_max=0.,max_log_loss_change=0.,
           max_dot_ece_change=0.,min_availability=.70,latency_budget_ms=20,
           incremental_api_cost=0,independent_next_season_required=True)
BEHAVIOUR=('faced','tempo','dot','single','boundary','recent6','recent24','bowler_work',
           'bowler_pace','required','phase_pressure','stand','remaining_wickets','chasing',
           'bat_form','bowl_form','bat_tempo','bowl_tempo','matchup','pressure_tempo',
           'powerplay','death','wickets_late','progress')
PITCH=('region','venue','venue_wicket','region_wicket','surface_phase','surface_pressure')
CROSS=('surface_form','surface_settled','surface_matchup')
GROUPS={'behaviour':BEHAVIOUR,'pitch':PITCH,'combined':BEHAVIOUR+PITCH+CROSS}
ROOT=Path(__file__).resolve().parent

@lru_cache(1)
def _model():
    raw=(ROOT/'behaviour_fit19.json').read_bytes()
    a=json.loads(raw)
    if (a['version']!=VERSION or a['through']!=THROUGH or a['gates']!=GATES or
        a['pitch_sha']!=pm.artifact()[1] or a['groups']!={k:list(v) for k,v in GROUPS.items()}):
        raise ValueError('Frozen method changed')
    return a,hashlib.sha256(raw).hexdigest()

def _rates(pid,m,pace,role):
    if not pid:return 0.,0.,0,None
    day=m['date']
    # Forward-only form. Count only data in the same role.
    model=eg.models()[m['format']+'/'+m['gender']]
    s=sm._form(pid,m['format'],m['gender'],day,model['rate'],pace)
    key='bat_balls' if role=='bat' else 'bowled'
    if not s or not s.get(key):return 0.,0.,0,None
    if s['last']>=day:raise ValueError('Form cutoff')
    return s[role+'_pace'],s[role+'_form'],s[key],s['last']

def _interval(success,n):
    if not n:return None
    z=1.96; p=success/n; h=z*math.sqrt((p*(1-p)+z*z/(4*n))/n)
    return [round((p+z*z/(2*n)+sign*h)/(1+z*z/n),4) for sign in (-1,1)]

def inputs(m,b,art):
    fmt=m['format'];gender=m['gender']
    cfg=er.rules(fmt);limit,unit=cfg[:2]
    target=m.get('target')
    if (not b or gender not in ('male','female') or fmt not in ('T20','ODI','List A','Hundred') or
        m.get('limit',limit)!=limit or m.get('number',2 if target else 1)!=(2 if target else 1) or
        any(m.get(k) for k in ('reason','interrupted','revised','revised_target','super_over','declared','method','follow_on'))):
        raise ValueError('Unsupported state')
    if date.fromisoformat(m['date']).isoformat()<'2026-01-01':raise ValueError('Outside baseline dates')
    st=eg.state(b,cfg,target)
    if st is None:raise ValueError('Innings complete')
    score,n,lost,stand,_,free,_=st
    left=limit-n;need=target-score if target else None;progress=n/limit
    phase=er.phase(n,cfg)
    who,_,bowl=er.next_pair(b[-1],n,cfg)
    # On wickets a replacement cannot be identified from scoreboard data alone.
    if b[-1]['wicket']:who=None
    who=sm._pid(who);bowl=sm._pid(bowl)
    bat=[e for e in b if who and e.get('batter_id')==who and not e.get('wide')]
    bowling=[e for e in b if bowl and e.get('bowler_id')==bowl]
    count=len(bat);runs=sum(e['bat'] for e in bat)
    dots=sum(e['runs']==0 for e in bat)
    singles=sum(e['bat']==1 for e in bat)
    boundaries=sum(e['bat'] in (4,6) and not e.get('non_boundary') for e in bat)
    stand_balls=0
    for e in reversed(b):
        if e['wicket']:break
        stand_balls+=int(e['legal'])
    obs=dict(striker=who,bowler=bowl,faced=count if who else None,runs=runs if who else None,
        dots=dots if who else None,singles=singles if who else None,boundaries=boundaries if who else None,
        stand_balls=stand_balls,stand_runs=stand,phase=phase,required=need,remaining=left,
        required_rate=round(need*unit/left,4) if need else None,legal=n,score=score,lost=lost,unit=unit,
        bowled=sum(e['legal'] for e in bowling) if bowl else None,free_hit=free,
        descriptive_95={k:_interval(v,count) for k,v in [('dot',dots),('single',singles),('boundary',boundaries)]})
    pace=1.25 if fmt in ('T20','Hundred') else .85
    bp,bf,nb,lb=_rates(who,m,pace,'bat');zp,zf,nz,lz=_rates(bowl,m,pace,'bowl')
    model=eg.models()[fmt+'/'+gender]
    prior=model['rate'];db=model['stats']
    base=er.smooth(db,phase,prior,200)
    pooled=(base+er.smooth(db,'bat'+str(who),base,150)+er.smooth(db,'bowl'+str(bowl),base,150))/3
    pair,w=db.get(f'{who}:{bowl}',(0,0)) if who and bowl else (0,0)
    matchup=sm._clip((w-pair*pooled)/(pair+80)/prior) if pair>=5 else 0.
    vid=art.get('venue',{}).get(m.get('venue')) if fmt=='T20' else None
    ground=pm.artifact()[0]['grounds'][gender].get(vid) if vid else None
    support=dict(bat=nb,bowl=nz,pair=pair,ground=ground['matches'] if ground else 0,
                 ground_id=vid if ground else None,ground_through=ground['last'] if ground else None,
                 batter_through=lb,bowler_through=lz,pair_weight=pair/(pair+80) if pair>=5 else 0)
    reg,loc,wr,wl=ground['x'] if ground else [0.,0.,0.,0.]
    if ground and ground['last']>='2026-01-01':raise ValueError('Ground cutoff')
    pressure=sm._clip((need/left-pace)/pace) if need else 0.
    settled=count/(count+18)
    def recent(window):
        rows=bat[-window:]
        return sum(e['bat']-pace for e in rows)/(len(rows)+12)
    x=dict(faced=settled,tempo=(runs-count*pace)/(count+20),
           dot=(dots-.4*count)/(count+20),single=(singles-.3*count)/(count+20),
           boundary=(boundaries-.15*count)/(count+20),recent6=recent(6),recent24=recent(24),
           bowler_work=(obs['bowled'] or 0)/(limit//5),
           bowler_pace=sum(e['runs']-pace for e in bowling)/(len(bowling)+18),
           required=pressure,phase_pressure=progress*pressure,stand=stand_balls/(stand_balls+24),
           remaining_wickets=(5-lost)/5,chasing=float(bool(target)),bat_form=bf,bowl_form=zf,
           bat_tempo=bp,bowl_tempo=zp,matchup=matchup,pressure_tempo=pressure*settled,
           powerplay=float(phase=='powerplay'),death=float(phase=='death'),wickets_late=progress*lost/10,
           progress=progress,region=reg,venue=loc,venue_wicket=wl,region_wicket=wr,
           surface_phase=loc*progress,surface_pressure=loc*pressure,
           surface_form=loc*(bp+zp),surface_settled=loc*settled,surface_matchup=loc*matchup)
    return obs,support,x

def hold(obs,fmt):
    if fmt!='T20':return 'Player observations only. Numerical pilot covers regulation T20.'
    if not obs['striker']:return 'Next striker unresolved. No guessed identity.'
    if obs['free_hit']:return 'Free hit excluded.'
    if not 5<=obs['legal']<=109:return 'Outside sampled innings resources.'
    if obs['required'] is not None and obs['required']<=7:return 'Near-terminal chase excluded.'
    return ''

def values(x,branch,reg):
    return [sm._clip(x[k]/scale) for k,scale in zip(GROUPS[branch],reg['scale'],strict=True)]

def apply(base,v,reg):
    prob=[p*math.exp(max(-1.,min(1.,math.sumprod(v,w)))*reg['temperature']) for p,w in zip(base,reg['weights'],strict=True)]
    z=math.fsum(prob)
    if not 0<z<math.inf:raise ValueError('Invalid probability')
    return [p/z for p in prob]

def evaluate(m,b,rows,wicket):
    """Read-only. A separate next-attempt diagnostic, never a second pitch vote."""
    out=dict(status='Withheld',weight=0,version=VERSION,observed={},support={},provenance={},forecasts={},
        uncertainty='Run bins for one attempt only. Intent, line, shot, variation, dew and ball condition are unobserved.',
        explain='Is state par alag behaviour forecast available nahi hai.')
    def abstain(why):return dict(out,reason=why)
    try:
        art,sha=_model()
        obs,support,x=inputs(m,b,art)
        out.update(observed=obs,support=support,
            provenance=dict(model_sha=sha,pitch_sha=art['pitch_sha'],model_through=THROUGH,version=VERSION,
                format=m['format'],category=m['gender'],date=m['date'],ground=m.get('venue'),
                prior='Cricsheet. 10 earlier same-format and category games within 730 days, 180-day half-life.',
                pair='Through 2022. Minimum five prior attempts, then shrink towards player and phase rates.',
                venue_scope='Through 2025. Country plus ground association only. No physical strip measurements.'))
        if obs['required'] is not None:
            out['explain']=f"{obs['remaining']} legal balls mein {obs['required']} runs chahiye. Isse shot ka iraada pata nahi chalta."
        why=hold(obs,m['format'])
        if why:return abstain(why)
        if m['date']<=THROUGH:return abstain('Fitting or calibration period.')
        if type(wicket) not in (float,int) or not 0<=wicket<=1:return abstain('Wicket review unavailable.')
        row=rows.get('ball') or {}
        p=row.get('value')
        if row.get('status','Enabled')!='Enabled' or not isinstance(p,dict) or set(p)!=set(BINS):
            return abstain('Next-attempt run baseline withheld.')
        base=[p[k] for k in BINS]
        if not all(type(v) in (float,int) and 0<=v<=1 for v in base) or not math.isclose(sum(base),1.,abs_tol=1e-8):
            return abstain('Inconsistent run baseline.')
        branches=['behaviour']+(['pitch','combined'] if support['ground'] else [])
        output={'baseline':dict(p)}
        for k in branches:
            reg=art['models'][k]
            output[k]=dict(zip(BINS,apply(base,values(x,k,reg),reg),strict=True))
        key=branches[-1];g=output[key]
        if not all(math.isclose(sum(v.values()),1.,abs_tol=1e-9) for v in output.values()):
            return abstain('Invalid probability sum.')
        out.update(status='Experimental',reason='Research comparison only. No independent future confirmation.',
            forecasts=output,reference_wicket=wicket,branch=key,
            features={name:round(x[name],7) for name in GROUPS[key]},
            calibration={k:art['models'][k]['temperature'] for k in branches})
        focus=max(BINS,key=lambda k:abs(g[k]-p[k]))
        event='Other runs' if focus=='other' else f'{focus} team run' + ('s' if focus!='1' else '')
        ground=(f"{support['ground']} purane ground matches ka estimate laga." if key=='combined'
                else 'Ground ka bharosemand record nahi mila.')
        out['explain']=(f"Striker ne {obs['faced']} balls par {obs['runs']} runs banaye. {ground} "
                        f"{event} ka chance {100*p[focus]:.1f}% se {100*g[focus]:.1f}% hua. "
                        "Yeh sirf experiment hai, shot ka iraada unknown hai.")
        return out
    except (OSError,sqlite3.Error,KeyError,IndexError,ValueError,TypeError,AttributeError,ArithmeticError) as exc:
        return abstain('State or model checks failed · '+type(exc).__name__)
