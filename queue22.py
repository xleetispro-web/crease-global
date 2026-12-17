"""Paced, opt-in existing-credit work. No article text, tokens or keys in the queue."""
import calendar,datetime as dt
IST=dt.timezone(dt.timedelta(hours=5,minutes=30))
def init(c):
    c.execute('create table if not exists gemini_quota22(attempt integer primary key,day text not null)')
    c.execute('create index if not exists gem22_day on gemini_quota22(day)')
    c.execute('create table if not exists gemini_pending22(digest text primary key,added real,expires real)')
    c.execute('create table if not exists gemini_probe22(attempt integer primary key,checked text not null)')

def enabled(cfg):
    import context19
    return bool(cfg and context19.mode(cfg) and cfg.get('queue22') is True)

def plan(c,cfg,now,b):
    # Rolling 25 hours covers even the longer US Pacific day on clock rollback.
    active=enabled(cfg)
    rpd=cfg.get('project_rpd',0)
    tpm=cfg.get('project_tpm',0)
    limit=min(cfg.get('limit',5),rpd or 5)
    calls=c.execute('select count(*) from nw_attempts where started>=?',(now-90000,)).fetchone()[0]
    today=dt.datetime.fromtimestamp(now,IST)
    days=calendar.monthrange(today.year,today.month)[1]-today.day+1
    start=today.replace(hour=0,minute=0,second=0,microsecond=0).timestamp()
    spent=c.execute('select coalesce(sum(milli),0) from context19_charge where started>=?',(start,)).fetchone()[0]
    left=round(b['gemini']['remaining']*1000)
    # Redistribute only available money. One full rupee must fit before dispatch.
    pace=min(left,max(0,max(1000,(left+spent)//days)-spent))
    import policy29
    if active and policy29.rpd(cfg):
        limit=rpd
        calls=c.execute('select count(*) from nw_attempts where started>=?',(policy29.google_day(now),)).fetchone()[0]
        pace=left
    pending=c.execute('select count(*) from gemini_pending22 where expires>?',(now,)).fetchone()[0]
    reason=('Rolling Gemini allowance' if calls>=limit else
            'Input TPM below conservative request bound' if 0<tpm<8192 else
            'Paced Gemini allowance' if pace<1000 else '')
    return dict(active=active,rpd=rpd,tpm=tpm,limit=limit,rolling=calls,available=pace/1000,
        queued=pending,reason=reason if active else '')

def sync(c,items,now):
    """Recheck against currently eligible proofs and refuse repeat transmissions."""
    c.execute('begin immediate')
    c.execute('delete from gemini_pending22 where expires<=? or digest in (select digest from nw_dispatch)',(now,))
    for (key,) in c.execute('select digest from gemini_pending22').fetchall():
        if key not in items:c.execute('delete from gemini_pending22 where digest=?',(key,))
    for key,s in items.items():
        expiry=s['published']+86400
        if expiry>now:
            c.execute('''insert or ignore into gemini_pending22 select ?,?,?
                where not exists(select 1 from nw_dispatch where digest=?)
                and (select count(*) from gemini_pending22)<64''',(key,now,expiry,key))
    head=c.execute('select digest from gemini_pending22 order by added,expires,digest limit 1').fetchone()
    return items.get(head[0]) if head else None
