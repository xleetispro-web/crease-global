"""Live source controls. The sole browser entry point requires an authenticated owner session."""
from pathlib import Path
from tempfile import NamedTemporaryFile
from datetime import datetime,timezone
import json,os,re,threading,time
import core,vault,worker,membership

NAMES=("sportradar","sportmonks","opencricket","openmeteo","gnews","telegram")
KEY=re.compile(r"[a-zA-Z0-9._~-]{8,512}")
MAX=262144
mutex=threading.Lock()
ATTEMPTS={}
class Problem(ValueError):pass

def check(ok,reason="Review the required fields and source permissions."):
    if not ok:raise Problem(reason)

def keypath(data,name):
    check(type(name) is str and name in (*NAMES,"gemini"),"Unknown service.")
    root=Path(data)
    for folder in (root,root/"providers"):
        check(not folder.is_symlink() and not folder.is_junction() and
              (not folder.exists() or folder.is_dir()),"Check the protected directory.")
    path=root/"providers"/(name+".dpapi")
    check(not path.is_symlink() and not path.is_junction() and (not path.exists() or
          path.is_file() and path.stat().st_nlink==1 and path.stat().st_size<=16384),
          "Check the protected key file.")
    return path

def acceptable(name,text):
    if name=="gemini":
        import gemini_live
        return gemini_live.valid_key(text)
    if name=="opencricket":return type(text) is str and re.fullmatch(r"oc_live_[a-zA-Z0-9._~-]{1,504}",text) is not None
    if name=="telegram":
        import activation_telegram
        return activation_telegram.valid_token(text)
    return type(text) is str and KEY.fullmatch(text) is not None

def key_state(data,name):
    try:
        p=keypath(data,name)
        if not p.exists():return "Missing"
        if acceptable(name,vault.read(p)):return "Saved"
    except Exception:pass
    return "Locked"

def credential(data,name,value=None):
    import activation_sources as src
    path=keypath(data,name)
    if value is not None:
        check(acceptable(name,value),"Check the credential format. Do not include quotes, spaces or a URL.")
    # A different account must never inherit a cricket authorization.
    if name in ("sportradar","sportmonks","opencricket"):
        cfg=src.read(data/"providers.json")
        # Current grants are keyed by provider. Rotation invalidates that pin only.
        # Legacy profiles have no per-provider binding and must be paused before replacement.
        check(value is None or not cfg.get("enabled") or isinstance(cfg.get("_approved_keys"),dict),
              "Pause the legacy cricket profile before replacing a key.")
    if name=="telegram":
        import activation_telegram
        activation_telegram.save(data,{"enabled":False})
    if value is None:
        path.unlink(missing_ok=True)
        return
    path.parent.mkdir(exist_ok=True)
    encrypted=vault.transform(value.encode('ascii'),True)
    check(vault.transform(encrypted,False)==value.encode('ascii'),"Windows key protection failed.")
    tmp=None
    try:
        with NamedTemporaryFile(dir=path.parent,prefix=".protected-",suffix=".tmp",delete=False) as f:
            tmp=Path(f.name)
            f.write(encrypted)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if tmp:tmp.unlink(missing_ok=True)

def study(data,config):
    import activation_sources as src,conditions
    p=data/"condition-study.json"
    src.read(p)
    if config=={"enabled":False}:
        src.commit(p,{})
        return
    check(set(config)=={"enabled","approved","matches","sources","rights_ref","expires"} and
          config["enabled"] is True and config["approved"] is True)
    ids=config["matches"]
    families=config["sources"]
    check(type(ids) is list and 1<=len(ids)<=1000 and all(type(k) is str and src.LIVE.fullmatch(k) for k in ids)
          and len(set(ids))==len(ids),"List distinct approved live innings IDs.")
    check(type(families) is dict and 2<=len(families)<=8 and all(re.fullmatch(r"[a-zA-Z0-9_-]{1,48}",n)
          and src.text(v,80) for n,v in families.items()) and len(set(v.casefold().strip()
          for v in families.values()))==len(families),"Provide distinct, documented original scorer families.")
    check(conditions.stamp(config["expires"])>time.time(),"Enter a future approval expiry.")
    src.commit(p,dict(owner_approved=True,training_and_retention=True,rights_ref=src.text(config["rights_ref"]),
           start=datetime.now(timezone.utc).isoformat(),expires=config["expires"],sources=families,matches=ids))

