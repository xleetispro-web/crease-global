"""Time-bounded sports context. No article, prompt or model response is executable."""
from collections import defaultdict,Counter
from datetime import datetime,timezone,timedelta
from pathlib import Path
from urllib.parse import urlsplit
from statistics import mean,stdev
import json,hashlib,math,re,sqlite3,unicodedata,time,os
import evidence,world,news_labels

UTC=timezone.utc
CATEGORIES={
 'Injury':{'out','doubtful','available'},
 'Team':{'selected','omitted','replacement','captain'},
 'Pitch':{'dry','seam','spin','flat','slow','balanced','grass','bounce','two-paced','used','deteriorating'},
 'Weather':{'rain','clear','dew','wind','hot','humidity','cloud'},
 'Expert':{'batting','bowling','neutral'},
 'Former player':{'batting','bowling','neutral'}}
TTL={'Injury':168,'Team':48,'Pitch':24,'Weather':1,'Expert':48,'Former player':48}
LEGACY=frozenset(CATEGORIES)
CATEGORIES.update(news_labels.EXTRA)
CATEGORIES['Pitch'].add('damp')
TTL.update({'Form':72,'Availability':48,'XI':12,'Strategy':24,'Batting order':12,'Commentator':24})
TERMS={
 'Injury':('injury','injured','ruled out','sidelined','recovered','fitness','unfit','चोट','घायल','انجری','চোট','চোট','காயம்'),
 'Team':('squad','captain','playing xi','replacement','line-up','lineup','कप्तान','टीम','کپتان','দল','அணி'),
 'Pitch':('pitch','surface','grass','turning track','पिच','وکٹ','পিচ','ஆடுகளம்'),
 'Weather':('rain','weather','dew ','humidity','बारीश','बारिश','मौसम','بارش','বৃষ্টি','மழை'),
 'Expert':('predicts','prediction','reckons','analysis','भविष्यवाणी','تجزیہ','বিশ্লেষণ','கணிப்பு')
}
def norm(s):return ' '.join(unicodedata.normalize('NFKC',s).casefold().split())
def triage(s):
    t=norm(s)
    labels=[k for k,terms in TERMS.items() if any(a in t for a in terms)]
    script=next((name for ch in t for group,name in [('DEVANAGARI','Devanagari'),('ARABIC','Arabic'),('BENGALI','Bengali'),('TAMIL','Tamil')] if group in unicodedata.name(ch,'')),'Latin / other')
    return dict(labels=labels or ['Cricket'],script=script)
def init(c):
    import news_intel
    news_intel.init(c)
    c.executescript("""CREATE TABLE IF NOT EXISTS news(
      number INTEGER PRIMARY KEY,match TEXT,category TEXT,subject TEXT,claim TEXT,side TEXT,speaker TEXT,
      summary TEXT,url TEXT,published REAL,received REAL,source_group TEXT,proof TEXT UNIQUE);
      CREATE INDEX IF NOT EXISTS news_match ON news(match,received);
      CREATE TRIGGER IF NOT EXISTS news_u BEFORE UPDATE ON news BEGIN SELECT RAISE(ABORT,'append only');END;
      CREATE TRIGGER IF NOT EXISTS news_d BEFORE DELETE ON news BEGIN SELECT RAISE(ABORT,'append only');END;""")
def stamp(t):
    d=datetime.fromisoformat(t.replace('Z','+00:00'))
    if d.utcoffset() is None:raise ValueError('Specify time zone')
    return d.timestamp()
