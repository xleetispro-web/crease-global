"""Evidence-aware match summaries. Do not feed these retrospective views to inference."""
from collections import Counter
import json, math
from urllib.parse import urlsplit
import world,integrity,engine_rules

def live(s,e):
    b=s['balls']
    if not b:return 'Waiting for the first attempt'
    return f"{sum(x['runs'] for x in b)} runs, {sum(x['wicket'] for x in b)} wickets in {sum(x['legal'] for x in b)} legal balls. Last delivery by {b[-1]['bowler']} to {b[-1]['batter']}."
def history(s,e):
    i=s['intel']
    if i.get('competition'):return f"Earlier competition sample of {i['competition']} matches averaged {i['compMean']:.1f} batting first."
def batting(s,e):
    a=s['intel'].get('bat',[])
    if a:return f"Previous {a[0]['n']} batting appearances, {a[0]['r']} runs, {a[0]['bounds']} boundaries."
def bowling(s,e):
    a=s['intel'].get('bowl',[])
    if a:return f"Previous {a[0]['n']} bowling appearances, {a[0]['legal']} balls, {a[0]['wkts']} wickets."
def matchup(s,e):
    p=s['intel'].get('pair')
    if p and p.get('events',0)>0:return f"{p['runs']} runs off the bat from {p['events']} head-to-head attempts." + (' Sparse sample.' if p['events']<80 else '')
def ground(s,e):
    if 'ground_profile' in s['intel']:return s['intel']['ground_profile'].get('summary') or None
    n=s['intel'].get('n')
    if n:return f"{s['meta']['venue']} · {s['intel']['chases']} successful chases in {n} matches."
def reports(e,k):return [r for r in e if r['kind']==k]
def reviewed(s,*cats):
    board=s.get('newsBoard',{})
    data=board.get('current',{})
    if data.get('overflow'):return 'Too many observations to establish agreement.'
    rows=[r for r in data.get('reports',[]) if r['category'] in cats and r['status']!='Superseded']
    if not rows:return
    rows.sort(key=lambda x:x['published'],reverse=True)
    current=rows[0]
    who=current.get('speaker') or current['subject']
    disputed=sum(r['status']=='Disputed' for r in rows)
    return f"{len(rows)} current reports, {disputed} disputed. Latest · {who} · {current['claim']} · {current['status']} · {current['published']}"
def pitch(s,e):
    summary=reviewed(s,'Pitch')
    if summary:return summary
    rows=reports(e,'pitch')
    if rows:return f"{len(rows)} attributed observations. Surface properties have not been independently measured."
def weather(s,e):
    summary=reviewed(s,'Weather')
    if summary:return summary
    rows=reports(e,'weather')
    if rows:return rows[0]['title']
    if s.get('weather_grid'):return s['weather_grid']
def news(s,e):
    summary=reviewed(s,'Team','Injury')
    if summary:return summary
    rows=reports(e,'news')
    if rows:return f"{len(set(r['title'].casefold() for r in rows))} distinct headlines on {len(set(urlsplit(r['url']).hostname for r in rows))} domains."
def opinions(s,e):
    summary=reviewed(s,'Former player','Expert')
    if summary:return summary
    rows=reports(e,'expert')
    if rows:return f"{len(rows)} attributed opinions. No predictive weight without a timestamped evaluation."
def teams(s,e):
    by=Counter(b['bowler'] for b in s['balls'] if b['legal'])
    if by:return 'Bowling workload in legal balls · '+', '.join(f'{a} {n}' for a,n in by.most_common())
def toss(s,e):
    if s.get('reported_toss'):return s['reported_toss']
    t=s['meta'].get('toss')
    if t:return f"{t['winner']} chose to {t['decision']}. Ground sample covers {s['intel'].get('toss',0)} decisive toss records."
def tournament(s,e):
    if not s['meta'].get('indexed'):return
    g=world.game(s['meta']['match_id'])
    with world.database() as db:
        recent=world.previous(db,g,"competition=? and end>=date(?,'-14 days')",(g['competition'],g['date']),500)
    return 'Same event name, earlier games in the last 14 days · '+', '.join(a+' '+str(sum(a in (r['team1'],r['team2']) for r in recent)) for a in s['meta']['teams'])
def phase(s,e):
    if s.get('accepted_major'):return s['accepted_major'].get('phase')
    return s['forecast'].get('analysis',{}).get('Phase')
def verify_data(s,e):
    balls=s['balls']
    if len(balls)!=s['pos'] or any(b['runs']!=b['bat']+b['extras'] for b in balls):return 'Score inconsistency'
    linked=sum(bool(b.get('batter_id') and b.get('bowler_id')) for b in balls)
    return f"Run totals reconcile. Registry identities on {linked}/{len(balls)} attempts."
def verify_sources(s,e):
    overview=reviewed(s,'Injury','Team','Weather','Pitch','Former player','Expert')
    if overview:return overview
    if e:return f"{sum('Conflicting claims' in r['credibility'] for r in e)} flagged reports. Claims require editorial review."
def verify_prediction(s,e):
    if s['forecast']:return 'Distribution checks passed.' if integrity.valid(s['forecast'],s['meta'],s['balls']) else 'Distribution error'
    p=s.get('accepted_major')
    if p:
        import oversight
        names=p.get('engines',[])
        bins=p.get('ball',{})
        ok=(p.get('checked') is True and p.get('independent') is False and len(names)==5
            and all(0<=v['wicket']<=1 for v in names) and 0<=p['wicket']<=1
            and (not bins or (set(bins)==oversight.BINS and oversight.mass(list(bins.values())))))
        return 'Issued research probability checks passed.' if ok else 'Distribution error'
def accuracy(s,e):
    x=s['metrics']
    if x['n']:return f"{x['n']} settled predictions. Wicket Brier {x['brier']:.5f}."
MODULES=[('Match',live),('History',history),('Batting',batting),('Bowling',bowling),('Matchup',matchup),('Ground',ground),('Pitch',pitch),('Weather',weather),('News',news),('Experts',opinions),('Teams',teams),('Toss',toss),('Tournament',tournament),('Phase',phase),('Score checks',verify_data),('Source checks',verify_sources),('Prediction checks',verify_prediction),('Accuracy',accuracy)]
def status(s,observe=None):
    out=[]
    for name,fn in MODULES:
        result=fn(s,s['evidence']) if observe is None else observe(name,fn,s,s['evidence'])
        out.append([name,result or 'No qualifying observations'])
    return out