def status(data,health):
    import activation_cricket,activation_sources,activation_telegram,gnews,condition_ledger
    with core.db() as c:
        limit=worker.setting(c)
        shared_used=worker.general_calls(c)
        events=[dict(id=row[0],match=json.loads(row[1]).get('name',''),venue=json.loads(row[1]).get('venue',''),age=max(0,int(time.time()-row[2])))
                for row in c.execute("select id,meta,stamp from matches where status='Live' and stamp between ? and ? order by stamp desc limit 32",(time.time()-90,time.time()+2))]
    safe={}
    for name in ("discovery","providers","conditions","weather","research","gnews","wire"):
        result=health.get(name,{})
        if type(result) is not dict:continue
        safe[name]={k:v for k,v in result.items() if k in ("attempted","configured","published","saved","skipped","inserted","eligible","scheduled","structured") and type(v) is int}
        safe[name]["status"]=result.get("status") if result.get("status") in ("Partial","Checked","Blocked","Off","OK","Ready") else "Pending"
        safe[name]["checked"]=health.get(name+"_checked")
    out=dict(provider_mode=worker.policy29.active(),keys={n:key_state(data,n) for n in NAMES},daily=limit,used=shared_used,offline=worker.offline(),
             events=events,workers=safe,study=bool(condition_ledger._policy(data,time.time())))
    for name,mod in (("cricket",activation_cricket),("telegram",activation_telegram),("gnews",gnews)):
        try:out[name]=mod.status(data)
        except Exception:out[name]=dict(enabled=False,state="Review",reason="Review existing permissions.")
    out.update(activation_sources.status(data))
    return out

def check_worker(kind,health):
    import gnews,activation_telegram
    routes=dict(cricket=worker.live_providers,schedule=worker.upcoming,weather=worker.live_weather,
                news=worker.run,commentary=worker.condition_bulletins,gnews=gnews.run)
    check(kind in routes or kind=="telegram")
    check(not worker.offline(),"Offline mode is enabled.")
    now=time.monotonic()
    check(now-ATTEMPTS.get(kind,float('-inf'))>=30,"Wait 30 seconds between manual checks.")
    ATTEMPTS[kind]=now
    if kind=="telegram":
        result=activation_telegram.probe(core.DATA)
        return "Telegram verified the bot identity. No message was sent." if result.get("ok") else "Bot identity could not be verified. Check the saved token and network."
    check(kind=='commentary' or worker.enabled(),"Set a daily request limit before testing an approved feed.")
    name=dict(cricket="providers",schedule="discovery",news="research",commentary="conditions").get(kind,kind)
    worker.update(health,name,routes[kind])
    return "Worker check finished. Review status and counts. Scheduling and quota limits still apply."

def coverage20(health):
    """Local owner summary only. Do not export provider packets, headlines or credentials."""
    import major_live,major_http,news_weather,radar19,live_costs
    state=status(core.DATA,health)
    with core.db() as c:
        now=time.time()
        budget=live_costs.budget(c,core.DATA,now)
        used=c.execute("select count(*) from major_calls where started>?",(now-3600,)).fetchone()[0]
        major=major_live.status(c,1,'Live')
        latest=c.execute("select max(stamp) from usage where host in (?,?)",(worker.WEATHER,worker.CUSTOMER_WEATHER)).fetchone()[0]
        fields=[]
        if major['enabled']:
            for raw, in c.execute("select detail from major_fixtures where status='Live' and detail is not null order by received desc limit 25"):
                try:
                    row=json.loads(raw)
                    fields.append(dict(competition=row['league'],season=row.get('season_id'),gender=row['gender'],
                        format=row['format'],received=row['received'],eligible=bool(row.get('eligible') and not row['diagnostics'] and
                        major['status']=='Connected' and -2<=now-row['received']<90 and -2<=now-row['stamp']<90),
                        deliveries=len(row['events']),lineup=len(row.get('lineup',[])),consistent=row.get('consistent') is True))
                except (TypeError,KeyError,ValueError):continue
    m={k:major[k] for k in ('status','enabled','trial_end','renewal','last_ok','http_ms','counts','coverage','missing','requests_today','remaining','reset','study')}
    m.update(access_end=major.get("access_end"),fields=fields,hour_left=max(0,major_http.MAX_HOUR-used),manual_left=max(0,80-major['requests_today']),
        automatic_left=max(0,major_http.WINDOW-major['requests_today']),weather_today=major['cost']['weather'])
    summary=dict(major=m,budget=budget,last_weather_attempt=latest)
    try:
        radar=radar19.control({'action':'radar19','op':'status'})['radar']
        summary['radar']={k:radar.get(k) for k in ('key','status','meter','plan','expires','last_trial','allowance27','saved27')}
    except Exception:summary['radar']=dict(status='Review permissions')
    try:
        data=news_weather.report()
        summary.update(ai={k:data['ai'][k] for k in ('status','key','verified','enabled','limit','used','last','model','until')},
            rss=[{k:r[k] for k in ('label','enabled','ai','success','state','fresh','matched')} for r in data['rss']],
            weather={k:data['weather']['test'][k] for k in ('attempted','received','latest')})
    except Exception:summary['support_error']='Review News and Weather Setup.'
    return dict(status=state,coverage=summary)

