"""Owner-only, frozen-prefix wicket ablations. Never read by production inference."""
import math, time, json
import ai_health, core, engine_global as eg, review17
VERSION='research-mix-1'

def _validate(q):
    require=core.require
    require(type(q) is dict and q.get('op')=='components')
    if len(q)==1:return
    require(set(q)=={'op','revision','weights','enabled','review'})
    require(type(q['revision']) is int and 0<=q['revision']<2**53 and type(q['review']) is bool)
    require(type(q['weights']) is list and len(q['weights'])==5 and
            all(type(x) is int and 0<=x<=1000 for x in q['weights']))
    require(type(q['enabled']) is list and len(q['enabled'])==5 and
            all(type(x) is bool for x in q['enabled']))
    require(any(v and on for v,on in zip(q['weights'],q['enabled'])))

def _compare(packet,q):
    # Uncalibrated probability pooling only. No post-hoc application of the
    # champion's calibration transform or production cricket rules.
    doc=dict(packet)
    seal=doc.pop('seal')
    core.require(review17.digest(doc)==seal and doc['version']==review17.VERSION and
                 doc['published'] is None and doc['review_status'] in ('WARNING','CHECKS PASSED'))
    proof=doc['proof']
    core.require(proof['selected']['verified'] and proof['model']['version']==eg.VERSION)
    votes=proof['engines']
    core.require([v['name'] for v in votes]==list(eg.NAMES) and
                 all(v['status']=='Executed' and 0<=v['wicket']<=1 for v in votes))
    active=[w if on else 0 for w,on in zip(q['weights'],q['enabled'])]
    total=sum(active)
    core.require(total>0)
    effective=[w/total for w in active]
    estimate=math.fsum(w*v['wicket'] for w,v in zip(effective,votes))
    reference=proof['selected']['pre_rules']
    core.require(0<=estimate<=1 and 0<=reference<=1)
    explanation=None
    if q['review']:
        # An arithmetic check specific to this hypothetical mix, never reuse
        # the baseline's narrative, publication or reviewer status for it.
        core.require(math.isclose(estimate,sum(w*v['wicket'] for w,v in zip(active,votes))/total,abs_tol=1e-12))
        explanation='Replay mein '+str(sum(w>0 for w in active))+' wicket estimates ka mix hai. '+(
            'Reference se farq '+format(100*(estimate-reference),'+.4f')+' percentage points hai. Accuracy verify nahi hui.')
    return dict(reference=reference,estimate=estimate,effective=effective,review=explanation,
                state=doc['state']['id'],forecast=doc['forecast_id'],model=proof['model']['sha256'],
                votes=[v['wicket'] for v in votes],version=VERSION,scope='Replay only · pre-rule, uncalibrated')

def report(q):
    _validate(q)
    replay=ai_health.report()['replay']
    core.require(replay.get('review') and not replay.get('error'),'Replay unavailable')
    doc=replay['review']
    default=dict(enabled=[True]*5,weights=[round(w*1000) for w in replay['trace']['decision']['effective']],review=True)
    # A pooled policy may use no engine. Do not synthesize a manual mix.
    with core.db() as c:
        c.execute('begin immediate')
        c.execute("""create table if not exists component_studies23(
            revision integer primary key, created real, config text, evidence text)""")
        last=c.execute('select revision,config from component_studies23 order by revision desc limit 1').fetchone()
        revision=last[0] if last else 0
        config=json.loads(last[1]) if last else default
        if 'revision' in q:
            core.require(q['revision']==revision,'Research configuration changed. Reload.')
            config={k:q[k] for k in ('enabled','weights','review')}
        result=_compare(doc,config) if any(config['weights']) else None
        if 'revision' in q:
            revision=c.execute('insert into component_studies23(created,config,evidence) values(?,?,?)',
                    (time.time(),core.dump(config),core.dump(result))).lastrowid
        history=[]
        for rev,at,raw in c.execute('select revision,created,evidence from component_studies23 order by revision desc limit 8'):
            row=json.loads(raw)
            history.append(dict(revision=rev,at=at,estimate=row['estimate'],state=row['state'][:16],version=row['version']))
    import phase27
    try:groups=phase27.artifact()[0]['groups']
    except (OSError,ValueError,KeyError):groups={}
    return dict(revision=revision,config=config,result=result,names=list(eg.NAMES),history=history,groups27=groups)
