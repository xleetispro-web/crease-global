"""Pre-outcome fingerprints and owner-only scoring. No provider fetch, second
collector, new startup schema, copied raw feeds or changes to the production vote.
The event labels here are stricter than a subsequent provider response.
"""
from collections import Counter, defaultdict
import heapq
from functools import lru_cache
from pathlib import Path
import hashlib
import json
import math

import engine_global
from condition_ledger import SHA, CANON, _read
from horizon_audit import BINS
from version44 import VERSION

DESIGN='paired-prefix-54.1'
BASE='Champion'
FIVE='Original five · calibrated'
SIX='Sixth Sense AI'
FULL='Six shadow · combined'
PRIMARY=(*engine_global.NAMES,SIX)
VALIDITY=90


def finite(n):
    return type(n) in (float,int) and math.isfinite(n)


@lru_cache(maxsize=1)
def artifact():
    # Fingerprint the local loaded release once per process. Do not hash models
    # on each delivery. The signed manifest also identifies the horizon assets.
    p=Path(__file__).parent/'FILES.sha256'
    if not p.is_file():return None
    return hashlib.sha256(p.read_bytes()).hexdigest()


def freeze(key,m,balls,p,cut,stamp,revision,identity,proof,*,major=False):
    """Store in the existing sealed receipt, before publication. Reference the
    exact outputs in predictions or sm_shadow instead of duplicating payloads.
    """
    fmt,gender=m.get('format'),m.get('gender')
    prefix=p.get('prefix') or proof
    pos=len(balls)
    clock=p.get('clock') or {}
    if not clock:
        clock={k:sum(int(b[f]) for b in balls) for k,f in
               (('score','runs'),('lost','wicket'),('legal','legal'))}
    components=p.get('engines') or []
    five=None
    if tuple(e['name'] for e in components)==engine_global.NAMES:
        model=engine_global.models().get(str(fmt)+'/'+str(gender))
        votes=[e['wicket'] for e in components]
        if model and all(finite(v) and 0<=v<=1 for v in votes):
            five=engine_global.aggregate(model,votes)
    from horizons import THROUGH
    return dict(design=DESIGN,app=VERSION,release=artifact(),engine=engine_global.VERSION,
        horizonThrough=THROUGH,policy='single' if major else 'paired',attempt=pos+1,
        innings=2 if m.get('target') else 1,target=m.get('target'),format=fmt,gender=gender,
        revision=revision,cut=cut,stamp=stamp,expires=min(stamp,cut)+VALIDITY,
        identity=SHA(CANON(identity)),evidence=proof,prefix=prefix,clock=clock,
        # Only state known at issuance. The previous delivery's pair can rotate.
        state54=dict(id=key,unit=m.get('balls_per_over') or 6,
                     stage='chase' if m.get('target') else 'first' if fmt in ('ODI','T20','T10') else 'innings',
                     revised=m.get('revised'),interruption=m.get('interruption'),
                     priorPair={k:balls[-1].get(k) for k in ('batter','bowler')} if balls else {}),
        forecastId=p.get('review_id') or SHA(CANON([DESIGN,VERSION,key,prefix,cut,revision,proof])),
        # Outcome independent and explicitly pre-committed. This is not a seventh model.
        prior=(clock['lost']+.5)/(pos+1) if pos else None,five=five)


def paired_stamp(policy,marker,received):
    """Corroboration is mandatory even at intermediate attempts where the
    forecast was withheld. Update timestamps never form part of this check.
    """
    sources=marker.get('sources') or []
    if not isinstance(sources,list) or len(sources)!=2 or not all(type(s)==str for s in sources):return
    groups=[policy['sources'].get(s) for s in sources]
    if not all(type(s)==str and s.strip() for s in groups):return
    if len({s.strip().casefold() for s in groups})!=2:return
    proof=marker.get('pair54') or {}
    if proof.get('study')!=policy.get('token') or not proof.get('study'):return
    times=proof.get('events')
    if not isinstance(times,list) or len(times)!=2 or not all(finite(t) for t in times):return
    if not (0<min(times)<=max(times)<=received and max(times)-min(times)<=2
            and marker.get('received')==received and marker.get('event')==min(times)
            and received-min(times)<=VALIDITY):return
    return min(times),max(times),tuple(sorted(sources))