def major_check20(q):
    """One explicitly approved read-only request. Never enables or changes polling."""
    import major_http as h,live_costs
    check(set(q)=={'action','confirm','included'} and q['confirm'] is True and q['included'] is True)
    check(key_state(core.DATA,'sportmonks')=='Saved','Save the Sportmonks token first.')
    with core.db() as c:
        check(not live_costs.budget(c,core.DATA,time.time())['paused'],'Budget checks paused.')
        check(worker.setting(c)>0 and (worker.policy29.active() or worker.general_calls(c)<worker.setting(c)),'Shared diagnostics are paused.')
        check(not c.execute("select 1 from major_calls where kind='probe' and started>? limit 1",(time.time()-30,)).fetchone(),
              'Wait 30 seconds between diagnostics.')
    try:
        items,reply=h.fetch('livescores',h.FULL,expected=h.pin(core.DATA),manual=True)
    except ValueError:
        raise Problem('Check the trial expiry, offline switch, hourly quota, manual allowance and cooldown.') from None
    count=0;score=0;cards=0
    valid=type(items) is list and all(type(v) is dict for v in items)
    if valid:
        for v in items:
            balls=v.get('balls')
            if type(balls) is list:
                count+=len(balls)
                score+=sum(type(b) is dict and type(b.get('score')) is dict for b in balls)
            cards+=int(bool(v.get('batting') and v.get('bowling')))
    return dict(http=reply['http'],ms=reply['ms'],count=len(items) if valid else None,
                deliveries=count,with_score=score,scorecards=cards,pages=reply['pages'])

