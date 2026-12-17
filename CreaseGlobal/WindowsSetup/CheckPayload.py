"""Verifier run from the newly extracted, independently pinned application only."""
from pathlib import Path
import sys, hashlib, json
import bootstrap, crypto40
ROOT = Path.cwd()
PACK = ROOT.parent
assert ROOT == bootstrap.ROOT and not (ROOT/'private').exists()
checks = (PACK/'SHA256SUMS.txt').read_bytes()
sig = json.loads((PACK/'Windows-20.23-signature.json').read_bytes())
key = bytes.fromhex(sig['public'])
if hashlib.sha256(key).hexdigest() != 'accac75eae436d08fa2fbb16f8e9fa29a06588966b2203895b799ae0f682d80a':
    raise ValueError('Unexpected publisher')
crypto40.authenticate(key, b'Crease/Windows/20.23\0'+checks, bytes.fromhex(sig['signature']))
if sig['release']!='20.23' or sig['checklist']!='SHA256SUMS.txt':
    raise ValueError('Unexpected version')
names = ['CreaseGlobal-Windows-x64.zip','CreaseGlobal-Data.zip','pitch-profiles.sqlite']
rows = checks.decode('ascii').splitlines()
if [r[66:]for r in rows]!=names:
    raise ValueError('Unexpected file list')
for i,(filename,line) in enumerate(zip(names,rows)):
    if i==0 and line[:64]!=sys.argv[1]:
        raise ValueError('Bootstrap digest mismatch')
    if i:
        bootstrap.check((ROOT if i==2 else PACK)/filename,line[:64])
print('PASS  Publisher signature and all three release hashes',flush=True)
bootstrap.prepare(ROOT)
files = bootstrap.verify_app(ROOT)
for name,digest in bootstrap.data_manifest(ROOT).items():
    bootstrap.check(ROOT/name,digest)
expected=set(files)|set(bootstrap.DATABASES)|{'pitch-profiles.sqlite','FILES.sha256'}
if {p.relative_to(ROOT).as_posix() for p in ROOT.rglob('*') if p.is_file()}!=expected:
    raise ValueError('Unexpected application files')
print('PASS  Verified',len(files),'application files, three history stores and the pitch library')
