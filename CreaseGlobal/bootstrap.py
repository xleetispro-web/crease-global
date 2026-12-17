"""Private Windows release integrity checks and bounded extraction of fixed data files."""
from contextlib import nullcontext
from pathlib import Path, PureWindowsPath
from tempfile import TemporaryDirectory
from zipfile import ZipFile, BadZipFile, ZIP_STORED, ZIP_DEFLATED
import hashlib
import os
import re
import shutil
import stat
import sys
import unittest
import zlib

ROOT = Path(__file__).resolve().parent
PACK = 'CreaseGlobal-Data.zip'
DATABASES = ('world.db', 'deliveries.sqlite', 'formats_replay.sqlite')
MAX_DATABASE = 512 * 1024 * 1024
ERRORS = (ValueError, OSError, BadZipFile, EOFError, zlib.error, RuntimeError)


class SetupError(ValueError):
    pass


def member(base, name):
    """Resolve manifest names lexically. Do not follow links or junctions."""
    parts = name.split('/')
    if (PureWindowsPath(name).drive or any(part in ('', '.', '..') or part.rstrip('. ') != part
            or part.casefold() in ('private', '.git') or not re.fullmatch(r'[A-Za-z0-9_.() +@-]+',part)
            or getattr(os.path,'isreserved',lambda x:False)(part) for part in parts)):
        raise SetupError('Unsupported path in release list.')
    here = base
    for component in parts:
        here = here / component
        if here.is_symlink() or here.is_junction():
            raise SetupError('A link was found in the installation. Extract a fresh copy.')
    return here


def manifest(base, name):
    path = member(base, name)
    if not path.is_file() or path.stat().st_size > 1024*1024:
        raise SetupError(f'Missing or invalid {name}. Extract the entire Windows ZIP first.')
    records = {}
    seen = set()
    for line in path.read_text(encoding='utf-8-sig').splitlines():
        digest, separator, filename = line.partition('  ')
        if not separator or not re.fullmatch('[a-fA-F0-9]{64}',digest) or filename.casefold() in seen:
            raise SetupError(f'Invalid or duplicate entry in {name}. Use a fresh release copy.')
        member(base, filename)
        seen.add(filename.casefold())
        records[filename] = digest.lower()
    return records


def check(path, expected):
    if not path.is_file():
        raise SetupError(f'Missing {path.name}. Extract both components from the same release.')
    with path.open('rb') as stream:
        actual = hashlib.file_digest(stream,'sha256').hexdigest()
    if actual != expected:
        raise SetupError(f'{path.name} failed its SHA-256 check. Keep your existing files. '
                         'Use a fresh folder and the matching downloads.')


def verify_app(base=ROOT):
    files = manifest(base, 'FILES.sha256')
    required = {'Start.cmd','bootstrap.py','install.py','DATA.sha256','server.py','runtime/python.exe',
                'backup.py','restore.py','supervisor.py','tls_settings.py'}
    if not required.issubset(files):
        raise SetupError('Incomplete Windows application list. Extract the complete v0.4 app.')
    for name, expected in files.items():
        if name.lower().endswith(('.db','.sqlite','.dpapi','.key','.bak','.log','.env','.pem')):
            raise SetupError('App list includes unexpected private data or databases.')
        check(member(base,name), expected)
    return files


def data_manifest(base):
    files = manifest(base,'DATA.sha256')
    if set(files) != set(DATABASES):
        raise SetupError('The v0.4 data manifest must list exactly three known databases.')
    return files


def find_pack(base):
    for parent in (base, base.parent, base.parent.parent):
        candidate = member(parent,PACK)
        if candidate.is_file():
            return candidate
    raise SetupError(f'Cannot find {PACK}. Place it beside Start.cmd, keep it zipped, then retry.')


def validate_archive(z):
    entries = z.infolist()
    if len(entries)!=len(DATABASES) or {x.orig_filename for x in entries}!=set(DATABASES):
        raise SetupError('Expected only the three database files at the root of the data ZIP.')
    for entry in entries:
        kind = stat.S_IFMT(entry.external_attr >> 16)
        if (entry.filename != entry.orig_filename or kind not in (0, stat.S_IFREG)
                or entry.flag_bits & 1 or entry.compress_type not in (ZIP_STORED,ZIP_DEFLATED)
                or not 0 < entry.file_size <= MAX_DATABASE):
            raise SetupError('Invalid file type, length, encryption or compression in data ZIP.')


