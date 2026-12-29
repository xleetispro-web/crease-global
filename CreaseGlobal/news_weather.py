"""Combined owner controls. No ambient vendor access and no raw model responses."""
from datetime import datetime,timezone
from pathlib import Path
from urllib.parse import urlsplit
import hashlib,json,re,time,threading
import activation,activation_sources as src,core,vault,worker,conditions,live_costs
import queue22,context19 as credit
check=activation.check
LOCK=threading.Lock()
def init(c):
    queue22.init(c)
    c.executescript("""
    CREATE TABLE IF NOT EXISTS nw_attempts(
      id INTEGER PRIMARY KEY,account TEXT,kind TEXT,started REAL,finished REAL,code TEXT,
      input_tokens INTEGER DEFAULT 0,output_tokens INTEGER DEFAULT 0);
    CREATE INDEX IF NOT EXISTS nw_time ON nw_attempts(started);
    CREATE TABLE IF NOT EXISTS nw_dispatch(
      digest TEXT PRIMARY KEY,attempt INTEGER UNIQUE,started REAL);
    CREATE TABLE IF NOT EXISTS nw_extract(
      digest TEXT PRIMARY KEY,fixture TEXT,original TEXT,received REAL,processed REAL,
      packet TEXT,seal TEXT);
    CREATE INDEX IF NOT EXISTS nw_fixture ON nw_extract(fixture,processed);
    CREATE INDEX IF NOT EXISTS nw_proof ON nw_extract(json_extract(packet,'$.proof'));
    CREATE TABLE IF NOT EXISTS nw_decisions(
      digest TEXT,ordinal INTEGER,decision TEXT,recorded REAL,PRIMARY KEY(digest,ordinal));
    """)
    for name in ('nw_extract','nw_decisions'):
        for op in ('delete','update'):
            c.execute(f"""create trigger if not exists lock_{name}_{op} before {op} on {name}
                          begin select raise(abort,'append only'); end""")

def _path():return core.DATA/'news-weather.json'
def _pin():
    p=activation.keypath(core.DATA,'gemini')
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else ''
def current_consent(cfg,now):
    # Old, dated grants expire at the originally approved instant.
    end=cfg.get('until')
    return cfg['since']<=now and ((end is None and cfg.get('standing_consent') is True)
                              or type(end) in (int,float) and now<end)

def _config():
    import gemini_live as g
    cfg=src.read(_path())
    if not cfg or cfg.get('model')!=g.MODEL or not cfg.get('pin') or cfg['pin']!=_pin():return {}
    if not (current_consent(cfg,time.time()) and (cfg['free'] is True or credit.mode(cfg))
            and type(cfg['limit'])==int and 1<=cfg['limit']<=100000000):return {}
    return cfg

def _quota(c,now):
    return c.execute("select count(*) from usage where day=? and host=?",(worker.day(),'generativelanguage.googleapis.com')).fetchone()[0]
def _report(c,now,cfg):
    import gemini_live as g
    info=dict(key=activation.key_state(core.DATA,'gemini'),prepaid=cfg.get('prepaid') is True,model=g.MODEL,limit=cfg.get('limit',5),
              used=_quota(c,now),until=cfg.get('until'),enabled=bool(cfg.get('enabled')),verified=False,
              status='Untested',last=None,code='',inputs=0,outputs=0,major=cfg.get('major') is True,
              language17=cfg.get('language17') is True)
    if cfg:
        rows=c.execute("select * from nw_attempts where account=? and started>=? order by id desc limit 400",
                      (cfg['pin'],cfg['since'])).fetchall()
        if rows:
            a=rows[0]
            info.update(last=a['finished'] or a['started'],status=g.MESSAGES.get(a['code'],'Check interrupted'),
                        code=a['code'],inputs=a['input_tokens'],outputs=a['output_tokens'])
            valid=c.execute("""select code,started from nw_attempts where account=? and started>=?
                  and (kind='probe' or code in ('access','model','key','denied')) order by id desc limit 1""",
                  (cfg['pin'],cfg['since'])).fetchone()
            info['verified']=bool(valid and valid['code']=='ok' and (not queue22.enabled(cfg) or valid['started']>=cfg['queue_since']))
    info['provider_mode']=worker.policy29.rpd(cfg)
    info['audit']=credit.status(c,cfg,now)
    if info['language17']:
        import language17
        info['language_report']=language17.report(c,cfg)
    return info

