"""Offline publisher hook. Only call inside an approved signed release job."""
from pathlib import Path
import json,zipfile,base64,re
def package(repo,root,archive,workers,out):
    import pc_follow as f,github44 as gh,crypto40,vault,releasepack40 as pack,release31 as rel
    from release31 import require
    with zipfile.ZipFile(archive) as z:
        proof=json.loads(z.read(pack.PROOF))
        version=re.fullmatch(r"VERSION = '(\d+\.\d+)'",z.read('version44.py').decode().strip())[1]
    tree=proof['tree']
    require(archive.name==gh.ASSET and out.name==f.ASSET and not out.exists())
    require(re.fullmatch('[0-9a-f]{40,64}',tree) and proof['base']==rel.current(root))
    require(tree==pack.git(repo,'rev-parse','HEAD^{tree}').decode().strip() and not pack.git(repo,'status','--porcelain'))
    data={k:workers.read_bytes() if k=='PC-Workers47.proof.json' else pack.git(repo,'show',tree+':Operations/'+k) for k in f.FILES}
    require(proof['target'].encode() in data['model_archive.py'] and proof['target'].encode() in data['Enable-Laptop.ps1'])
    require(all(len(b)<=800000 and not re.search(rb'-----BEGIN .*PRIVATE KEY|github_pat_|ghp_[a-zA-Z0-9]{26}|AIza[A-Za-z0-9_-]{32}',b) for b in data.values()))
    meta=dict(version='v'+version,tree=tree,base=proof['base'],target=proof['target'],archive=rel.digest(archive),
              files={k:f.wire.sha(v) for k,v in data.items()})
    key=rel.loc(root,pack.TAG)
    require(key.is_file() and key.stat().st_nlink==1 and key.stat().st_size<8192)
    pub,sig=crypto40.attest(vault.transform(key.read_bytes(),False),f.material(meta))
    raw=f.wire.enc(dict(metadata=meta,publisher=pub.hex(),signature=sig.hex(),
                        data={k:base64.b64encode(v).decode() for k,v in data.items()}))
    require(len(raw)<=4000000)
    f.validate_assets(raw,archive.read_bytes(),meta['version'],meta['target'],root)
    with out.open('xb') as dst:dst.write(raw)
    return rel.digest(out)