def transfer(stream, target, expected):
    # The caller controls the destination. ZIP metadata never determines a path.
    checksum = hashlib.sha256()
    total = 0
    with target.open('xb') if target else nullcontext(None) as output:
        while chunk := stream.read(1024*1024):
            total += len(chunk)
            if total > MAX_DATABASE:
                raise SetupError('Data file exceeded its permitted size.')
            checksum.update(chunk)
            if output:
                output.write(chunk)
        if not total or checksum.hexdigest()!=expected:
            raise SetupError('Data ZIP checksum mismatch. Use both ZIPs from the same release.')
        if output:
            output.flush()
            os.fsync(output.fileno())


def prepare_data(source=ROOT, destination=None, *, audit_only=False):
    """Validate local files first. Read the ZIP only if a component is missing."""
    destination = destination or source
    expected = data_manifest(source)
    local = {}
    missing = []
    for name in DATABASES:
        candidate = member(source,name)
        if candidate.exists():
            check(candidate,expected[name])
            local[name]=candidate
        else:
            missing.append(name)
    if not missing and source==destination:
        return
    pack = find_pack(source) if missing else None
    if pack:
        print('Checking cricket archive. Please leave this window open.',flush=True)
    with ZipFile(pack) if pack else nullcontext(None) as z:
        if z:
            validate_archive(z)
        if audit_only:
            for name in DATABASES:
                with z.open(name) as stream:
                    transfer(stream,None,expected[name])
            return
        needed = list(DATABASES) if destination!=source else missing
        required = sum(local[name].stat().st_size if name in local else z.getinfo(name).file_size
                       for name in needed)
        if shutil.disk_usage(destination).free < required+16*1024**2:
            raise SetupError('Insufficient free space for the data files. Free space and retry.')
        with TemporaryDirectory(prefix='crease-data-',dir=destination) as scratch:
            stage = Path(scratch)
            for name in DATABASES:
                # For a partial extraction, also validate unused ZIP members so
                # that a mixture of valid and damaged content fails closed.
                if name in local and z:
                    with z.open(name) as stream:
                        transfer(stream,None,expected[name])
                if name in needed:
                    with local[name].open('rb') if name in local else z.open(name) as stream:
                        transfer(stream,stage/name,expected[name])
                    check(stage/name,expected[name])
            # All hashes passed. Atomic no-clobber publication of each file.
            # A power loss is recoverable by checking the completed subset again.
            for name in needed:
                output = member(destination,name)
                if os.name=='nt':
                    (stage/name).rename(output)  # Windows refuses existing destinations
                else:
                    os.link(stage/name,output)


def prepare(base=ROOT):
    verify_app(base)
    prepare_data(base)


def test():
    prepare()
    with TemporaryDirectory(prefix='crease-check-') as temp:
        os.environ['CREASE_DATA'] = temp
        tests=[name[:-3] for name in manifest(ROOT,'FILES.sha256')
               if re.fullmatch(r'test_[a-zA-Z0-9_]+\.py',name)]
        if not tests:
            raise SetupError('No release checks were listed in the application manifest.')
        suite=unittest.defaultTestLoader.loadTestsFromNames(sorted(tests))
        if not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful():
            raise SetupError('Checks failed. Keep this installation offline.')


def main():
    try:
        if sys.argv[1:]==['--test']:
            test()
            print('Installed checks passed.')
        elif sys.argv[1:]==['--check']:
            verify_app()
            prepare_data(audit_only=True)
            print('Application and cricket data match the supplied checksums.')
        elif not sys.argv[1:]:
            prepare()
            private=ROOT/'private'
            if private.is_symlink() or private.is_junction() or (private.exists() and not private.is_dir()):
                raise SetupError('Private storage must be a normal local folder.')
            if (private/'restore-review.pending').exists():
                raise SetupError('Review this recovery using Review restore.cmd before starting.')
            print('Application and local data checked.')
        else:
            raise SetupError('Unknown setup command.')
    except ERRORS as exc:
        print('Setup stopped.',exc,flush=True)
        return 1
    return 0


if __name__=='__main__':
    raise SystemExit(main())
