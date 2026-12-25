"""Laptop, private. Read closed-origin packets, never reopen the reserve or refit the champion.
Keep new first-seen evidence out of earlier forecasts, including newly acquired CC0 data.
No URLs accepted here. The two Wikidata query results and register must be supplied offline.
"""
import csv,json,re,hashlib,math,sqlite3,sys
from collections import Counter,defaultdict
from pathlib import Path
from contextlib import closing
from datetime import datetime,timezone
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'CreaseGlobal'))
import archive29,history,player54,engine_rules,observed54 as obs
import matrix53_researchB as protocol
from matrix53 import digest
from atlas54 import handle
from context_ablation54 import compare,estimate,adjust,loss

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def styles(response,labels,people,atlas):
    """Q id + exact, unique Register identifiers. No name, club or country guesses."""
    read=lambda f:json.loads(f.read_bytes())['results']['bindings']
    def q(row,k):
        return re.fullmatch(r'https?://www.wikidata.org/entity/(Q[1-9][0-9]*)',row[k]['value'])[1]
    lut={q(r,'style'):r['name']['value'] for r in read(labels) if r['name'].get('xml:lang')=='en'}
    by=defaultdict(set)
    with people.open(encoding='utf-8-sig',newline='') as file:
        for person in csv.DictReader(file):
            for k,v in person.items():
                if re.fullmatch('key_cricinfo(_[23])?',k) and v and re.fullmatch('[a-f0-9]{8}',person['identifier']):
                    by[v].add(person['identifier'])
    found=defaultdict(set);review=Counter();ids=defaultdict(set);rows=read(response)
    source=datetime.fromtimestamp(max(response.stat().st_mtime,labels.stat().st_mtime,people.stat().st_mtime),timezone.utc)
    for r in rows:
        players=by[r['id']['value']]
        if len(players)!=1:
            review['ambiguousId' if players else 'noRegisterId']+=1;continue
        p=next(iter(players));tok=handle(p)
        if tok not in atlas:
            review['outsideAtlas']+=1;continue
        entity=q(r,'player');style=q(r,'style');changed=obs.iso(r['changed']['value'])
        if changed>source or style not in lut or style=='Q24206679':
            review['invalidOrArmOnly']+=1;continue
        ids[entity].add(tok)
        found[tok].add((entity,style,changed.isoformat()))
    book={}
    for tok,values in found.items():
        if len(values)!=1 or any(len(ids[x[0]])!=1 for x in values):
            review['ambiguousClaims']+=len(values);continue
        entity,style,day=next(iter(values))
        book[tok]=dict(entity=entity,style=style,label=lut[style],lastRevision=day)
    assert len(book)+sum(review.values())==len(rows)
    return dict(authority='Wikidata structured data CC0 P2697/P2545, Cricsheet Register ODC-By 1.0',
        source='https://www.wikidata.org/wiki/Property:P2545',register='https://cricsheet.org/register/',
        inputSHA256=[sha(p) for p in (response,labels,people)],firstSeen=source.isoformat(),
        statements=len(rows),unique=len(book),held=dict(review),classes=dict(Counter(x['label'] for x in book.values())),
        players=book)

def classify(book,tok,day,retrospective=False):
    if not tok:return None
    r=book['players'].get(tok)
    if not r or r['lastRevision'][:10]>=day:return None
    if not retrospective and book['firstSeen'][:10]>=day:return None
    if r['style'] in ('Q45085','Q7440678'):return 'pace'
    if r['style'] in ('Q1520158','Q3277896','Q1480954','Q1684170','Q675614','Q3532407','Q1812306'):return 'spin'

def rank_feature(rows,grants,p,cohort,cut,clock,category):
    if not p:return None
    for r in obs.ranking(rows.get(p,[]),grants,p,cohort,cut,clock,'training'):
        if r['category']==category and r['rating'] is not None:
            return r['rating']/1000
    return None

def data_features(extra,book,group,game,ground,day,batter,bowler,now):
    """Only as-of records. No fallback from ground rates to pitch or from start time to actual light."""
    cut=datetime.fromisoformat(day).replace(tzinfo=timezone.utc)
    e=extra.get('authorized',{});gs=e.get('sources',{});rr=e.get('players',{})
    reports=e.get('matches',{}).get(game,[])
    observed=obs.observed(reports,gs,game,ground,cut,now,'training')
    forecasts=defaultdict(set)
    for r in reports:
        if not ground or not obs.allowed(r,gs,'training','Weather',cut,now):continue
        if r.get('venue')!=ground or r.get('match')!=game or r.get('matchDay')!=day:continue
        try:
            if not obs.iso(r['validFrom'])<=obs.iso(r['scheduledStart'])<obs.iso(r['validTo']):continue
            if not r['forecast'] is True or obs.iso(r['scheduledStart'])<cut:continue
            if not all(type(r[k]) in (float,int) and lo<=r[k]<=hi for k,lo,hi in
                [('temperature',-70,65),('dewPoint',-90,60),('humidity',0,100),('rain',0,100)]):continue
            if r['dewPoint']>r['temperature']:continue
            forecasts[obs.iso(r['published'])].add((r['temperature'],r['dewPoint'],r['humidity'],r['rain']))
        except (KeyError,ValueError,TypeError):continue
    values=forecasts[max(forecasts)] if forecasts else ()
    weather=None
    if len(values)==1:
        t,dew,h,rain=next(iter(values))
        weather=((t-20)/20,(t-dew)/20,h/100,rain/100)
    bat=rank_feature(rr,gs,batter,group,cut,now,'Batting')
    bowl=rank_feature(rr,gs,bowler,group,cut,now,'Bowling')
    style=classify(book,bowler,day)
    def one(v,labels):return tuple(float(v==k) for k in labels) if v in labels else None
    return dict(bowlingStyle=one(style,('spin','pace')),
        iccRanks=(bat,bowl) if bat is not None and bowl is not None else None,
        pitch=one(observed.get('Pitch'),obs.SURFACE),light=one(observed.get('Light'),('Day','Day/night','Night')),
        weather=weather)

