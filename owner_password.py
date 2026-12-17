"""Optional local owner password. No password or recovery code is returned by HTTP."""
from collections import deque
from contextlib import closing
import ctypes
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import stat
import tempfile
import threading
import time
import unicodedata

import membership
import vault

FILE = 'owner-password.dpapi'
TTL = 600
TRIES = 5
mutex = threading.Lock()
attempts = deque()


class Denied(Exception):
    def __init__(self, message, status='403 Forbidden'):
        self.status = status
        super().__init__(message)


def regular(path, directory=False):
    s = path.lstat()
    ok = stat.S_ISDIR(s.st_mode) if directory else stat.S_ISREG(s.st_mode) and s.st_nlink == 1
    if not ok or getattr(s, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError('Unsupported profile path')


def owner(db, base):
    regular(base, True)
    if (base/'restore-review.pending').exists():
        raise ValueError('Pending restore')
    keys = db.execute("SELECT token FROM users WHERE role='owner'").fetchall()
    if len(keys) != 1:
        raise ValueError('Owner unavailable')
    path = base/'owner.dpapi'
    regular(path)
    key = vault.read(path)
    if not re.fullmatch(r'[a-zA-Z0-9_-]{43}',key) or not hmac.compare_digest(
            hashlib.sha256(key.encode('ascii')).hexdigest(), keys[0][0]):
        raise ValueError('Owner protection mismatch')
    return keys[0][0]


def read(base, account):
    path = base/FILE
    if os.path.lexists(path):
        regular(path)
        if path.stat().st_size > 16384:
            raise ValueError('Profile size')
        document = json.loads(vault.read(path))
        if document['v'] != 1:
            raise ValueError('Profile version')
        if hmac.compare_digest(document['binding'],account):
            return document
    # A separate owner-key rotation invalidates both the password and any code.
    return dict(v=1, binding=account)


def save(base, data):
    path = base/FILE
    if os.path.lexists(path):
        regular(path)
    raw = json.dumps(data, separators=(',',':')).encode()
    encrypted = vault.transform(raw, True)
    if not hmac.compare_digest(vault.transform(encrypted, False),raw):
        raise OSError('Windows protection failed')
    temp = None
    try:
        with tempfile.NamedTemporaryFile(dir=base, prefix='cg-password-', suffix='.dpapi', delete=False) as stream:
            temp = Path(stream.name)
            stream.write(encrypted)
            stream.flush()
            os.fsync(stream.fileno())
        if temp.read_bytes() != encrypted:
            raise OSError('Write verification failed')
        os.replace(temp, path)
    finally:
        if temp:
            temp.unlink(missing_ok=True)


def code_hash(salt, digits):
    return hashlib.sha256((salt + ':' + digits).encode('ascii')).hexdigest()


def issue_local(base):
    """Only the installed Windows helper mints a code. No HTTP operation calls this."""
    regular(base,True)
    path=base/'crease.db'
    regular(path)
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=rw',uri=True,timeout=8)) as db:
        db.execute('PRAGMA trusted_schema=OFF')
        db.execute('BEGIN IMMEDIATE')
        account=owner(db,base)
        doc=read(base,account)
        digits=f'{secrets.randbelow(100000000):08d}'
        salt=secrets.token_hex(16)
        doc['challenge']=dict(salt=salt,proof=code_hash(salt,digits),created=int(time.time()),left=TRIES)
        save(base,doc)
        db.commit()
        return digits


def normalize(value):
    value = unicodedata.normalize('NFC',value)
    value.encode('utf-8')
    return value


def derive(password,salt):
    # Local fixed parameters, never taken from a request or a persisted document.
    return hashlib.scrypt(password.encode('utf-8'),salt=bytes.fromhex(salt),n=2**17,r=8,p=1,
                          maxmem=192*1024*1024,dklen=32).hex()


def matches(doc, password):
    record = doc.get('password')
    salt = record['salt'] if record else '00'*16
    digest = derive(password,salt)
    return bool(record and hmac.compare_digest(digest,record['digest']))


def parse(env):
    if (env.get('HTTP_X_CREASE_CLIENT')!='web' or env.get('HTTP_AUTHORIZATION') or
            env.get('QUERY_STRING') or env.get('HTTP_SEC_FETCH_SITE','same-origin')!='same-origin'):
        raise Denied('Use the local sign-in page.')
    raw=env['wsgi.input'].read(4097)
    if len(raw)>4096:
        raise Denied('Request too large.','413 Payload Too Large')
    try:
        q=json.loads(raw.decode('utf8'),object_pairs_hook=membership.no_duplicates)
        if not isinstance(q,dict) or not all(isinstance(v,str) and len(v)<=256 for v in q.values()):
            raise ValueError()
        fields={'login':{'op','password'},'change':{'op','current','password','confirm'},
                'reset':{'op','code','password','confirm'}}
        if q.get('op') not in fields or set(q)!=fields[q['op']]:
            raise ValueError()
        return {k:normalize(v) for k,v in q.items()}
    except (RecursionError,ValueError,UnicodeError):
        raise Denied('Check the sign-in fields.','400 Bad Request') from None


def authenticate(db, base, q, active, now):
    """Caller serializes the verifier, session renewal and invalidation."""
    op=q['op']
    password=q['password']
    if op!='login':
        if not 15<=len(password)<=128 or not password.strip() or any(ord(c)<32 for c in password):
            raise Denied('Use a password or phrase of 15 to 128 characters.','400 Bad Request')
        if q['confirm']!=password:
            raise Denied('Passwords do not match.','400 Bad Request')
    if op!='reset' and not membership.limit(attempts,now,6,60):
        raise Denied('Too many attempts. Try again in one minute.','429 Too Many Requests')
    db.execute('BEGIN' if op=='login' else 'BEGIN IMMEDIATE')
    account=owner(db,base)
    if op=='change' and active!=account:
        raise Denied('Sign in as the owner first.')
    doc=read(base,account)
    if op=='reset':
        code=q['code'].strip()
        challenge=doc.get('challenge')
        if not challenge or not 0<=time.time()-challenge['created']<TTL or challenge['left']<=0:
            raise Denied('Open Owner password.cmd on this PC for a fresh code.')
        if not re.fullmatch('[0-9]{8}',code) or not hmac.compare_digest(
                code_hash(challenge['salt'],code),challenge['proof']):
            challenge['left']-=1
            if not challenge['left']:
                del doc['challenge']
            save(base,doc)
            raise Denied('Check the Windows code.' if 'challenge' in doc else 'Open Owner password.cmd for a fresh code.')
    else:
        if not matches(doc, password if op=='login' else q['current']):
            raise Denied('Check your password or use Set or reset password.')
    if op!='login':
        if op=='change' and q['current']==password:
            raise Denied('Choose a different password.','400 Bad Request')
        salt=secrets.token_hex(16)
        doc['password']=dict(salt=salt,digest=derive(password,salt))
        doc.pop('challenge',None)
        save(base,doc)
    attempts.clear()
    return account


def local_window():
    import bootstrap
    base=bootstrap.ROOT/'private'
    title='Crease Global  |  Windows password setup'
    try:
        bootstrap.verify_app()
        digits=issue_local(base)
    except Exception:
        ctypes.windll.user32.MessageBoxW(None,
            'Could not verify the local owner. Run this tool from your original installation and Windows account.',
            title,0x10030)
        return 1
    body=('Your one-time code is  '+digits[:4]+'  '+digits[4:]+'\n\n'
          'In Crease Global, select Set or reset password. Type the 8 digits without spaces and choose a password.'
          '\n\nThe code works once for 10 minutes. You can close this window with OK. Never share this code.')
    # Use the interactive desktop only. No clipboard, stdout, browser URL or command-line secret.
    ctypes.windll.user32.MessageBoxW(None,body,title,0x10040)
    return 0


if __name__=='__main__':
    raise SystemExit(local_window())