def _reserve(cfg,manual,snip,*,insight=False):
    import gemini_live as g
    if worker.offline() or _config()!=cfg or (not manual and (not cfg['enabled'] or not worker.enabled())):raise ValueError()
    if snip and not _valid(snip):raise ValueError()
    if credit.mode(cfg):
        with core.db() as c:
            c.execute('begin immediate')
            uid=credit.charge(c,cfg,'insight61' if insight else 'probe' if manual else 'extract',time.time())
            if snip:
                digest=_fingerprint(snip)
                c.execute('insert into nw_dispatch values(?,?,?)',(digest,uid,time.time()))
                c.execute('delete from gemini_pending22 where digest=?',(digest,))
            return uid
    with core.db() as c:
        now=time.time()
        if now<credit.cooldown(c):raise ValueError()
        if _quota(c,now)>=cfg['limit']:raise ValueError()
        cost=live_costs.budget(c,core.DATA,now)
        if cost['paused'] or credit.prior_meter(c,cfg):raise ValueError()
        if any(x['key']=='ai' and x['per_thousand'] for x in cost['services']):raise ValueError()
    if manual:
        with worker.free_probe(g.HOST):worker.reserve(g.HOST)
    else:worker.reserve(g.HOST)
    with core.db() as c:
        uid=c.execute('insert into nw_attempts(account,kind,started,code) values(?,?,?,?)',
                         (cfg['pin'],'insight61' if insight else 'probe' if manual else 'extract',now,'pending')).lastrowid
        if snip:c.execute('insert into nw_dispatch values(?,?,?)',(_fingerprint(snip),uid,now))
        return uid

def _valid(s):
    import rss_live,quality_context as qc
    if not credit.permitted(s.get('title')):return False
    if s['key'].startswith('open43-'):
        import open_form43
        with core.db() as c:return open_form43.valid(c,s,time.time())
    if not rss_live.valid(s['proof']):return False
    now=time.time()
    if not (now-86400<=s['published']<=s['received']<=now and
        (s['key'].startswith('ctx39-') or datetime.fromtimestamp(s['published'],timezone.utc).date().isoformat()==s['meta']['date'])):return False
    with core.db() as c:
        if s['key'].startswith('ctx39-'):
            import context39
            return context39.allowed_item(c,s,now)
        if qc.is_major(s['key']):
            return bool(qc.scope(c,s['key'],now,s['received']) and
                        qc.matches(c,s['key'],s['meta'],now,s['title'],s['published']))
        conditions.current(c,s['key'],s['meta'],now)
    return True

def _fingerprint(s):
    import news_labels as labels
    if s['key'].startswith('open43-'):return conditions.digest(['prior43',s['proof']])
    normalized=' '.join(re.findall(r'\w+|[?!]',labels.norm(s['title'])))
    if s['key'].startswith('ctx39-'):
        import gemini_live
        return conditions.digest(['ctx39-v1',gemini_live.MODEL,conditions.identity(s['key'],s['meta']),normalized])
    return conditions.digest([conditions.identity(s['key'],s['meta']),normalized])

def _duplicate(s):
    with core.db() as c:
        return c.execute('select 1 from nw_dispatch where digest=?',(_fingerprint(s),)).fetchone() is not None

