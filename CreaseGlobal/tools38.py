"""Allowlisted, read-only, cutoff-bound tools. No user-defined URL or dispatch expression."""
import json,math,time,re
from contextlib import closing
import core,worker
NAMES=('get_match_context','get_venue_forecast','get_player_form','get_matchups_24_months','get_source_evidence')
def resolve(name,args,v,cut,roles=None):
    if not (name in NAMES and type(args)==dict and set(args)=={'fixture','revision'} and
            type(args['fixture'])==int and 0<args['fixture']==v['fixture']['id'] and
            args['revision']==v['revision'] and type(cut) in (int,float) and math.isfinite(cut) and
            v['received']<=cut and v['available']<=cut<v['expires'] and not v['stale']):raise ValueError('Scope')
    if name=='get_match_context':return {k:v['fixture'][k] for k in ('format','start','gender','status','xi_confirmed')}
    if name=='get_venue_forecast':
        w=v['weather']
        if not w.get('hours') or not w['received']<=cut<w['expires']:return
        return {k:w[k] for k in ('hours','issued','units','received','kind')}
    if name=='get_source_evidence':return {k:v[k] for k in ('source','reference','available','grade','missing')}
    if not roles or roles.get('revision')!=v['revision'] or roles['asOf']>cut:return
    r=roles['snapshot']
    if name=='get_player_form':return {k:s['series'] for k,s in r['roles'].items()}
    if r['pair']:return {k:x for k,x in r['pair']['recent'].items() if k!='sources'}
def select(models,regular):
    names={m['name'][7:] for m in models if isinstance(m,dict) and
        re.fullmatch(r'models/gemini-[0-9a-z.-]{1,75}',str(m.get('name',''))) and
        'generateContent' in (m.get('supportedGenerationMethods') or [])}
    candidates=sorted(k for k in names if '-pro' in k and 'preview' not in k and 'experimental' not in k)
    return dict(routine=regular if regular in names else None,review=candidates[:4],seen=sorted(names),
        tools='Local only. URL, media and paid escalation require tested support and source rights.')
def discover():
    # Metadata only. No generateContent call and no model substitution.
    import activation,channels44,gemini_live as g,vault,news_weather as nw,live_costs,intel38 as it
    if worker.offline() or not (core.DATA/'server35.flag').exists():return
    cfg=nw._config()
    if not cfg.get('enabled') or not worker.enabled() or channels44.paused('gemini'):return
    now=time.time();status='Check account';models={}
    with core.db() as c:
        c.execute('begin immediate')
        if not it.enabled(c) or now<it.get(c,'catalog').get('next',0):return
        budget=live_costs.budget(c,core.DATA,now)
        if (budget['paused'] or budget['estimated']>=min(7200,budget['alert_inr']) or
            any(x['key']=='ai' and x['per_thousand'] for x in budget['services']) or
            nw._quota(c,now)>=cfg['limit'] or now<nw.credit.cooldown(c) or
            not nw._report(c,now,cfg).get('verified')):return
        it.put(c,'catalog',dict(at=now,next=now+86400,status='Interrupted or pending'))
    try:
        token=vault.read(activation.keypath(core.DATA,'gemini'))
        if not g.valid_key(token) or worker.offline() or nw._config()!=cfg:raise ValueError()
        with closing(worker.DirectTLS(g.HOST,worker.addresses(g.HOST)[0])) as conn:
            conn.set_debuglevel(0)
            worker.reserve(g.HOST)
            conn.request('GET','/v1beta/models?pageSize=100',headers={'Accept':'application/json','Accept-Encoding':'identity','x-goog-api-key':token})
            with conn.getresponse() as r:
                status='HTTP '+str(r.status)
                if r.status==200:
                    if r.getheader('Content-Type','').split(';')[0].strip()!='application/json':raise ValueError()
                    buf=r.read(524289)
                    if len(buf)>524288:raise ValueError()
                    data=json.loads(buf)
                    models=select(data['models'],g.MODEL)
                    models['more']=bool(data.get('nextPageToken'))
    except Exception:status='Catalog unavailable · existing verified route unchanged'
    with core.db() as c:
        it.put(c,'catalog',dict(at=now,next=now+7*86400,status=status,**models))
