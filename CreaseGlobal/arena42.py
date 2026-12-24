"""Protected read projections and reauthenticated controls. Never accept metrics over HTTP."""
import json,time,math,sqlite3,collections as co
from contextlib import closing
import core,accounts40,manager35,desk40,control39,meta42 as meta,reward42,timing42
from meta42 import check,lab
MESSAGES={
'coverage43':[
 ('Verify outcome clocks','Compare Sportmonks deliveries with authorized independent Sportradar event times and corrections. Measure paired coverage before any new plan.'),
 ('घटना का समय','अनुमत Sportradar और Sportmonks घटनाओं का समय, सुधार और कवरेज जाँचें।'),
 ('Event timing','Authorized Sportradar aur Sportmonks delivery times, corrections aur coverage compare karein.')],
'dataset43':[
 ('Missing historical evidence','Seek dated ball-tracking tags, pitch notes and archived forecasts with observation and publication times. Verify retained training rights first.'),
 ('डेटा की कमी','समय सहित शॉट, पिच और पुराने मौसम पूर्वानुमान खोजें। संग्रह और प्रशिक्षण की अनुमति जाँचें।'),
 ('Data gap','Time-stamped shot tags, pitch reports aur archived forecasts ki storage aur training permission check karein.')],
'model43':[
 ('Probability calibration','Compare a regularized log-odds intercept with a loss-weighted blend on new match days. Keep frozen test labels separate.'),
 ('संभावना की जाँच','नए मैचों पर सीमित कैलिब्रेशन और भारित मिश्रण की तुलना करें। अंतिम परीक्षण अलग रखें।'),
 ('Calibration check','Naye match days par calibrated intercept aur loss-weighted blend ko test karein. Final holdout alag rakhein.')],
'infra43':[
 ('Capacity investigation','Measure worker wait and queue depth on separate training and serving hosts. Benchmark a bounded shared cache before adding infrastructure.'),
 ('क्षमता की जाँच','प्रशिक्षण और वितरण अलग रखकर कतार और साझा कैश जाँचें।'),
 ('Capacity check','Laptop training aur server delivery alag rakhkar queue depth aur shared cache compare karein.')],
'evidence': [('Missing evidence','Obtain permission and dated observations before testing.'),
 ('साक्ष्य उपलब्ध नहीं','अनुमति और सही समय वाले रिकॉर्ड मिलने पर ही जाँच करें।'),
 ('Evidence pending','Permission aur dated observations milne par hi test karein.')],
'experiment':[('Development comparison','Test form, venue and pressure on earlier matches.'),
 ('प्रयोग','फॉर्म, मैदान और दबाव की तुलना पुराने मैचों पर करें।'),
 ('Development test','Purane matches par form, venue aur pressure compare karein.')],
'analysis':[('Challenger review','Review matched calibration and loss. Keep the current live model.'),
 ('मॉडल की समीक्षा','कैलिब्रेशन और त्रुटि की तुलना करें। मौजूदा मॉडल जारी रखें।'),
 ('Challenger review','Calibration aur loss dekhein. Live model abhi same rakhein.')],
'forward':[('Independent results missing','Verify an authorized timestamped settlement pair. Additional access needs a quote.'),
 ('स्वतंत्र परिणाम नहीं','दो अनुमत स्रोतों पर नतीजे का समय जाँचें। नई सेवा के लिए भाव लें।'),
 ('Independent result pending','Do authorized feeds ki outcome timing verify karein. Nayi service ka quote chahiye.')],
'pair':[('No server handoff','Pair the laptop and server only over an approved encrypted transfer.'),
 ('सर्वर से संपर्क नहीं','लैपटॉप और सर्वर को स्वीकृत सुरक्षित माध्यम से जोड़ें।'),
 ('Server sync pending','Approved secure transfer se laptop aur server pair karein.')],
'bias':[('Forecast regression','Compare phase calibration on development matches before changing the ensemble.'),
 ('त्रुटि बढ़ी','मॉडल बदलने से पहले अलग मैचों में हर चरण की जाँच करें।'),
 ('Model review','Model badalne se pehle phase-wise calibration compare karein.')],
'budget':[('Ledger alert','Check the ledger and existing authorizations. No automatic spending increase.'),
 ('खर्च की चेतावनी','सीमा और खर्च की जाँच करें।'),('Budget alert','Ledger aur limits verify karein.')],
'latency':[('Publication delay','Compare feature, inference and delivery timings on identical states.'),
 ('पूर्वानुमान में देरी','एक जैसी स्थिति में हर चरण का समय जाँचें।'),
 ('Forecast slow','Same state par timing ka breakdown dekhein.')]}
