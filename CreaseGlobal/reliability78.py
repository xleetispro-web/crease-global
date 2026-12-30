"""Small deterministic decisions shared by collector, laptop and viewer. No provider I/O."""
import re
import rz_events66 as ev

def terminal(m,seq):
    """A provider result can omit is_completed on an all-out or winning chase.
    Caller must have reconciled every attempt. Never infer a delivery from a total."""
    if m.get('status')!='Completed' or not m.get('periods'):return False
    periods=m['periods']
    if all(p['done'] for p in periods):return True
    if len(periods)!=2 or not ev.standard(m) or not m.get('result') or m.get('resultStatus'):return False
    if re.search(r'abandon|draw|cancel|no result|dls|d/l|forfeit|awarded|super over',m['result'],re.I):return False
    cap=m['overs'][0]*6
    a,b=periods
    if not a['done'] or a['legal']!=cap and a['wickets']!=10:return False
    if a['team']==b['team'] or b['legal']>cap or m.get('current')!=b['innings']:return False
    for p in periods:
        balls=seq.get(p['innings'],[])
        if not balls or (sum(x['runs']for x in balls),sum(x['legal']for x in balls),sum(x['wicket']for x in balls))!=(p['runs'],p['legal'],p['wickets']):return False
    last=seq[b['innings']][-1]
    if m.get('last') and last['id']!=m['last']:return False
    winner=b if b['runs']>a['runs'] else a
    if a['runs']==b['runs'] or not m['result'].casefold().startswith(winner['team'].casefold()+' '):return False
    if b['runs']>a['runs']:
        return b['runs']-last['runs']<m['target']['runs'] and not last['wicket']
    return b['legal']==cap or b['wickets']==10 and bool(last['wicket'])

def priority(m):
    import league76,match71
    league=league76.league(m)
    tour=m.get('tour') or ''
    if m.get('format')=='T20' and (('--ca--bblt20--' in tour and m.get('gender')=='male')
        or ('--ca--wbblt20--' in tour and m.get('gender')=='female')):return 0
    if tour and league in ('Big Bash League',"Women's Big Bash League",'Indian Premier League',"Women's Premier League",'Pakistan Super League'):return 0
    if match71.circuit74(m)=='International' or tour and '--icc--' in tour and 'tour-' in tour:
        return 1 if m.get('format') in ('T20','ODI') else 2
    return 3 if tour and league else 4

def timing(o):
    # Only an adapter with actual ball occurrence evidence may set this field.
    when=o.get('occurred')
    if not (type(when) in (float,int) and o['published']<when<=o['received'] and
            o.get('occurrenceEvidence') and not o.get('excluded')):return 'descriptive'
    return 'independent' if o.get('independent') and o.get('independentEvidence') else 'timed-single'

def sensitivity(meta,bb,win):
    """Recompute the prior prefix with the same model. Never adjust a published estimate."""
    if not win or 'reach' not in win or not bb or bb[-1]['runs'] or len(bb)<2:return False
    if not bb[-1]['legal'] or meta.get('format')!='T20' or not meta.get('target'):return False
    import horizons
    prev=horizons.forecast(meta,bb[:-1])['horizons'].get('chase') or {}
    return prev.get('status')=='Enabled' and win['reach']>prev['value']+.0005

def weather_period(doc,live,default,changed):
    """Reuse a shared site response. Never shorten provider expiry or the retry deadline."""
    if not live:return default
    if changed:return 900
    history=doc.get('history') or []
    stamps=sorted({v.get('issued')for v in history if type(v.get('issued')) in (int,float)})
    if len(stamps)>1 and stamps[-1]-stamps[-2]>=3600:return 3600
    if doc.get('http61')==304 or doc.get('unchanged78'):return 3600
    return 900
