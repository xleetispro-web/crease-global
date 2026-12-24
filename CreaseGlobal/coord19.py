"""Additional audited run comparison. Does not change reviewed numeric outputs."""
import math,time,json,sqlite3
from functools import lru_cache
import quality_players as people
from version44 import VERSION

@lru_cache(maxsize=1)
def model():
    try:
        import behaviour19
        return behaviour19._model()[1]
    except Exception:return 'unavailable'

def compare(m,b,rows,wicket,state_id,forecast_id,observation=None):
    t=time.perf_counter()
    try:
        import behaviour19
        x=behaviour19.evaluate(m,b,rows,wicket)
        if x.get('status')=='Experimental':
            if x['weight']!=0 or x['forecasts']['baseline']!=rows['ball']['value']:raise ValueError()
            if x['observed']['legal']!=sum(r['legal'] for r in b):raise ValueError()
            if not all(math.isfinite(p) and 0<=p<=1 for group in x['forecasts'].values() for p in group.values()):raise ValueError()
        x.update(state_id=state_id,forecast_id=forecast_id,version19=VERSION,
          evidence=(observation or {}).get('version'),elapsed_ms=round((time.perf_counter()-t)*1000,3),
          used_news=False,used_grid=False,independent=False)
        x['receipt']=people.digest(x)
        return x
    except Exception as e:return dict(status='Withheld',reason='Comparison unavailable · '+type(e).__name__)

def weather(c,f,cut):
    """Display scope only. Never copy a grid or quotation into a training table."""
    import major_context as mc,situation_evidence as se,major_http as net,core
    try:
        if f.get('status')!='Live' or not mc._recent(f,cut):return []
        mc._active(c,f,cut,net.pin(core.DATA))
        if c.execute('select paused from live_controls').fetchone()[0]:return []
        return se._weather(c,f,cut)
    except Exception:return []

def screen(c,f,now,active):
    import quality_venues
    k=quality_venues.resolve(f)
    out=dict(version=VERSION,verified=False,venue=k.get('vid'),mapped=[],weather=[],history=[],
             division=f.get('gender_evidence'),updated=f.get('stamp'),received=f.get('received'),
             edits=f.get('interior_edits',0),ordered=f.get('reordered',False))
    if active:
        out['weather']=weather(c,f,now)
        # Only report current roster links, never reinterpret a stored publication.
        out['mapped']=[dict(provider=i,name=v[0],registry=v[1])for i,v in people.roster(f).items()]
    if f.get('status')=='Completed' and active:
        import major_research as sm
        rows=c.execute("""select s.seq,s.fixture,s.episode,s.inning,s.pos,s.received,s.built,s.valid_until,s.body,s.proof,
           p.issued,p.witness from sm_shadow s join sm_publication p using(seq)
           where s.fixture=? order by s.seq desc limit 12""",(f['id'],)).fetchall()
        for row in rows:
            try:
                saved=sm._valid(row);z=saved['forecast']
                out['history'].append(dict(id=z.get('review_id'),issued=row[10],innings=row[3],attempts=row[4],
                   wicket=z['wicket'],five=z['horizons'].get('5',{}).get('value'),proof=row[9]))
            except (KeyError,TypeError,ValueError):out['integrity']='Receipt withheld'
    return out

def telegram_refs(c,now):
    """All IDs refer to the same live publications. Never return scores or participant names."""
    import major_live as ml,major_research as sm,major_cache as cache,major_match as mm,situation_state
    state,on=ml._view(c,now)
    if not on or state!='Connected':return []
    cfg=ml._ctl(c);out=[]
    for fid,raw in c.execute("select id,detail from major_fixtures where status='Live' and detail is not null order by id"):
        try:
            f=json.loads(raw)
            if not mm.eligible(f,now) or not mm.witnessed(cfg.get('last_live'),f['received'],f.get('detail_receipt'),now):continue
            health=cache.health(c,fid,now)
            if not health.get('eligible') or health.get('deferred_until'):continue
            row=sm._row(c,fid);v=sm._view(row,now)
            if not v.get('forecast') or not v['forecast'].get('checked'):continue
            import review17
            d=review17.deliver(sm._valid(row),row[10],now,fid,situation_state.capture(f)['id'])
            if d.get('review_status') in ('WARNING','CHECKS PASSED') and d.get('expires',0)>now:
                out.append(d['forecast_id'])
        except (KeyError,TypeError,ValueError,sqlite3.Error):continue
    return out
