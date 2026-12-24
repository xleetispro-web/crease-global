"""Authorized private context. No outbound calls, model promotion or independent credit."""
import json,math,re,time
from datetime import datetime,timezone
import core,conditions,condition_ledger as journal,major_context as ctx,major_http as net
import major_match as mm,worker

KEY=re.compile(r'live-major-([1-9][0-9]{0,14})-([12])')
def is_major(key):
    return type(key) is str and KEY.fullmatch(key) is not None

def _enabled(c,key,now):
    p=net.pin(core.DATA)
    row=c.execute('select pin,enabled,until from major_ctl where k=1').fetchone()
    if not (p and row and row[0]==p and row[1] and now<min(row[2],net.deadline())
            and not worker.offline() and not c.execute('select paused from live_controls').fetchone()[0]):
        return None
    # Same prior match allowlist, training and retention declaration as the paired study.
    return journal.permit(core.DATA,key,now)

def scope(c,key,now,cut=None):
    """Only newly opted-in, previously approved public snippets. No retroactive grants."""
    import news_weather as nw
    cfg=nw._config()
    if not cfg.get('enabled') or cfg.get('major') is not True or not (0<cfg.get('major_since',0)<=(cut or now)):return None
    token=_enabled(c,key,now)
    if not token:return None
    if cut is not None and (not 0<cut<=now or token!=journal.permit(core.DATA,key,cut)):
        return None
    return conditions.digest(['major-headlines-v1',token,cfg.get('major_since'),cfg['pin'],net.pin(core.DATA)])

def proposed(c,key,now):
    """Bind extract/review to the same active fixture, side, innings, ground and target."""
    k=KEY.fullmatch(key)
    if not k or not scope(c,key,now) or c.execute('select 1 from matches where id=?',(key,)).fetchone():
        raise ValueError('No unique authorized Major fixture')
    fid,inning=map(int,k.groups())
    row=c.execute("select detail from major_fixtures where id=? and status='Live'",(fid,)).fetchone()
    if not row or not row[0]:raise ValueError('Missing cached fixture')
    f=ctx._active(c,json.loads(row[0]),now,net.pin(core.DATA))
    if f['id']!=fid or f.get('innings')!=inning or not mm.eligible(f,now):raise ValueError('Ineligible fixture')
    m=mm.metadata(f)
    if not conditions.identified(key,m):raise ValueError('Unidentified match')
    return m

def games(c,now):
    import news_weather as nw
    if not nw._config().get('major'):return []
    rows=c.execute("select id,detail from major_fixtures where status='Live' and detail is not null limit 65").fetchall()
    if len(rows)>64:return []
    out=[]
    for fid,raw in rows:
        try:
            key='live-major-%d-%d'%(fid,json.loads(raw)['innings'])
            out.append((key,proposed(c,key,now)))
        except (ValueError,KeyError,TypeError):continue
    return out

def matches(c,key,meta,now,title,published):
    import rss_live
    fresh=proposed(c,key,now)
    if conditions.identity(key,meta)!=conditions.identity(key,fresh):return False
    row=c.execute('select detail from major_fixtures where id=?',(int(KEY.fullmatch(key)[1]),)).fetchone()
    f=json.loads(row[0])
    item=dict(title=title,published=published)
    # Reject a competing scheduled fixture even if it is not licensed for extraction.
    return [i for i,m in ctx._games(c,f) if rss_live._matches(m,item)]==[f['id']]

def _weather(c,f,cut):
    """Read only the checked station cache. Never infer ground dew from a forecast."""
    site=ctx.site(f)
    if not site:return []
    if not c.execute("select 1 from sqlite_master where type='table' and name='weather_location'").fetchone():return []
    loc,scope_key=ctx._location(site,net.pin(core.DATA))
    row=c.execute('select attempted,sample,proof,error from weather_location where location=? and scope=?',(loc,scope_key)).fetchone()
    if not row:return []
    attempt,raw,proof,error=row
    if error or conditions.digest([loc,scope_key,attempt,raw,error])!=proof:return []
    sample=json.loads(raw)
    received=sample.get('received')
    if not attempt<=received<=cut<attempt+ctx.INTERVAL*2:return []
    view=ctx.met._reading(site,attempt,sample,None,cut)
    rows=[]
    for kind in ('estimate','forecast'):
        block=view[kind]
        if not block or any(block.get(x) is not None and block[x]>cut for x in ('observed','issued')):continue
        vals={k:conditions.numeric(k,x) for k,x in block['values'].items()
              if k in {'air_c','humidity','dew_c','wind_kmh','cloud_pct','rain_probability_pct','rain_mm','rain_interval_min'}}
        if vals:
            rows.append(dict(kind=kind,received=received,valid=block['valid'],values=vals,proof=proof,
                             source='Open-Meteo',venue_id=f['venue_id']))
    return rows

def capture(c,f,m,record,cut):
    """Capture is part of the new prefix's sealed receipt only. No backfills or writes here."""
    import news_intel,news_trial
    def result(reason):return dict(cut=cut,present=[],status='Withheld',reason=reason,scored=False)
    try:
        key='live-major-%d-%d'%(f['id'],f['innings'])
        if not (is_major(key) and cut==f['received'] and cut<=time.time()
                and ctx._recent(f,cut) and mm.eligible(f,cut) and conditions.identified(key,m)
                and conditions.identity(key,m)==conditions.identity(key,mm.metadata(f))
                and record['forecast'].get('checked') is True and record['forecast'].get('independent') is False):
            return result('Ineligible live prefix')
        token=_enabled(c,key,cut)
        if not token or token!=_enabled(c,key,time.time()):
            return result('No active fixture-specific study and retention grant')
        out=result('No time-eligible contextual observations')
        news=news_intel.snapshot(c,key,m,cut)
        facts=sorted(news['features']);opinions=sorted(news['opinions'])
        if news['suppressed'] or news['overflow']:facts=[];opinions=[]
        sources=[dict(proof=x['proof'],published=x['published'],received=x['received'],reviewed=x['processed'],
                      category=x['category'],expires=x['expires']) for x in news['reports']
                 if x['proof'] in news['refs'] and x['status']=='Corroborated']
        if len(sources)>48:return result('Too many news reports for bounded evidence')
        grid=_weather(c,f,cut)
        if not (facts or opinions or grid):return out
        out.update(status='Recorded',authorization=token,reason='Experimental inputs only. No independent result.',
            present=facts+opinions+['weather_'+x['kind'] for x in grid],facts=facts,opinions=opinions,
            sources=sources,weather=grid)
        # No invented mean for the heterogeneous 'other' run bucket. Limit Major news shadows to wickets.
        p=record['forecast']['wicket']
        if facts or opinions:
            model=news_trial.current(c,news_trial.cohort(m),token,cut)
            if model and 0<p<1:
                spec=model['variants'][model['selected']]
                frame=dict(facts=facts,opinions=opinions,base={'wicket':p})
                pairs=news_trial.ablations(frame,spec,('wicket',))
                if pairs:
                    out.update(status='Shadow',version=model['version'],control=p,
                               wicket=news_trial.value(frame,spec,'wicket'),without=pairs,
                               reason='News shadow only. No independent result.')
        json.dumps(out,allow_nan=False)
        return out
    except Exception as exc:
        return result('Context rejected / '+type(exc).__name__)
