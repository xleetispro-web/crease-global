"""Explicit private installation opt-in. Preserve legacy operator controls on other profiles."""
import core,time,datetime as dt
POLICY=b'provider-quotas-v29\n'
def active():
    p=core.DATA/'provider-policy29'
    try:return not p.is_symlink() and p.is_file() and p.stat().st_nlink==1 and p.read_bytes()==POLICY
    except OSError:return False
def weather(c,now):
    # All private free weather routes share a meter. Include failed reservations.
    month=dt.datetime.fromtimestamp(now,dt.timezone.utc).replace(day=1,hour=0,minute=0,second=0,microsecond=0).timestamp()
    for start,n in ((now-60,600),(now-3600,5000),(now-86400,10000),(min(month,now-30*86400),300000)):
        # Reserve three units for each 2-day stadium request (up to 30
        # combined current, hourly and daily variables). Failures count too.
        if (1+c.execute("select count(*) from usage where host=? and stamp>=?",('api.open-meteo.com',start)).fetchone()[0])*3>n:
            raise ValueError('Weather provider limit')
def rpd(cfg):
    return bool(active() and cfg and cfg.get('queue22') and cfg.get('prepaid') and cfg.get('project_rpd',0)>0)
def google_day(now):
    import context19
    # Resolve the last Pacific midnight even on 23/25 hour DST dates.
    day=context19.project_reset(now-90001)
    while True:
        nxt=context19.project_reset(day+1)
        if nxt>now:return day
        day=nxt
