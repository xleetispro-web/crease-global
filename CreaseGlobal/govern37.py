"""Vote logging, independent research qualification and authenticated laptop/server handoff."""
import time,math,sqlite3,json,datetime as dt,collections as co
from contextlib import closing
import core,memory37 as m,learn37 as l,features29 as f,evolution35 as ev,archive29 as ar
import research34 as r,loop29,six29 as sx,sync35 as sync,vault
from memory37 import check,event
def unpack(row):
    check(row and row['phase']=='complete' and ar.digest(row['model'])==row['hash'],'Model integrity')
    t=ar.unpack(row['model'])
    check(t['schema']==l.REV and t['group']==row['g'])
    return t
def vote(t,version,trained,day,balls,s,obs,site,state,player,venue,weather,words,comp,location):
    base=sx.cached(core.DATA,t['base'])[0]
    if base['group']!=t['group'] or base['through']>l.BASE or obs[1]not in base['dist'] or day<=t['cut']:return
    q=sx.adjust(sx.raw(base,obs,s,site)[0],base['coeff'])
    p=l.Prefix()
    for b in balls:p.add(b)
    x=p.vector(s,player,venue,weather,words)
    fields=dict(l.features_for((s.i,len(balls)+1,obs[1],s.pair[0],s.pair[2],x,q,0),dict(comp=comp,site=location)))
    x+=[int(fields.get(k)==v)for (k,v),_,_ in t['targets']]
    values,w,blend=ev.infer(t,obs[1],x,q)
    v=dict(version=version,trained=trained,cut=t['cut'],day=day,built=time.time(),weight=0,state=state,p=values,
           weights=w,blend=blend,control=q,source=t['base'],group=t['group'])
    check(r.valid(v,state,v['built']))
    import engine_rules
    v['_raw']=[engine_rules.logit(b)+math.sumprod(x,w) for b,w in zip(q,t['beta'],strict=True)]
    v['_vector']=x[:29]
    return v
def shadow(g,match,balls,s,site,obs,state,now):
    day=match['date'];location=m.ground(match.get('venue'));comp=match.get('competition')
    if (core.DATA/'server35.flag').exists():
        pkg=staged(g,now)
        if not pkg or day<=pkg['through']:return
        data=vote(pkg['model'],pkg['id'],pkg['stamp'],day,balls,s,obs,site,state,
              lambda p:pkg['players'].get(p,[0.]*8),pkg['grounds'].get(location,[0.,0.]),None,co.Counter(),comp,location)
        if data:
            data.pop('_raw',None);data.pop('_vector',None)
        return data
    if not (core.DATA/'memory37.db').is_file() or not (core.DATA/'six29.db').is_file():return
    with closing(ar.connect(core.DATA,True))as db:
        if ar.read(db,'blocked')or not (ar.read(db,'progress')or{}).get('complete'):return
    with closing(m.open_db(True))as c:
        c.execute('pragma busy_timeout=50');c.execute('begin')
        if m.state(c,'pending',1) or c.execute("select 1 from pending where src in (?,?)",('task:'+g,'task:archive')).fetchone():return
        row=c.execute("""select * from runs where g=? and phase='complete'
              and not exists(select 1 from watch37 w where w.id=runs.id and w.verdict='Rollback')
              order by updated desc limit 1""",(g,)).fetchone()
        if not row or row['updated']>now:return
        cursor=json.loads(row['trigger'])['revision']
        if c.execute('''select 1 from revisions r join books b on b.id=r.before
           where r.id>? and b.g=? and b.end<=? limit 1''',(cursor,g,day)).fetchone():return
        t=unpack(row)
        if day<=t['cut']:return
        venue,met=l.contextual(c,g,day,location)
        data=vote(t,row['id'],row['updated'],day,balls,s,obs,site,state,lambda pid:l.prior(c,g,day,pid),venue,
            met,l.commentary(c,day),comp,location)
        if data:
            # End the read transaction before the cold-start path enqueues a
            # format on another connection to the same rollback-mode database.
            c.rollback()
            try:
                import live38
                item=live38.shadow(g,day,s,obs,match,balls,t,data,state,now)
                if item:data['temporal38']=item
            except Exception as exc:data['held38']=type(exc).__name__
            finally:data.pop('_raw',None);data.pop('_vector',None)
        return data