def iso(t):return datetime.fromtimestamp(t,UTC).isoformat(timespec='seconds')
def submit(c,key,q,now=None,*,channel=None):
    now=now if now is not None else time.time()
    if not re.fullmatch('live-[a-z0-9_-]{1,48}',key):raise ValueError('Use an identified live innings')
    category=q['category'];side=q['side'];claim=q['claim']
    if category not in CATEGORIES or claim not in CATEGORIES[category] or side not in ('batting','fielding','ground'):
        raise ValueError('Unknown signal')
    if (category in news_labels.SIDES)==(side=='ground'):raise ValueError('Check the affected side')
    def clean(k,limit=90):
        value=' '.join(q.get(k,'').split())
        if len(value)>limit or not value or not value.isprintable():raise ValueError('Check '+k)
        return value
    url=evidence.public_url(clean('link',600))
    parts=urlsplit(url)
    if parts.query or parts.fragment:raise ValueError('Provide a public article permalink without parameters')
    group=norm(clean('publisher',80))
    name=clean('subject')
    attribution=clean('speaker') if category in news_labels.VOICES else ''
    when=stamp(q['published'])
    if not 0<=now-when<TTL[category]*3600:raise ValueError('Expired or future publication')
    if q.get('rights')!='yes':raise ValueError('Only enter authorized observations')
    summary=clean('summary',320)
    import news_intel
    reviewed=channel is None and q.get('reviewed')=='yes'
    if reviewed:
        news_intel.check_review(c,key,now,category,claim,summary,url)
    material=[key,category,norm(name),claim,side,norm(attribution),url,when]
    if reviewed:material.append("owner-reviewed-v1")
    proof=hashlib.sha256(json.dumps(material).encode()).hexdigest()
    cur=c.execute('insert or ignore into news values(NULL,?,?,?,?,?,?,?,?,?,?,?,?)',
        (key,category,name,claim,side,attribution,summary,url,when,now,group,proof))
    if not cur.rowcount:raise ValueError('Report already recorded')
    news_intel.record(c,key,proof,now,reviewed,channel,legacy='op' not in q and 'reviewed' not in q)
    return proof
def read(c,key,cut):
    rows=[]
    for r in c.execute('select * from news where match=? and received<=? and published<=? and published>? order by published desc,number desc limit 501',(key,cut,cut,cut-168*3600)):
        row=dict(r)
        rows.append(row)
    return rows
def resolve(rows,cut):
    groups=defaultdict(list);values=set();sources=set();public=[]
    for r in rows:
        if not r['published']<=r['received']<=cut or cut-r['published']>=3600*TTL[r['category']]:continue
        groups[r['category'],norm(r['subject']),r['side']].append(r)
    for (cat,subject,side),items in groups.items():
        # Independent reporting families must be declared by the reviewing owner.
        current={}
        for r in sorted(items,key=lambda x:(x['published'],x['received']),reverse=True):current.setdefault(r['source_group'],r)
        claims={r['claim'] for r in current.values()}
        hosts={urlsplit(r['url']).hostname for r in current.values()}
        summaries={norm(r['summary']) for r in current.values()}
        voices={norm(r['speaker']) for r in current.values()}
        opinions=cat in news_labels.VOICES
        status='Disputed' if len(claims)>1 else 'Single source'
        if len(claims)==1 and min(len(hosts),len(summaries),len(current))>=2 and (not opinions or len(voices)>=2):
            status='Corroborated'
            values.add('|'.join((cat,side,next(iter(claims)))))
            sources.update(r['proof'] for r in current.values())
        for r in items:
            public.append(dict(category=cat,subject=r['subject'],speaker=r['speaker'],summary=r['summary'],link=r['url'],
                 publisher=r['source_group'],published=iso(r['published']),received=iso(r['received']),claim=r['claim'],
                 status=status if r is current[r['source_group']] else 'Superseded',opinion=opinions))
    # Suppress all adjustments if an incomplete scan could hide a dispute.
    if len(rows)>500:values.clear();sources.clear()
    return dict(cutoff=iso(cut),overflow=len(rows)>500,features=sorted(values),refs=sorted(sources),reports=public)
def model(data):
    p=data/'models'/'news.json'
    try:return json.loads(p.read_bytes()) if p.exists() else {}
    except (ValueError,OSError):return {}
