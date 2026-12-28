"""Prospective owner laboratory. Never count a replay, a guessed event time or a late forecast."""
import datetime as dt,hashlib,json,logging,math,statistics as stats,sqlite3,threading,time
from collections import defaultdict,Counter
from contextlib import closing
import core,live_costs,condition_ledger as journal
import prospective54
from horizon_audit import Ledger,INVALID,BINS
from condition_samples import _identity
LOG=logging.getLogger(__name__)
def additional(meta,balls,p):
    try:
        import over_forecast
        return over_forecast.forecast(meta,balls,p)
    except Exception as e:
        LOG.warning("Supplement unavailable (%s)",type(e).__name__)
        return {'status':'Unavailable','horizons':{}}
def signals(c,key,m,cut,offset=0):
    try:
        import news_intel
        x=news_intel.snapshot(c,key,m,cut,offset=offset)
        if x['overflow']:return {}
        return dict(facts=sorted(x['features']),opinions=sorted(x['opinions']),refs=x['refs'],version=x['version'])
    except Exception as e:
        LOG.warning('News review unavailable (%s)',type(e).__name__)
        return {}
def news_trial(c,m,p,snap,base,token,cut):
    if not token or (p.get('news') or {}).get('offset') or not snap.get('intel'):return {}
    try:return news_trial_module.infer(c,m,base,snap.get('intel') or {},token,cut)
    except Exception as e:
        LOG.warning('Trial withheld (%s)',type(e).__name__)
        return {}
import news_trial as news_trial_module

def view_trial(c,key,pos,now):
    token=journal.permit(core.DATA,key,now)
    if not token:return {}
    latest=journal._last(c,key,pos)
    if not latest:return {}
    rev,built,_,_,raw,cut=latest[0]
    item=journal._read(raw)
    if item.get('study')!=token:return {}
    t=item.get('trial') or {}
    if not t:return {}
    meta=json.loads(c.execute("select meta from matches where id=?",(key,)).fetchone()[0])
    spec=news_trial_module.current(c,news_trial_module.cohort(meta),token,now)
    if not spec or t['version']!=spec['version']:return {}
    return dict(cut=cut,issued=built,revision=rev,base=t['base'],outputs=t['predictions'],selected=t['selected'])
def witness(key,pos,revision,available,seal):
    return journal.SHA(journal.CANON([key,pos,revision,float(available),seal]))
def publish(key):
    """Read back the committed forecast. Availability is a server observation, never a browser click."""
    try:
        with core.db() as c:
            row=c.execute("""select m.pos,r.revision,r.created,r.seal from matches m join condition_journal r using(id,pos)
                where m.id=? and m.status='Live' and r.kind='revision' and not exists
                (select 1 from outcomes o where o.id=m.id and o.pos=m.pos)
                order by r.revision desc limit 1""",(key,)).fetchone()
            if not row:return
            pos,rev,built,seal=row
            if c.execute("select 1 from live_issues where id=? and pos=? and revision=?",(key,pos,rev)).fetchone():return
            available=float(time.time())
            if available<built:return
            c.execute("""insert or ignore into live_issues select ?,?,?,?,?,?
                         where not exists(select 1 from outcomes where id=? and pos=?)""",
                      (key,pos,rev,available,seal,witness(key,pos,rev,available,seal),key,pos))
    except Exception as e:LOG.warning('Publication unconfirmed (%s)',type(e).__name__)

