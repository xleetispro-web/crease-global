"""Owner-only counts. Agreement is not accuracy and update lag is not stadium latency."""
import time,statistics
from contextlib import closing
import observation26 as ob, providers as p

def summarize(rows):
    if not rows:return dict(accepted=0)
    missing={k:sum(r[k] is None for r in rows) for k in ('shot','contact','variation','px','py')}
    gaps=[r['updated']-r['event'] for r in rows]
    return dict(accepted=len(rows),missing=missing,negative=sum(d<0 for d in gaps),
                median_update_difference=round(statistics.median(gaps),3),independent=False)
def report(data):
    if not (data/'observations26.db').is_file():return dict(accepted=0)
    try:
        now=time.time()
        cfg=p.configuration(data/'providers.json')
        ob.grant(cfg,now)
        p.approved_credentials(data,cfg)
        with closing(ob.connect(data)) as db:
            rows=db.execute("""select shot,contact,variation,px,py,updated,event from obs
                where scope=? and until is null and received<=? and expires>?""",(ob.digest(cfg),now,now))
            return summarize(list(rows))
    except Exception:return dict(held=True)