def govern(arms,token,now):
    if not (core.DATA/'memory37.db').exists():return
    with closing(m.open_db())as c,c:
        for ver,values in arms.items():
            row=c.execute("select * from runs where id=? and phase='complete'",(ver,)).fetchone()
            if not row or row['decision']!='Await independent live evidence':continue
            t=unpack(row);g=row['g'];last=c.execute("select * from champions where g=?",(g,)).fetchone()
            if last and last['scope']!=token:continue
            prior=c.execute('select verdict from watch37 where id=?',(ver,)).fetchone()
            if prior and prior[0]=='Rollback':continue
            watch=bool(last and last['id']==ver)
            cut=dt.datetime.fromtimestamp(last['stamp']if watch else row['updated'],dt.timezone.utc).date().isoformat()
            test=[v for v in values if v[0]>max(t['cut'],cut)]
            result=loop29.decision(test,watch);action=result['action']
            if test:
                result['bias']=[abs(math.fsum(v[i]-v[5] for v in test)/len(test)) for i in (2,3)]
            if action=='Promote research model' and not last:
                c.execute('insert into champions values(?,?,null,?,?)',(g,ver,now,token))
                event(c,'qualified',ver,scope='independent research only')
            elif action=='Rollback' and watch:
                c.execute('delete from champions where g=?',(g,))
                event(c,'rollback',ver,scope='independent research only')
            else:
                if last and not watch:action='Retain incumbent'
                if watch:continue
            c.execute('insert or replace into watch37 values(?,?,?,?,?)',(ver,g,now,action,json.dumps(result)))
def validate(pkg):
    check(pkg['schema']==l.REV and pkg['proof']['action']=='Promote research model')
    check(all(k in pkg['proof']for k in ('bias','n','games','dates','bands')))
    proof=pkg['proof']
    check(proof['n']>=1500 and proof['games']>=75 and proof['dates']>=30 and len(proof['bands'])==4)
    check(all(math.isfinite(lo) and lo<=hi<0 for lo,hi in proof['bands']) and proof['bias'][0]<=proof['bias'][1])
    t=pkg['model']
    check(t['group']==pkg['group']and t['schema']==l.REV and m.ident(t)==pkg['modelDigest'])
    check(len(t['beta'])==len(t['weights']['all'])==len(t['choice'])==6)
    check(pkg['through']>=t['cut'] and len(pkg['players'])<=200000 and len(pkg['grounds'])<=50000)
    for table,width in ((pkg['players'],8),(pkg['grounds'],2)):
        check(all(len(row)==width and all(type(x) in (float,int)and math.isfinite(x)for x in row) for row in table.values()))
    p,w,z=ev.infer(t,'probe',[0.]*(29+len(t['targets'])),[.04]*6)
    check(len(p)==6 and all(0<u<1 for u in p) and all(0<=u<=1 for u in w) and abs(sum(w)-1)<1e-9 and 0<z<1)
def exchange(cfg,permission):
    if not cfg.get('transfer')or not permission:return 'Unpaired or no active independent grant'
    now=time.time()
    if cfg['role']=='Laptop':
        if not (core.DATA/'memory37.db').is_file():return 'No memory'
        out={}
        with closing(m.open_db(True))as c:
            for row in c.execute("""select r.*,w.record from runs r join champions q on r.id=q.id join watch37 w on r.id=w.id
                 where q.scope=? and w.verdict='Promote research model'""",(permission,)):
                t=unpack(row);g=t['group']
                # No owner, time-limited or private-weather-trained artifacts may cross this channel.
                if json.loads(row['report'])['support'].get('weather') or any(any(w[27:29])for w in t['beta']):continue
                day=dt.datetime.now(dt.timezone.utc).date().isoformat()
                pids={k[0]for k in c.execute("select distinct pid from people p join books b on b.id=p.id where b.g=? and b.provider='Cricsheet'",(g,))}
                sites={k[0]for k in c.execute("select distinct site from books where g=? and provider='Cricsheet' and site is not null",(g,))}
                out[g]=dict(schema=l.REV,group=g,stamp=now,through=day,id=row['id'],model=t,modelDigest=m.ident(t),
                    players={pid:l.prior(c,g,day,pid)for pid in pids},grounds={s:l.contextual(c,g,day,s)[0]for s in sites},
                    proof=json.loads(row['record']))
                validate(out[g])
        if not out:return 'No qualified transfer'
        sync.release('memory',out,cfg,now+86400)
        return 'Verified private research package sent'
    packet=sync.receive('memory',cfg)
    if not packet:return 'No update'
    meta,models=packet;dest=sync.local()/'memory-stage.dpapi'
    check(0<len(models)<=11)
    for key,pkg in models.items():
        validate(pkg)
        check(pkg['group']==key and pkg['stamp']<=meta['stamp'] and sx.cached(core.DATA,pkg['model']['base'])[0]['group']==key)
    if dest.exists():
        old=json.loads(vault.read(dest))
        check(meta['stamp']>=old['meta']['stamp'])
        if meta['sha']==old['meta']['sha']:return 'Unchanged'
        sync.save(sync.local()/'memory-prior.dpapi',dest.read_bytes())
    vault.write(dest,sync.enc(dict(meta=meta,models=models)).decode())
    return 'Accepted in independent research slot'
def staged(g,now):
    path=core.DATA/'manager35'/'memory-stage.dpapi'
    if not path.is_file():return
    import live_validation
    if not live_validation.journal._policy(core.DATA,now):return
    doc=json.loads(vault.read(path));meta=doc['meta']
    if meta['expires']<=now or meta['stamp']>now or meta['app']!=sync.sha((core.ROOT/'FILES.sha256').read_bytes()):return
    pkg=doc['models'].get(g)
    if pkg:validate(pkg)
    return pkg