def issue(c,key,pos,revision,token,marker,received,seq,game):
    r=c.execute("""select p.created,p.result,a.seq,j.created,j.cutoff,j.payload,j.seq,j.seal,i.available,i.proof
        from predictions p join chain a on a.id=p.id and a.pos=p.pos and a.kind='predictions'
        join condition_journal j on j.id=p.id and j.pos=p.pos and j.kind='revision'
        join live_issues i on i.id=j.id and i.pos=j.pos and i.revision=j.revision and i.seal=j.seal
        where p.id=? and p.pos=? and j.revision=?""",(key,pos,revision)).fetchone()
    if r is None:return
    created,raw,anchor,built,cut,blob,index,seal,available,proof=r
    event=marker.get('event')
    if (proof!=witness(key,pos,revision,available,seal) or index>=seq or not event or
            not created<=cut<=built<=available<event<=received<=game.chain[pos][0] or received-event>90):return
    if pos>game.first and game.chain[pos-1][0]>cut:return
    p=json.loads(raw)
    game.valid(pos,created,anchor,p)
    item=journal._read(blob)
    if item['prefix']!=p['prefix'] or item.get('study')!=token:return
    if 'pair54' in marker and not prospective54.validate(item.get('receipt54'),game,p,pos,revision,cut,available,event):
        return
    if any(x['received']>cut or any(x.get(k) is not None and x[k]>cut for k in ('observed','issued'))
           for x in item['snapshot']['records']):return
    if abs((dt.datetime.fromtimestamp(event,dt.timezone.utc).date()-dt.date.fromisoformat(game.date)).days)>1:return
    return p,item,cut,available,event,built

def dataset(c,now,policy,counters,training=False):
    if not policy:return
    keys=set(policy['matches'])
    groups=defaultdict(list)
    for key,meta,n,status in c.execute("""select id,meta,pos,status from matches where id like 'live-%' and pos>0
                                  and status in ('Live','Conflict') order by stamp desc"""):
        if key not in keys:continue
        try:groups[_identity(json.loads(meta))].append((key,meta,n,status))
        except INVALID:counters['identity']+=1
    for game,parts in groups.items():
        if len(set(bool(json.loads(m)['target']) for _,m,_,_ in parts))!=len(parts):
            counters['ambiguous']+=1;continue
        parsed=[]
        for key,meta,n,status in parts:
            try:
                blocked=c.execute("""select 1 from audit where action in ('suspended','study_clock_dispute')
                    and substr(detail,1,length(?)+1)=?||' ' and detail!=?||' Missing, malformed or stale sources' limit 1""",(key,key,key)).fetchone()
                if blocked:counters['disputed']+=1;continue
                g=Ledger(c,key,'Live',meta,n,now)
                if not g.final and (training or status!='Live'):continue
                parsed.append((key,json.loads(meta),g))
            except INVALID:counters['pending']+=1
        paths={key:prospective54.PathProof(c,g,policy) for key,m,g in parsed}
        match_result=None
        if len(parsed)==2:
            (_,m1,a),(_,m2,b)=sorted(parsed,key=lambda x:bool(x[2].target))
            chase=paths[b.id]
            if (a.final and b.final and a.final[0]+1==b.target and a.team!=b.team and a.final[1]<b.started
                    and (chase.legacy or (b.first==0 and chase.terminal.get(0)))):
                match_result='tie' if b.final[0]==b.target-1 else (b.team if b.final[0]>=b.target else a.team)
        settled=max([g.final[1] if g.final else now for _,_,g in parsed]+[0])
        if training and settled>now-2*86400:continue
        for key,m,g in parsed:
            calls=c.execute("""select pos,revision,seq,created,payload from condition_journal
               where id=? and kind='settlement' order by pos""",(key,))
            for i,revision,seq,received,blob in calls:
                if i not in g.chain:continue
                try:
                    marker=journal._read(blob)
                    if not marker.get('event'):
                        counters['no_clock']+=1
                        if (marker.get('pair54') or {}).get('events'):counters['clock_disagreement']+=1
                        continue
                    if not revision:
                        sent=c.execute('select min(available) from live_issues where id=? and pos=?',(key,i)).fetchone()[0]
                        reason=('missing_forecast' if sent is None else
                                'late_issue' if sent>=marker['event'] else 'ineligible_revision')
                        counters[reason]+=1
                        continue
                    import pipeline47
                    if not pipeline47.pair(policy,marker):
                        counters['no_independent_pair']+=1;continue
                    path=paths[key]
                    if 'pair54' in marker and i not in path.clocks:
                        counters['unconfirmed_clock_path']+=1;continue
                    loaded=issue(c,key,i,revision,policy['token'],marker,received,seq,g) if revision else None
                    if not loaded:
                        counters['late_or_unconfirmed']+=1
                        item=c.execute("""select payload from condition_journal where id=? and pos=?
                                          and revision=? and kind='revision'""",(key,i,revision)).fetchone()
                        if item and (journal._read(item[0]).get('receipt54') or {}).get('expires',math.inf)<marker['event']:
                            counters['expired']+=1
                        continue
                    p,payload,cut,issued,event,generated=loaded
                    at=marker.get('settled_at')
                    if marker.get('received')!=received or (at is not None and not received<=at<=now):
                        counters['bad_settlement']+=1;continue
                    b=g.chain[i][2]
                    y=dict(runs=b['runs'],wicket=int(b['wicket']),boundary=int(b['bat'] in (4,6) and not b.get('non_boundary')),extras=int(bool(b['extras'])))
                    r=dict(game=game,day=m['date'],format=m['format'],gender=m['gender'],competition=m['competition'],
                           actual=y,trial=payload.get('trial',{}),authorization=policy['token'],cut=cut,settled=settled)
                    if training:
                        if r['trial']:yield r
                        continue
                    if 'pair54' in marker:
                        valid_labels,verified_legal,final=path.labels(i)
                        if not final and g.final:counters['unverified_suffix']+=1
                        y.update(valid_labels)
                    else:
                        y.update(g.labels(i))
                        verified_legal,final=g.limit,bool(g.final)
                    if 'current' in y:y['current_total']=y['current']+p.get('over',{}).get('scored',0)
                    if final and g.target:y['chase']=int(g.final[0]>=g.target)
                    if final and not g.target and match_result and (path.legacy or
                            (not chase.legacy and path.clocks[i][2]==chase.clocks[0][2]
                             and path.clocks[g.cursor-1][1]<chase.clocks[0][0])):
                        y['match']=match_result
                    yield dict(r,key=key,pos=i,pairedClock54=i in path.clocks,generated=generated,settled_at=at,issued=issued,event=event,received=received,revision=revision,p=p,
                               ledger=g,final=final,verifiedLegal=verified_legal,receipt54=payload.get('receipt54'),
                               base=payload['base'],shadow=payload.get('shadow',{}),
                               field_pairs=payload.get('field_pairs',{}),variant=payload.get('variant'),
                               features=payload.get('features',{}),gate=payload.get('gating44'),
                               paired=marker.get('decision')=='Eligible' and len(set(marker.get('sources',[])))>=2)
                except INVALID:counters['invalid']+=1

