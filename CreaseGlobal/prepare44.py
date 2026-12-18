"""Prepare the exact unsigned delta on a verified Windows staging installation.
Use the base runtime from its application directory. No signing material needed.
"""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import zipfile

sys.path.insert(0,str(Path.cwd()))
import bootstrap
import crypto40
import release31 as rel
import releasepack40 as pack

PIN='accac75eae436d08fa2fbb16f8e9fa29a06588966b2203895b799ae0f682d80a'


def prepare(repo, reviewed, output):
    for ref in ('main','staging'):
        tree=pack.git(repo,'rev-parse','--verify',f'refs/heads/{ref}^{{tree}}').strip().decode()
        rel.require(tree==reviewed)
    subtree=pack.git(repo,'rev-parse',reviewed+':CreaseGlobal').strip().decode()
    base=rel.current(rel.ROOT)
    old=bootstrap.verify_app()
    new=dict(old)
    output.mkdir()
    with tempfile.TemporaryDirectory() as tmp:
        # Project the reviewed subdirectory into an isolated bare repository.
        scratch=Path(tmp)
        pack.git(scratch,'init','--bare','--quiet')
        objects=pack.git(repo,'rev-parse','--path-format=absolute','--git-path','objects').strip()
        (scratch/'objects/info/alternates').write_bytes(objects+b'\n')
        commit=pack.git(scratch,'-c','user.name=Crease','-c','user.email=local@example.invalid',
                        '-c','commit.gpgsign=false','commit-tree',subtree,'-m','projection').strip().decode()
        for branch in ('main','staging'):
            pack.git(scratch,'update-ref','refs/heads/'+branch,commit)
        for name,raw in pack.source(scratch,subtree):
            if name in old and rel.loc(rel.ROOT,name).read_bytes().replace(b'\r\n',b'\n')==raw.replace(b'\r\n',b'\n'):
                continue
            rel.require(name not in rel.BOOT and b'\0' not in raw)
            rel.loc(output,name).write_bytes(raw)
            new[name]=hashlib.sha256(raw).hexdigest()
    (output/'FILES.sha256').write_bytes(''.join(f'{v}  {k}\n' for k,v in sorted(new.items())).encode())
    rel.changes(rel.ROOT,output,old,new,False)
    rel.require((output/'version44.py').is_file() and base==rel.current(rel.ROOT))
    payload=pack.proof(reviewed,base,rel.current(output))
    with output.with_suffix('.request').open('xb') as request:
        request.write(payload)
    print('Review base, target and tree before authorizing a signature',base,rel.current(output),reviewed)


def seal(folder,proof):
    meta=json.loads(proof.read_bytes())
    pub=bytes.fromhex(meta['key'])
    rel.require(hashlib.sha256(pub).hexdigest()==PIN)
    rel.require(meta['target']==rel.current(folder) and meta['base']==rel.current(rel.ROOT))
    message=pack.proof(meta['tree'],meta['base'],meta['target'])
    rel.require(message==folder.with_suffix('.request').read_bytes())
    crypto40.authenticate(pub,message,bytes.fromhex(meta['sig']))
    edits=rel.changes(rel.ROOT,folder,bootstrap.verify_app(),bootstrap.manifest(folder,'FILES.sha256'),False)
    rel.require(set(p.name for p in folder.iterdir())==set(edits)|{'FILES.sha256'})
    dest=folder.parent/'CreaseGlobal-update.zip'
    with zipfile.ZipFile(dest,'x',zipfile.ZIP_DEFLATED) as z:
        for name in edits+['FILES.sha256']:
            z.write(folder/name,name)
        z.writestr(pack.PROOF,json.dumps({k:meta[k] for k in ('tree','base','target','key','sig')}))
    (folder.parent/'SHA256SUMS-update.txt').write_bytes(f'{rel.digest(dest)}  {dest.name}\n'.encode())


if __name__=='__main__':
    if sys.argv[1]=='prepare':
        prepare(Path(sys.argv[2]).resolve(),sys.argv[3],Path(sys.argv[4]).resolve())
    elif sys.argv[1]=='seal':
        seal(Path(sys.argv[2]).resolve(),Path(sys.argv[3]).resolve())
    else:
        raise SystemExit('Expected prepare or seal')