def _call(cfg,s=None):
    import gemini_live as g,quality_context as qc
    requested=None
    if s and qc.is_major(s['key']):
        with core.db() as c:
            requested=qc.scope(c,s['key'],time.time(),s['received'])
            if not requested:return 'withheld'
    token=vault.read(activation.keypath(core.DATA,'gemini'))
    uid=None
    def authorize():
        nonlocal uid
        if uid is not None:raise ValueError()
        if requested:
            with core.db() as c:
                if requested!=qc.scope(c,s['key'],time.time(),s['received']):raise ValueError()
        uid=_reserve(cfg,s is None,s)
        return True
    try:
        res=(credit.transport(cfg,token,s,authorize) if credit.mode(cfg) else
             g.probe(token,free_only=True,authorize=authorize) if s is None else
             g.extract(token,s['title'],s['meta'],free_only=True,public_permitted=True,authorize=authorize))
    finally:del token
    if not uid:return res.get('code') if res.get('code') in ('offline','denied','key','transport') else 'withheld'
    code=res['code'] if res.get('code') in g.MESSAGES else 'invalid'
    now=time.time()
    with core.db() as c:
        c.execute("update nw_attempts set finished=?,code=?,input_tokens=?,output_tokens=? where id=?",
                  (now,code,res.get('input_tokens',0),res.get('output_tokens',0),uid))
        credit.remember_http(c,uid,res,now)
        if s is None and code=='ok' and res.get('checked_claim'):
            c.execute('insert into gemini_probe22 values(?,?)',(uid,json.dumps(res['checked_claim'])))
        if credit.mode(cfg):credit.settle(c,uid,res.get('input_tokens'),res.get('output_tokens'))
    if _config()!=cfg or worker.offline():return 'withheld'
    if s and code=='ok' and _valid(s):
        v={k:s[k] for k in ('key','url','source','family','proof','received','published','title','id')}
        v.update(identity=conditions.identity(s['key'],s['meta']),claims=res['claims'],processed=now,model=g.MODEL)
        v.update(audit=credit.record(s,res['claims'],now))
        with core.db() as c:
            c.execute('begin immediate')
            if requested:
                if requested!=qc.scope(c,s['key'],now,s['received']):return 'withheld'
                if not qc.matches(c,s['key'],s['meta'],now,s['title'],s['published']):return 'withheld'
                v['major_scope']=requested
            elif s['key'].startswith('open43-'):
                import open_form43
                if not open_form43.valid(c,s,now):return 'withheld'
                v['audit']['evidence_kind']='Prior match · page revision date only'
            elif s['key'].startswith('ctx39-'):
                import context39
                if not context39.allowed_item(c,s,now):return 'withheld'
            else:conditions.current(c,s['key'],s['meta'],now)
            c.execute('insert or ignore into nw_extract values(?,?,?,?,?,?,?)',
                 (_fingerprint(s),s['key'],s['title'],s['received'],now,conditions.dump(v),conditions.digest(v)))
    elif s and code=='ok':return 'withheld'
    return code

def run():
    import rss_live,gemini_live as g,insight61
    if not worker.enabled() or not LOCK.acquire(False):return {'status':'Off'}
    try:
        cfg=_config()
        if not cfg.get('enabled'):
            insight61.clear('Automatic Gemini analysis disabled')
            return {'status':'Off'}
        with core.db() as c:
            info=_report(c,time.time(),cfg)
        if not info['verified'] or info['audit']['blocked_by']:
            insight61.status(status='Configured',reason=str(info['audit']['blocked_by'] or 'Verified probe required'))
        elif not info['audit']['prior_meter'] or credit.mode(cfg):
            try:
                result=insight61.run(cfg)
                if result:return result
            except Exception as exc:
                insight61.status(status='Failed',reason=type(exc).__name__)
        if queue22.enabled(cfg):
            items={}
            for s in rss_live.snippets()[:100]:
                try:
                    if _valid(s) and g.eligible(s['title'],s['meta']):items.setdefault(_fingerprint(s),s)
                except (ValueError,KeyError,TypeError):continue
            with core.db() as c:snip=queue22.sync(c,items,time.time())
            if not info['verified'] or info['audit']['blocked_by']:return {'status':'Blocked','saved':0}
            if not snip:
                import open_form43
                return open_form43.run(cfg)
            code=_call(cfg,snip)
            return dict(status='Checked' if code=='ok' else 'Blocked',saved=int(code=='ok'))
        if not info['verified'] or info['audit']['blocked_by']:return {'status':'Blocked','saved':0}
        if info['audit']['prior_meter'] and not credit.mode(cfg):return {'status':'Credit mode required'}
        candidates=rss_live.snippets()[:100]
        for s in candidates:
            try:
                if not _valid(s) or not g.eligible(s['title'],s['meta']) or _duplicate(s):continue
            except (ValueError,KeyError,TypeError):continue
            code=_call(cfg,s)
            return dict(status='Checked' if code=='ok' else 'Blocked',saved=int(code=='ok'))
        import open_form43
        return open_form43.run(cfg)
    finally:LOCK.release()