class Summary:
    def __init__(self):
        self.audit54=prospective54.Matrix()
        self.acc=defaultdict(lambda:[0,0.,0.,0.,0,0])
        self.bins=defaultdict(lambda:[0,0.,0.])
        self.bin_games=defaultdict(set)
        self.days=defaultdict(lambda:[0,0.,0.,0.])
        self.counts=Counter()
        self.groups=defaultdict(set)
        self.recent=[]
        self.completed=set()
        self.latency=[]
        self.engine_games=defaultdict(set)
    def event(self,row):
        p,y,game=row['p'],row['actual'],row['game']
        self.audit54.add(row)
        self.groups[(row['competition'],row['format'],row['gender'])].add(game)
        if row['final']:self.completed.add(game)
        self.latency.append(row['received']-row['event'])
        def add(name,kind,loss,log=0.,bias=0.,covered=None):
            if not all(math.isfinite(x) for x in (loss,log,bias)):return
            rec=self.acc[name,kind]
            rec[0]+=1;rec[1]+=loss;rec[2]+=log;rec[3]+=bias
            if covered is not None:rec[4]+=int(covered);rec[5]+=1
            self.engine_games[name,kind].add(game)
        def binary(label,q,t):
            if type(q) in (int,float) and 0<=q<=1:
                add(label,'Brier',(q-t)**2,news_trial_module.bce(q,t),q-t)
        def distribution(label,d,actual,bins):
            if type(d) is dict and all(type(d.get(k)) in (int,float) and 0<=d[k]<=1 for k in bins) and math.isclose(sum(d[k] for k in bins),1):
                add(label,'Multi Brier',sum((d[k]-int(k==actual))**2 for k in bins),-math.log(max(1e-8,d[actual])))
        def runs(label,pred,target,lo=None,hi=None):
            if type(pred) in (float,int):add(label,'MAE',abs(pred-target),bias=pred-target,
                    covered=lo<=target<=hi if lo is not None and hi is not None else None)
        def scored(k,label,val,interval=None):
            if k=='ball':
                result=str(y['runs']);distribution(label,val,result if result in BINS else 'other',BINS)
            elif k in y and k=='chase':binary(label,val,y['chase'])
            elif k in y:runs(label,val,y[k],*(interval or [None,None]))
        q=p['probs']['wicket']
        binary('Wicket · selected',q,y['wicket'])
        binary('Format · '+row['format']+' · wicket',q,y['wicket'])
        # A pre-event empirical reference, using the innings prefix only.
        previous=row['ledger'].chain
        prior=[int(z[2]['wicket']) for pos,z in previous.items() if pos<row['pos']]
        if prior:
            binary('Prefix rate · reference',(sum(prior)+0.5)/(len(prior)+1),y['wicket'])
            binary('Prefix rate · selected on same sample',q,y['wicket'])
        challenger=p.get('six29') or {}
        if (challenger and challenger.get('state')==p.get('prefix') and challenger.get('state') and
            challenger.get('scope')=='Prospective shadow' and challenger.get('weight')==0 and
            challenger['trained']<=challenger['built']<=row['issued']<row['event']):
            for label,q6 in zip((*challenger['names'],'Combined'),[*challenger['probabilities'],challenger['blend']],strict=True):
                binary('Six · '+challenger['version'][:10]+' · '+label,q6,y['wicket'])
            new=challenger.get('calibration30') or {}
            if new and new.get('weight')==0:
                binary('Reweighted context',new['context'],y['wicket'])
                distribution('Temperature calibration',dict(zip(('0','1','2','3','4','6','other'),new['runs'],strict=True)),str(y['runs']) if str(y['runs']) in BINS else 'other',BINS)
            if challenger.get('study31'):
                import study31
                s31=challenger['study31']
                if study31.valid(s31,challenger['state'],row['issued'],q):
                    binary('Behaviour · '+s31['version'][:10]+' · control',q,y['wicket'])
                    binary('Behaviour · '+s31['version'][:10]+' · candidate',s31['q'],y['wicket'])
                    for k,value in s31['scores'].items():binary('Behaviour · '+s31['version'][:10]+' · '+k,value,y['wicket'])
            surf=challenger.get('surface') or {}
            if surf and surf['weight']==0:
                for label,surface_p in zip(surf['labels'],surf['estimates'],strict=True):
                    binary('Ground · '+surf['version'][:10]+' · '+label,surface_p,y['wicket'])
            distribution('Six · next runs',challenger['runs'],str(y['runs']) if str(y['runs']) in BINS else 'other',BINS)
        if 'innings' in y and row['final'] and p.get('residual30'):
            import residual30
            final=p['expanded']['horizons']['innings']
            trial=p['residual30']
            if final['status']=='Enabled' and residual30.eligible(trial,final['value'],p['prefix'],row['issued']):
                runs('Competition innings · paired control',final['value'],y['innings'])
                runs('Competition innings · challenger',trial['value'],y['innings'])
        # ensemble_wicket is the selected policy probability, even when a single
        # engine won. Score only a sealed calibrated combination as the blend.
        five=(row.get('receipt54') or {}).get('five')
        if five is None and p.get('wicket_method')=='ensemble' and not (p.get('news') or {}).get('offset'):
            five=p.get('ensemble_wicket')
        binary('Wicket · five-engine blend',five,y['wicket'])
        for item in p['engines']:binary('Wicket · '+item['name'],item.get('wicket'),y['wicket'])
        for task in ('extras','boundary'):binary(task,p['probs'].get(task),y[task])
        group=' · '.join((row['competition'],row['format'],row['gender']))
        binary('Competition · '+group,q,y['wicket'])
        self.bin_games[min(9,int(q*10))].add(game)
        a=self.bins[min(9,int(q*10))];a[0]+=1;a[1]+=q;a[2]+=y['wicket']
        d=self.days[row['day']];d[0]+=1;d[1]+=(q-y['wicket'])**2;d[2]+=q;d[3]+=y['wicket']
        scored('ball','ball · simulation',p['probs'])
        extra=p.get('supplement') or {}
        for block in (p.get('expanded') or {},extra):
            for k,x in block.get('horizons',{}).items():
                if x.get('status')!='Enabled':continue
                if k=='current_total' and 'current' in y:y[k]=y['current']+x['scored']
                scored(k,k+' · ensemble',x.get('value'),[x.get('low'),x.get('high')])
                scored(k,row['format']+' · '+k,x.get('value'),[x.get('low'),x.get('high')])
                intervals=extra.get('candidate_intervals',{}).get(k) or []
                for j,(name,val) in enumerate(zip(block.get('names') or [],x['candidates'])):
                    scored(k,k+' · '+name,val,intervals[j] if j<len(intervals) else None)
        for k in y:
            item=(p.get('increments',{}).get(k) if k.isdigit() else
                 {'current':p['over'],'next':p.get('next_over'),'innings':p['innings'],'current_total':p['over'].get('total')}.get(k))
            if item:
                runs(k+' · simulation',item.get('mean'),y[k],item.get('low'),item.get('high'))
        g=row['ledger']
        for k,x in p.get('checkpoints',{}).items():
            if not str(k).isdigit():continue
            stop=int(k)*g.unit
            z=g.reached(stop)
            if g.states[row['pos']][1]<stop<=min(g.limit,row.get('verifiedLegal',g.limit)) and z is not None:runs('Checkpoint '+str(k),x['mean'],z,x['low'],x['high'])
        if 'chase' in y:binary('Chase · simulation',p['innings'].get('win'),y['chase'])
        match=p.get('match') or {}
        if 'match' in y and match.get('status')=='Enabled':
            outcome='tie' if y['match']=='tie' else 'win1' if match.get('team1')==y['match'] else 'win2'
            distribution('Match · regulation',match,outcome,('win1','win2','tie'))
        t=row['trial']
        if t and t.get('predictions'):
            for name,values in [('Control',t['base']),*t['predictions'].items()]:
                binary('News · '+name,values['wicket'],y['wicket'])
                runs('News · '+name,values['runs'],y['runs'])
            selected=t['predictions'].get(t.get('selected'))
            if selected:
                for tag,omitted in t.get('without',{}).items():
                    for arm,values in (('with',selected),('without',omitted)):
                        label='News feature · '+tag+' · '+arm
                        if 'wicket' in omitted:binary(label,values['wicket'],y['wicket'])
                        if 'runs' in omitted:runs(label,values['runs'],y['runs'])
        for field,tasks in row.get('field_pairs',{}).items():
            for k,pair in tasks.items():
                if k not in y or k=='match':continue
                for arm,v in zip(('with','without'),pair):
                    label='Condition offset · '+field+' · '+k+' · '+arm
                    if k in ('wicket','boundary','extras','chase'):binary(label,v,y[k])
                    else:runs(label,v,y[k])
        for k,v in row['shadow'].items():
            if k not in y or k=='match':continue
            if k in ('wicket','boundary','extras','chase'):binary('Conditions · '+k,v,y[k])
            else:runs('Conditions · '+k,v,y[k])
        self.recent.append([row['key'],row['pos']+1,row['revision'],row['issued'],row['event'],row['received'],q,y['runs'],y['wicket'],row.get('generated'),row.get('settled_at')])
        if len(self.recent)>60:self.recent=sorted(self.recent,key=lambda x:x[4],reverse=True)[:30]
    def report(self):
        result=[]
        for (name,kind),(n,loss,log,bias,hits,trials) in sorted(self.acc.items()):
            result.append([name,kind,n,len(self.engine_games[name,kind]),loss/n,log/n if 'Brier' in kind else None,
                           bias/n if kind!='Multi Brier' else None,hits/trials if trials else None])
        days=sorted(self.days)
        drift=dict(state='Awaiting 20 separate match dates')
        if len(days)>=20:
            v=[self.days[d][1]/self.days[d][0] for d in days[-20:]]
            gap=stats.fmean(v[10:])-stats.fmean(v[:10])
            error=math.sqrt((stats.variance(v[10:])+stats.variance(v[:10]))/10)
            drift=dict(state='Review deterioration' if gap>max(.001,2*error) else 'No alert on recent dates',change=gap)
        return dict(metrics=result,calibration=[[k,n,a/n,b/n] for k,(n,a,b) in sorted(self.bins.items()) if n>=30 and len(self.bin_games[k])>=5],
                    groups=[[*k,len(v)] for k,v in sorted(self.groups.items())],completed=len(self.completed),
                    recent=sorted(self.recent,key=lambda x:x[4],reverse=True)[:30],
                    eligible=len(self.latency),games=len(set().union(*self.groups.values())),drift=drift,
                    median=stats.median(self.latency) if self.latency else None,
                    p95=sorted(self.latency)[math.ceil(.95*len(self.latency))-1] if self.latency else None,
                    excluded=dict(self.counts),independent54=self.audit54.report())