def card(row,lang,status):
    obj=json.loads(row['body']);kind=row['kind']
    title,proposal=MESSAGES[kind][{'en':0,'hi':1,'hinglish':2}[lang]]
    decision=row['status']
    possible=[]if decision in ('Resolved','Rejected')else ['resolve','later','reject']
    if decision in ('Open','Later'):possible.append('approve')
    if status in ('Retry','Queued')and decision in ('Open','Approved','Later'):possible.append('run')
    external=kind in ('pair','forward','evidence','coverage43','dataset43','infra43')
    return dict(result=obj.get('decision'),id=row['id'],job=row['job'],at=row['at'],status=decision,problem=title+' · '+obj.get('worker',''),
       evidence=obj['evidence'],proposal=proposal,benefit='Check timing and coverage before any new commitment' if external else 'Measure errors without changing customer forecasts',
       confidence='Observed gap · benefit unmeasured' if external else 'Development evidence only',
       resources='Verified source permissions and matching timestamps' if external else 'Existing local resources',
       cost='Verify terms and approve any new costs separately' if kind in ('forward','evidence','coverage43','dataset43','infra43')else '₹0 additional',
       risk='Requires owner verification'if external else 'Low',owner='Owner access required'if external else 'Local research only',
       availableActions=possible)
def advice(c,lang):
    return [card(r,lang,r['state'])for r in c.execute("""select a.*,w.status as state from advice a left join work w on w.id=a.job
        where a.until<=? order by a.at desc limit 80""",(time.time(),))]
def jobs(c):
    out=[]
    for row in c.execute("""select w.*,a.sha,a.body from work w left join artifacts a on a.id=w.id order by created desc limit 40"""):
        data=json.loads(row['config'])
        item=dict(data,id=row['id'],at=row['finished']or row['created'],state=row['status'],result=row['detail']or 'Awaiting evaluation',
           action='Supervisor · standard queue',lead=row['lead'])
        if row['body']:
            check(meta.hashlib.sha256(row['body'].encode()).hexdigest()==row['sha'])
            report=json.loads(row['body'])
            decisions=report['contrasts']['phase selector']
            item.update(action='Shadow only · no deployment',engine='All six',digest=report['digest'])
            extra=report.get('correction43')
            if extra:
                check(extra['weight']==0 and extra['seal']==lab.m.ident(extra['plan']))
                item['diagnostics43']=dict(scores={k:{p:q[p]for p in ('n','brier','loss','ece')}
                     for k,q in extra['scores'].items()},workerSupport=extra['support'],windows=extra.get('windows',{}))
            for label,f in report['slices'].items():
                if not label.startswith('league/'):continue
                a=f['metrics']
                out.append(dict(item,league=label[7:],engine=f['best'],id=row['id']+'-'+meta.digest(label)[:10],
                   objective='League slice · same development study',evidence=f"{f['n']} attempts · lowest observed Brier · {f['best']}",
                   result=f"Phase selector {a[-2]['brier']:.8f} → {a[-1]['brier']:.8f}",slice=True))
        out.append(item)
    return out
def system():
    try:return meta.system_status()
    except Exception:return dict(paired=False,live=None,target=75)