class PathProof:
    """Bound labels to the contiguous, corroborated part of each innings.
    Never impute a requested legal endpoint from an early chase finish.
    """
    def __init__(self,c,g,policy):
        self.ends={}
        self.terminal={}
        self.clocks={}
        self.g=g
        self.legacy=True
        for pos,received,raw in c.execute("""select pos,created,payload from condition_journal
                where id=? and kind='settlement' order by pos""",(g.id,)):
            m=_read(raw)
            if 'pair54' in m:self.legacy=False
            t=paired_stamp(policy,m,received)
            if (t and pos in g.chain and t[1]<=received<=g.chain[pos][0]
                    and finite(m.get('settled_at')) and received<=m['settled_at']<=g.now):
                self.clocks[pos]=t
        # Linear pass, independent of the number of horizons and engines.
        for i in reversed(sorted(g.chain)):
            t=self.clocks.get(i)
            if not t:continue
            nxt=self.clocks.get(i+1)
            end=self.ends[i+1] if nxt and t[1]<nxt[0] and t[2]==nxt[2] else i
            self.ends[i]=end
            self.terminal[i]=bool(g.final and end==g.cursor-1)

    def labels(self,i):
        if i not in self.ends:return {},0,False
        g=self.g
        end=self.ends[i]
        legal=g.states[end][1]+int(g.chain[end][2]['legal'])
        start=g.states[i][1]
        stop=start+g.unit-start%g.unit
        final=self.terminal[i]
        z={}
        for k,y in g.labels(i).items():
            threshold=(start+int(k)*g.unit if k.isdigit() else
                       {'current':stop,'next':stop+g.unit}.get(k))
            if k=='innings' and final or threshold is not None and threshold<=legal:z[k]=y
        return z,legal,final


def validate(ref,g,p,pos,revision,cut,issued,event):
    # The match stamp can precede a later pre-ball evidence revision.
    # The revision cutoff and issue still have to precede the earliest event.
    if not isinstance(ref,dict):return False
    if not all(finite(v) for v in (cut,issued,event,ref.get('stamp'),ref.get('expires'))):return False
    if not isinstance(ref.get('clock'),dict) or not 0<ref['stamp']<=issued:return False
    return (ref.get('design')==DESIGN and ref.get('policy')=='paired' and
            ref.get('prefix')==p.get('prefix') and ref.get('revision')==revision and
            ref.get('target')==g.target and ref.get('attempt')==pos+1 and
            ref.get('innings')==(2 if g.target else 1) and ref.get('cut')==cut and
            cut<=issued<event<=ref['expires']==min(cut,ref['stamp'])+VALIDITY and
            tuple(ref['clock'].get(k) for k in ('score','legal','lost'))==g.states[pos])


class Values:
    def __init__(self):
        self.n=0
        self.hits=self.decisions=self.tied=0
        self.loss=self.control=self.log=self.sum_y=0.
        self.games=defaultdict(lambda:[0,0.])
        self.buckets=defaultdict(lambda:[0,0.,0])
        self.inside=self.ranged=0

    def add(self,game,y,p,control,interval=None):
        if isinstance(p,dict):
            if not isinstance(control,dict):return
            keys=set(control)
            if keys not in (set(BINS),{'win1','win2','tie'}) or y not in keys:return
            for dist in (p,control):
                if set(dist)!=keys or not all(finite(f) and 0<=f<=1 for f in dist.values()) or not math.isclose(sum(dist.values()),1,abs_tol=1e-6):return
            best=max(p.values())
            if list(p.values()).count(best)==1:
                self.decisions+=1
                self.hits+=int(p[y]==best)
            else:self.tied+=1
            loss=lambda a:sum((a[k]-int(y==k))**2 for k in keys)
            self.log-=math.log(max(p[y],1e-12))
        elif finite(p) and finite(control) and interval is not None:
            loss=lambda a:abs(y-a)
            lo,hi=interval
            if finite(lo) and finite(hi) and lo<=hi:
                self.inside+=int(lo<=y<=hi)
                self.ranged+=1
        elif interval is None and finite(p) and finite(control) and 0<=control<=1 and 0<=p<=1 and y in (0,1):
            loss=lambda a:(a-y)**2
            self.log-=math.log(max(1e-12,p if y else 1-p))
            self.sum_y+=y
            z=self.buckets[min(9,int(p*10))];z[0]+=1;z[1]+=p;z[2]+=y
        else:return
        a,b=loss(p),loss(control)
        self.loss+=a;self.control+=b
        self.n+=1
        self.games[game][0]+=1
        self.games[game][1]+=a-b

    def report(self,h):
        n=self.n
        metric='Brier' if h in ('wicket','chase') else 'sumBrier' if h in ('ball','match') else 'MAE'
        row=dict(n=n,matches=len(self.games),metric=metric)
        if not n:return row
        row.update(value=self.loss/n,sameRowsChampion=self.control/n,delta=(self.loss-self.control)/n)
        # Cluster by game, not delivery. Descriptive uncertainty only.
        m=len(self.games)
        if m>=5 and n>=30:
            variance=m/(m-1)*sum((delta-size*row['delta'])**2 for size,delta in self.games.values())/n**2
            row['pairedMatchSE']=math.sqrt(variance)
        if metric!='MAE':row['logLoss']=self.log/n
        if self.decisions or self.tied:
            row.update(correct=self.hits,classified=self.decisions,tiedTop=self.tied,
                       accuracy=self.hits/self.decisions if self.decisions else None)
        if self.ranged:row.update(intervalCount=self.ranged,coverage=self.inside/self.ranged)
        if self.buckets:
            row.update(rate=self.sum_y/n,ece=sum(abs(b[1]-b[2]) for b in self.buckets.values())/n,
                       calibration=[[i,n0,p/n0,y/n0] for i,(n0,p,y) in sorted(self.buckets.items()) if n0>=30])
        return row


