"""Private, on-demand reconciliation of sealed Sportmonks issues. No I/O beyond one fixture.
The first committed issue owns each attempt, including illegal deliveries. No study credit.
"""
import hashlib
import json
import math
from collections import Counter, defaultdict
from datetime import datetime, timezone

BINS=('0','1','2','3','4','6','other')
FIELDS=('identity','team','target','unit','limit','revision')
QUERY="""select s.seq,s.fixture,s.episode,s.inning,s.pos,s.received,s.built,
 s.valid_until,s.body,s.proof,p.issued,p.witness from sm_shadow s
 left join sm_publication p on p.seq=s.seq where s.fixture=? order by s.seq"""


def prob(p):
    return type(p) in (float,int) and 0<=p<=1


def logloss(q):
    return -math.log(max(1e-15,q))


def mean(x):
    return math.fsum(x)/len(x) if x else None


def binary(rows):
    return dict(n=len(rows),positive=sum(y for p,y in rows),
                brier=mean([(p-y)**2 for p,y in rows]),
                logLoss=mean([logloss(p if y else 1-p) for p,y in rows]),
                expected=mean([p for p,y in rows]))


def summary(items):
    pairs=[(z['selected'],z['wicket']) for z in items]
    paired={}
    for name in sorted(set().union(*(x['votes'] for x in items))):
        sub=[x for x in items if name in x['votes']]
        paired[name]=dict(**binary([(x['votes'][name],x['wicket']) for x in sub]),
                          sameChampion=binary([(x['selected'],x['wicket']) for x in sub]))
    calibration=[]
    for lo,hi in zip([0,.025,.05,.075,.1,.2],[.025,.05,.075,.1,.2,1.01]):
        z=binary([(p,y) for p,y in pairs if lo<=p<hi])
        if z['n']:calibration.append(dict(fromInclusive=lo,toExclusive=hi,**z))
    return dict(champion=binary(pairs),engines=paired,calibration=calibration,
                distinctInnings=len({x['innings'] for x in items}))


def utc(t):
    return datetime.fromtimestamp(t,timezone.utc).isoformat() if t is not None else None


def compact(v):
    # Release all bulky diagnostics while streaming the indexed ledger.
    z={k:v.get(k) for k in (*FIELDS,'terminal','prefix','prev34','event','clock','banked',
        'model','scope56','lastId56','app34','state_id','mapping54','receipt54','roles')}
    f=v.get('forecast') or {}
    z['p']={k:f.get(k) for k in ('review_id','wicket','engines','ball','method')}
    z['h']={k:{name:t.get(name) for name in ('unit','value','win2','tie','team1','team2')}
            for k,t in (f.get('horizons') or {}).items()}
    z['shadow']=(v.get('execution') or {}).get('six29')
    return z


def read(c,fixture,first=0,offset=0,*,snapshot=False):
    import major_research as research
    if (type(fixture)!=int or not 0<=fixture<2**63 or type(first)!=int or
            not 0<=first<=1000000 or type(offset)!=int or not 0<=offset<=1000000):
        raise ValueError('Invalid audit range')
    if snapshot and (not fixture or first or offset):
        raise ValueError('A complete snapshot needs one explicit fixture')
    if not fixture:
        z=c.execute('select fixture from sm_shadow where seq=(select max(seq) from sm_publication)').fetchone()
        fixture=z[0] if z else 0
    rows=[]
    for r in c.execute(QUERY,(fixture,)):
        try:
            v=compact(research._valid(r))
        except (ValueError,TypeError,KeyError,AttributeError):
            v=None
        rows.append((tuple(r[:8])+(None,r[9],r[10]),v))
    return evaluate(rows,fixture,first,offset,snapshot=snapshot)


def step(rows,i,conflict):
    if i+1>=len(rows):return 'No successor retained'
    r,a=rows[i];s,b=rows[i+1]
    if not a or not b:return 'Invalid witness'
    if s[3]!=r[3]:return 'Innings changed'
    if s[4]!=r[4]+1:return 'Target skipped or revised'
    if s[2]!=r[2] or any(a[k]!=b[k] for k in FIELDS):return 'Changed sequence or rules'
    if (not a['prefix'] or b['prev34']!=a['prefix'] or
            (r[3],r[4]) in conflict or (s[3],s[4]) in conflict):return 'Conflicting prefix'
    x,y=a['clock'],b['clock']
    if not (0<=y['score']-x['score']<=25 and y['lost']-x['lost'] in (0,1)
            and y['legal']-x['legal'] in (0,1)):return 'Inconsistent scoreboard'
    if s[5]<=r[5] or (r[10] is not None and s[5]<=r[10]):return 'Outcome already observed'
    t=b['event']
    if t is not None:
        if not r[5]<t<=s[5] or (a['event'] and a['event']>=t):return 'Event clock conflict'
        if r[10] is not None and not r[10]<t<=r[7]:return 'Late or expired'
    return ''


