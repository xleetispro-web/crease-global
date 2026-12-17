"""Separate, private research lane. Never modify a published estimate or promote a fit."""
import json,math,time,sqlite3
from pathlib import Path
from functools import lru_cache
import core,engine_global as eg,quality_venues as venues,pitch_model as pm,pitch_profiles as profiles,pitch_text
from conditions import digest

@lru_cache(maxsize=1)
def science():
    return json.loads(Path(__file__).with_name('pitch_science.json').read_text(encoding='utf8'))['records']

def references(p):
    local=[x for x in science() if x.get('country')==p.get('country') and x.get('country')]
    return (local[:2]+science()[:2])

class Paths:
    """Change run support weights within each dismissal stratum. Preserve its marginal."""
    def __init__(self,beta):
        self.beta=beta
        self.transitions=0
    def start(self):pass
    def regime(self,used,a,b):
        self.transitions+=1
        return True
    def future(self,table,s=None,regime=None):
        raw={k:v*math.exp(self.beta*k[0]) for k,v in table.items()}
        den=[0.,0.];src=[0.,0.]
        for k,p in raw.items():
            w=int(bool(k[3]));den[w]+=p;src[w]+=table[k]
        return {k:v*src[int(bool(k[3]))]/den[int(bool(k[3]))] if v else 0. for k,v in raw.items()}

def compare_paths(m,b,v,raw,delta):
    import situation
    start=eg.adjust(v[5],False,raw)
    # Map a fitted change per remaining legal ball into a distribution scenario.
    def rate(d):return sum(k[0]*p for k,p in d.items())/sum(k[2]*p for k,p in d.items())
    goal=rate(start)+delta/(120-v[1][1])
    left,right=-.15,.15
    if not rate(Paths(left).future(start))<=goal<=rate(Paths(right).future(start)):
        return dict(status='Withheld',reason='Run shift outside simulation support')
    for i in range(32):
        mid=(left+right)/2
        if rate(Paths(mid).future(start))<goal:left=mid
        else:right=mid
    branch=Paths(mid);d=branch.future(start)
    def go(x,path):
        obj=situation.runpaths(v,m,b,x,120,path)
        if obj['status']!='Simulation only':raise ValueError('Unavailable paths')
        return dict(next_delivery=eg.probabilities(x),innings=obj['innings']['mean'],
                    checkpoints={k:q['mean'] for k,q in obj['checkpoints'].items()})
    a=go(start,None);z=go(d,branch)
    if not math.isclose(a['next_delivery']['wicket'],z['next_delivery']['wicket'],abs_tol=1e-10):raise ValueError('Wicket drift')
    try:
        import paths19
        uncertainty=paths19.compare(m,b,v,start,delta)
    except Exception as exc:uncertainty=dict(status='Withheld',reason=type(exc).__name__)
    return dict(status='Uncalibrated scenario',before=a,after=z,trials=120,transitions=branch.transitions,beta=mid,
                uncertainty=uncertainty)

def candidate(m,b,vid,rows,wicket,v=None):
    base={k:r['value'] for k,r in rows.items() if k in pm.ACTIONS and r.get('status','Enabled')=='Enabled'}
    data=pm.compute(m,b,base,vid)
    if data['status']!='Experimental':return data
    q=data['forecasts']
    if not q:return dict(status='Withheld',reason='No reviewed run forecast')
    if 'current'in q:
        n=sum(t['legal'] for t in b)%6
        idx=len(b)
        while n and idx:
            idx-=1;n-=int(b[idx]['legal'])
        while idx and not b[idx-1]['legal']:idx-=1
        scored=sum(t['runs'] for t in b[idx:])
        q['current_total']={k:q['current'][k]+scored for k in ('before','after')}
        if 'current_total'in rows and not math.isclose(q['current_total']['before'],rows['current_total']['value']):
            q.pop('current_total')
    data.update(vid=vid,independent=False,weight=0,wicket='No wicket change. Wicket ablation failed its comparison.')
    if 'innings' in q and isinstance(v,tuple):
        r=q['innings']
        try:data['paths']=compare_paths(m,b,v,wicket,r['after']-r['before'])
        except Exception as e:data['paths']=dict(status='Withheld',reason=type(e).__name__)
    k='innings' if 'innings' in q else next(iter(q))
    r=q[k];g=data['ground']
    data['explanation']=(f"{g['matches']} purane T20 aur {g['national']} host-country matches ke overlap se ground ka andaaza mila. "
        f"{'Innings' if k=='innings' else 'Window '+k} ke runs {r['before']:.1f} se {r['after']:.1f} hue. "
        "Batter ka experience ground ke saath test hua. Paanch wicket engines ki weights wahi hain. "
        "Aaj ki strip, style, news aur dew ka asar abhi prove nahi hua. Ye sirf experiment hai.")
    return data