def experiment(parts):
    support={k:[sum(x is not None for _,p,x,y in v),len({m for m,p,x,y in v if x is not None})] for k,v in parts.items()}
    below=[k for k,(n,m) in protocol.PROTOCOL['minimum'].items() if support.get(k,[0,0])[0]<n or support.get(k,[0,0])[1]<m]
    report=dict(support=support,shortFolds=below,weight=0)
    if below:return report
    # Single prespecified ridge step on fit residuals. Insufficient inputs keep the paired baseline.
    fit=[r for r in parts['fit'] if r[2] is not None];d=len(fit[0][2])
    gram=[[sum(p*(1-p)*x[i]*x[j] for _,p,x,_ in fit)+16*(i==j) for j in range(d)] for i in range(d)]
    beta=protocol.solve(gram,[sum((y-p)*x[i] for _,p,x,y in fit) for i in range(d)])
    def project(k):
        return [(m,p,sum(a*b for a,b in zip(beta,x,strict=True)) if x is not None else 0.,y)
                for m,p,x,y in parts[k]]
    cal=project('calibration')
    a=min((0.,.25,.5,.75,1.),key=lambda z:sum(loss(adjust(p,x,z),y) for _,p,x,y in cal))
    report.update(scale=a,beta=beta,selection=compare(project('selection'),a),test=compare(project('test'),a))
    return report

def gather(index,pulse,training,extra,book,matrix):
    """No new delivery index, engine replay or tuning. Only resolve prior identities on eligible games."""
    ro=lambda p:closing(sqlite3.connect(p.resolve().as_uri()+'?mode=ro',uri=True))
    if (training/'private/server35.flag').exists():raise ValueError('laptop only')
    if protocol.prior.digest_engine(training)!=matrix['engines']:raise ValueError('champion')
    result={};now=datetime.now(timezone.utc)
    with ro(index) as db,ro(pulse) as cache,ro(training/'private/library.db') as catalog,ro(training/'deliveries.sqlite') as raw:
        for c in db,cache,catalog,raw:c.execute('begin')
        db.row_factory=sqlite3.Row
        for name,ref in matrix['groups'].items():
            features=defaultdict(lambda:defaultdict(list));origin=[];selected=Counter();counts=Counter()
            group=name.split('/')
            for g in db.execute("""select * from game where fmt=? and gender=? and scope=? and day>=? and day<? and available<?
                      and hold='' order by day,id""",(*group,protocol.PROTOCOL['start'],protocol.prior.CUTS[-1],protocol.prior.CUTS[-1])):
                fold=protocol.prior.split(g);k=g['id']
                if fold not in protocol.PROTOCOL['minimum']:continue
                row=cache.execute('select packet from snapshots join active using(id,sha) where id=? and ver=? and sha=?',
                                  (k,matrix['revision'],g['sha'])).fetchone()
                if not row:continue
                eligible=book['players'].keys() | extra.get('authorized',{}).get('players',{}).keys()
                contenders={handle(p) for p, in db.execute('select pid from person where id=?',(k,)) if re.fullmatch('[0-9a-f]{8}',p)}
                if not eligible.isdisjoint(contenders):
                    sha,doc=archive29.source(catalog,raw,k)
                    if sha!=g['sha']:raise ValueError('source drift')
                    inn=history.parse(doc,k)
                else:inn=None
                for r in archive29.unpack(row[0])['rows']:
                    if r['day']!=g['day'] or r['game']!=k:raise ValueError('alignment')
                    bat=bowl=None
                    if inn:
                        prefix=inn[r['i']-1]['balls'][:r['attempt']]
                        if digest(prefix)!=r['prefix']:raise ValueError('identity mismatch')
                        a,_,b=engine_rules.next_pair(prefix[-1],r['n'],engine_rules.rules(g['fmt']))
                        if a and not prefix[-1]['wicket']:bat=handle(a)
                        if b:bowl=handle(b)
                    if fold=='test':origin.append((k,r['prefix']))
                    x=data_features(extra,book,group,k,g['venue'],g['day'],bat,bowl,now)
                    if bowl in book['players']:counts[fold]+=1
                    if classify(book,bowl,g['day'],True):selected[fold]+=1
                    for field,v in x.items():features[field][fold].append((k,r['q'],v,r['labels']['wicket']))
            if digest(origin)!=ref['testOrigins']:raise ValueError('origin mismatch')
            for parts in features.values():
                if {k:[len(v),len(set(a[0] for a in v))] for k,v in parts.items()}!=ref['splits']:raise ValueError('split mismatch')
            result[name]=dict(origins=ref['testOrigins'],knownNow=dict(counts),olderRevision=dict(selected),
                available={key:experiment(parts) for key,parts in features.items()})
    return result