def _eligible(x):
    import news_labels as labels,sports_news
    category=x['category']
    if x['polarity']!='affirmative':return False
    if category in labels.VOICES:return x['kind']=='opinion' and bool(x['attribution']) and x['claim'] in sports_news.CATEGORIES[category]
    if x['kind']!='report' or x['certainty']!='stated':return False
    return x['claim'] in sports_news.CATEGORIES.get(category,()) or (category=='Weather' and x['claim']=='wet_ball')

def _queue(c,now):
    import rss_live,quality_context as qc
    items=[]
    seen=set(c.execute("select digest,ordinal from nw_decisions where recorded>=?",(now-172800,)).fetchall())
    seen={tuple(pair) for pair in seen}
    for d,packet,seal in c.execute("select digest,packet,seal from nw_extract where processed>=? order by processed desc limit 40",(now-86400,)):
        v=json.loads(packet)
        if seal!=conditions.digest(v) or not rss_live.valid(v['proof']) or not credit.permitted(v['title']):continue
        if v['key'].startswith(('ctx39-','open43-')):continue # private dossier only, no training approval
        major=qc.is_major(v['key'])
        if major:
            try:
                m=qc.proposed(c,v['key'],now)
                if not qc.matches(c,v['key'],m,now,v['title'],v['published']):continue
            except (ValueError,KeyError,TypeError):continue
        else:
            row=c.execute('select meta from matches where id=?',(v['key'],)).fetchone()
            if not row:continue
            m=json.loads(row[0])
        if v['identity']!=conditions.identity(v['key'],m):continue
        for i,x in enumerate(v['claims']):
            if (d,i) in seen:continue
            items.append(dict(digest=d,index=i,eligible=_eligible(x) and not (major and x['claim']=='wet_ball'),claim=x,fixture=v['identity']['fixture'],
                 title=v['title'],url=v['url'],source=v['source'],published=v['published'],received=v['received'],processed=v['processed'],
                 audit=v.get('audit'),model=v['model'],expires=v['published']+86400))
    return items[:30]