def freeze(c,key,m,data,cut):
    # New research-only categories are never accepted by the legacy single-offset estimator.
    rows=read(c,key,cut)
    bundle=resolve([r for r in rows if r["category"] in LEGACY and r['claim']!='damp'],cut)
    if len(rows)>500:bundle.update(overflow=True,features=[],refs=[])
    bundle.pop('reports')
    bundle.update(offset=0.0,reason='No corroborated signals')
    if bundle['overflow']:bundle['reason']='Too many reports to verify'
    if not bundle['features']:return bundle
    def unapproved(ref):
        row=c.execute("select mode from news_research where fixture=? and origin=?",(key,ref)).fetchone()
        return not row or row[0] not in ('reviewed','legacy')
    if any(unapproved(ref) for ref in bundle['refs']):
        bundle.update(reason='Unreviewed evidence present',features=[],refs=[])
        return bundle
    bundle['reason']='Validation pending'
    if len(bundle['features'])!=1:
        bundle['reason']='Multiple signals need joint validation'
        return bundle
    state=model(data)
    group='/'.join((m['format'],m['gender'],bundle['features'][0]))
    if not isinstance(state,dict) or not isinstance(state.get('groups'),dict):return bundle
    gate=state['groups'].get(group,{})
    if not isinstance(gate,dict) or type(gate.get('games')) is not int:return bundle
    if any(type(v) not in (int,float) or not -1e14<v<1e14 for v in (state.get('trained'),gate.get('offset'))):return bundle
    if (gate.get('enabled') is True and gate.get('games',0)>=240 and 0<state.get('trained',0)<cut and cut-state['trained']<14*86400
        and math.isfinite(gate['offset']) and abs(gate['offset'])<=.25):
        bundle.update(offset=gate['offset'],reason='Validated adjustment',trained=iso(state['trained']),support=gate['games'])
    return bundle
def change(p,beta):
    if not 0<p<1:return p
    return p*math.exp(beta)/(1-p+p*math.exp(beta))