def live(f,m,b,record,v,ev):
    try:
        p=venues.resolve(f)
        if p['status']!='matched':return dict(status='Withheld',reason=p['reason'])
        if not ev.get('binding'):return dict(status='Withheld',reason='Missing fresh evidence scope')
        z=record['forecast']
        out=candidate(m,b,p['vid'],z['horizons'],z['wicket'],v)
        out.update(context=dict(observations=len(ev['reports']),weather=len(ev['weather']),conflicts=ev['conflicts'],
                    text=ev.get('pitch_count',0),used=False))
        if out['status']=='Experimental':
            try:
                import pitch23
                out['strip_sensitivity']=pitch23.stress(m,b,v,z['wicket'],p['vid'],ev)
            except (KeyError,TypeError,ValueError,ArithmeticError,OSError,sqlite3.Error):
                out['strip_sensitivity']=dict(status='Withheld',reason='Scenario unavailable')
        return out
    except Exception as e:return dict(status='Withheld',reason=type(e).__name__)

def package(profile,ev,text,branch):
    values=ev.get('values',{})
    return dict(history=profile,science=references(profile),reports=text['reports'],text_status=text['status'],
        conditions=values,conflicts=ev.get('conflicts',[]),weather=ev.get('weather',[]),model=branch,
        outlook='No measured change in surface properties can be inferred from the score alone.',
        explanation=branch.get('explanation') or 'Ground ka record sirf context hai. Is state mein pitch adjustment nahi laga. Paanch engines ki weights unchanged hain.')

def replay(m,b,doc,provider):
    import world
    if provider:
        p=profiles.fixture(provider[0])
    else:
        with world.database() as c:
            row=c.execute('select vid from games where id=? and date=? and format=? and gender=?',(m['match_id'],m['date'],m['format'],m['gender'])).fetchone()
        p=profiles.profile(row[0] if row else None,m['format'],m['gender'],m['date'],m['competition'],
            [b[-1].get(k) for k in ('batter_id','bowler_id')])
    v=None
    if m['format']=='T20' and m['date']>pm.artifact()[0]['through']:
        v=eg.prepare(b,m['format'],m['target'],None,m['gender'],m['date'],m['competition'],m['venue'],m['team'])
    branch=candidate(m,b,p.get('vid'),doc['rows'],doc['proof']['selected']['wicket'],v)
    return package(p,{},dict(status='Replay without retrospective articles',reports=[]),branch)