def review(q):
    """Only a signed-in owner's separately checked, exact-source decision can enter the trial."""
    import rss_live,news_intel,sports_news,news_labels,condition_ledger,live_validation
    now=time.time()
    check(set(q)=={'digest','index','accept','confirm'} and type(q['index'])==int and q['index']>=0 and
          type(q['accept'])==bool and q['confirm'] is True)
    d,i=q['digest'],q['index']
    with core.db() as c:
        c.execute('begin immediate')
        packet,seal=c.execute('select packet,seal from nw_extract where digest=?',(d,)).fetchone()
        v=json.loads(packet)
        check(seal==conditions.digest(v) and rss_live.valid(v['proof']))
        x=v['claims'][i]
        c.execute('insert into nw_decisions values(?,?,?,?)',(d,i,'reviewed' if q['accept'] else 'dismissed',now))
        if not q['accept']:return
        check(credit.permitted(v['title']))
        key=v['key']
        import quality_context as qc
        major=qc.is_major(key)
        if major:
            m=qc.proposed(c,key,now)
            check(qc.matches(c,key,m,now,v['title'],v['published']) and x['claim']!='wet_ball')
        else:
            row,m,balls=core.current(c,key)
            pos=conditions.current(c,key,m,now)
        check(v['identity']==conditions.identity(key,m) and _eligible(x))
        cat=x['category'];claim=x['claim'];text=v['title']
        until=v['published']+3600*sports_news.TTL[cat]
        check(v['published']<=v['received']<=v['processed']<=now<min(until,v['published']+86400))
        check(news_labels.scope(m,text,cat)==(x['side'],x['subject']))
        voice=cat in news_labels.VOICES
        if not voice:news_intel.check_text(m,cat,claim,text,v['url'])
        if not major and cat in ('Pitch','Weather') and claim in ('wet_ball','dew','dry','flat','spin','seam','slow','balanced','damp'):
            fields={'wet_ball':{'wet_ball':'yes'},'dew':{'ground_dew':'yes'}}.get(claim,{'pitch':claim})
            meta=v['identity']
            conditions.submit(c,key,m,dict(**fields,fixture=meta['fixture'],venue=meta['venue'],date=meta['date'],
                 innings=str(meta['innings']),kind='reported',uncertainty='medium',summary=text,
                 observed=sports_news.iso(v['published']),link=v['url'],rights='yes',pos=pos),now)
        if claim!='wet_ball':
            news_intel._write(c,key,m,dict(category=cat,claim=claim,subject=x['subject'],speaker=x['attribution'],
                side=x['side'],summary=text,published=v['published'],received=v['received'],processed=now,
                expires=until,link=v['url'],publisher=v['family'],region='Unspecified',mode='reviewed',
                opinion=voice,kind=x['kind'],confidence='medium',language='English',origin=conditions.digest([d,i]),
                classifier='Owner after Gemini',rss_proof=v['proof']))
        if major:
            c.commit()
            import situation
            situation.refresh(int(key.split('-')[2]))
            return
        p=c.execute('select result from predictions where id=? and pos=?',(key,pos)).fetchone()
        if p:condition_ledger.refresh(c,key,m,balls[:pos],json.loads(p[0]),core.DATA)
    live_validation.publish(key)

def report():
    import meteo_live,rss_live,insight61
    now=time.time()
    cfg=_config()
    with core.db() as c:
        budget=live_costs.budget(c,core.DATA,now)
        active=[dict(id=k,name=m['name'],venue=m['venue'],date=m['date'])
            for k,raw in c.execute("select id,meta from matches where status='Live' and stamp between ? and ? order by stamp desc limit 32",(now-90,now+2))
            if conditions.identified(k,(m:=json.loads(raw)))]
        info=dict(ai=_report(c,now,cfg),clock=now,queue=_queue(c,now),matches=active,offline=worker.offline(),
            budget={k:budget[k] for k in ('month','cap','estimated','remaining','level','alert','alert_inr','fixed','reserved','uncommitted','gemini')},
            daily=worker.setting(c),used=worker.general_calls(c),provider_mode=worker.policy29.active())
        info['ai']['editor61']=insight61.receipt(c,now)
        import match_weather49
        info['weather61']=match_weather49.diagnostics(c,now)
    try:
        import sqlite3,intel38
        with core.db() as c:
            auth=intel38.access(c,now) if intel38.exists(c) else None
            if auth:
                scope=intel38.digest(['private38',*auth])
                n,ok=c.execute("""select count(*),sum(case when json_extract(i.v_body,'$.scope')=?
                    and json_extract(i.v_body,'$.weather.expires')>?
                    and json_array_length(i.v_body,'$.weather.hours')>0 then 1 else 0 end)
                    from major_fixtures f left join cg_ext_intel38 i on i.id=cast(f.id as text) and i.v_end>?
                    where f.status='Live' or (f.status='Upcoming' and f.start between ? and ?)""",
                    (scope,now,now,now-86400,now+172800)).fetchone()
                info['weather40']=dict(accessible=n,grid=ok or 0)
    except (ValueError,TypeError,KeyError,RuntimeError,AttributeError,sqlite3.Error):
        pass
    import research24
    info.update(weather=meteo_live.status(),rss=rss_live.status(),research=research24.run(True))
    return info

