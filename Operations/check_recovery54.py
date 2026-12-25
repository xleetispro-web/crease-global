"""Rehydrate a local model snapshot without copying a DB or enabling collection."""
from pathlib import Path
import gzip,sys,json,sqlite3,hashlib,re,math
from unittest.mock import patch
from contextlib import closing
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'CreaseGlobal'))
import matrix53_researchB as paired,history,archive29,inference42
from matrix53 import digest

def check(x):
    if not x:raise ValueError('Recovery mismatch')

def sha(data):return hashlib.sha256(data).hexdigest()

def audit(root,tr,matrix,index,pulse):
    token=(root/'CURRENT.txt').read_text('utf8').strip()
    check(re.fullmatch('[0-9a-f]{64}',token))
    folder=(root/token).resolve()
    check(folder.parent==root.resolve())
    raw=(folder/'inventory.json').read_bytes()
    check(sha(raw)==token)
    manifest=json.loads(raw)
    check(manifest['release']==sha((tr/'FILES.sha256').read_bytes()))
    bundles={};n=0;total=0;runtime=0
    for file,h in manifest['files'].items():
        f=(folder/file).resolve()
        check(f.is_relative_to(folder) and not f.is_symlink())
        body=f.read_bytes()
        check(sha(body)==h);total+=len(body)
        content=gzip.decompress(body) if file.endswith('.gz') else body
        obj=json.loads(content)
        if file.startswith('runtime/'):
            runtime+=1
            check(sha((tr/f.name).read_bytes())==h)
            if f.name in ('engine_models.json.gz','wicket_review.json'):bundles[f.name]=obj
        elif file.endswith('.gz'):
            check(f.name==sha(content)+'.json.gz' and 'parameters' in obj)
            n+=1
    check(n==sum(manifest['counts'].values()))
    rev=matrix['revision']
    check(paired.prior.digest_engine(folder/'runtime')==matrix['engines'])
    review=bundles['wicket_review.json']
    check(review['models_sha256']==matrix['engines'][0])
    for p in ('engine_rules.py','inference42.py','engine_global.py','engine.py'):
        check((tr/p).read_bytes()==(Path(paired.__file__).parent/p).read_bytes())
    ro=lambda p:closing(sqlite3.connect(p.as_uri()+'?mode=ro',uri=True))
    samples={};diff=0
    with ro(index) as m,ro(pulse) as f,ro(tr/'private/library.db') as data,ro(tr/'deliveries.sqlite') as raw,\
         patch.object(inference42,'models',lambda:bundles['engine_models.json.gz']),\
         patch.object(inference42,'review_wickets',lambda:review['groups']):
        for group in matrix['groups']:
            fmt,gender,scope=group.split('/')
            for k,s in m.execute("""select id,sha from game where fmt=? and gender=? and scope=? and hold=''
                and day>=? and day<? and available<? order by day,id""",(fmt,gender,scope,paired.PROTOCOL['start'],
                   paired.prior.CUTS[-1],paired.prior.CUTS[-1])):
                rec=f.execute("select packet from snapshots join active using(id,sha) where id=? and sha=? and ver=?",(k,s,rev)).fetchone()
                if not rec:continue
                rows=archive29.unpack(rec[0])['rows']
                if not rows:continue
                h,doc=archive29.source(data,raw,k);check(h==s)
                innings=history.parse(doc,k)
                r=rows[0];inc=innings[r['i']-1]
                prefix=inc['balls'][:r['attempt']]
                check(digest(prefix)==r['prefix'])
                pred=inference42.prepare(prefix,fmt,inc['target'],None,gender,r['day'],inc['competition'],inc['venue'],inc['team'],prospective=True)[0]
                values=[pred['probs']['wicket']]+[x['wicket'] for x in pred['engines']]
                expected=[r['q']]+r['votes'];check(len(values)==6)
                diff=max(diff,max(abs(v-w)for v,w in zip(values,expected,strict=True)))
                check(diff<=1e-9)
                samples[group]=dict(game=k,prefix=r['prefix'],champion=values[0],votes=values[1:]);break
    check(set(samples)==set(matrix['groups']))
    return dict(inventory=token,files=len(manifest['files']),runtime=runtime,research=n,bytes=total,samples=samples,
        maxAbsoluteDifference=diff,independentHost=False,live=False,sixthReplayed=False)
