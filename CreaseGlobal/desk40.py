"""Local owner desk. No arbitrary commands, paths, secrets, or model approval from browser inputs."""
import os,json,collections,shutil,subprocess,threading,sys,time,sqlite3,ipaddress,re
from contextlib import closing
from pathlib import Path
from urllib.parse import urlsplit
import accounts40 as acct,core,audience40 as a,membership,portal40
from audience40 import check
LOCK=threading.Lock()
CALLS=collections.deque()
def analytics(c,gateway,reveal):
    visitors=a.report(c,reveal)
    paid=c.execute("""select count(*)from beta_accounts b where joined>=? and exists
        (select 1 from orders40 o where o.account=b.id and status='Paid')""",(time.time()-visitors['retention']*86400,)).fetchone()[0]
    return dict(paid=paid,visitors=visitors,host=getattr(gateway,'beta_host',None),seo=a.get(c,'seo',portal40.DEFAULT),sponsor=a.get(c,'sponsor',False))
def measure(net):
    """Per engine matched-test deltas, including the six fitted arms even if the selector declined them."""
    import control39 as ctl,memory37 as mem
    if not net or not net['study']['jobs']:return {},0
    effects={i:[0.]*6 for i in ctl.ARMS}
    used=set();train=total=0
    with closing(mem.open_db(True))as db:
        for g,body in db.execute('select g,result from experiment39 where finished is not null order by queued desc limit 60'):
            if g in used:continue
            used.add(g)
            r=json.loads(body);score=r['metrics']
            n=r['parts'][3];train+=r['fit'];total+=n
            for i,(prev,new) in ctl.ARMS.items():
                for j in range(6):
                    if score[new][j]['n']!=n or score[prev][j]['n']!=n:raise ValueError()
                    effects[i][j]+=(score[new][j]['brier']-score[prev][j]['brier'])*n
    return ({i:[x/total for x in values]for i,values in effects.items()}if total else {}),train
def summary(c,view):
    import major_live,live_costs,control39,manager35,offsite38,relay38,engine_global
    now=time.time();alerts=[];x={}
    def safe(k,fn):
        try:x[k]=fn() or {}
        except Exception:alerts.append(k+' · check service and storage');x[k]={}
    safe('network',control39.report)
    safe('manager',manager35.status)
    safe('backup',offsite38.report)
    safe('relay',relay38.report)
    if view=='EngineHealth':
        import pulse_runtime38,intel38
        safe('pulse38',pulse_runtime38.admin)
        safe('auto38',lambda:intel38.report(c,now))
        x['polls38']=dict(a.FEED38)
        safe('badges38',lambda:intel38.rewards(now))
    if view=='Training':
        import instance49
        x['separate49']=instance49.separate()
        import pc_follow
        safe('pcFollow',pc_follow.report)
        safe('pcDelivery',lambda:pc_follow.delivery(c,now))
        safe('relaySources',lambda:{k:k in relay38.rights(now)[0] for k in relay38.SOURCES})
    cost=live_costs.budget(c,core.DATA,now)
    if cost['estimated']>=cost['alert_inr']:alerts.append('Spending alert · check API commitments')
    net=x['network'];net.pop('probes',None)
    if net.get('master',{}).get('stale'):alerts.append('Check the supervisor heartbeat')
    if net.get('dead'):alerts.append('Worker failures need review')
    if not x['backup'].get('remote_confirmed'):alerts.append('No verified independent remote copy')
    if not x['manager'].get('paired'):alerts.append('Training laptop and server are not paired')
    if x['relay'].get('overdue'):alerts.append('Live records are approaching expiry')
    if view in ('Training','EngineHealth'):
        x['effects'],x['fitted']=measure(net)
        if view=='Training':
            import imports40
            safe('imports',imports40.report)
    if view=='Admin':
        with closing(a.connect())as d:
            x['online']=d.execute('select count(distinct visitor)from views where at>?',(now-300,)).fetchone()[0]
    local=max((p for p in (core.ROOT/'protected-backups').glob('crease-*.cgb')if p.is_file()and not p.is_symlink()),key=lambda f:f.stat().st_mtime,default=None)
    status=major_live.status(c,1,'Live',0)
    if not status.get('enabled') or status.get('status')!='Connected':alerts.append('Live feed · '+str(status.get('status','Unavailable')))
    feed=dict(status=status.get('status'),last=status.get('last_ok'),count=status.get('counts',{}).get('Live'))
    free=round(shutil.disk_usage(core.DATA).free/1024**3,1)
    if free<5:alerts.append('Low disk space')
    import condition_ledger
    eligible=condition_ledger._policy(core.DATA,now)
    x['target41']=c.execute('select target from live_controls').fetchone()[0]
    x['reason41']=('Only signed, paired live settlements with pre-event publication times count. '
        +('Active study · '+str(len(eligible['matches']))+' authorized innings.' if eligible else
          'Waiting for an authorized two-source settlement study. Single-source shadows are excluded.'))
    x.update(counts=acct.counts(c),engine=engine_global.VERSION,verified=major_live.verified(c,now),
        feed=feed,free=free,alerts=alerts,backlog=sum(r['n'] for r in net.get('queue',[]) if r['state']!='Ack'),
        local=dict(at=local.stat().st_mtime,size=local.stat().st_size,name=local.name)if local else None,
        cost={k:cost[k]for k in ('estimated','cap','fixed','alert_inr')}|{'gemini':{'cap':cost['gemini']['cap']}})
    return x
