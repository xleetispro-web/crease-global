"""Laptop-only official open archive refresh, separate from metered supplier transport."""
import time,sqlite3,json
from contextlib import closing
import core

def refresh():
    import updates,worker,channels44
    if worker.offline() or (core.DATA/'server35.flag').exists() or channels44.paused('api_cricsheet'):return 'Off'
    if not (core.DATA/'manager35/auto').is_file() or (core.DATA/'manager35/pause').exists():return 'Paused'
    if channels44.settings().get('pauseCalls'):return 'Network paused'
    if updates.RECENT!='https://cricsheet.org/downloads/recently_added_30_json.zip':raise ValueError('Unknown archive')
    # The paired trainer cannot consume a server provider/key quota. Only the open public ZIP,
    # once per rolling day. A reserved attempt survives power loss, errors and restarts.
    location=core.DATA/'library.db'
    if not location.is_file() or location.is_symlink() or location.stat().st_nlink!=1:return 'Check library'
    with closing(sqlite3.connect(core.DATA/'memory37.db',timeout=4)) as c:
        c.execute('pragma trusted_schema=off')
        c.execute("create table if not exists fetch43(at real primary key,status text,receipt text)")
        now=time.time()
        with c:
            c.execute('begin immediate')
            prior=c.execute('select at,status from fetch43 order by at desc limit 1').fetchone()
            if prior and now-prior[0]<86400:return prior[1]
            c.execute("insert into fetch43 values(?,'Interrupted',null)",(now,))
        try:
            raw=worker.checked_get(worker.endpoint(updates.RECENT),{'Accept':'application/zip'},24000000)
            import io,zipfile
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                if z.getinfo('LICENSE.txt').file_size>150000 or b'ODC Attribution License (ODC-By)' not in z.read('LICENSE.txt'):
                    raise ValueError('Review archive licence')
            data=updates.apply(core.DATA,raw)
            status='Cricsheet ODC-By · '+str(data['added'])+' new games, '+str(data['unchanged'])+' duplicates, '+str(data['revisions'])+' revisions'
        except Exception as e:
            status='Cricsheet held · '+type(e).__name__
            data={}
        with c:c.execute("update fetch43 set status=?,receipt=? where at=?",(status,json.dumps(data),now))
        return status