def status(lang='en'):
    check(lang in ('en','hi','hinglish'))
    now=time.time();sys=system()
    try:net=control39.report()
    except Exception:net={}
    if (core.DATA/'server35.flag').exists():
        import receipt48
        remote=receipt48.remote()
        # Private status only. Never source scores, promotions or rewards from an exchange message.
        net=dict(net,master=remote.get('master',dict(stage='Waiting for laptop report')),workers=remote.get('workers',[]))
    with meta.db()as c:
        profiles={i:json.loads(b)for i,b in c.execute('select i,body from registry where rev=?',(meta.REV,))}
        controls=meta.prefs(c);scores=reward42.snapshot(c,now);tasks=jobs(c)
        tips=advice(c,lang)
        reviews=[]
        for k,period in meta.PERIODS.items():
            v=meta.latest(c,k);at=v['at']if v else None
            reviews.append(dict(label=k,last=at,next=at+period if at else None,summary=json.loads(v['body'])['summary'] if v else 'Waiting for first supervised check'))
        past=list(c.execute("select kind,ref,body from journal where kind in ('Evaluated','Held','Retry','Paused') order by seq desc limit 100"))
    workers=[]
    for i,profile in profiles.items():
        w=next((r for r in net.get('workers',[])if r['i']==i),dict(i=i,status='No worker receipt',processed=0,training=0,units='records'))
        stats=scores[i].copy()
        verified=[f"{r['reason']} · {r['matches']} matches · {r['score']:.2f}"for r in stats.pop('history')]
        stats.pop('pending',None)
        if not (controls['adaptive'] and controls['rewards'] and meta.enabled(controls)):stats.update(allocation=1,expires=None)
        work=[r for r in tasks if not r.get('slice')and i in r['workers']]
        active=[r for r in work if r['state']in ('Queued','Retry','Running')]
        keys={r['id']for r in work}
        history=[f"{s} · {r[:10]} · {json.loads(v).get('reason')or json.loads(v).get('decision','')}"for s,r,v in past if r in keys]
        workers.append({**w,**profile,**stats,'assignment':(active[0]['format']+' · '+active[0]['objective'])if active else w.get('missing')or profile['objective'],
          'successes':sum(v['state']=='Evaluated'for v in work),'failures':sum(v['state']=='Held'for v in work),
          'history':(verified+history)[:20]})
    alerts=[str(n)+' held · '+str(k) for k,n in net.get('alerts',[])]
    if not controls['training']:alerts.append('Automatic training paused')
    if controls['emergency']:alerts.append('Discretionary optimization stopped')
    if net.get('master',{}).get('stale'):alerts.append('No recent supervisor heartbeat')
    if sys.get('live')is None:alerts.append('Independent count awaiting a current verification check')
    if sys.get('live')==0:alerts.append('Independent outcomes pending · reward rankings withheld')
    if not sys.get('paired'):alerts.append('Laptop and server are unpaired')
    latency=timing42.report()
    for v in latency:
        if v['stage']=='Receipt to publication' and v['n']>=20 and v['p95']>200:alerts.append('Observed p95 publication time exceeds 200 ms')
    return dict(workers=workers,controls=controls,jobs=tasks,suggestions=tips,latency=latency,reviews=reviews,
        engines=meta.scorecard(net),master=net.get('master',{}),alerts=alerts,verified=sys.get('live'),target=sys.get('target',75))
def allowed_deployment():
    if not meta.path().exists():return False
    try:
        with meta.db()as c:
            f=meta.prefs(c)
            return f['deployment']and meta.enabled(f) and f['training']
    except Exception:return False
def set_flag(c,k,v):
    check(k in meta.DEFAULT and type(v)is bool)
    c.execute('insert or replace into flags values(?,?)',(k,int(v)))
def action(c,id,act):
    item=c.execute('select * from advice where id=?',(id,)).fetchone()
    check(item and item['until']<=time.time())
    row=c.execute('select status from work where id=?',(item['job'],)).fetchone()
    check(act in card(item,'en',row[0]if row else None)['availableActions'])
    now=time.time()
    if act=='run':
        p=meta.prefs(c)
        check(meta.enabled(p) and p['training']and p['research'] and not (core.DATA/'server35.flag').exists())
        check(c.execute("update work set priority=1 where id=? and status in ('Queued','Retry')",(item['job'],)).rowcount)
    state={'resolve':'Resolved','later':'Later','approve':'Approved','run':'Prioritized','reject':'Rejected'}[act]
    if act=='reject' and row and row[0]in ('Queued','Retry'):
        c.execute("update work set status='Declined' where id=?",(item['job'],))
    c.execute('update advice set status=?,until=? where id=?',(state,now+86400 if act=='later' else 0,id))
    meta.journal(c,'Advisory decision',id,dict(action=act))
    return 'Prioritized for the next eligible supervisor cycle.' if act=='run' else state+' · no outside commitment.'