def windows(rows,i,ends,finish,last):
    # Endpoints require a continuous prefix chain, including the ball completing each over.
    r,a=rows[i];x=a['clock'];u=a['unit'];n=x['legal'];stop=(n//u+1)*u
    def at(k):
        return ends.get(k,finish['clock']['score'] if finish and k>=finish['clock']['legal'] else None)
    result={}
    for k,h in a['h'].items():
        val=h['value'];actual=None
        if type(val) not in (float,int) or not math.isfinite(val):continue
        if h['unit']=='runs':
            if k in ('current','current_total') and at(stop)!=None:
                actual=at(stop)-x['score']+(a['banked'] if k=='current_total' else 0)
            elif k=='next' and stop in ends and at(stop+u)!=None and (not finish or finish['clock']['legal']>stop):
                actual=at(stop+u)-at(stop)
            elif k.isdigit() and int(k)>0 and at(n+int(k)*u)!=None:
                actual=at(n+int(k)*u)-x['score']
            elif k.startswith('checkpoint_') and k[11:].isdigit():
                actual=at(int(k[11:])*u)
            elif k=='innings' and finish:actual=finish['clock']['score']
            if actual is not None:result[k]=dict(value=val,actual=actual,ae=abs(val-actual))
        elif k=='chase' and finish and a['target'] and prob(val):
            actual=int(finish['clock']['score']>=a['target'])
            result[k]=dict(value=val,actual=actual,brier=(val-actual)**2,logLoss=logloss(val if actual else 1-val))
        elif (k=='match' and finish and last and last['identity']==a['identity'] and
              last['team']!=finish['team'] and last['target']==finish['clock']['score']+1 and
              {h['team1'],h['team2']}=={last['team'],finish['team']}):
            score=last['clock']['score']
            side=last['team'] if score>=last['target'] else finish['team']
            y='tie' if score==last['target']-1 else 'win1' if side==h['team1'] else 'win2'
            v=cat(dict(win1=val,win2=h['win2'],tie=h['tie']),y,('win1','win2','tie'))
            if v:result[k]=v
    # Endpoint receipt timing can differ from the first ball. Always descriptive.
    return result


def cat(p,y,keys):
    if not (isinstance(p,dict) and set(p)==set(keys) and all(prob(t) for t in p.values())
            and abs(sum(p.values())-1)<=.0001):return None
    return dict(value=p,actual=y,brier=sum((v-int(y==k))**2 for k,v in p.items()),logLoss=logloss(p[y]))


def breakdown(items):
    """Partition after first-publication selection, never select again by release."""
    editions=defaultdict(list)
    for d in items:
        editions[tuple(d.get(k) for k in ('app','release','model','engine','format','gender'))].append(d)
    out=[]
    for (app,release,model,engine,fmt,gender),ds in editions.items():
        horizons=defaultdict(list)
        for d in ds:
            if 'runOutcome' in d:horizons[d['category']+' ball'].append(d['runOutcome'])
            for key,v in d.get('observedHorizons',{}).items():horizons[key].append(v)
        out.append(dict(app=app,release=release,model=model,engine=engine,format=fmt,gender=gender,
            issued=len(ds),firstSeq=ds[0]['seq'],lastSeq=ds[-1]['seq'],
            chosen=sum(d['firstSeq']==d['seq'] for d in ds),
            excluded=dict(Counter(d['excluded'] for d in ds if 'excluded' in d)),
            timed=summary([d for d in ds if d.get('category')=='timed']),
            observed=summary([d for d in ds if d.get('category')=='observed']),
            horizons=metrics(horizons)))
    return out


def metrics(wins):
    return {k:dict(n=len(data),**{m:mean([z[m] for z in data]) for m in ('ae','brier','logLoss') if m in data[0]})
            for k,data in wins.items()}


def evaluate(rows,fixture,first,offset,*,snapshot=False):
    import prospective54
    prefixes=defaultdict(set);issued=[];scopes=set()
    for i,(r,v) in enumerate(rows):
        prefixes[r[3],r[4]].add(v['prefix'] if v else None)
        if v:
            ref=v.get('receipt54') or {}
            scope=v.get('scope56') or (ref.get('format'),ref.get('gender'))
            if all(scope):scopes.add(tuple(scope))
        if r[10] is not None:issued.append(i)
    conflict={k for k,p in prefixes.items() if len(p)>1 or None in p}
    # Preserve original commit order even if the wall clock regresses.
    pool=issued[:first] if first else issued
    chosen={}
    for i in pool:
        r=rows[i][0]
        chosen.setdefault((r[3],r[4]+1),i)
    errors=Counter();counts=Counter();wins=defaultdict(list);groups=defaultdict(list)
    led={};ends={};finish=None;last=None
    selected=set(pool)
    for i in reversed(range(len(rows))):
        r,v=rows[i];key=(r[3],r[4]+1)
        reason=step(rows,i,conflict)
        if reason:
            ends={};finish=None
        else:
            b=rows[i+1][1];y=b['clock']
            if y['legal']>v['clock']['legal']:ends[y['legal']]=y['score']
        if v and v['terminal'] and (r[3],r[4]) not in conflict:
            finish=v
            if r[3]==2 and i==len(rows)-1:last=v
        if i not in selected:continue
        f=v['p'] if v else {};ref=(v.get('receipt54') or {}) if v else {}
        d=led[i]=dict(seq=r[0],sequence=r[2],innings=r[3],targetAttempt=key[1],
                      id=f.get('review_id') or ref.get('forecastId') or r[9],
                      firstSeq=rows[chosen[key]][0][0],receivedUTC=utc(r[5]),publishedUTC=utc(r[10]),
                      expiresUTC=utc(r[7]),source='Sportmonks',selected=f.get('wicket'))
        if v:
            fmt,gender=v.get('scope56') or (ref.get('format'),ref.get('gender'))
            roles=v.get('roles')
            # Only record role coverage actually frozen at issue, never re-resolve past targets.
            if isinstance(roles,dict):
                d['linkedRoles']=[k for k in ('batter_id','non_striker_id','bowler_id') if roles.get(k)]
            d.update(format=fmt,gender=gender,revision=v['revision'],identity=v['identity'],prefix=v['prefix'],last=v['clock'],
                     lastId=v.get('lastId56'),model=v['model'],app=v.get('app34'),method=f.get('method'),
                     engine=ref.get('engine'),release=ref.get('release'),state=v.get('state_id'),
                     providerUpdateUTC=utc(ref.get('stamp')),previousEventUTC=utc(v['event']),
                     horizons=v['h'],ball=f.get('ball'),issuedVotes=f.get('engines'))
        if chosen[key]!=i:reason='Repeat or revised target'
        elif not v:reason='Invalid issue witness'
        elif not prob(f.get('wicket')):reason='No valid issued probability'
        elif ref and (ref.get('policy')!='single' or ref.get('attempt')!=key[1] or ref.get('innings')!=r[3] or
              ref.get('receipt')!=r[5] or ref.get('revision')!=v['revision'] or
              ref.get('expires')!=r[7] or (f.get('review_id') and ref.get('forecastId')!=f['review_id'])):
            reason='Mismatched receipt'
        if reason:
            d['excluded']=reason;errors[reason]+=1;continue
        x=v['clock'];s,b=rows[i+1];y=b['clock']
        wicket=y['lost']-x['lost'];runs=str(y['score']-x['score'])
        label='timed' if b['event'] is not None else 'observed'
        engines=f.get('engines') or []
        freq=Counter(p['name'] for p in engines)
        votes={p['name']:p['wicket'] for p in engines if freq[p['name']]==1 and prob(p.get('wicket'))}
        shadow=v.get('shadow')
        if prospective54.six_ok(shadow,v['state_id'],r[10]):votes['Sixth Sense (shadow)']=shadow['probabilities'][-1]
        votes['Prefix baseline']=(1+x['lost'])/(20+r[4])
        d.update(category=label,wicket=wicket,votes=votes,legal=y['legal']-x['legal'],runs=int(runs),
                 outcomeSeq=s[0],outcomeRevision=b['revision'],outcomePrefix=b['prefix'],outcomeId=b.get('lastId56'),
                 outcomeUTC=utc(b['event']),outcomeReceivedUTC=utc(s[5]),afterExpiry=s[5]>r[7])
        groups[label].append(d);counts[r[3]]+=1
        z=cat(f.get('ball'),runs if runs in BINS else 'other',BINS)
        if z:d['runOutcome']=z;wins[label+' ball'].append(z)
        d['observedHorizons']=windows(rows,i,ends,finish,last)
        for k,z in d['observedHorizons'].items():wins[k].append(z)
    all_entries=[led[i] for i in pool]
    roles=[set(d['linkedRoles']) for d in all_entries if 'linkedRoles' in d]
    result=dict(fixture=fixture,allIssues=len(issued),raw=len(pool),unique=len(chosen),matches=int(bool(pool)),
                observed=summary(groups['observed']),timed=summary(groups['timed']),independent=None,
                receiptAfterExpiry=sum(d['afterExpiry'] for d in groups['observed']),
                byInnings=dict(counts),excluded=dict(errors),horizons=metrics(wins),scopes=sorted(scopes),
                editions=breakdown(all_entries),stateRows=len(rows),
                roleCounts=dict(recorded=len(roles),pair=sum({'batter_id','bowler_id'}<=a for a in roles),
                                partner=sum('non_striker_id' in a for a in roles)),
                offset=offset,entries=all_entries if snapshot else all_entries[offset:offset+10])
    if snapshot:
        result['schema']='private-audit-57'
        result['snapshotId']=hashlib.sha256(json.dumps([fixture,all_entries],sort_keys=True,
            allow_nan=False,separators=(',',':')).encode()).hexdigest()
        result['definitions']=dict(wicket='First published attempt, including illegal deliveries. Team dismissal.',
            runs=list(BINS),brier='Binary squared error. Categorical sum over classes.',logLoss='Natural log, floor 1e-15',
            source='Sportmonks only. Observed and multi-delivery horizons are descriptive. No independent credit.')
    return result