def _probe(kind,args,health):
    import meteo_live,rss_live,gemini_live as g
    check(not worker.offline(),"Network access is disabled.")
    check(args.get('confirm') is True)
    if kind=='geminiTest':
        check(set(args)=={'confirm'})
        check(LOCK.acquire(False),"News analysis is busy. Retry later.")
        try:
            cfg=_config()
            check(cfg,"Save the project mode and key first.")
            with core.db() as c:
                info=_report(c,time.time(),cfg)
                check(credit.mode(cfg) or not info['audit']['prior_meter'],"Existing metered use detected. Choose existing credits before testing.")
                check(worker.policy29.active() or queue22.enabled(cfg) or info['audit']['remaining'] or not credit.mode(cfg) and not info['audit']['shared_limit'] and info['audit']['shared']<6,
                      "Shared application allowance exhausted. Local reset at 05:30 IST. No Google request sent.")
                check(worker.policy29.rpd(cfg) or info["used"]<cfg["limit"],"Daily Gemini limit reached.")
                check(time.time()>=credit.cooldown(c),"Request cooldown active. See the next eligible check in the Gemini panel.")
                if credit.mode(cfg):check(not info['audit']['blocked_by'],"Review the monthly Gemini allowance and spending controls.")
            return g.MESSAGES.get(_call(cfg),'Test withheld')
        finally:LOCK.release()
    if kind=='weatherTest':
        check(set(args)=={'venue','confirm','noncommercial'} and args['noncommercial'] is True)
        with worker.free_probe(worker.WEATHER):
            station=meteo_live.probe(args['venue'],True)['test']
        return 'Weather check · '+station['latest']
    check(set(args)=={'id','confirm'})
    feed=next(x for x in rss_live.status() if x['id']==args['id'])
    with worker.free_probe(urlsplit(feed["url"]).hostname):rss_live.probe(feed['id'])
    return 'See the feed status and last successful check.'

