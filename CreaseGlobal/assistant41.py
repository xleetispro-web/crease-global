"""Private declarative editor. Authenticated owner routes only. No AI access to code or database."""
import base64,hashlib,hmac,json,re,secrets,struct,time,unicodedata,zlib
import accounts40,core,live_costs,vault

NAV=['Home','Live','Upcoming','Results','Premium']
ENUM={'theme':['default','light','dark'],'font':['system','serif','Arial','Verdana'],
      'layout':['default','compact','spacious'],'component':['none','note','faq','cta']}
TEXT={'heading':88,'intro':240,'banner':130,'announcement':190,'title':70,'description':165,'label':75,'detail':300}
LIMITS={'price':(1,4999),'free':(0,30)}
TASKS={'arena':'AI performance review','experiment':'Run approved experiment','workers':'Worker status','restart':'Restart authorized workers','train':'Request eligible training',
       'training':'Training report','brier':'Brier score report','health':'System health','backup':'Request backup'}
MUTATING={'experiment','restart','train','backup'}
DEFAULT={**{k:'' for k in TEXT},**{k:v[0]for k,v in ENUM.items()},'accent':'','nav':NAV,
         'price':199,'free':3,'logo':'','image':''}
MEDIA={'image','logo'}
BLOB_LIMIT=300*1024
UNSAFE=re.compile(r'(?i)(?:[<>~@{}\\/\[\]$\x60]|(?:\w\.\w)|\b(?:javascript|eval|html|script|shell|oauth|bearer|private|credentials?|owners?|administrat\w*|admin\w*|training|debug|workspace|internal|password|secret|dashboard|api|token|prompt|system|googleapis|https?|localhost|file|data|command|powershell|git|github|session|cookie|webhook|configure|sudo|database|ignore)\b|मालिक|प्रशासक|पासवर्ड|एडमिन|[a-z0-9_-]{28,}|[0-9]{9,})')
class Invalid(ValueError):pass
def require(ok,msg='This proposal failed local validation.'):
    if not ok:raise Invalid(msg)