def validate(rows):
    # One average loss per fixture. Use disjoint dates and avoid counting the same game twice.
    by=defaultdict(list)
    for game,day,prob,y in rows:by[day,game].append((prob,y))
    result=dict(games=len(by),enabled=False,reason='Insufficient fixtures')
    days=sorted({k[0] for k in by})
    if len(by)<240 or len(days)<90:return result
    d1,d2=days[len(days)//2],days[len(days)*3//4]
    folds=[[],[],[]]
    for (day,key),v in by.items():
        if day in (d1,d2):continue
        folds[0 if day<d1 else 1 if day<d2 else 2].append((day,v))
    if min(map(len,folds))<40:return result
    def losses(p,y):
        p=min(.999999,max(.000001,p))
        return ((p-y)**2,-math.log(p if y else 1-p))
    def evaluate(fold,offset):
        byday=defaultdict(list)
        for day,game in fold:
            delta=[(losses(p,y),losses(change(p,offset),y)) for p,y in game]
            byday[day].append([mean(a[j]-b[j] for a,b in delta) for j in (0,1)])
        return [[mean(a[j] for a in v) for v in byday.values()] for j in (0,1)]
    beta=max([0,-.05,.05,-.10,.10,-.15,.15,-.2,.2,-.25,.25],key=lambda b:mean(evaluate(folds[0],b)[1]))
    for label,fold in zip(['validation','holdout'],folds[1:]):
        gains=evaluate(fold,beta)
        result[label]=dict(n=len(fold),brier_gain=mean(gains[0]),logloss_gain=mean(gains[1]))
        if any(len(v)<20 or mean(v)<=3.8*stdev(v)/math.sqrt(len(v)) for v in gains):
            result['reason']='No reliable improvement';return result
    result.update(enabled=True,reason='Two time periods passed',offset=beta)
    return result
def train(data,c,now):
    import live_validation,news_intel
    allowed=live_validation.permitted_positions(c,data,now)
    rows=defaultdict(list)
    for r in c.execute("""select p.id,p.created,o.created,p.result,o.ball,m.meta,p.pos from predictions p
          join outcomes o using(id,pos) join matches m using(id)
          join chain cp on cp.id=p.id and cp.pos=p.pos and cp.kind='predictions'
          join chain co on co.id=p.id and co.pos=p.pos and co.kind='outcomes'
          where p.id like 'live-%' and p.created<o.created and o.created<? and cp.seq<co.seq
          and not exists (select 1 from audit a where a.action='suspended' and
             substr(a.detail,1,length(p.id)+1)=p.id||' ' and
             a.detail!=p.id||' Missing, malformed or stale sources')
          and json_extract(p.result,'$.origin')='Live'""",(now-2*86400,)):
        key,start,end,raw,ball,meta,pos=r
        if (key,pos) not in allowed:continue
        p=json.loads(raw);m=json.loads(meta)
        context=p.get('news',{})
        features=context.get('features',[])
        if len(features)!=1 or not context.get('refs') or not p.get('verified') or not p.get('raw_wicket'):continue
        if features[0].split('|')[0] not in LEGACY or features[0].endswith('|damp'):continue
        # Never fit from a headline, unreviewed bulletin or pre-consent archive.
        if not news_intel.approved(c,key,m,context['refs'],start):continue
        if stamp(context['cutoff'])>start or not 0<end-start<=90:continue
        if abs((datetime.fromtimestamp(start,UTC).date()-datetime.fromisoformat(m['date']).date()).days)>1:continue
        if abs(p['probs']['wicket']-change(p['raw_wicket'],context.get('offset',0)))>1e-7:continue
        game=m['name']+'|'+m['date']
        family='/'.join((m['format'],m['gender'],features[0]))
        rows[family].append((game,m['date'],p['raw_wicket'],int(json.loads(ball)['wicket'])))
    out=dict(trained=now,groups={k:validate(r) for k,r in rows.items()})
    folder=data/'models';folder.mkdir(exist_ok=True)
    temp=folder/'news.pending';temp.write_text(json.dumps(out,allow_nan=False))
    os.replace(temp,folder/'news.json')
    return dict(groups=len(rows),enabled=sum(r['enabled'] for r in out['groups'].values()))
def view(c,s,data):
    archived=s['status']=='Replay'
    key=s['id'];meta=s['meta']
    notes=json.loads((world.ROOT/'source_notes.json').read_bytes()).get(meta.get('match_id'),[]) if archived else []
    current=resolve(read(c,key,time.time()),time.time()) if s['status']=='Live' else {'reports':[],'features':[]}
    return dict(notes=notes,current=current,features=s['forecast'].get('news'),kinds={k:sorted(v) for k,v in CATEGORIES.items()})

def collect(data):
    # Each authorized group has a single replaceable bulletin in a local trusted inbox.
    import core
    policy=data/'bulletins.json'
    stats=dict(saved=0,duplicates=0,blocked=0)
    if not policy.is_file():return stats
    def load(path):
        if path.is_symlink() or path.stat().st_size>128000:raise ValueError('Invalid bulletin')
        return json.loads(path.read_bytes())
    groups=load(policy)
    if not isinstance(groups,dict) or len(groups)>40:raise ValueError('Invalid policy')
    now=time.time()
    for key,cfg in groups.items():
        try:
            if not re.fullmatch('[a-z0-9_-]{1,36}',key):raise ValueError()
            if not (cfg.get('enabled') is True and (cfg.get('free') is True or
                    (cfg.get('free') is False and all(cfg.get(k) is True for k in ('prepaid','no_overage','owner_approved'))
                    and type(cfg.get('cost_usd_micros')) is int and cfg['cost_usd_micros']==0)) and cfg['rights_ref'].strip()
                    and stamp(cfg['expires'])>now and isinstance(cfg['matches'],list)):raise ValueError()
            path=data/'bulletins'/(key+'.json')
            if not path.is_file():continue
            items=load(path)
            if not isinstance(items,list) or len(items)>50:raise ValueError()
            with core.db() as c:
                c.execute('begin immediate')
                for r in items:
                    try:
                        ident=r['id']
                        if ident not in cfg['matches'] or urlsplit(r['link']).hostname!=cfg['host']:raise ValueError()
                        row=c.execute("select stamp,meta from matches where status='Live' and id=?",(ident,)).fetchone()
                        if not row or not -2<=now-row[0]<=90 or json.loads(row[1])['name']!=r['fixture']:raise ValueError()
                        submit(c,ident,dict(r,publisher=cfg['family'],rights='yes'),now,channel=cfg)
                        stats['saved']+=1
                    except (TypeError,KeyError,AttributeError,ValueError,OverflowError) as e:
                        stats['duplicates' if str(e)=='Report already recorded' else 'blocked']+=1
        except (TypeError,KeyError,AttributeError,ValueError,OverflowError,OSError):stats['blocked']+=1
    return stats


def reliability(board):
    # A current per-innings inventory. No claim that corroboration establishes truth.
    rows=board.get('current',{}).get('reports',[])
    buckets=defaultdict(Counter)
    for r in rows:
        if r['status']=='Superseded':continue
        k=(r['publisher'],r['speaker'] if r.get('opinion') else '')
        d=buckets[k]
        d[r['status']]+=1;d['count']+=1
        d['delay']+=max(0,stamp(r['received'])-stamp(r['published']))
    return [[name,speaker or '—',v['count'],v['Corroborated'],v['Disputed'],round(v['delay']/v['count']/60,1)] for (name,speaker),v in sorted(buckets.items())]

