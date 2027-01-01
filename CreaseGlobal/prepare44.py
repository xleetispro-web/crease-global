"""Prepare the exact unsigned delta on a verified Windows staging installation.
Use the base runtime from its application directory. No signing material needed.
"""
import hashlib
import json
import re
import subprocess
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
            raw=(folder/name).read_bytes()
            expected=meta['target'] if name=='FILES.sha256' else bootstrap.manifest(folder,'FILES.sha256')[name]
            rel.require(hashlib.sha256(raw).hexdigest()==expected)
            z.writestr(zipfile.ZipInfo(name),raw,compress_type=zipfile.ZIP_DEFLATED)
        signed=json.dumps({k:meta[k] for k in ('tree','base','target','key','sig')})
        z.writestr(zipfile.ZipInfo(pack.PROOF),signed,compress_type=zipfile.ZIP_DEFLATED)
    (folder.parent/'SHA256SUMS-update.txt').write_bytes(f'{rel.digest(dest)}  {dest.name}\n'.encode())


def release_notes(notes,base):
    # Never advertise a single-base delta to an unrelated installed manifest.
    rel.require(re.fullmatch(r'[a-f0-9]{64}',base))
    route='CreaseBase '+base+' CreaseGlobal-update.zip'
    rows=[line for line in notes.splitlines() if line.lstrip().startswith('CreaseBase')]
    rel.require(not rows or rows==[route])
    return (notes.rstrip() if rows else notes.rstrip()+'\n\n'+route)+'\n'


def publish(repo,folder,proof,notes):
    """Run on the trusted publisher host after a successful rehearsal."""
    meta=json.loads(proof.read_bytes())
    target='xleetispro-web/crease-global'
    commit=pack.git(repo,'rev-parse','refs/heads/main').decode().strip()
    for branch in ('staging','main'):
        tree=pack.git(repo,'rev-parse','refs/heads/'+branch+'^{tree}').decode().strip()
        rel.require(tree==meta['tree'])
    version=rel.loc(folder,'version44.py').read_text('ascii').strip()
    match=re.fullmatch(r"VERSION = '([0-9]{1,5}\.[0-9]{1,5})'",version)
    rel.require(match and notes.is_file() and 0<notes.stat().st_size<=32000)
    tag='v'+match.group(1)
    remote=subprocess.check_output(['gh','api','repos/'+target+'/commits/main','--jq','.sha'],
                                   timeout=60,text=True).strip()
    rel.require(remote==commit)
    archive=folder.parent/'CreaseGlobal-update.zip'
    checksum=folder.parent/'SHA256SUMS-update.txt'
    # Rebuild in a new directory and compare the exact reviewed bytes, including proof.
    import shutil
    with tempfile.TemporaryDirectory() as tmp:
        copy=Path(tmp)/'delta'
        shutil.copytree(folder,copy)
        shutil.copyfile(folder.with_suffix('.request'),copy.with_suffix('.request'))
        seal(copy,proof)
        rel.require(rel.digest(archive)==rel.digest(Path(tmp)/archive.name))
        rel.require(checksum.read_bytes()==(Path(tmp)/checksum.name).read_bytes())
    # Only the sealed, reviewed archive reaches Releases. A branch or a QA
    # build is never treated as an update by the Windows reader.
    with tempfile.TemporaryDirectory() as tmp:
        body=Path(tmp)/'release.md'
        body.write_bytes(release_notes(notes.read_text('utf-8-sig'),meta['base']).encode())
        subprocess.run(['gh','release','create',tag,str(archive),str(checksum),
                        '--repo',target,'--target',commit,'--title','Crease Global '+tag,
                        '--notes-file',str(body),'--latest'],check=True,timeout=300)
    check=json.loads(subprocess.check_output(['gh','api','repos/'+target+'/releases/latest'],
                                             timeout=60))
    rel.require(check['tag_name']==tag and not check['draft'] and not check['prerelease'])
    assets={a['name']:a['digest'] for a in check['assets']}
    rel.require(assets=={p.name:'sha256:'+rel.digest(p) for p in (archive,checksum)})
    print('Latest release and asset digests verified',tag)


if __name__=='__main__':
    if sys.argv[1]=='prepare':
        prepare(Path(sys.argv[2]).resolve(),sys.argv[3],Path(sys.argv[4]).resolve())
    elif sys.argv[1]=='seal':
        seal(Path(sys.argv[2]).resolve(),Path(sys.argv[3]).resolve())
    elif sys.argv[1]=='publish':
        publish(*(Path(arg).resolve() for arg in sys.argv[2:]))
    else:
        raise SystemExit('Expected prepare, seal or publish')