_cache={}
_guard=threading.Lock()
def compute(c,now,cfg,bank=None):
    import integrity
    z=Summary()
    if cfg:
        integrity.verify(c)
        z.audit54.inventory(c,cfg)
        for row in dataset(c,now,cfg,z.counts):
            z.event(row)
            if bank is not None and row.get('paired'):
                import gating44
                gating44.collect(bank,row,now)
    return z.report()
def refresh(data):
    try:
        cfg=journal._policy(data,time.time())
        if not cfg:return
        with core.db() as c,closing(sqlite3.connect("")) as dest:
            c.backup(dest,pages=100,sleep=.04)
            moment=time.time()
            import gating44,channels44
            bank={} if not channels44.paused('gating44') else None
            report=compute(dest,moment,cfg,bank)
            if bank is not None:gating44.publish(data,cfg,moment,bank)
        _cache[data,cfg['token']]=(moment,report)
    except Exception as exc:
        LOG.warning("Lab check failed (%s)",type(exc).__name__)
        _cache.clear()
    finally:_guard.release()
def monitor():
    while True:
        try:
            import channels44
            import pipeline47
            pipeline47.pulse('validation','Checking eligible matches')
            if not channels44.due('live_validation'):
                pipeline47.pulse('validation','Paused, stopped or outside schedule')
                time.sleep(15)
                continue
            cfg=journal._policy(core.DATA,time.time())
            if cfg and _guard.acquire(False):refresh(core.DATA)
            if not cfg:_cache.clear()
            pipeline47.pulse('validation',('Waiting for authorized pair' if not cfg else
                'Assessment completed' if (core.DATA,cfg.get('token')) in _cache else 'Awaiting assessment'))
            channels44.observed('live_validation','Checked' if cfg else 'Off')
        except Exception as exc:
            channels44.observed('live_validation','Error')
            LOG.warning("Lab monitor (%s)",type(exc).__name__)
        time.sleep(180)
