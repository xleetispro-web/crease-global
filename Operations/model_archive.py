"""Model-only archive for the PC. Never uploads or copies complete databases."""
import gzip,hashlib,json,os,re,sqlite3,sys,tempfile,zlib
from pathlib import Path
from contextlib import closing
PIN='2af2f4f212135e6f49b01360fdc58abb0157efe79c1194996e16e62be34263b4'
# Only allow a previous manifest for offline, read-only snapshot verification.
ARCHIVE_RELEASES=(PIN,'3674bd4c86bedee7dfe8de5d8bdb6ad24de4ffa3eb6e9dbac46176926d795bc9','170e7dbcd2ea3d8fb9b1d9510bec52f2d57ba9bd1769bba9c2f11d61bba4dcc7','e3a97e54cd6f89dfd40c676f6613f61ce865071ff8dc3f108e7f27385ea6e50f','bc649d45996c67bbe95c3d96a54823da07a4016dbb4e690c7f59f34ea693d205','374cb701057db68a5896ff6fcd9dbf68667672be7c300a5c869bff9b164a312d','fb369c3be065ecea7d77ee31dcb7803234253e6b797c0144aa38d65274c12cd6','18105d03220c3169f04a6c7507892740f081b1ed85aabe3379fc50da271daf9d','82bf0ef42cd8ee9900d2ebcd1b03bd8a727c1c102d399fc7f2c1ea4f441732ab','32354a9f2fde20b02840c21ad7e3ff4c9f9c255374ece6af1ebfe166346b2068','9ec093aec3da4d3a5ac34d06cac5ea4b661b55975dda4888873dd3ca5ddfb540','e2566935b5f8cdc294c48aa192ac3f7b6842bd96121fb8c3a6e520e57671d666','c608b5a5872963c917b58eb1a6cabd46a52b13c0ccd893bc5f048b4e0c8dcd7e','60f589277b467c3d4a2d043a6e84ac1ea06977393037a22c0a152706b7ce4580','791007bea318a8f1a6af4892aa4faf247e51c7dfbbfb9f6767ec118714f59b2b','7aa85d61303fa22665aecb0fef25aed2d36124b7b7e29532070d093602b61ccb','f0c286aab69e36e7bc117645d79fbb61a11aa94c1bf64544f67b45c2e4667ca6','da70c72c2a33d42b0e61f57b34d72e6d9282570df3ffaaa506817c8b7e7fd423','c3fc2f6457fccf7ef336d2de471575d0be33676c96b63edff686fd493fa1f29a','65a3819d8494895668c70e26cf943a8cfe234f4266a2366e34cc660dd0d75a15','4affc501f4c3b87499f7aa5a3cd51358148ab3c7b93bedd0430cd37199cf67d7','f371cdec60dbd5de2cf81a51734abc73f1e827c71ea8b5b6a1f7923fc55f040a','fa6f72fe15fb1a9acf9a6a7a467b2acb712015ddc89493efa8ed1539032bee0f','6fef4305646e33d259daac416967c5161e10598a73ba3b640d02a61daa446bc8','2544f3b879a0e2a722ec67d79581d98a786707f0529552c2d5343fb1b22436d0','9a498a182a3b88af7e7f5ac862342f5f98f6568d6b00355c48557320e442affd','5d8c4e14b426e976b1205144e3f03a7aed534a19eaafc5eb69641b051545493a','91c178f30f2a23ea54d3a1c5c28c571030c955eb383f3e931f053f19664ba0db','f1a9ba94208330a396dbec708ee56e5ee7b706ea74bacdfda0fd4b586f4e2a91','8ef2a54a78bd300b40591e9a404beccf7d81ed977dabd8c9cc5789e07c58c950','a405e100de59f75e9df51962327759e52f50e31ea946610a38b317ea83af72af','dc6d3d87a899ad67fc56ffed04845be0f754ba049989e43a9e227ecde84a2840','63b21aa7a6602c43b321f4cb76e4cc038741b840ba4ba284c6d0a210d448440a','eae33d4568605f8027c5944b0f65eb8fe2e62fedf8f3645461b78efc825ffcbf','50b5412ea7de53f2325cc8a09a7283ffc79d427220d4732615de7c151830bbe8','83355965652d82d9e5a7aec829eca207a9084c70c1247006c41dd5639762330c','c000cc7ea10ae0514ecf165c2c2f8e003939534cc3e164826eef3025db9aad81','f751d896f5304f67e164a4c1afb4a32be7580add403eea84759f2f101b89257e','e0ee8965e3b613dc92d9d57257d2e93dabe2680aa66eb2ff3b990fecd8dc0b0c','af1f6a1d57b855bd4212308a459f57a063593efb56df665a4a3a3813ff245af5','a499b1a77a957f5a70deff08b85d00abe7f5b3b1d570ac31228fbbbfe221fdf1','82f0470f72fee064f0fbceaa3383d420ef129a9b6ddcb3a0a1e2eb77af607996','60447a041585f51fbd77f7e83e7de8a25dcdfc5638862b8fd8d1640672ea02a8','3fca7c148c12d7ffdd17810a8c1db827f8d0b5e6a3d144312a2013b066aca068','429e70b183d0788dd4a70cbf78a0b8f7076dce628ba15c0f20f6249a80bfae1d','b8f9da67deefb5ba061cc0df3ec44bc0e3fac9c8df305061c9b757b01cfbc16d','12ff4e3ec8ca23f4fd755cce7afa502aad848348dffd3f90b5b7d5a9056ef34e','6aea205bba7a2efce579b786dd51f69626e54c6e1ca18627619e2f3b441a35ca','57d8c6c4c900be9e437e5468dee2db45a3b871a1e4e6f9d4c08c9558e5bf1762','ad95db4dd85c36ebd8c5c8dab3ec1e2f9116f71eb4c4ddcca002839b18c72752','a085660e02b7dc4dc6629d740ce5b1f84e23ae911fa6b3d4b4f5a1445c503de9','f13105fe373d55c433c1a1b6bc34940af8a3f6b6cdf95ec70ed9e7f42f7f9942')
SOURCES=(
 ('six29','models','data','cohort,fold,version,trained,cal,test'),
 ('training35','fitted','model','g,signature,through,version,n'),
 ('research34','results','model','g,ver,cut'),
 ('deep36','models','model','id,g,through'),
 ('evolution35','candidates','model','id,g,cut,base'),
 ('memory37','runs','model','id,g,phase,decision'),
 ('meta42','artifacts','body','id,sha'),
 ('learning28','fits','data','version,stamp'))