def process(q,health):
    import activation_cricket,activation_sources,activation_telegram,gnews
    data=core.DATA
    action=q.get("action")
    kind=q.get("kind")
    detail=""
    if action=='coverage20':
        check(set(q)=={'action'})
        return coverage20(health)
    if action=='majorCheck20':
        result=major_check20(q)
        return dict(coverage20(health),diagnostic=result)
    if action=='radar19':
        import radar19
        return radar19.control(q)
    if action=="engineHealth":
        check(set(q)=={'action'})
        import ai_health
        return {'engineHealth':ai_health.report()}
    if action=='situationEvidence':
        import situation_evidence
        return situation_evidence.control(q)
    if action=='conditionScenario':
        import situation
        return situation.scenario(q)
    if action=='auditFixtures57':
        check(set(q)=={'action'})
        with core.db() as c:
            c.execute('pragma query_only=on')
            return dict(fixtures=[dict(fixture=f,count=n) for f,n in c.execute(
                'select s.fixture,count(*) from sm_publication p join sm_shadow s on s.seq=p.seq '
                'group by s.fixture order by max(s.seq) desc')])
    if action in ('audit56','snapshot57'):
        import audit56
        check(set(q)=={'action','fixture','first','offset'})
        with core.db() as c:
            c.execute('pragma query_only=on')
            return audit56.read(c,q['fixture'],q['first'],q['offset'],snapshot=action=='snapshot57')
    if action=='reviewCase':
        import review17
        check(set(q)=={'action','sample'} and q['sample'] in ('early','late','odi','pitch'))
        with core.db() as c:return dict(review=review17.replay(c,q['sample']))
    if action=='matchCentre':
        import major_live
        check(set(q)-{'criteria'}=={'action','page','filter','fixture'})
        with core.db() as c:
            data=major_live.status(c,q['page'],q['filter'],q['fixture'],criteria=q.get('criteria'))
            return dict(major=data)
    if action in ("major","majorControl"):
        import major_live
        return major_live.control(q)
    if action=="newsWeather":
        import news_weather
        return news_weather.control(q,health)
    if action in ("laboratory","budget","pauseStudy","rollbackStudy"):
        import live_validation
        return live_validation.control(q,health)
    if action=="status":check(set(q)=={"action"})
    elif action in ("saveKey","removeKey"):
        check(set(q)==({"action","kind","secret"} if action=="saveKey" else {"action","kind","confirm"}))
        check((action=="saveKey" and type(q.get("secret")) is str) or
              (action=="removeKey" and q.get("confirm") is True))
        check(kind in NAMES)
        if not (action=='saveKey' and kind=='sportmonks' and key_state(data,kind)=='Saved'
                and vault.read(keypath(data,kind))==q['secret']):
            credential(data,kind,q.get("secret"))
        detail="Key saved under this Windows account. Review access before enabling." if action=="saveKey" else "Local credential removed. Revoke the old key with its provider if needed."
    elif action=="check":
        check(set(q)=={"action","kind","confirm"} and q["confirm"] is True)
        detail=check_worker(kind,health)
    elif action=="configure":
        check(set(q)=={"action","kind","config"} and type(q["config"]) is dict)
        cfg=q["config"]
        if kind!="limit":
            raw=json.dumps(cfg,ensure_ascii=False)
            for name in (*NAMES,"gemini"):
                if key_state(data,name)=="Saved":
                    check(vault.read(keypath(data,name)) not in raw,"Keep credentials in the protected key form only.")
        if kind=="limit":
            n=cfg.get("daily")
            check(set(cfg)=={"daily"} and type(n) is int and 0<=n<=10000000,"Use a whole number between zero and 10 million.")
            with core.db() as c:
                check(c.execute("update settings set value=? where key='daily_requests'",(n,)).rowcount==1)
        elif kind=="study":study(data,cfg)
        elif kind in ("weather","news","commentary"):activation_sources.save(data,kind,cfg)
        elif kind in ("cricket","telegram","gnews"):
            try:{"cricket":activation_cricket,"telegram":activation_telegram,"gnews":gnews}[kind].save(data,cfg)
            except ValueError as e:
                if (type(e) is ValueError and len(str(e))<=160 and str(e).isprintable() and
                        not any(c in str(e) for c in ["://","{","}","'","\\","=","@"])):
                    raise Problem(str(e)) from None
                raise Problem("Check credentials, access scope, quota, expiry and mappings.") from None
        else:raise Problem("Unknown source.")
        detail="Local settings saved. Verify the feed separately."
    else:raise Problem("Unknown request.")
    return dict(status=status(data,health),message=detail)

def request(env,health):
    """Separate JSON parser, size cap, generic diagnostics and no credential-bearing logs."""
    import activation_sources
    try:
        raw=env["wsgi.input"].read(MAX+1)
        if len(raw)>MAX:return "413 Payload Too Large",{"error":"Split large fixture mappings."}
        def reject(_):raise Problem("Use ordinary finite numbers.")
        q=json.loads(raw.decode("utf8"),object_pairs_hook=membership.no_duplicates,parse_constant=reject)
        check(type(q) is dict)
        if 'ownerConfirmation' in q:
            import accounts40
            try:
                with core.db() as c:accounts40.reauth(c,q.pop('ownerConfirmation'))
            except ValueError:return "403 Forbidden",{"error":"Owner verification failed. Check your current password."}
        if not mutex.acquire(timeout=1):return "409 Conflict",{"error":"Another setup check is in progress."}
        try:
            result=process(q,health)
            # Only fixed action labels enter the audit trail, never submitted values.
            action=q['action']
            label=None
            if action in ('saveKey','removeKey','configure','check'):
                label=action+' '+q['kind']
            elif action in ('majorControl','budget','pauseStudy','rollbackStudy','majorCheck20'):
                label=action
            elif action in ('newsWeather','radar19') and q.get('op') in (
                    'weatherTest','geminiTest','rssTest','limits','geminiQueue','gemini','geminiRemove',
                    'pause','rss','mapWeather','review','trial','enable27','stop27','resume27','approve','disable','probe'):
                label=action+' '+q['op']
            if label:
                import beta23
                with core.db() as c:beta23.log(c,0,label)
            return "200 OK",result
        finally:mutex.release()
    except (Problem,activation_sources.FormError) as e:return "400 Bad Request",{"error":str(e)[:180]}
    except Exception:return "400 Bad Request",{"error":"Check setup fields, Windows account and local permissions."}