def fixture(c,f,now,on):
    ev=f.get('evidence',{}) if on else {}
    text=pitch_text.snapshot(c,f,now,ev=ev) if on else dict(status='Provider paused',reports=[])
    players=[]
    if on and f.get('lineup'):
        import quality_players
        active=quality_players.active(f,quality_players.roster(f)) if f.get('events') else {}
        players=[active.get(k) for k in ('batter_id','bowler_id','non_striker_id')]
    p=profiles.fixture(f,players)
    review=f.get('situation',{})
    branch=review.get('result',{}).get('pitch') if on and now<review.get('expires',0) else None
    if branch and branch.get('vid') and branch['vid']!=p.get('vid'):branch=None
    reason={'Live':'No fresh issued shadow for this state','Upcoming':'Awaiting eligible first-innings delivery','Completed':'Result only. No retrospective prediction.'}
    out=package(p,ev,text,branch or dict(status='Withheld',reason=reason.get(f['status'],'Unsupported state')))
    if f.get('gender') not in ('male','female'):
        out['alternatives']=[z for g in ('male','female') if (z:=profiles.fixture(dict(f,gender=g))).get('status')=='available']
    if review.get('expires'):out['expires']=review['expires']
    if on and ev.get('binding') and f.get('consistent'):
        out['observed']=[]
        for n in (12,24):
            seq=f['events'][-n:]
            if len(seq)==n:
                out['observed'].append(dict(attempts=n,runs=sum(x['runs'] for x in seq),
                    legal=sum(x['legal'] for x in seq),dots=sum(x['runs']==0 for x in seq),
                    wickets=sum(x['wicket'] for x in seq)))
        out['asof']=f['received']
        out['expires']=min(out.get('expires',now+90),f['received']+90,f['stamp']+90)
        for person in p.get('players',[]):
            person['archived_features']=pitch_text.training_features(c,person['id'],now).get('features',{})
    out['changes']=[dict(issued=h['issued'],changes=h['changes']) for h in review.get('history',[])[:3]]
    return out

def scan(c,now):
    """Only scope hashes and checks retained. Revalidate source permissions on every read."""
    import situation_evidence as ev
    c.execute("""create table if not exists pitch_scan(fixture integer primary key,checked real,
        fingerprint text,changed real,revisions integer,profile text,observations integer)""")
    rows=c.execute("""select f.id,coalesce(f.detail,f.summary),s.fingerprint,f.status from major_fixtures f
      left join pitch_scan s on s.fixture=f.id where f.status in ('Upcoming','Live')
      and (s.checked is null or s.checked<=?-case when f.status='Live' then 45 when f.start<?+86400 then 240 else 3600 end)
      order by f.status='Live' desc,coalesce(s.checked,0),f.start limit 24""",(now,now)).fetchall()
    changed=[];failed=0
    for fid,data,old,status in rows:
        try:
            f=json.loads(data)
            if f['status']!=status or f['id']!=fid:raise ValueError('Unbound cache')
            e=ev.snapshot(c,f,now) if status=='Live' else {}
            z=pitch_text.snapshot(c,f,now,ev=e)
            p=profiles.fixture(f)
            h=digest([pm.VERSION,p.get('version'),p.get('vid'),p['status'],status,
                [f.get(k) for k in ('date','start','format','gender','league_id','venue_id','team_ids')],e.get('version'),z['version']])
            if old!=h and status=='Live':changed.append(fid)
            with c:
                c.execute("""insert into pitch_scan values(?,?,?,?,1,?,?) on conflict(fixture) do update set
                   checked=excluded.checked,profile=excluded.profile,observations=excluded.observations,
                   changed=case when fingerprint!=excluded.fingerprint then excluded.checked else changed end,
                   revisions=revisions+(fingerprint!=excluded.fingerprint),fingerprint=excluded.fingerprint""",
                   (fid,now,h,now,p['status'],len(z['reports'])))
        except (ValueError,KeyError,TypeError,sqlite3.Error):failed+=1
    return dict(checked=len(rows)-failed,failed=failed),changed

def tick():
    import major_live as ml,situation
    now=time.time()
    with core.db() as c:
        if c.execute('select paused from live_controls').fetchone()[0]:return dict(status='Paused')
        report=pitch_text.tick(c,now)
        if not ml.enabled(ml._ctl(c),now):return report
        summary,changed=scan(c,now)
    for fid in changed:situation.refresh(fid)
    return dict(summary,archive=report['status'],refreshed=len(changed))