STATIC=('behaviour_fit19.json','engine_intervals.json','opening03.json','pitch_fit.json',
        'situation_model.json','trees28.json','wicket_review.json','engine_validation.json',
        'formats_report.json','horizon_report.json','match_report.json','over_report.json')
def check(x):
    if not x:raise ValueError('Archive verification failed')
def sha(b):return hashlib.sha256(b).hexdigest()
def canonical(v):return json.dumps(v,sort_keys=True,allow_nan=False,separators=(',',':')).encode()
def write(path,raw):
    path.parent.mkdir(exist_ok=True,parents=True)
    check(not path.is_symlink() and not path.parent.is_symlink())
    if path.is_file() and sha(path.read_bytes())==sha(raw):return
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    os.replace(f.name,path)
def decode(val):
    if type(val)==str:val=val.encode()
    for mode,fn in [('json',lambda b:b),('gzip',gzip.decompress),('zlib',zlib.decompress)]:
        try:return mode,json.loads(fn(val))
        except (ValueError,OSError,zlib.error):continue
    raise ValueError('Unsupported payload')
def screen(raw):
    # Restrict exports to numerical JSON. Never export operational state, journals or user rows.
    lower=raw.lower()
    if not any(x in lower for x in b'begin github_ ghp_ gho_ ghu_ ghs_ ghr_ aiza sk- http: https: :\\\\users @ password secret session access_token api_key authorization owner email cookie customer commentary_text phone totp raw_response'.split()):return
    check(not re.search(rb'(?i)(?:BEGIN .{0,16}PRIVATE KEY|github_pat_|gh[pousr]_[a-z0-9]{25}|AIza[a-z0-9_-]{28}|sk-[a-z0-9_-]{27}|https?://|[a-z]:\\\\users\\\\|@[\w.-]{1,160}\.[a-z]{2,}|"(?:password|secret|session|access_token|api_key|authorization|owner|email|cookie|customer|commentary_text|phone|totp|raw_response)"\s*:)',raw))
