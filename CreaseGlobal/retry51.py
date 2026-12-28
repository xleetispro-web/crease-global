"""One retry of a requested GitHub transaction before workers start. No new authority."""
import hashlib
import json
import shutil
import sqlite3
import time
import tempfile
from contextlib import closing
from pathlib import Path

import bootstrap
import crypto40
import release31 as rel
import releasepack40 as pack
import vault

BLOCKED = 'Blocked before deployment'
RECEIPT = 'retry51.dpapi'


def verify_plan(root, plan):
    rel.validate(root, plan)
    rel.require(plan['direction'] == 'Install' and plan['source'] == 'staging31')
    rel.require(plan['previous'] == rel.current(root))
    stage = rel.loc(root, 'staging31')
    rel.require(rel.current(stage) == plan['version'])
    files = bootstrap.manifest(stage, 'FILES.sha256')
    edits = rel.changes(root, stage, bootstrap.verify_app(root), files, False)
    rel.require(edits == plan['edits'])
    rel.require({p.name for p in stage.iterdir()} == {'FILES.sha256', *edits})


def retire(root, plan):
    """Only called after a fresh install decision and verification of the new archive."""
    stage = rel.loc(root, 'staging31')
    if not stage.exists():
        return
    if plan.get('status') == BLOCKED:
        verify_plan(root, plan)
    else:
        rel.require(plan.get('status') in ('Healthy', 'Rolled back'))
        rel.validate(root, plan)
        rel.require(rel.current(stage) in (plan['previous'], plan['version']))
    stage.rename(rel.loc(root, 'installed44-' + plan['id']))


def proof_ok(plan, meta, pin):
    pub = bytes.fromhex(meta['key'])
    rel.require(hashlib.sha256(pub).hexdigest() == pin)
    rel.require((plan['previous'], plan['version']) == (meta['base'], meta['target']))
    crypto40.authenticate(pub, pack.proof(meta['tree'], meta['base'], meta['target']), bytes.fromhex(meta['sig']))


def write(root, data):
    rel.write(rel.loc(root, RECEIPT), vault.transform(json.dumps(data).encode(), True))


def arm(root, meta, pin):
    plan = rel.state(root)
    rel.require(plan['status'] == 'Approved')
    rel.validate(root, plan)
    proof_ok(plan, meta, pin)
    write(root, dict(id=plan['id'], proof=meta, created=time.time(), used=False))


def preflight(root):
    import backup
    # The private directory is never an application manifest member.
    data = root/'private'
    rel.require(data.is_dir() and not data.is_junction() and not data.is_symlink())
    if (data/backup.tls.REVIEW).exists():
        return 'Finish the outstanding protected restore review.'
    # Allow SQLite itself to recover interrupted transactions. Never delete sidecars.
    for name in ('crease.db', 'shield41.db', 'library.db', 'learning28.db', 'six29.db',
                 'players33.db', 'research34.db', 'evolution35.db', 'training35.db',
                 'deep36.db', 'memory37.db', 'words32.db', 'observed32.db',
                 'meta42.db', 'dispatch44.sqlite', 'cycle31.db', 'provider-quota.db'):
        path = rel.loc(data, name)
        journals = [rel.loc(data, name+s) for s in ('-journal', '-wal', '-shm')]
        if not any(p.exists() for p in journals):
            continue
        rel.require(path.is_file() and all(p.is_file() and p.stat().st_nlink == 1 for p in [path, *journals] if p.exists()))
        with closing(sqlite3.connect(path.as_uri()+'?mode=rw', uri=True, timeout=2)) as db:
            db.execute('pragma trusted_schema=off')
            db.execute('select count(*) from sqlite_master').fetchone()
    try:
        entries = backup.inventory(data)
    except ValueError as exc:
        if str(exc) == 'Stop writers and close database journals first.':
            return 'A database journal remains open. Close other writers before retrying.'
        return 'Private inventory failed. Check file types and links before retrying.'
    size = sum(row[0] for row in entries.values() if row)
    if shutil.disk_usage(root).free <= size:
        return 'Insufficient free space for a complete private backup.'
    with tempfile.TemporaryDirectory(dir=root, prefix='preflight51-') as scratch:
        try:
            backup.protect(Path(scratch))
        except Exception:
            return 'Windows could not secure the backup directory for this service account.'
    try:
        backup.validate(data)
    except (ValueError, sqlite3.DatabaseError):
        return 'Private database, ledger or protected owner verification failed.'


def resume(root, pin):
    """Startup only, before the collector threads or any requests are accepted."""
    phase = 'protected update state'
    try:
        plan = rel.state(root)
        if plan.get('status') != BLOCKED:
            return ''
        path = rel.loc(root, RECEIPT)
        if not path.exists():
            return 'Backup or preparation stopped. Retry from the verified release.'
        rel.require(path.stat().st_size <= 16384 and path.stat().st_nlink == 1)
        marker = json.loads(vault.read(path))
        if marker['id'] != plan['id'] or marker['used'] is not False:
            return 'Automatic retry exhausted. Original code retained. Check backup and retry.'
        write(root, dict(marker, used=True))
        if not 0 <= time.time()-marker['created'] <= 600 or time.time() >= plan['expires']:
            return 'Retry window expired. Approve a fresh install.'
        phase = 'publisher signature and exact signed staging'
        proof_ok(plan, marker['proof'], pin)
        verify_plan(root, plan)
        if rel.loc(root, 'undo31-'+plan['id']).exists():
            return 'Partial undo copy retained. Approve a fresh install.'
        phase = 'offline backup checks'
        problem = preflight(root)
        if problem:
            return problem
        phase = 'original owner approval and schema'
        with rel.LOCK:
            rel.matches(root, plan)
            rel.require(rel.state(root) == plan and 0 <= time.time()-marker['created'] <= 600)
            # The old id, expiry, schema, edits and signature are unchanged.
            # request() still validates the full plan. Never issue a new approval.
            rel.save(root, dict(plan, status='Approved'))
            try:
                rel.request(root, plan['id'])
            except Exception:
                if rel.state(root).get('status') == 'Approved':
                    rel.save(root, plan)
                raise
        return 'Retrying the same verified update once. Waiting for backup and restart.'
    except Exception as error:
        # Owner output must not contain file paths, credentials or provider data.
        code = getattr(error, 'winerror', None) or getattr(error, 'sqlite_errorcode', None)
        return 'Retry paused at '+phase+' ('+type(error).__name__+(f' {code}' if code else '')+'). Check and retry.'
