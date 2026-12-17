"""Optional encrypted backup transport for a dedicated, pre-authorized Firebase Storage prefix.

Use the underlying Google Cloud Storage JSON API. No billing/IAM changes, public URLs,
path following or delete requests. Outside of local setup, configuration defaults to off.
"""
import base64,hashlib,hmac,http.client,json,math,os,re,shutil,ssl,time
from contextlib import closing
from pathlib import Path
from urllib.parse import quote,urlencode
import crypto40,offsite38 as store,sync35
from backup import check,encode
CFG='firebase40.dpapi'
STATUS='firebase40-status.dpapi'
MB=1048576
DAY=86400
HOST='storage.googleapis.com'
AUTH='oauth2.googleapis.com'
BUCKET=r'[a-z][a-z0-9-]{4,28}[a-z0-9]\.(?:appspot\.com|firebasestorage\.app)'
ROOT=r'crease-[a-z0-9-]{3,40}/'
MANIFEST=r'[0-9]{10}-[0-9a-f]{16}\.cg38'
WEEK=r'week-[a-f0-9]{32}'
class Budget(ValueError):pass
class Retention(ValueError):pass
class Access(ValueError):pass
def b64(raw):return base64.urlsafe_b64encode(raw).decode().rstrip('=')
def md5(raw):
    # Provider transport checksum. Recovery uses the independent SHA-256 and encrypted HMAC.
    return base64.b64encode(hashlib.md5(raw,usedforsecurity=False).digest()).decode()
def destination(bucket,prefix):
    check(re.fullmatch(BUCKET,bucket) and re.fullmatch(ROOT,prefix))
    return 'gs://'+bucket+'/'+prefix
def credential(path):
    p=Path(path)
    check(p.is_absolute() and '..' not in p.parts and p.suffix=='.json')
    for q in p.parents:
        store.path_ok(q,True)
        check(not (q/'.git').exists() and q.name.casefold()!='.git')
    check(not p.resolve().is_relative_to(store.ROOT.resolve()))
    raw=json.loads(store.read(p,65536))
    check(raw['type']=='service_account')
    check(re.fullmatch(r'[a-z0-9.-]{3,120}@[a-z0-9-]{4,50}\.iam\.gserviceaccount\.com',raw['client_email']))
    check(raw.get('token_uri')=='https://'+AUTH+'/token')
    check(re.fullmatch(r'[0-9a-f]{40}',raw['private_key_id']))
    check(type(raw['private_key'])is str)
    return {k:raw[k]for k in ('client_email','private_key','private_key_id')}
def jwt(key,readonly,now):
    head={'alg':'RS256','typ':'JWT','kid':key['private_key_id']}
    doc=dict(iss=key['client_email'],scope='https://www.googleapis.com/auth/devstorage.'+('read_only'if readonly else 'read_write'),
             aud='https://'+AUTH+'/token',iat=int(now),exp=int(now)+1800)
    msg=(b64(encode(head))+'.'+b64(encode(doc))).encode()
    return msg.decode()+'.'+b64(crypto40.rs256(key['private_key'].encode(),msg))
def https(host,method,path,data,headers,limit):
    check(host in (AUTH,HOST) and path.startswith('/') and not path.startswith('//'))
    with closing(http.client.HTTPSConnection(host,443,timeout=30,context=ssl.create_default_context())) as conn:
        conn.request(method,path,data,headers)
        with closing(conn.getresponse()) as r:
            if r.status in (401,403):raise Access()
            if r.status!=200:raise ValueError('Cloud operation unavailable')
            check(not r.getheader('Content-Encoding') or r.getheader('Content-Encoding')=='identity')
            value=r.read(limit+1)
            check(len(value)<=limit)
            return value
def valid_policy(config,doc):
    # Explicit lifecycle for this prefix only. Refuse hidden retention and public buckets.
    try:
        check(doc['name']==config['bucket'] and doc['storageClass']=='STANDARD')
        check(doc['iamConfiguration']['publicAccessPrevention']=='enforced')
        check(doc['iamConfiguration']['uniformBucketLevelAccess']['enabled']is True)
        check(not doc.get('versioning',{}).get('enabled') and not doc.get('defaultEventBasedHold'))
        check(not doc.get('retentionPolicy') and not doc.get('billing',{}).get('requesterPays'))
        check(int(doc.get('softDeletePolicy',{}).get('retentionDurationSeconds',0))==0)
        conditions=[]
        for rule in doc['lifecycle']['rule']:
            cond=rule['condition']
            targets=cond.get('matchesPrefix',[''])
            if not any(config['prefix'].startswith(x) or x.startswith(config['prefix']) for x in targets):continue
            check(rule['action']['type']=='Delete')
            conditions.append(cond)
        check(conditions==[dict(age=config['retention_days']+7,matchesPrefix=[config['prefix']])])
    except (ValueError,KeyError,TypeError):raise Retention()from None
