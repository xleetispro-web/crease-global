"""Database-only rollback. For all private state use Restore complete.cmd."""
from contextlib import closing
from pathlib import Path
import os
import secrets
import shutil
import sqlite3
import time
import core
import tls_settings as tls

def restore(path,expected=None):
    base=core.DATA
    path=Path(path)
    db=base/'crease.db'
    if (not path.is_file() or path.is_symlink() or path.resolve().parent!=(base/'backups').resolve()
            or (base/'backups').is_junction() or (base/'backups').is_symlink()
            or not db.is_file() or db.is_symlink() or (base/tls.REVIEW).exists()):
        raise ValueError('Expected a normal database in private/backups and initialized private storage.')
    if any((base/('crease.db'+s)).exists() for s in ('-wal','-shm','-journal')):
        raise ValueError('Close all writers and resolve database journals before recovery.')
    digest=tls.sha(path)
    if expected is not None and not secrets.compare_digest(digest,expected.lower()):
        raise ValueError('Backup checksum mismatch.')
    stage=base/('restore-'+secrets.token_hex(12)+'.db')
    previous=base/('before-'+str(time.time_ns())+'.db')
    try:
        with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro&immutable=1',uri=True)) as src, closing(sqlite3.connect(stage)) as dest:
            src.execute('pragma trusted_schema=off')
            if src.execute('pragma integrity_check').fetchone()!=('ok',) or src.execute('pragma user_version').fetchone()[0]!=2:
                raise ValueError('Invalid backup')
            head=core.integrity.verify(src)
            src.backup(dest)
            dest.execute('pragma trusted_schema=off')
            dest.execute('pragma journal_mode=delete')
            dest.execute("update users set role='retired',token=hex(randomblob(32)) where role='viewer'")
            changed=dest.execute("update users set token=? where role='owner'",(core.digest(core.vault.read(base/'owner.dpapi')),))
            if changed.rowcount!=1:raise ValueError('Invalid owner record.')
            dest.execute("update matches set status='Conflict' where status='Live'")
            dest.execute("insert into audit values(?,?,?,?)",(time.time(),'Owner','restore',path.name+' '+digest))
            dest.commit()
            if head!=core.integrity.verify(dest) or dest.execute('pragma integrity_check').fetchone()!=('ok',):
                raise ValueError('Recovery verification failed.')
        if tls.sha(path)!=digest:raise ValueError('Source changed during recovery.')
        before=tls.sha(db)
        with db.open('rb') as old,previous.open('xb') as saved:
            shutil.copyfileobj(old,saved)
            saved.flush()
            os.fsync(saved.fileno())
        if before!=tls.sha(previous) or before!=tls.sha(db):raise ValueError('Current database changed. Stop all writers.')
        os.replace(stage,db)
    finally:
        stage.unlink(missing_ok=True)
    print('Recovered. All viewers retired. Previous database saved as',previous.name)

if __name__=='__main__':
    import supervisor,bootstrap
    with supervisor.exclusive():
        bootstrap.prepare()
        tls.free_port(tls.INTERNAL)
        tls.free_port(tls.EXTERNAL)
        files=sorted((core.DATA/'backups').glob('*.db'))
        if not files:raise SystemExit('No database backups found.')
        print('Stop all workers. Restoring the newest database backup retires all viewers.',files[-1].name)
        expected=input('Enter a previously saved SHA-256 or leave blank for an unpinned local restore. ').strip()
        if input('Type RESTORE to continue. ')=='RESTORE':restore(files[-1],expected or None)