def export(app,home):
    check(sha((app/'FILES.sha256').read_bytes())==PIN)
    manifest={f:h for h,f in (l.split('  ',1)for l in (app/'FILES.sha256').read_text().splitlines())}
    files={};inventory={};index={}
    for n in sorted(manifest):
        if n not in STATIC and not re.fullmatch(r'(?:engine_models|formats_models|match_models|(?:over|horizon)_[A-Za-z]+_(?:fe)?male|residual30|study3[01])\.json\.gz',n):continue
        payload=(app/n).read_bytes()
        check(sha(payload)==manifest[n]);mode,obj=decode(payload);screen(canonical(obj))
        files['runtime/'+n]=payload
    check('runtime/engine_models.json.gz' in files)
    for db,table,col,fields in SOURCES:
        p=app/'private'/(db+'.db')
        check(p.exists() and not p.is_symlink())
        items=[]
        with closing(sqlite3.connect(p.as_uri()+'?mode=ro',uri=True,timeout=6)) as c:
            c.execute('pragma trusted_schema=off');c.execute('begin')
            for row in c.execute(f'select {fields},{col} from {table} where {col} is not null order by 1,2'):
                meta=dict(zip(fields.split(','),row[:-1]))
                codec,obj=decode(row[-1])
                if db=='meta42':
                    if obj.get('source')!='Cricsheet':continue
                    obj={k:obj[k] for k in ('model','group','weight') if k in obj}
                if db=='learning28':
                    obj={k:obj[k] for k in ('Bayesian roles','Pair + phase','Sequence + pressure','Venue + phase','cutoff','engine','selection','protocol') if k in obj}
                raw=canonical(dict(metadata=meta,codec=codec,parameters=obj));screen(raw)
                name='research/'+db+'/'+sha(raw)+'.json.gz'
                files[name]=gzip.compress(raw,compresslevel=4,mtime=0)
                items.append(name)
            if db in ('research34','evolution35'):
                index[db]=[list(r)for r in c.execute('select * from selected order by g')]
        inventory[db]=len(items)
    for f in ('opening.json','news.json'):
        p=app/'private'/'models'/f
        if p.is_file() and not p.is_symlink():
            raw=canonical(json.loads(p.read_bytes()));screen(raw)
            files['research/local/'+f]=raw
    data=canonical(dict(release=PIN,counts=inventory,selected=index,files={n:sha(b) for n,b in files.items()}))
    screen(data)
    target=home/sha(data)
    previous=None
    if (home/'CURRENT.txt').is_file():
        old=(home/'CURRENT.txt').read_text().strip()
        if re.fullmatch('[0-9a-f]{64}',old) and old!=target.name:
            previous=home/old
    for name,body in files.items():
        dest=target/name
        # Snapshots are immutable. Never link into the running application or database.
        if previous and not dest.exists():
            src=previous/name
            if src.is_file() and src.resolve().is_relative_to(home.resolve()) and sha(src.read_bytes())==sha(body):
                dest.parent.mkdir(exist_ok=True,parents=True)
                try:os.link(src,dest)
                except OSError:pass
        write(dest,body)
    write(target/'inventory.json',data)
    verify(target)
    write(home/'CURRENT.txt',(target.name+'\n').encode())
    return target,inventory
def verify(folder):
    body=(folder/'inventory.json').read_bytes()
    check(folder.name==sha(body))
    doc=json.loads(body)
    check(doc['release'] in ARCHIVE_RELEASES)
    for n,h in doc['files'].items():
        path=folder/n
        check(re.fullmatch('[A-Za-z0-9_./-]+',n) and path.resolve().is_relative_to(folder.resolve()))
        b=path.read_bytes();check(sha(b)==h);_,obj=decode(b);screen(canonical(obj))
    return len(doc['files'])
if __name__=='__main__':
    if sys.argv[1]=='verify':
        p=Path(sys.argv[2]);print('Verified files',verify(p/(p/'CURRENT.txt').read_text().strip()))
    else:
        dest,counts=export(Path(sys.argv[1]),Path(sys.argv[2]))
        print('Snapshot',dest.name,'files',len(json.loads((dest/'inventory.json').read_bytes())['files']),counts)