def budget(conf,state,operation,cost=1):
    check(operation in ('calls','egress') and type(cost)is int and cost>=0)
    t=time.time();day=int(t//DAY)
    ledger=state.setdefault('usage',{})
    for k in list(ledger):
        if int(k)<day-31:del ledger[k]
    total=sum(d.get(operation,0)for d in ledger.values())
    if (total+cost)*10>9*conf[operation]:raise Budget()
    bucket=ledger.setdefault(str(day),{})
    bucket[operation]=bucket.get(operation,0)+cost
class Bucket:
    def __init__(self,conf,state,restore=False):
        self.cfg=conf;self.state=state
        self.bucket=conf['bucket'];self.prefix=conf['prefix']
        self.url=destination(self.bucket,self.prefix)
        self.path='/storage/v1/b/'+self.bucket
        self.restore=restore
        self.token=None;self.exp=0
    def charge(self,kind,n):
        budget(self.cfg,self.state,kind,n)
        if not self.restore:store.save(STATUS,self.state)
    def call(self,method,path,body=None,limit=MB):
        check(path==self.path or path.startswith(self.path+'/o') or path.startswith('/upload'+self.path+'/o?'))
        if self.restore:check(method=='GET')
        self.charge('calls',1)
        if time.time()>=self.exp-90:
            ticket=jwt(self.cfg['key'],self.restore,time.time())
            content=urlencode({'grant_type':'urn:ietf:params:oauth:grant-type:jwt-bearer','assertion':ticket}).encode()
            r=json.loads(https(AUTH,'POST','/token',content,{'Content-Type':'application/x-www-form-urlencoded'},65536))
            check(r['token_type'].casefold()=='bearer' and re.fullmatch(r'[a-zA-Z0-9_~+/=.-]{10,16384}',r['access_token']))
            self.token=r['access_token']
            self.exp=time.time()+min(3600,int(r['expires_in']))
        headers={'Authorization':'Bearer '+self.token,'Accept-Encoding':'identity'}
        if body is not None:headers['Content-Type']='application/octet-stream'
        return https(HOST,method,path,body,headers,limit)
    def list(self):
        valid_policy(self.cfg,json.loads(self.call('GET',self.path)))
        out={};seen=set();params=dict(prefix=self.prefix,maxResults=500,fields='nextPageToken,items(name,size,generation,md5Hash)')
        while True:
            data=json.loads(self.call('GET',self.path+'/o?'+urlencode(params)))
            for obj in data.get('items',[]):
                name=obj['name'];check(name.startswith(self.prefix) and name not in out)
                check(0<int(obj['size'])<=sync35.LIMIT+68 and str(obj['generation']).isdigit())
                out[name]=obj
                check(len(out)<=100000)
            token=data.get('nextPageToken')
            if not token:break
            check(type(token)is str and token not in seen and len(token)<2048)
            seen.add(token);params['pageToken']=token
        return out
    def path_for(self,suffix):
        check(re.fullmatch(WEEK+'/(?:cg38\\.id|[a-f0-9]{64}\\.enc|'+MANIFEST+')',suffix))
        return self.prefix+suffix
    def create(self,suffix,raw):
        name=self.path_for(suffix)
        params=urlencode(dict(name=name,uploadType='media',ifGenerationMatch='0',fields='name,size,generation,md5Hash'))
        obj=json.loads(self.call('POST','/upload'+self.path+'/o?'+params,raw))
        check(obj['name']==name and int(obj['size'])==len(raw) and hmac.compare_digest(obj['md5Hash'],md5(raw)))
        check(str(obj['generation']).isdigit())
        return obj
    def download(self,suffix,limit):
        name=self.path_for(suffix)
        self.charge('egress',limit)
        return self.call('GET',self.path+'/o/'+quote(name,safe='')+'?alt=media',limit=limit)

def material(local,item):
    """Enumerate only the authenticated objects in the manifest, never arbitrary folder contents."""
    root=Path(local['root']);marker=root/'cg38.id';key=bytes.fromhex(local['key'])
    store.verify_root(root,key,local['salt'])
    identity=store.read(marker,256)
    check(identity[:32].hex()==local['salt'] and sync35.unseal(identity[32:],key)==b'cg38-backup-v1')
    path=Path(item['location'])
    check(path.parent.parent==root and path.parent.name==item['generation'] and re.fullmatch(MANIFEST,path.name))
    folder=store.path_ok(path.parent,True)
    key=store.generation_key(key,folder.name)
    blob=store.read(path,sync35.LIMIT+68)
    check(hmac.compare_digest(sync35.sha(blob),item['sha']))
    doc,_=store.inspect(folder,key,blob,path.name)
    digests={digest for entry in doc['entries']for kind in ('raw','portable')
             for digest in entry.get(kind,{}).get('objects',[])}
    entries=[(folder.name+'/cg38.id',marker,sync35.sha(identity),len(identity))]
    for digest in sorted(digests):
        obj=store.object_path(folder,key,digest)
        raw=store.read(obj,MB+4096)
        sync35.unseal(raw,key)
        entries.append((folder.name+'/'+obj.name,obj,sync35.sha(raw),len(raw)))
    entries.append((folder.name+'/'+path.name,path,item['sha'],len(blob)))
    return entries
def replicate(cloud,local,item):
    entries=material(local,item)
    inventory=cloud.list()
    current=sum(int(obj['size'])for obj in inventory.values())
    required=sum(size for suffix,p,sha,size in entries if cloud.path_for(suffix)not in inventory)
    if (current+required)*10>cloud.cfg['storage']*9:raise Budget()
    uploaded=added=0
    # Publish the manifest last so an interrupted transfer has no false completion receipt.
    for suffix,p,sha,size in entries:
        name=cloud.path_for(suffix)
        raw=store.read(p,sync35.LIMIT+68 if suffix.endswith('.cg38')else MB+4096)
        check(hmac.compare_digest(sync35.sha(raw),sha) and size==len(raw))
        if name in inventory:
            check(int(inventory[name]['size'])==len(raw) and hmac.compare_digest(inventory[name]['md5Hash'],md5(raw)))
            continue
        inventory[name]=cloud.create(suffix,raw)
        uploaded+=1;added+=len(raw)
    check(added==required)
    manifest_suffix=entries[-1][0]
    blob=cloud.download(manifest_suffix,entries[-1][3])
    check(hmac.compare_digest(sync35.sha(blob),item['sha']))
    return dict(state='Cloud object checks and manifest readback passed',verified_at=time.time(),
         sha=item['sha'],location=cloud.url+manifest_suffix,uploaded=uploaded,added=added,
         bytes=current+added,objects=len(inventory),retention_days=cloud.cfg['retention_days'])
def retrieve(cloud,suffix,pin,phrase,dest):
    """Reconstruct an independent local directory for normal recovery, including its key salt."""
    check(cloud.restore and re.fullmatch(WEEK+'/'+MANIFEST,suffix) and re.fullmatch('[a-f0-9]{64}',pin))
    dest=store.outside(Path(dest));check(not any(dest.iterdir()))
    week,name=suffix.split('/')
    marker=cloud.download(week+'/cg38.id',256)
    secret=store.derive(phrase,marker[:32])
    check(sync35.unseal(marker[32:],secret)==b'cg38-backup-v1')
    key=store.generation_key(secret,week)
    manifest=cloud.download(suffix,sync35.LIMIT+68)
    check(hmac.compare_digest(sync35.sha(manifest),pin))
    doc=json.loads(sync35.unseal(manifest,key))
    check(doc['generation']==week and doc['name']==name and doc['version']==1)
    digests={digest for entry in doc['entries']for kind in ('raw','portable')
             for digest in entry.get(kind,{}).get('objects',[])}
    check(len(digests)<=100000 and shutil.disk_usage(dest).free>(len(digests)+512)*MB)
    store.publish(dest/'cg38.id',marker)
    folder=dest/week
    folder.mkdir()
    for digest in sorted(digests):
        p=store.object_path(folder,key,digest)
        value=cloud.download(week+'/'+p.name,MB+4096)
        store.publish(p,value)
        store.object_data(folder,key,digest)
    store.inspect(folder,key,manifest,name)
    store.publish(folder/name,manifest)
    return folder/name

def report(local,state):
    try:
        cfg=store.config(CFG)
        if not cfg:return dict(state='No authorized Firebase configuration',enabled=False,configured=False,remote_confirmed=False)
        meter=store.config(STATUS)
        valid=cfg.get('root_salt')==local.get('salt')
        dest=destination(cfg['bucket'],cfg['prefix'])
        current=valid and meter.get('destination')==dest
        usage=[v for day,v in meter.get('usage',{}).items()if int(day)>=int(time.time()//DAY)-31]
        d=dict(configured=True,enabled=valid and bool(cfg['enabled'] and local.get('enabled')),
               state=meter.get('state','Awaiting upload')if valid else 'Re-authorize for this backup folder',
               destination=dest,retention_days=cfg['retention_days'],storage_inr_month=0,
               estimate_basis='Owner-authorized included capacity only. No billing query.',
               usage_calls=sum(v.get('calls',0)for v in usage),usage_egress=sum(v.get('egress',0)for v in usage),
               remote_confirmed=bool(current and meter.get('sha') and meter['sha']==state.get('sha')
                                    and meter['verified_at']>=time.time()-cfg['retention_days']*DAY))
        if current:
            d.update({k:meter.get(k)for k in ('location','verified_at','sha','bytes','next','objects','added','uploaded','attempt')})
        return d
    except Exception:return dict(state='Cloud settings unavailable',remote_confirmed=False,enabled=False)
def tick(local,item):
    """Caller owns the off-site lock. Remote retries cannot invalidate a good local backup."""
    try:
        conf=store.config(CFG)
        if not conf.get('enabled')or not local.get('enabled')or not item.get('sha'):return
        if conf.get('root_salt')!=local.get('salt')or time.time()-item['at']>=7*DAY:return
        state=store.config(STATUS)
        check(state['destination']==destination(conf['bucket'],conf['prefix']))
        if state.get('sha')==item['sha']or time.time()<state.get('next',0):return
        state.update(attempt=time.time(),state='Uploading encrypted backup',next=time.time()+900)
        store.save(STATUS,state)
        try:
            result=replicate(Bucket(conf,state),local,item)
            state.update(result,failures=0,next=0)
        except Exception as exc:
            n=min(state.get('failures',0)+1,6)
            state.update(state='Retry · '+type(exc).__name__,failures=n,next=time.time()+min(21600,900*2**(n-1)))
        store.save(STATUS,state)
    except Exception:return
def allocation():
    print('Use only existing included capacity. A 10% reserve applies. No billing or policy changes.')
    calls=int(input('Included Google Storage requests allocated to this device > '))
    egress=int(input('Included download MiB allocated to this device > '))
    check(1<=calls<=10**8 and 1<=egress<=10**7)
    return dict(calls=calls,egress=egress*MB)
def cli(choice):
    from getpass import getpass
    if choice=='9':
        with store.lock():
            cfg=store.config(CFG);check(cfg)
            store.save(CFG,dict(cfg,enabled=False))
        print('Firebase disabled. Local backup schedule unchanged.')
        return
    check(choice in ('7','8'))
    print('Use a private, least-privilege service-account JSON file outside this app and source control.')
    if choice=='7':
        local=store.config()
        check(local.get('enabled'),'First configure the encrypted backup folder.')
        bucket=input('Authorized Firebase bucket name only > ').strip()
        prefix=input('Dedicated prefix like crease-laptop/ > ').strip()
        url=destination(bucket,prefix)
        retention=int(input('Restore window in days (7 to 90) > '))
        check(7<=retention<=90)
        print('Requires enforced private IAM, STANDARD class and prefix lifecycle deletion age',retention+7,'days.')
        storage=int(input('Included storage MiB allocated to this dedicated prefix > '))
        check(1<=storage<=10**7)
    else:
        url=input('Full gs:// location of the .cg38 manifest > ').strip()
        found=re.fullmatch('gs://('+BUCKET+')/('+ROOT+')('+WEEK+'/'+MANIFEST+')',url)
        check(found)
        bucket,prefix,suffix=found.groups()
        dest=input('Dedicated empty local folder > ').strip().strip('"')
        pin=input('Independent SHA-256 of the manifest > ').strip().lower()
    cfg=allocation()
    cfg.update(bucket=bucket,prefix=prefix,key=credential(getpass('Absolute service-account JSON file path > ').strip().strip('"')))
    print('Destination',url)
    check(input('Confirm permissions, included capacity and data residency. Type AUTHORIZED > ')=='AUTHORIZED')
    if choice=='7':
        with store.lock():
            check(store.config()==local)
            prior=store.config(STATUS)
            store.save(STATUS,dict(destination=url,usage=prior.get('usage',{})))
            store.save(CFG,dict(cfg,enabled=True,retention_days=retention,storage=storage*MB,root_salt=local['salt']))
        print('Scheduled. Check option 5 for cloud verification and retain the location and hash independently.')
    else:
        phrase=getpass('Recovery phrase > ')
        path=retrieve(Bucket(cfg,{},True),suffix,pin,phrase,dest)
        result=store.recover(path,phrase,pin)
        print('Cloud restore verified for',result['files'],'files. Option 3 on a fresh matching release can restore',path)