def dashboard(health):
    import news_intel,worker
    now=time.time()
    cfg=journal._policy(core.DATA,now)
    cachekey=(core.DATA,cfg.get('token'))
    at,report=_cache.get(cachekey,(None,Summary().report()))
    import channels44
    if cfg and (not at or now-at>45) and not _guard.locked() and channels44.due('live_validation') and _guard.acquire(False):
        threading.Thread(target=refresh,args=(core.DATA,),daemon=True).start()
    with core.db() as c:
        budget=live_costs.screen(c,core.DATA,now)
        receipts=c.execute("select count(*),coalesce(sum(missed),0),avg(age) from live_receipts").fetchone()
        attempts=c.execute("select count(*) from live_issues").fetchone()[0]
        first=c.execute("select count(*) from live_receipts r where pos>0 and not exists (select 1 from live_receipts z where z.id=r.id and z.pos<r.pos)").fetchone()[0]
        suspended=c.execute("select count(*) from audit where action='suspended'").fetchone()[0]
        latest=[list(row) for row in c.execute("select id,pos+1,revision,available from live_issues order by available desc limit 10")]
        rows=[]
        if cfg:
            for built,cohort,mode,raw,through in c.execute("select created,cohort,decision,report,through_day from live_decisions where approval=? order by seq desc limit 12",(cfg['token'],)):
                r=json.loads(raw)
                rows.append(dict(created=built,cohort=cohort,state=mode,reason=r.get('reason'),games=r.get('games'),
                                 split=r.get('split'),winner=r.get('winner'),holdout=r.get('holdout'),through=through))
        return dict(budget=budget,authorized=bool(cfg),allowlist=len(cfg.get('matches',[])),asof=at,
                    major54=prospective54.single_source(c),
                    offline=worker.offline(),daily=worker.setting(c),calls=worker.general_calls(c),
                    reviewing=bool(cfg and _guard.locked()),report=report,news=news_intel.admin(c),decisions=rows,
                    intake=dict(receipts=receipts[0],missed=receipts[1],age=receipts[2],published=attempts,
                                latest=latest,suspended=suspended,joinedLate=first))