def manager(c,action,env):
    import manager35 as mgr,bootstrap
    check(ipaddress.ip_address(env['crease.ip']).is_loopback and not env.get('crease.external'))
    check(action in ('manager','file','folder','train','custom','resume','pause','sync','deploy','rollback','on','off'))
    with LOCK:
        check(membership.limit(CALLS,time.monotonic(),8))
        if mgr.status()['role']=='Server':check(action in ('pause','sync','deploy','rollback','on','off'))
        a.edit(c,'Training · '+action);c.commit()
        if action in ('pause','on','off'):
            return dict(message=mgr.main('pause'if action=='pause'else 'auto',dict(value=action=='on')))
        app=core.ROOT
        bootstrap.verify_app(app)
        cfg=dict(cwd=app,env=dict(os.environ,CREASE_OFFLINE='1',CREASE_DATA=str(core.DATA)),stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
        if action in ('manager','file','folder'):
            exe=Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
            p=subprocess.Popen([str(exe),'-NoProfile','-STA','-ExecutionPolicy','RemoteSigned','-File',str(app/'manager35.ps1'),'-Picker',action],stdin=subprocess.DEVNULL,**cfg)
            msg='Opening the Windows Training Manager on this computer.'
        else:
            check(not mgr.status()['active'])
            params={'mode':('Custom Dataset Training' if action=='custom'else 'Incremental Training')}
            p=subprocess.Popen([str(app/'runtime/python.exe'),'-B','manager35.py','train'if action=='custom'else action],stdin=subprocess.PIPE,**cfg)
            p.stdin.write(json.dumps(params).encode());p.stdin.close()
            msg='Job submitted. Check Training Manager for the result.'
        threading.Thread(target=p.wait,daemon=True).start()
        return dict(message=msg)
class PairField(ValueError):
    pass

def overview34(c):
    """Read the current score cache and its publication receipts, never poll from a browser."""
    import hosting44,major_live,major_schedule,pipeline47,relay38,collector34
    now=time.time()
    import health47
    result={'at':now,'resources':health47.report()}
    try:
        import connections62
        policy=connections62.effective(hosting44.read()['policy'],c)
        host=policy.get('primary')
        domain=policy.get('domains',{}).get(host,{})
        ready=bool(policy['online'] and not policy['maintenance'] and host and hosting44.verified(policy)
                   and (domain.get('expiry') or 0)>now and domain.get('http')==200)
        result['site']=dict(ready=ready,host=host,enabled=policy['online'],maintenance=policy['maintenance'],
                            guests=policy['guests'],scores=policy['scores'],fixtures=policy['fixtures'],forecasts=policy['forecasts'],capacity=policy['capacity'],rpm=policy.get('rpm'),state=hosting44.STATE,checked=domain.get('checked'))
    except (KeyError,TypeError,ValueError,OSError):
        result['site']=None
    try:
        relay=relay38.report()
        import receipt48
        remote=receipt48.projection(relay.get('peer'),now)
        result['workers48']=remote.get('master')
        result['link']=dict(paired=relay['paired'],peer=(relay.get('peer') or {}).get('at'),
                            roundtrip=relay.get('roundtrip'),last_sync=relay.get('last_sync'),
                            pending=relay.get('pending'),overdue=relay.get('overdue'),role=relay.get('role'))
    except (KeyError,TypeError,ValueError,OSError,sqlite3.Error):
        result['link']=None
    try:
        pipeline=pipeline47.status(c,now)
        state,enabled=major_live._view(c,now)
        feed=major_live._feed(c,major_live._ctl(c),now,state,enabled)
        dispatch=collector34.snapshot('sportmonks',now)
        issue=dispatch.get('reason') or feed.get('error')
        current=bool(enabled and state=='Connected' and not feed['stale'] and not issue
                     and pipeline['state'] in ('Connected','Waiting for eligible match'))
        counts=dict(c.execute("select status,count(*) from major_fixtures group by status"))
        issued=[]
        if current and counts.get('Live'):
            for (key,) in c.execute("select id from major_fixtures where status='Live' order by received desc limit 64"):
                health=major_schedule.health(c,key,now)
                if health.get('eligible') and health.get('forecast_at'):issued.append(health['forecast_at'])
        label='Requests paused' if dispatch['paused'] or dispatch['remaining']==0 else pipeline['state']
        if enabled and not issue and not counts.get('Live') and not major_live._active(c,now) and feed.get('last_count')==0 and (feed.get('next_attempt') or 0)>now and feed.get('stale'):
            label='Between scheduled checks'
            issue='Last sweep found no live games. Next check '+time.strftime('%d %b %H:%M:%S IST',time.gmtime(feed['next_attempt']+19800))+'. Play remains unconfirmed.'
        if not current and label in ('Connected','Waiting for eligible match'):label='Feed delayed'
        result['feed']=dict(state=label,current=current,last=feed.get('last_success'),
                            issue=issue,live=counts.get('Live',0),upcoming=counts.get('Upcoming',0),
                            issued=max(issued,default=None),predictions=len(issued),period=feed.get('period_seconds'))
    except (KeyError,TypeError,ValueError,OSError,sqlite3.Error):
        result['feed']=None
    try:
        import rz_live66,roanuz66
        active=roanuz66.scope(c)
        if active and active.get('included'):
            result['feed']=rz_live66.overview72(c,active,now)
            if result.get('site') and rz_live66.grant(c,policy,now):
                # Presentation only. Never write an inferred grant back into policy.
                result['site'].update(fixtures=True,scores=True,forecasts=bool(active.get('forecast') or policy.get('forecasts')),source='Roanuz')
    except (KeyError,TypeError,ValueError,OSError,sqlite3.Error):pass
    return result

def provider34(c,q,gateway=None):
    """Restricted owner adapter. Return only display fields, never the saved key or its binding."""
    import activation,channels44,collector34,meteo_live,news_weather
    import connections62
    import roanuz66
    if q.get('provider')=='roanuz':return roanuz66.owner(c,q)
    names=sorted(set(channels44.HOSTS.values()))
    keyed=(*activation.NAMES,'gemini')
    def snapshot(name):
        row={'name':name,'key':activation.key_state(core.DATA,name) if name in keyed else None}
        try:
            data=collector34.summary(name)
            if name in ('sportmonks','sportradar'):
                import field_watch44
                row['watch44']=field_watch44.report(name)
            row.update({k:data.get(k) for k in ('used','limit','remaining','reset','last_ok','last_attempt',
                         'paused','reason','period_seconds','recommended')})
            # Diagnostics are numeric counters. Never serialize unrecognized provider text or headers.
            detail=data.get('detail') or {}
            row['detail']={k:detail[k] for k in ('http','retry','gap','cache_hits','merged','until',
                           'active','discovery','trial','tool_charges') if type(detail.get(k)) in (int,float,bool)}
            for section,keys in (('windows',('minute','hour','day','month')),
                                 ('tokens',('reports','input','output','cached','tool_input'))):
                values=detail.get(section) or {}
                row['detail'][section]={k:values[k] for k in keys if type(values.get(k)) is int}
            if name=='gemini':
                cfg=news_weather._config()
                ai=news_weather._report(c,time.time(),cfg)
                row.update(project=('prepaid' if ai['prepaid'] else 'free') if cfg else None,
                           verified=bool(ai['verified']),enabled=bool(ai['enabled']),gemini_status=ai['status'])
            if name=='sportmonks':
                row['publication']=connections62.describe(c)
                for key in ('quiet','earliest','complete','pages','measured','play_seconds','header_retry'):
                    if type(detail.get(key)) in (int,float):row['detail'][key]=detail[key]
                row['detail']['vendor']=[n if type(n) in (int,float) else None for n in (detail.get('vendor') or [])[:5]]
                row['detail']['hold']=data.get('reason') or detail.get('hold','')
                receipt=detail.get('recovery',{})
                row['detail']['recovery']={k:receipt[k] for k in ('used','held','reset','sweep','issued','expires') if type(receipt.get(k)) in (float,int)}
                row['detail']['pages_today']=[int(n) for n in detail.get('pages_today',[]) if type(n) is int]
                term=c.execute('select until from major_ctl where k=1').fetchone()
                row.update(major=bool(term),termEnd=term[0] if term else None)
        except (KeyError,ValueError,OSError,TypeError,sqlite3.Error):
            row['unavailable']=True
        return row
    if q=={'op':'provider34','action':'status'}:
        try:
            import stadium53
            cards=stadium53.owner(c,time.time())
        except Exception:cards=[]
        return dict(providers=[snapshot(k) for k in names],venues=list(meteo_live.CATALOG),at=time.time(),stadiums53=cards,roanuz=roanuz66.status(c))
    name=q.get('provider')
    action=q.get('action')
    fields={'op','action','provider','current','confirm'}
    check(name in names and q.get('confirm') is True)
    check(action in ('save','remove','pause','resume','test','term48'))
    if action=='term48':
        check(name=='sportmonks')
        fields.update(('verified','reference','expiry','previous'))
    if action=='test':check(name in ('sportradar','opencricket'))
    if action=='save':
        fields.update(('secret','daily'))
        if 'agreement' in q:
            check(name=='sportmonks' and gateway is not None)
            fields.add('agreement')
        if 'term' in q:
            fields.add('term')
            check(name=='sportmonks' and isinstance(q['term'],dict) and set(q['term']) in (
                {'verified','reference','expiry','previous'},{'verified','expiry','previous'}))
            if 'reference' not in q['term']:
                q['term']=dict(q['term'],reference='Owner confirmation '+str(time.time_ns()))
        if 'station' in q:
            fields.add('station')
            check(name=='openmeteo' and q['station'] in meteo_live.CATALOG)
        check(type(q.get('daily')) is int and 1<=q['daily']<=100000000)
        check(type(q.get('secret')) is str and len(q['secret'])<=512)
        if 'mode' in q:
            fields.add('mode')
            check((name=='gemini' and q['mode'] in ('free','prepaid')) or
                  (name=='sportmonks' and q['mode']=='major'))
        if name not in keyed:check(not q['secret'])
    if action=='remove':check(name in keyed)
    check(set(q)==fields)
    try:acct.reauth(c,q['current'])
    except ValueError:raise PairField('Owner verification failed. Check your current password. After repeated attempts wait a minute.') from None
    try:
        if action=='term48':
            import major_http
            with c:
                major_http.record_term(c,q)
                a.edit(c,'Updated Sportmonks private access window')
            return dict(provider=snapshot(name))
        # Collector serializes key updates with legacy activation and reserves each call separately.
        if action=='test':
            report=collector34.test_schedule(name)
            a.edit(c,'Provider '+name+' · test')
            return dict(diagnostic=dict(http=report['http'],reason=str(report['count'])+' fixtures on this page'))
        notice=''
        if action=='save':
            if 'agreement' in q:connections62.check_agreement(q['agreement'])
            if 'term' in q:
                import major_http
                with c:major_http.record_term(c,q['term'])
            if name in keyed and (name!='openmeteo' or q['secret']):
                collector34.save(name,q['secret'],q['daily'],q.get('mode'))
            else:collector34.set_daily(name,q['daily'])
            if name in ('sportmonks','sportradar','gemini','openmeteo','metnorway'):
                c.commit()
                try:
                    if q.get('agreement',{}).get('kind')=='private':
                        connections62.apply(gateway,q['agreement'],c)
                        notice='Public supplier coverage withdrawn.'
                    else:
                        notice=connections62.validate(name,snapshot(name),q.get('station'))
                        if 'agreement' in q:
                            connections62.apply(gateway,q['agreement'],c,probed=notice.startswith('Connected · live response'))
                            notice+=' Website coverage saved for this host.'
                except activation.Problem as e:
                    notice='Needs attention · '+str(e)[:164]
                except (KeyError,OSError,sqlite3.Error,TypeError,ValueError,RuntimeError):
                    notice='Needs attention · check access dates, DNS and the last service response. No new grant confirmed.'
        elif action=='remove':collector34.remove(name)
        else:collector34.action(name,action)
        a.edit(c,'Provider '+name+' · '+action)
        c.commit()
    except activation.Problem as exc:
        raise PairField(str(exc)[:200]) from None
    except (OSError,sqlite3.Error):
        raise PairField('Protected storage is unavailable. Check disk space and Windows permissions, then refresh before retrying.') from None
    return dict(provider=snapshot(name),notice=notice)

def dispatch(c,q,env,gateway):
    op=q['op']
    if op in ('efficiency52','set52','undo52','profiles53'):
        import gateway52
        return gateway52.owner(c,q)
    if op in ('appearance50','branding50','publish50','undo50','diagnose50','poster50','citation50','media50'):
        import style50
        return style50.owner(c,q)
    if op=='provider34':return provider34(c,q,gateway)
    if q=={'op':'overview34'}:return overview34(c)
    if op=='summary':
        check(q['view']in ('Admin','Operations','Intelligence','Budget','Training','EngineHealth'))
        return summary(c,q['view'])
    if op=='probe50':
        import browser48,relay38
        check(browser48.local(env) and set(q)=={'op'})
        with LOCK:check(membership.limit(CALLS,time.monotonic(),8))
        try:return dict(message=relay38.probe50())
        except (OSError,ValueError):raise PairField('Check the Exchange folder, matching signed versions, clock and pairing key.') from None
    if op!='analytics':
        check(q['confirm']is True)
        if op=='pair49':
            if q.get('transfer') is not True:
                raise PairField('Confirm transfers within existing data grants.')
            if type(q.get('key')) is not str or not re.fullmatch(r'[A-Fa-f0-9]{64}',q['key']) or len(set(bytes.fromhex(q['key'])))<=12:
                raise PairField('Enter the complete 64-character key from Training Manager.')
            if set(q)!={'op','key','current','transfer','confirm'}:
                raise PairField('Check the pairing form fields and current owner password.')
        acct.reauth(c,q['current'])
        if op=='followPC':
            import pc_follow,browser48
            check(browser48.local(env) and set(q)=={'op','enabled','current','confirm'})
            pc_follow.enable(q['enabled'])
            a.edit(c,'Paired laptop signed updates '+('on' if q['enabled'] else 'off'))
            return dict(message='Saved. The next authenticated status will carry your choice.')
        if op=='auto38':
            import intel38
            check(set(q)=={'op','enabled','confirm','current'})
            intel38.toggle(c,q['enabled'])
            a.edit(c,'Automatic Match Intelligence · '+('on' if q['enabled'] else 'paused'))
            return dict(message='Private context schedule saved.')
        if op=='manager':return manager(c,q['action'],env)
        if op=='pair49':
              import browser48,instance49,manager35,sync35
              check(browser48.local(env) and instance49.separate() and q.get('transfer') is True)
              if manager35.status()['role']!='Server' or sync35.config():
                  raise PairField('A new pairing needs an unpaired server. Check Laptop connection.')
              target=core.ROOT/'Exchange'
              target.mkdir(exist_ok=True)
              if target.is_junction() or target.is_symlink() or any(target.iterdir()):
                  raise PairField('The server Exchange folder must be empty and local before first pairing. Check pending files without deleting them.')
              with manager35.guard():
                  check(not sync35.config())
                  sync35.configure(str(target),'Server',q['key'],True)
                  manager35.main('auto',dict(value=True))
              a.edit(c,'Private transfer configured. Awaiting laptop receipt.')
              return dict(message='Key protected on the server. Waiting for authenticated laptop contact.')
        if op=='seo':portal40.settings(c,q['settings'],getattr(gateway,'beta_host',None))
        elif op=='sponsor':
            obj=q['ad']
            if obj is not False:
                check(set(obj)=={'url','text','results','home'} and all(type(obj[k])is bool for k in ('home','results')))
                check((obj['results']or obj['home']) and obj['text'].isprintable()and 1<=len(obj['text'])<=125)
                u=urlsplit(obj['url'])
                check(u.scheme=='https'and u.hostname and re.fullmatch('[A-Za-z0-9.-]+',u.hostname) and not u.username and not u.password and not u.query and not u.fragment and len(obj['url'])<250)
            a.save(c,'sponsor',obj)
        elif op=='reveal':a.edit(c,'Viewed request addresses')
        elif op in ('block','unblock','retention'):a.change(c,q)
        else:raise ValueError()
    return analytics(c,gateway,op=='reveal')
def handle(env,respond,gateway):
    try:
        raw=env['wsgi.input'].read(419841);check(len(raw)<=419840)
        if len(raw)>8192:check(raw.startswith(b'{"op":"poster50",'))
        q=json.loads(raw,object_pairs_hook=membership.no_duplicates);check(type(q)is dict)
        with core.db()as c:data=dispatch(c,q,env,gateway)
        return respond('200 OK',data)
    except PairField as exc:return respond('400 Bad Request',dict(error=str(exc)))
    except (KeyError,IndexError,TypeError,ValueError,AttributeError,RecursionError,OverflowError):
        return respond('400 Bad Request',dict(error='Check the settings, owner password and required permissions.'))
    except Exception:
        return respond('503 Service Unavailable',dict(error='Owner service unavailable. Check the local installation.'))