def control(q,health):
    import gemini_live as g,rss_live,meteo_live
    check(set(q)=={'action','op','args'} and type(q['args']) is dict)
    op=q['op'];a=q['args'];notice=''
    if op=='status':check(not a)
    elif op in ('weatherTest','geminiTest','rssTest'):
        notice=_probe(op,a,health)
    elif op=='limits':
        check(set(a)=={'month','daily','cap','alert','higher','confirm'} and
           type(a['daily']) is int and 0<=a['daily']<=10_000_000 and a['confirm'] is True)
        with core.db() as c:
            c.execute('begin immediate')
            target=c.execute('select target from live_controls').fetchone()[0]
            try:live_costs.approve(c,{k:a[k] for k in ('month','cap','alert','higher')}|{'target':target},time.time())
            except ValueError:raise activation.Problem('Check the month and owner-approved spending limits.') from None
            c.execute("update settings set value=? where key='daily_requests'",(a['daily'],))
        notice='Local shared limits saved. No provider subscription changed.'
    elif op=='geminiQueue':
        check(set(a)=={'active','rpd','tpm','confirm'} and a['confirm'] is True and type(a['active']) is bool
              and type(a['rpd']) is int and 0<=a['rpd']<=10000000 and type(a['tpm']) is int and 0<=a['tpm']<=1000000000)
        check(LOCK.acquire(False),"News analysis is busy. Retry later.")
        try:
            cfg=_config()
            check(credit.mode(cfg),"Current existing-credit consent required.")
            start=cfg['queue_since'] if queue22.enabled(cfg) else time.time()
            src.commit(_path(),dict(cfg,queue22=a['active'],queue_since=start,project_rpd=a['rpd'],project_tpm=a['tpm']))
            with core.db() as c:c.execute('delete from gemini_pending22')
            notice='Queue limits saved. Activation requires a passed sample test. No billing changes.'
        finally:LOCK.release()
    elif op=='gemini':
        check(set(a)-{'major','language17','prepaid'}=={'secret','limit','free','consent','enabled'}
              and type(a['free']) is bool and type(a.get('prepaid',False)) is bool and a['free']!=a.get('prepaid',False)
              and a['consent'] is True and
              type(a.get('major',False)) is bool and type(a.get('language17',False)) is bool and
              type(a['limit'])==int and 1<=a['limit']<=100000000 and type(a['enabled']) is bool and type(a['secret']) is str)
        check(LOCK.acquire(False),"News analysis is busy. Retry later.")
        try:
            old=_config()
            if a['secret']:
                check(g.valid_key(a['secret']),"Check the Gemini key format.")
                activation.credential(core.DATA,'gemini',a['secret'])
                old={}
            pin=_pin()
            check(pin and activation.key_state(core.DATA,'gemini')=='Saved',"Enter your key in the protected field.")
            now=time.time()
            cfg=dict(pin=pin,model=g.MODEL,limit=a['limit'],free=a['free'],enabled=a['enabled'],
                     since=old.get("since",now),until=None,standing_consent=True)
            if a.get('prepaid'):
                cfg.update(prepaid=True,pricing=credit.VERSION)
                if queue22.enabled(old):
                    cfg.update({k:old[k] for k in ('queue22','queue_since','project_rpd','project_tpm')})
            if a.get('major') and a['enabled']:
                cfg.update(major=True,major_since=old.get('major_since',now) if old.get('major') else now)
            if a.get('language17') is True:
                cfg.update(language17=True,language17_since=now)
            src.commit(_path(),cfg)
            notice='Saved under this Windows account. Connection tests use the selected project mode and local limits.'
        finally:LOCK.release()
    elif op in ('geminiRemove','pause'):
        check(a=={'confirm':True} and a['confirm'] is True)
        check(LOCK.acquire(False),"News analysis is busy. Retry later.")
        try:
            import insight61
            insight61.clear('Automatic Gemini analysis disabled')
            if op=='geminiRemove':
                src.read(_path())
                src.commit(_path(),{})
                activation.credential(core.DATA,'gemini')
            else:
                cfg=_config()
                if cfg:src.commit(_path(),dict(cfg,enabled=False,major=False,language17=False))
            with core.db() as c:c.execute('delete from gemini_pending22')
            notice='Gemini processing stopped.'
        finally:LOCK.release()
    elif op=='rss':
        check(set(a)=={'id','enabled','interval','ai','ai_ref'} and type(a['ai_ref']) is str)
        check(not re.search(r'(?:AIza|AQ\.)[a-zA-Z0-9._~-]{12,}',a['ai_ref']))
        for n in (*activation.NAMES,'gemini'):
            if activation.key_state(core.DATA,n)=='Saved':
                check(vault.read(activation.keypath(core.DATA,n)) not in a['ai_ref'],"Keep credentials out of reference fields.")
        rss_live.configure(a)
        notice='RSS preferences saved. Review the shared polling allowance.'
    elif op=='mapWeather':
        check(set(a)=={'id','noncommercial','confirm','model_use','minutes'} and a['noncommercial'] is True
            and a['confirm'] is True and type(a['model_use']) is bool and type(a['minutes']) is int and 15<=a['minutes']<=180)
        with core.db() as c:
            _,m,_=core.current(c,a['id'])
            conditions.current(c,a['id'],m,time.time())
        site=meteo_live.CATALOG.get(m['venue'])
        check(site,'Exact stadium match required. Verify coordinates in Live API setup for other grounds.')
        old=src.read(core.DATA/'weather.json')
        check(not old.get('enabled') or old.get('free') is True,'Pause any existing customer weather plan first.')
        src.save(core.DATA,'weather',dict(enabled=True,id=a['id'],plan='free',approved=True,no_overage=False,
            rights_ref='Private noncommercial research with Open-Meteo attribution',
            expires=old['expires'] if old.get('enabled') else datetime.fromtimestamp(time.time()+86400*7,timezone.utc).isoformat(),
            venue=m['venue'],lat=site['lat'],lon=site['lon'],verified=True,noncommercial=True,
            interval_minutes=a['minutes'],model_use=a['model_use']))
        notice='Stadium mapping saved. Scheduled requests respect provider access and budget controls.'
    elif op=='review':
        review(a);notice='Review recorded. Confirmed facts still require corroboration.'
    else:raise activation.Problem('Unknown news or weather control.')
    return dict(setup=report(),message=notice)