def control(q,health):
    action=q['action']
    if action=='laboratory':
        if set(q)!={'action'}:raise ValueError()
    elif action=='budget':
        if set(q)!={'action','settings'} or type(q.get('settings')) is not dict:raise ValueError()
        with core.db() as c:
            c.execute("begin immediate")
            live_costs.approve(c,q["settings"],time.time())
    elif action in ("pauseStudy","rollbackStudy"):
        if set(q)!={'action','confirm'} or q.get('confirm') is not True:raise ValueError()
        with core.db() as c:
            c.execute('begin immediate')
            if action=='pauseStudy':
                c.execute("update live_controls set paused=1-paused")
            else:
                for name,token in list(c.execute("select distinct cohort,approval from live_decisions where decision='Shadow'")):
                    news_trial_module.append(c,time.time(),name,token,'Rollback','',{'reason':'Owner restored frozen baseline'},None)
                c.execute('update live_controls set paused=1')
    else:raise ValueError()
    return {'laboratory':dashboard(health)}
def weekly(c,data,now):
    cfg=journal._policy(data,now)
    if (data/'server35.flag').exists():return {'state':'PC training only'}
    if not cfg or c.execute('select paused from live_controls').fetchone()[0]:return {'state':'Off'}
    limited=[]
    for r in dataset(c,now,cfg,Counter(),training=True):
        if len(limited)>=50000:return {'state':'Study exceeds local training capacity. Use an isolated trainer.'}
        limited.append(r)
    return news_trial_module.learn(data,c,now,limited)


def permitted_positions(c,data,now):
    cfg=journal._policy(data,now)
    if not cfg:return set()
    return {(r['key'],r['pos']) for r in dataset(c,now,cfg,Counter()) if r['final'] and r['settled']<=now-2*86400}