def six_ok(s,prefix,issued):
    if not isinstance(s,dict) or not prefix:return False
    vector=s.get('probabilities')
    return (s.get('scope')=='Prospective shadow' and s.get('state')==prefix
            and s.get('weight')==0 and s.get('independent') is False and s.get('version')
            and all(finite(v) for v in (s.get('trained'),s.get('built'),issued))
            and 0<s['trained']<=s['built']<=issued
            and isinstance(s.get('names'),(list,tuple)) and isinstance(vector,(list,tuple))
            and len(vector)==6 and all(finite(v) and 0<=v<=1 for v in vector)
            and finite(s.get('blend')) and 0<=s['blend']<=1
            and tuple(s['names'])==PRIMARY)

def issued_primary(metrics,v,issued):
    """Count only witnessed issues, also when there is no target clock.
    Do not retain a second copy of a player, delivery or licence record."""
    tally=metrics.setdefault('published54',{})
    f=v.get('forecast') or {}
    if not f:return
    def valid(x):return finite(x) and 0<=x<=1
    def count(name):tally[name]=tally.get(name,0)+1
    if valid(f.get('wicket')):count(BASE)
    for name in engine_global.NAMES:
        candidates=[z for z in f.get('engines',()) if z.get('name')==name]
        if len(candidates)==1 and valid(candidates[0].get('wicket')):count(name)
    if six_ok((v.get('execution') or {}).get('six29'),v.get('state_id'),issued):
        count(SIX)
        count(FULL)