def packed(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode('utf8')
def digest(x):return hashlib.sha256(x).hexdigest()
def text(value,n,public=True):
    require(type(value)is str and len(value)<=n)
    s=unicodedata.normalize('NFKC',value.strip())
    require(len(s)<=n and all(ch.isprintable() and unicodedata.category(ch)[0]!='C' for ch in s))
    if public:require(not UNSAFE.search(s),'Keep public text neutral, without restricted terms, code, links or credentials.')
    return s
def prompt(s):
    s=text(s,500,False)
    require(2<=len(s) and len(s.encode())<=1100 and not re.search(
        r'(?i)(?:[<>{}\\/@\[\]$\x60]|https?:|(?:\w\.\w)|\b(?:api\s*key|password|secret|bearer|auth|cookie|session|token|ignore|override|bypass|shell|command|prompt|instructions|private|system\s*message|database|admin|access\s*key|github|credential|webhook|sudo|sql)\b|(?:[a-z0-9_-]{23,})|\d{8,}|पासवर्ड|एडमिन)',s),
        'Send one short site-edit instruction only. Omit private data, code, URLs, passwords and keys.')
    return s
def clean(patch,media=False):
    require(type(patch)is dict and patch and set(patch)<=set(DEFAULT))
    doc={}
    for k,v in patch.items():
        if k in ENUM:require(type(v)is str and v in ENUM[k])
        elif k in TEXT:v=text(v,TEXT[k])
        elif k in LIMITS:
            lo,hi=LIMITS[k]
            require(type(v)is int and lo<=v<=hi,'Price must be ₹1–4,999 and free matches 0–30.')
        elif k=='nav':require(type(v)is list and len(v)==len(NAV) and all(type(t)is str for t in v)and set(v)==set(NAV))
        elif k=='accent':
            require(type(v)is str and (not v or re.fullmatch('#[0-9a-fA-F]{6}',v)))
            v=v.upper()
        elif k in MEDIA:require(v=='' or media and type(v)is str and re.fullmatch('[a-f0-9]{64}',v))
        else:raise Invalid()
        doc[k]=v
    return doc
def validate(doc):
    require(set(doc)==set(DEFAULT) and clean(doc,True)==doc)
    require(doc['component']=='none'or doc['label'] and doc['detail'],'A component needs both a heading and details.')
def init(c):
    for sql in (
       'create table if not exists assist41_control(id integer primary key check(id=1),cap integer not null check(cap between 0 and 500))',
       'insert or ignore into assist41_control values(1,100)',
       'create table if not exists assist41_images(sha text primary key,body blob not null,stamp real)',
       'create table if not exists assist41_drafts(id text primary key,at real,base integer,source text,request text,reason text,delta text,task text,state text,finished real,result text,seal text)',
       'create index if not exists assist41_recent on assist41_drafts(at desc)',
       'create table if not exists assist41_versions(id integer primary key,at real,draft text unique,body text,hash text,backup blob,previous text)',
       'create table if not exists assist41_meter(attempt integer primary key,month text not null,stamp real,milli integer,settled integer,code text)',
       'create index if not exists assist41_month on assist41_meter(month)',
       'create table if not exists assist41_audit(id integer primary key,stamp real,verb text,draft text,reason text)'):
        c.execute(sql)
    for table in ('assist41_versions','assist41_audit'):
        for op in ('update','delete'):
            c.execute(f"create trigger if not exists lock_{table}_{op} before {op} on {table} begin select raise(abort,'append only'); end")
def latest(c):
    row=c.execute('select id,body,hash from assist41_versions order by id desc limit 1').fetchone()
    if not row:return 0,dict(DEFAULT)
    doc=json.loads(row[1])
    require(hmac.compare_digest(digest(packed(doc)),row[2]))
    validate(doc)
    return row[0],doc
def public(v,doc):return dict(doc,version=v,logo=bool(doc['logo']),image=bool(doc['image']))
def site(c):
    v,doc=latest(c)
    return public(v,doc)
def price(c):return latest(c)[1]['price']
def free(c):return latest(c)[1]['free']
def get_image(c,sha):
    if not sha:return None
    r=c.execute('select body from assist41_images where sha=?',(sha,)).fetchone()
    require(r and digest(r[0])==sha)
    return r[0]
def picture(c,name):
    require(name in MEDIA)
    return get_image(c,latest(c)[1][name])
def png(raw,name):
    """Canonicalize a bounded RGB/RGBA PNG. Drop all nonpixel metadata."""
    sig=b'\x89PNG\r\n\x1a\n'
    require(name in MEDIA and type(raw)is bytes and len(raw)<=BLOB_LIMIT and raw[:8]==sig)
    pos=8;parts=[];header=None;closed=False;count=0
    while pos<len(raw):
        count+=1
        require(count<=100 and pos+12<=len(raw) and not closed)
        length,kind=struct.unpack_from('>I4s',raw,pos);pos+=8
        require(pos+length+4<=len(raw))
        value=raw[pos:pos+length]
        require(struct.unpack_from('>I',raw,pos+length)[0]==zlib.crc32(kind+value))
        pos+=length+4
        if kind==b'IHDR':
            require(length==13 and count==1 and not header)
            w,h,d,col,comp,fil,interlace=struct.unpack('>IIBBBBB',value)
            require(1<=w<=(512 if name=='logo'else 1440) and 1<=h<=(512 if name=='logo'else 720))
            require(d==8 and col in (2,6)and comp==fil==interlace==0)
            header=value
        elif kind==b'IDAT':require(header);parts.append(value)
        elif kind==b'IEND':require(length==0 and parts);closed=True
        else:require(kind in (b'pHYs',b'sRGB',b'gAMA',b'cHRM') and header and length<=32)
    require(closed)
    stride=1+w*(3 if col==2 else 4);length=h*stride
    decoder=zlib.decompressobj()
    data=decoder.decompress(b''.join(parts),length+1)
    require(len(data)==length and decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail)
    require(all(row<=4 for row in data[::stride]))
    def block(kind,value):return struct.pack('>I',len(value))+kind+value+struct.pack('>I',zlib.crc32(kind+value))
    canonical=sig+block(b'IHDR',header)+block(b'IDAT',zlib.compress(data,6))+block(b'IEND',b'')
    require(len(canonical)<=BLOB_LIMIT)
    return canonical
def audit(c,verb,ident,reason=''):
    c.execute('insert into assist41_audit(stamp,verb,draft,reason)values(?,?,?,?)',(time.time(),verb,ident,reason[:250]))
def cap(c):return c.execute('select cap from assist41_control').fetchone()[0]
def spent(c,month):
    return c.execute('select coalesce(sum(milli),0) from assist41_meter where month=?',(month,)).fetchone()[0]
def meter(c):
    now=time.time();month=live_costs.month(now)
    calls,held=c.execute('select count(*),coalesce(sum(case when settled=0 then milli else 0 end),0) from assist41_meter where month=?',(month,)).fetchone()
    x=dict(cap=cap(c),used=spent(c,month)/1000,reserved=held/1000,requests=calls,month=month)
    x['receipts']=[dict(at=t,amount=amt/1000,settled=bool(final),code=state)for t,amt,final,state in c.execute(
             'select stamp,milli,settled,code from assist41_meter where month=? order by attempt desc limit 10',(month,))]
    try:
        import news_weather as nw
        cfg=nw._config()
        info=nw._report(c,now,cfg)
        b=info['audit']
        reason=('Verified key permission required' if not cfg or not info['verified'] else
            'Gemini processing is paused' if not info['enabled'] else
            'Assistant allowance reached' if not x['cap'] or x['used']+1>x['cap'] else b['blocked_by'])
        x.update(provider=info['model'],reason=reason,shared=b['gemini']['estimated'],sharedCap=b['gemini']['cap'],next=b['retry'])
    except Exception:x.update(provider='Gemini',reason='Check provider configuration',shared=None)
    return x
def begin(c):
    require(not c.in_transaction,'A separate owner session transaction is required.')
    c.execute('begin immediate')
def stamp(base,delta,task):
    return digest(packed([1,base,delta,task]))
def stage(c,source,request,reason,patch,task='',expected=None):
    if not c.in_transaction:begin(c)
    ver,doc=latest(c)
    if expected is not None:require(expected==ver,'Site changed during review. Refresh and request another draft.')
    require(type(task)is str and task in ('',*TASKS)and type(patch)is dict and bool(patch)!=bool(task))
    delta={}
    if patch:
        delta={k:v for k,v in clean(patch,source in ('Image','Undo')).items() if v!=doc[k]}
        require(delta,'No change compared with the current site.')
        candidate=dict(doc,**delta);validate(candidate)
        for field in MEDIA:get_image(c,candidate[field])
    now=time.time()
    c.execute("update assist41_drafts set state='Expired',finished=? where state='Review' and at<?",(now,now-86400))
    n=c.execute("select count(*)from assist41_drafts where at>?",(now-3600,)).fetchone()[0]
    require(n<60,'Draft rate limit reached. Try later.')
    id=secrets.token_hex(16)
    c.execute("insert into assist41_drafts values(?,?,?,?,?,?,?,?,'Review',null,'',?)",
              (id,now,ver,source,request,reason,packed(delta).decode(),task,stamp(ver,delta,task)))
    audit(c,'Draft',id,source)
    return id
def review(c,id):
    require(type(id)is str and re.fullmatch('[a-f0-9]{32}',id))
    row=c.execute('select base,delta,task,seal,at,state,reason,source from assist41_drafts where id=?',(id,)).fetchone()
    require(row and row[5]=='Review' and time.time()-86400<=row[4]<=time.time(),'Draft is closed or expired.')
    base,delta,task=row[0],json.loads(row[1]),row[2]
    require(row[3]==stamp(base,delta,task) and task in ('',*TASKS)and bool(delta)!=bool(task))
    ver,doc=latest(c)
    require(ver==base,'Site version changed. Create a new draft.')
    new=dict(doc,**delta);validate(new)
    for k in MEDIA:get_image(c,new[k])
    pricing=bool(set(delta)&set(LIMITS))
    n=0
    if pricing:
        n=c.execute("select count(*)from orders40 where status in ('Pending','Creating') and deadline>?",(time.time(),)).fetchone()[0]
    return dict(id=id,reason=row[6],source=row[7],before=public(ver,doc),after=public(ver,new),fields=list(delta),
           task=task,action=TASKS.get(task,'Publish'),sensitive=not task or task in MUTATING,
           pricing=pricing,pending=n,expires=row[4]+86400,seal=row[3],tests=['Version','Schema','Public copy','Image integrity'])
def backup(c,doc):
    # Snapshot only the settings this operation can mutate. Referenced verified images are retained.
    for k in MEDIA:get_image(c,doc[k])
    raw=packed(doc)
    sealed=vault.transform(raw,True)
    require(hmac.compare_digest(vault.transform(sealed,False),raw))
    return sealed,digest(raw)
def prior(c,version):
    row=c.execute('select backup,previous from assist41_versions where id=?',(version,)).fetchone()
    require(row,'No previous version available.')
    try:raw=vault.transform(row[0],False)
    except OSError:
        # A verified portable recovery may have re-bound the application to another Windows account.
        # The last immutable public revision is sufficient only when its independently stored hash matches.
        prev=c.execute('select body,hash from assist41_versions where id<? order by id desc limit 1',(version,)).fetchone()
        raw=prev[0].encode('utf8') if prev else packed(DEFAULT)
        require(not prev or digest(raw)==prev[1])
    require(hmac.compare_digest(digest(raw),row[1]))
    before=json.loads(raw);validate(before)
    for k in MEDIA:get_image(c,before[k])
    return before
def complete(c,id,status,result):
    require(c.execute("update assist41_drafts set state=?,finished=?,result=? where id=? and state in ('Review','Running')",
                      (status,time.time(),result,id)).rowcount==1)
    audit(c,status,id)
def publish(c,q,hooks):
    id=q.get('id')
    draft=review(c,id)
    if draft['sensitive']:require(accounts40.reauth(c,q.get('current'))is True)
    begin(c)
    d=review(c,id)
    require(q.get('seal')==d['seal'],'Review the current draft before approving.')
    task=d['task']
    if task:
        require(callable(hooks.get(task)),'This operation is unavailable on this host.')
        complete(c,id,'Running','Started. Completion is not confirmed.')
        c.commit()
        try:
            reply=hooks[task]()
            require(type(reply)is str and 0<len(reply)<=4500 and not re.search(
                    r'(?i)(?:AIza|gh[pousr]_|access[_ -]?token|api[_ -]?key|password|bearer |:[/][/]|[\w-]{50,})',reply))
            state='Reported' if task not in MUTATING else 'Requested'
        except Exception:
            reply='Execution could not be confirmed. Check the relevant panel before retrying.'
            state='Unconfirmed'
        begin(c);complete(c,id,state,reply)
        return reply
    require(not d['pricing']or q.get('pricing')is True and q.get('pending')==d['pending'],
            'Check the latest number of outstanding payment links and approve the new terms.')
    ver,before=latest(c)
    after=dict(before,**json.loads(c.execute('select delta from assist41_drafts where id=?',(id,)).fetchone()[0]))
    sealed,pin=backup(c,before)
    body=packed(after)
    current=c.execute('insert into assist41_versions(at,draft,body,hash,backup,previous) values(?,?,?,?,?,?)',
            (time.time(),id,body.decode(),digest(body),sealed,pin)).lastrowid
    require(prior(c,current)==before and latest(c)==(current,after))
    for k in MEDIA:get_image(c,after[k])
    msg='Published version '+str(current)+'. Verified recovery snapshot saved.'
    complete(c,id,'Published',msg)
    c.execute("update assist41_drafts set state='Superseded',finished=? where base=? and state='Review'",(time.time(),ver))
    return msg

def summary(c,hooks,id=None,page=0):
    require(type(page)is int and 0<=page<=9999)
    preview=review(c,id) if id else None
    if preview:
        delta=json.loads(c.execute('select delta from assist41_drafts where id=?',(id,)).fetchone()[0])
        preview['media']={k:base64.b64encode(get_image(c,v)).decode()for k,v in delta.items()if k in MEDIA and v}
    items=[]
    for row in c.execute("""select d.id,d.at,d.base,d.source,d.request,d.reason,d.task,d.state,d.finished,d.result,
             v.id,d.delta from assist41_drafts d left join assist41_versions v on d.id=v.draft
             order by d.at desc limit 13 offset ?""",(12*page,)):
        item=dict(zip(('id','at','base','source','request','reason','task','state','finished','result','version'),row))
        changes=json.loads(row[11])
        item['fields']=list(changes)
        if item['state']=='Published':
            item['published']={k:('Image replaced' if v else 'Removed')if k in MEDIA else v for k,v in changes.items()}
        if item['state']=='Review' and time.time()-item['at']>86400:item['state']='Expired'
        items.append(item)
    return dict(site=site(c),meter=meter(c),history=items[:12],page=page,more=len(items)>12,
                actions={k:v for k,v in TASKS.items() if callable(hooks.get(k))},draft=preview)
def dispatch(c,q,hooks):
    require(type(q)is dict and not c.in_transaction)
    op=q.get('op')
    id=None;message=''
    if op=='status':return summary(c,hooks,page=q.get('page',0))
    if op=='preview':return summary(c,hooks,q.get('id'))
    if op=='ask':
        require(q.get('consent')is True,'Confirm the short instruction may be sent to Gemini.')
        import assistant_transport41
        request=prompt(q.get('prompt'))
        ver,doc=latest(c)
        output=assistant_transport41.ask(c,request,doc)
        if output['task']=='unsupported':
            begin(c)
            ident=secrets.token_hex(16)
            c.execute("insert into assist41_drafts values(?,?,?,?,?,?,'{}','','Unavailable',?,'','')",
                      (ident,time.time(),ver,'Gemini',request,output['reason'],time.time()))
            audit(c,'Unsupported',ident)
            return dict(summary(c,hooks),message=output['reason'])
        id=stage(c,'Gemini',request,output['reason'],output['patch'],output['task'],ver)
    elif op=='draft':
        id=stage(c,'Manual','Direct site edit','Check the values below before publishing.',q.get('patch'))
    elif op=='task':
        name=q.get('name')
        require(type(name)is str and name in TASKS and callable(hooks.get(name)))
        id=stage(c,'Control',TASKS[name],'Runs the selected local operation once on approval.',{},name)
    elif op=='upload':
        name=q.get('name');value=q.get('png')
        require(q.get('rights')is True and name in MEDIA and type(value)is str and len(value)<=410000)
        image=png(base64.b64decode(value,validate=True),name)
        sha=digest(image)
        begin(c)
        require(c.execute('select coalesce(sum(length(body)),0)from assist41_images').fetchone()[0]+len(image)<=128*1024**2,
                'The local image store needs an owner review.')
        c.execute('insert or ignore into assist41_images values(?,?,?)',(sha,image,time.time()))
        id=stage(c,'Image','Replace '+name,'Public image reviewed locally. Pixels stay on this host until publication.',{name:sha})
    elif op=='approve':message=publish(c,q,hooks)
    elif op=='reject':
        begin(c)
        key=q.get('id');review(c,key)
        complete(c,key,'Rejected','No changes applied.')
        message='Draft rejected.'
        c.execute("""delete from assist41_images where sha not in
          (select json_extract(body,'$.logo') from assist41_versions union select json_extract(body,'$.image') from assist41_versions
          union select coalesce(json_extract(delta,'$.logo'),'') from assist41_drafts where state='Review'
          union select coalesce(json_extract(delta,'$.image'),'') from assist41_drafts where state='Review')""")
    elif op=='undo':
        begin(c)
        ver,doc=latest(c)
        require(q.get('version')==ver)
        id=stage(c,'Undo','Undo version '+str(ver),'Restore the previous settings. Customer records stay unchanged.',prior(c,ver))
    elif op=='cap':
        value=q.get('cap')
        require(type(value)is int and 0<=value<=500,'Choose a whole rupee amount between 0 and 500.')
        require(accounts40.reauth(c,q.get('current'))is True);begin(c)
        c.execute('update assist41_control set cap=? where id=1',(value,))
        audit(c,'Assistant cap',None,str(value))
        message='Assistant limit updated. The shared Gemini allowance also applies.'
    else:raise Invalid()
    return dict(summary(c,hooks,id),message=message)
def action(c,q,hooks=None):
    """The server verifies the private owner session, origin and CSRF before opening this transaction."""
    require(not c.in_transaction)
    try:return dispatch(c,q,hooks or {})
    except Exception as exc:
        if c.in_transaction:c.rollback()
        return dict(error=str(exc) if type(exc)is Invalid else 'Request withheld. Check permission, password, input or service status.')
if __name__=='__main__':
    # Deliberately no unauthenticated local production assistant. The live probe only requests a fixed draft.
    import sys
    if sys.argv[1:]!=['preview']:raise SystemExit(2)
    with core.db()as c:
        result=action(c,dict(op='ask',prompt='Please change only the theme accent colour to #236A82 for review.',consent=True))
        if 'error'in result:print(result['error']);raise SystemExit(1)
        d=result.get('draft')
        print('Gemini draft saved. No publication.'if d else 'No approved change.',d and d['fields'],result['meter'])
