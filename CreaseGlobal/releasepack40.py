"""Offline release packaging. No fetch, push, uploaded code, shell execution or writable repo required."""
import hashlib,hmac,json,os,re,secrets,subprocess,sys,tempfile
from pathlib import Path
import bootstrap,crypto40,vault,release31 as rel
from release31 import require
TAG='publisher40.dpapi'
PROOF='SIGNED40.json'

def git(repo,*args,data=None):
    env={k:v for k,v in os.environ.items()if not k.upper().startswith('GIT_')}
    env.update(GIT_TERMINAL_PROMPT='0',GIT_NO_LAZY_FETCH='1',GIT_ALLOW_PROTOCOL='none')
    return subprocess.run(['git','--no-replace-objects','-C',str(repo),*args],input=data,stdout=subprocess.PIPE,
             stderr=subprocess.PIPE,check=True,timeout=90,env=env,creationflags=subprocess.CREATE_NO_WINDOW).stdout
def source(repo,tree):
    require(re.fullmatch('[0-9a-f]{40}(?:[0-9a-f]{24})?',tree))
    for branch in ('staging','main'):
        require(git(repo,'rev-parse','--verify','refs/heads/'+branch+'^{tree}').strip()==tree.encode())
    rows=[]
    for line in git(repo,'ls-tree','-z','-l',tree).split(b'\0'):
        if not line:continue
        meta,name=line.split(b'\t',1);name=name.decode('utf-8')
        if not(name.endswith(('.js','.html','.css','.py'))or name=='release40.json'):continue
        mode,kind,oid,length=meta.split()
        require(mode in (b'100644',b'100755') and kind==b'blob' and int(length)<=10000000)
        require(re.fullmatch('[a-zA-Z][a-zA-Z0-9_-]*[.][a-z0-9]+',name))
        rows.append((oid,name,int(length)))
    require(0<len(rows)<=2000 and sum(n for oid,k,n in rows)<=64000000)
    docs=git(repo,'cat-file','--batch',data=b''.join(oid+b'\n'for oid,k,n in rows))
    pos=0
    for oid,k,n in rows:
        header=oid+b' blob '+str(n).encode()+b'\n'
        require(docs.startswith(header,pos));pos+=len(header)
        raw=docs[pos:pos+n];pos+=n
        require(docs[pos:pos+1]==b'\n');pos+=1
        require((hashlib.sha1 if len(oid)==40 else hashlib.sha256)(b'blob '+str(n).encode()+b'\0'+raw).hexdigest().encode()==oid)
        yield k,raw
    require(pos==len(docs))

def proof(tree,base,target):
    return b'Crease/release40\0'+bytes.fromhex(tree)+bytes.fromhex(base)+bytes.fromhex(target)
def package(root,repo,tree,out):
    require(not os.path.lexists(out))
    files=bootstrap.verify_app(root)
    base=rel.current(root)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        stage=Path(tmp)/'files';stage.mkdir()
        for name,raw in source(repo,tree):
            if name in files and rel.loc(root,name).read_bytes().replace(b'\r\n',b'\n')==raw.replace(b'\r\n',b'\n'):continue
            require(name not in rel.BOOT and b'\0'not in raw)
            require(not re.search(rb'-----BEGIN (?:RSA |OPENSSH )?PRIVATE KEY-----|github_pat_[A-Za-z0-9_]{20,}|AIza[A-Za-z0-9_-]{35}',raw))
            rel.loc(stage,name).write_bytes(raw)
            files[name]=hashlib.sha256(raw).hexdigest()
        (stage/'FILES.sha256').write_bytes(''.join(v+'  '+k+'\n' for k,v in sorted(files.items())).encode())
        rel.changes(root,stage,bootstrap.verify_app(root),bootstrap.manifest(stage,'FILES.sha256'),False)
        require(base==rel.current(root))
        p=rel.loc(root,TAG)
        if not os.path.lexists(p):
            with p.open('xb')as f:f.write(vault.transform(secrets.token_bytes(32),True))
        require(p.stat().st_nlink==1 and p.stat().st_size<8192)
        target=rel.current(stage)
        pub,sig=crypto40.attest(vault.transform(p.read_bytes(),False),proof(tree,base,target))
        (stage/PROOF).write_text(json.dumps(dict(tree=tree,base=base,target=target,key=pub.hex(),sig=sig.hex())))
        stage.rename(out)
        return hashlib.sha256(pub).hexdigest()
def receive(root,folder,tree,fingerprint):
    require(not folder.is_symlink()and not folder.is_junction()and folder.is_dir())
    p=rel.loc(folder,PROOF)
    require(p.stat().st_size<=4096 and p.stat().st_nlink==1)
    meta=json.loads(p.read_bytes())
    require(re.fullmatch('[0-9a-f]{40}(?:[0-9a-f]{24})?',tree) and meta['tree']==tree)
    pub=bytes.fromhex(meta['key'])
    require(hmac.compare_digest(hashlib.sha256(pub).hexdigest(),fingerprint))
    target=rel.current(folder)
    require(meta['base']==rel.current(root)and meta['target']==target)
    crypto40.authenticate(pub,proof(tree,meta['base'],target),bytes.fromhex(meta['sig']))
    new=bootstrap.manifest(folder,'FILES.sha256')
    changed=rel.changes(root,folder,bootstrap.verify_app(root),new,False)
    require({q.name for q in folder.iterdir()}=={*changed,'FILES.sha256',PROOF})
    dest=rel.loc(root,'staging31')
    require(not os.path.lexists(dest))
    with tempfile.TemporaryDirectory(dir=root)as tmp:
        stage=Path(tmp)/'files';stage.mkdir()
        for k in changed:rel.replace(rel.loc(folder,k),rel.loc(stage,k),new[k])
        rel.replace(folder/'FILES.sha256',stage/'FILES.sha256',target)
        stage.rename(dest)
    rel.authorize(root,target)
    return target

if __name__=='__main__':
    try:
        op,a,b,c=sys.argv[1:]
        if op=='pack':
            pin=package(rel.ROOT,Path(a).resolve(),b,Path(c).absolute())
            print('Share through an independent secure channel. Signer SHA-256',pin)
        elif op=='receive':
            print('Verified and staged for owner review.',receive(rel.ROOT,Path(a).absolute(),b,c))
        else:raise ValueError()
    except Exception as exc:
        print('Package blocked.',type(exc).__name__)
        raise SystemExit(1)