class Matrix:
    """Paired comparisons only. Never aggregate two score rows into two matches."""
    def __init__(self):
        self.cells=defaultdict(Values)
        self.holds=Counter()
        self.games=set()
        self.attempts=0
        self.common=0
        self.issued=Counter()
        self.per_engine=Counter()
        self.version=Counter()
        self.origins=set()
        self.tape=[]
        self.models=Counter()

    def add(self,row):
        p,y,g=row['p'],row['actual'],row['game']
        ref=row.get('receipt54')
        if not ref:
            self.holds['prior_version']+=1
            return
        if not artifact() or ref.get('engine')!=engine_global.VERSION or ref.get('release')!=artifact() or ref.get('app')!=VERSION:
            self.holds['other_release']+=1
            return
        origin=(row['key'],row['pos'])
        if origin in self.origins:
            self.holds['duplicate']+=1
            return
        if (not row.get('paired') or not row.get('pairedClock54') or
                not finite(row.get('settled_at')) or not row['issued']<row['event']<=row['received']<=row['settled_at']):
            self.holds['unconfirmed']+=1
            return
        if any((ref.get('state54') or {}).get(k) for k in ('revised','interruption')):
            self.holds['revised_or_interrupted']+=1
            return
        self.origins.add(origin)
        self.version[ref['app']]+=1
        self.models[(ref.get('engine'),ref.get('release'))]+=1
        ledger=row['ledger']
        event=ledger.chain[row['pos']][2]
        score,legal,lost=ledger.states[row['pos']]
        sample=dict(id=row['key'],innings=ref['innings'],attempt=ref['attempt'],legalBefore=legal,
            completedOversAndBalls='%d.%d'%divmod(legal,ledger.unit),runs=score,wickets=lost,target=ref.get('target'),
            atIssue=ref.get('state54'),observedPair={k:event.get(k) for k in ('batter','bowler')},
            model=ref['engine'],forecast=ref['forecastId'],revision=row['revision'],
            issued=row['issued'],occurred=row['event'],settled=row['settled_at'],actual=y,
            wicket=p['probs']['wicket'],
            forecasts={k:v.get('value') for block in ('expanded','supplement')
                       for k,v in (p.get(block) or {}).get('horizons',{}).items() if v.get('status')=='Enabled'})
        # Games are visited by ID. Retain the latest records by settlement clock,
        # with a numeric tiebreaker so heap comparisons never reach payloads.
        heapq.heappush(self.tape,(sample['settled'],self.attempts,sample))
        if len(self.tape)>16:heapq.heappop(self.tape)
        group=(row['format'],row['gender'],row['competition'])
        self.attempts+=1
        # A complete first innings alone is not a completed game.
        if row['final'] and row['ledger'].target is not None:self.games.add(g)
        def add(h,name,target,value,champion,interval=None):
            if h in ('ball','match'):
                if not isinstance(value,dict) or set(value)!=set(BINS if h=='ball' else ('win1','win2','tie')):return
            elif isinstance(value,dict):return
            for scope in [(),group]:
                self.cells[scope,h,name].add(g,target,value,champion,interval)
        q=p['probs']['wicket']
        votes={v['name']:v['wicket'] for v in p['engines']}
        votes.update({BASE:q,FIVE:ref.get('five'),'Prefix rate':ref.get('prior')})
        six=p.get('six29') or {}
        shadow=six_ok(six,p['prefix'],row['issued'])
        if shadow:
            votes[SIX]=six['probabilities'][-1]
            votes[FULL]=six['blend']
            self.version['six/'+six['version']]+=1
        for name in PRIMARY:
            if not finite(votes.get(name)):self.holds['missing/'+name]+=1
        full=all(finite(votes.get(name)) and 0<=votes[name]<=1 for name in PRIMARY)
        if full:self.common+=1
        for name,v in votes.items():
            if finite(v):
                add('wicket',name,y['wicket'],v,q)
                if full:
                    self.cells[('six-common',),'wicket',name].add(g,y['wicket'],v,q)
        seen=set()
        for block in [p.get('expanded') or {},p.get('supplement') or {}]:
            for k,d in block.get('horizons',{}).items():
                if d.get('status')!='Enabled':
                    self.holds['unsupported/'+k]+=1
                    continue
                if k=='ball':
                    label=str(y['runs']);actual=label if label in BINS else 'other'
                elif k in y:actual=y[k]
                else:
                    self.holds['unsettled/'+k]+=1
                    continue
                if k in seen:
                    self.holds['overlap/'+k]+=1
                    continue
                seen.add(k)
                champion=d['value']
                numeric=k not in ('ball','chase')
                add(k,BASE,actual,champion,champion,(d.get('low'),d.get('high')) if numeric else None)
                if shadow and k=='ball' and isinstance(six.get('runs'),dict):
                    add(k,'Six shadow · run distribution',actual,six['runs'],champion)
                for name,v in zip(block['names'],d['candidates']):
                    add(k,name,actual,v,champion,(None,None) if numeric else None)
        m=p.get('match') or {}
        if 'match' in y and m.get('status')=='Enabled' and y['match'] in ('tie',m['team1'],m['team2']):
            who='tie' if y['match']=='tie' else 'win1' if y['match']==m['team1'] else 'win2'
            dist={k:m[k] for k in ('win1','win2','tie')}
            sample['forecasts']['match']=dist
            add('match',BASE,who,dist,dist)
        ledger=row['ledger']
        for k,d in p.get('checkpoints',{}).items():
            if not str(k).isdigit():continue
            end=int(k)*ledger.unit
            if ledger.states[row['pos']][1]<end<=row['verifiedLegal'] and end in ledger.at:
                add('checkpoint_'+str(k),'Simulation',ledger.at[end],d['mean'],d['mean'],(d.get('low'),d.get('high')))

    def inventory(self,c,policy):
        if not policy:return
        for key in set(policy['matches']):
            for avail,blob,raw in c.execute("""select i.available,j.payload,p.result from condition_journal j
                      join predictions p on p.id=j.id and p.pos=j.pos
                      left join live_issues i on j.id=i.id and j.pos=i.pos and j.revision=i.revision
                      where j.id=? and j.kind='revision'""",(key,)):
                item=_read(blob)
                if item.get('study')!=policy['token'] or not item.get('receipt54'):continue
                r=item['receipt54']
                if not artifact() or r.get('engine')!=engine_global.VERSION or r.get('release')!=artifact() or r.get('app')!=VERSION:
                    self.issued['otherRelease']+=1
                    continue
                self.issued['built']+=1
                if avail is None:self.issued['notPublished']+=1
                elif not finite(avail) or avail<r['stamp'] or avail>=item['receipt54']['expires']:self.issued['expired']+=1
                else:
                    self.issued['publishedRevisions']+=1
                    prediction=json.loads(raw)
                    for model in prediction.get('engines',[]):
                        if finite(model.get('wicket')):self.per_engine[model['name']]+=1
                    if six_ok(prediction.get('six29') or {},prediction.get('prefix'),avail):
                        self.per_engine[SIX]+=1
                    if finite(item['receipt54'].get('five')):self.per_engine[FIVE]+=1
                    self.per_engine[BASE]+=1

    def report(self):
        aggregate=[]
        for (scope,h,name),z in sorted(self.cells.items()):
            if not z.n or len(scope)>1 and (z.n<30 or len(z.games)<5):continue
            aggregate.append(dict(group=list(scope),horizon=h,component=name,**z.report(h)))
        return dict(design=DESIGN,studyGoal=75,initialGoal=3,closedGames=len(self.games),
                    attempts=self.attempts,commonSix=self.common,receipts=dict(self.issued),
                    issuedRevisionsByEngine=dict(self.per_engine),
                    excluded=dict(self.holds),
                    versions=dict(self.version),metrics=aggregate,
                    models=[dict(engine=k[0],manifest=k[1],n=v) for k,v in self.models.items()],
                    settlements=[x[2] for x in sorted(self.tape,reverse=True)],
                    clocks='Two corroborated event timestamps within 2s. Host NTP not attested.',
                    scope='Post-release sealed paired revisions only. No promotion or replay credit.')