def change(c,k,value):
    check(type(value)is bool)
    if k=='reset' or (k in ('rewards','adaptive')and not value):
        reward42.reset(c,time.time())
        c.execute("update work set priority=0 where status in ('Retry','Queued')")
    if k=='training':
        manager35.main('auto',dict(value=value))
    elif k!='reset':set_flag(c,k,value)
    meta.journal(c,'Control',k,dict(value=value))
    if k=='deployment':return 'Existing verified research eligibility only. No production model authority granted.'
    return 'Saved. In-flight work checks this setting at the next safe boundary.'
def dispatch(q,env):
    check(type(q)is dict and type(q.get('op'))is str)
    lang=q.get('lang','en')
    check(lang in ('en','hi','hinglish'))
    op=q['op']
    if op=='status':return status(lang)
    check(op in ('suggest','control')and q['confirm'] is True)
    with core.db()as users:
        accounts40.reauth(users,q['current'])
        if op=='control' and q['name']=='rollback':
            check(q.get('value')is True)
            p=core.DATA/'manager35'
            if (core.DATA/'server35.flag').exists():check((p/'prior.dpapi').is_file())
            else:
                f=p/'experiments.db'
                check(f.is_file())
                with closing(sqlite3.connect(f.as_uri()+'?mode=ro',uri=True)) as d:
                    check(d.execute('select 1 from selected where prior is not null and prior!=? limit 1',('',)).fetchone())
            message=desk40.manager(users,'rollback',env)['message']
            with meta.db()as c:meta.journal(c,'Rollback request','isolated staging',dict(result=message))
        else:
            with meta.db()as c:
                c.execute('begin immediate')
                message=change(c,q['name'],q['value'])if op=='control' else action(c,q['id'],q['action'])
        desk40.a.edit(users,'Meta Intelligence · '+op)
    return dict(status(lang),message=message)
def handle(env,respond):
    import membership
    try:
        raw=env['wsgi.input'].read(4097)
        check(len(raw)<=4096)
        q=json.loads(raw,object_pairs_hook=membership.no_duplicates)
        return respond('200 OK',dispatch(q,env))
    except (ValueError,AttributeError,OverflowError,TypeError,KeyError,RecursionError):
        return respond('403 Forbidden',dict(error='Check the action, owner password and current supervisor settings.'))
    except Exception:return respond('503 Service Unavailable',dict(error='Performance records temporarily unavailable.'))
def question():
    x=status('hinglish')
    best=sorted([v for v in x['workers']if v['score']is not None],key=lambda r:-r['score'])
    scores=x['engines'][:6]
    out=[('Verified leader · '+best[0]['label']) if best else 'Independent live evidence kam hai. Worker ranking abhi pending hai.']
    if scores:
        b=min(scores,key=lambda v:v['brier'])
        out.append(f"Historical wicket study · {b['name']} had lowest Brier {b['brier']:.8f} on {b['n']} attempts. Live accuracy alag hai.")
    out.extend(z['problem']+' · '+z['evidence']for z in x['suggestions'][:4])
    if best:out.append('Last verified change · '+str(best[0]['history'][:1]))
    leagues=[v for v in x['jobs']if v.get('slice')]
    if leagues:
        z=min(leagues,key=lambda r:int(r['evidence'].split(' ')[0]))
        out.append(z['league']+' · smallest eligible replay slice · '+z['evidence']+' · seek additional dated scorebooks')
    out.extend(x['alerts'])
    out.extend(f"{v['stage']} · p95 {v['p95']} ms" for v in x['latency']if v['n'])
    out.append('Winner research needs pre-result paired forecasts and outcomes. Compare reliability, Brier and log loss on later matches. No paid upgrade has demonstrated a verified incremental benefit.')
    out.extend(z['format']+' · '+z['result']for z in [j for j in x['jobs']if not j.get('slice')and j['state']=='Evaluated'][:4])
    return '\n'.join(out)[:3400]
def prioritize():
    with meta.db()as c:
        c.execute('begin immediate')
        v=c.execute("""select a.id from advice a join work w on w.id=a.job where a.status='Approved' and
                    w.status in ('Queued','Retry') order by a.at limit 1""").fetchone()
        return action(c,v[0],'run') if v else 'No approved pending experiment. Review suggestions in AI Performance Arena.'