def check_prefix(c,key,clock,n):
    """Invalidating a study is not a reason to withhold an agreed score."""
    from time import time
    if not n or not clock.get('chain'):return
    prior=c.execute("""select pos,payload from condition_journal where id=? and kind='settlement'
                     and pos<? order by pos desc limit 1""",(key,n)).fetchone()
    if not prior:return
    old=_read(prior[1]).get('pair54') or {}
    if not old.get('chain') or old.get('study')!=clock['token']:return
    if old['chain']==clock['chain'][prior[0]]:return
    detail=key+' delivery time history changed'
    c.execute("""insert into audit select ?,'feed','study_clock_dispute',?
                 where not exists(select 1 from audit where action='study_clock_dispute' and detail=?)""",
              (time(),detail,detail))


def single_source(c):
    """Bounded private diagnostic over precomputed counters, never independent."""
    if not c.execute("select 1 from sqlite_schema where name='sm_cursor'").fetchone():return None
    data=Counter()
    published=Counter()
    accounted=0
    latest=None
    for stamp,blob in c.execute('select seen,metrics from sm_cursor order by seen desc limit 50'):
        if latest is None:latest=stamp
        metrics=json.loads(blob)
        if 'published54' in metrics:
            accounted+=metrics['forecasts']
            published.update(metrics['published54'])
        for k in ('observations','forecasts','scored','unclocked','late','missed'):
            data[k]+=metrics.get(k,0)
        data['fixtures']+=1
    return dict(scope='Sportmonks · latest episode of up to 50 fixtures',seen=latest,
                independent=0,counts=dict(data),publishedByEngine=dict(published),counted=accounted,
                timing='Updated-at and receipt timestamps are not occurrence clocks.')
