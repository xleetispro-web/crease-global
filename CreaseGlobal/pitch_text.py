"""Text pilot. Approved local extracts and already authorized private RSS only.
No HTTP, credentials, model weight, untrusted commands or full article retention.
"""
from datetime import date,datetime,timezone
from urllib.parse import urlsplit
from collections import defaultdict
import hashlib,json,math,re,sqlite3,time,unicodedata
import conditions,core,world
VERSION='pitch-text-1'
digest=conditions.digest
MAX_BYTES=262144
MAX_LINES=256
MAX_SHARDS=64
BATCH=12
SOURCES={'preview':'report','official':'report','report':'report','commentary':'observation',
         'pitch report':'report','curator':'quotation','captain':'quotation','player':'quotation',
         'innings break':'quotation','postmatch':'retrospective','expert':'opinion','former player':'opinion'}
PLAYER={'form','fitness','technique','strength','weakness','availability'}
VOCAB={
 'form':['in form','out of form'],
 'fitness':['injured','fit','recovering from injury','passed a fitness test'],
 'availability':['ruled out','available for selection','unavailable for selection'],
 'technique':['changed stance','changed grip','shortened run up','widened stance','changed action'],
 'strength':['strong against spin','strong against pace','effective yorkers','effective cutters'],
 'weakness':['struggles against spin','struggles against pace','vulnerable to swing'],
 'surface':['dry pitch','damp pitch','flat pitch','slow pitch','two paced pitch','cracked pitch'],
 'bounce':['uneven bounce','low bounce','consistent bounce','steep bounce'],
 'motion':['ball skidding','ball holding up','seam movement','ball swinging'],
 'spin':['sharp turn','low turn','turning pitch','strong grip','little grip'],
 'moisture':['wet ball','wet outfield','rain wetness','ground dew','drying surface','ball replaced'],
 'strip':['fresh strip','used strip','drop in pitch','grass cover']}
PHRASES={x:k for k,items in VOCAB.items() for x in items}

def _check(x):
    if not x:raise ValueError('Rejected source or identity')
def _clock(x):
    return type(x) in (float,int) and math.isfinite(x) and 0<x<4102444800
def _fields(pairs):
    obj=dict(pairs)
    _check(len(obj)==len(pairs))
    return obj
def _json(data):
    return json.loads(data.decode('utf-8'),object_pairs_hook=_fields,
                      parse_constant=lambda x:_check(False))
def _label(x):
    _check(type(x) is str and 2<=len(x)<=84 and re.fullmatch(r"[\w .,'’&()\-]+",x)
           and not re.search(r'[\w-]{28,}',x))
    return x
def _bytes(path,limit):
    for entry in [path.parent,path]:
        _check(not entry.is_symlink() and not entry.is_junction())
    _check(path.is_file() and path.stat().st_nlink==1 and path.stat().st_size<=limit)
    with path.open('rb') as stream:
        data=stream.read(limit+1)
    _check(0<len(data)<=limit)
    return data
def _rights(now):
    """Owner-controlled allowlist, separate from all third-party content.
    Each approval covers one exact file and host. Never treat RSS reader permission as training rights.
    """
    folder=core.DATA/'pitch-text'
    file=folder/'rights.json'
    if not file.exists():return {}
    docs=_json(_bytes(file,65536))
    _check(type(docs) is list and len(docs)<=MAX_SHARDS)
    approved={};seen=set()
    for row in docs:
        _check(type(row) is dict and set(row)=={'host','sha256','publisher','written_reference',
                    'from','until','processing','retention','training'})
        _check(_clock(row['from']) and _clock(row['until']) and row['from']<row['until'])
        _check(all(type(row[k]) is bool for k in ('processing','retention','training')))
        _check(re.fullmatch('[a-f0-9]{64}',row['sha256']) and row['sha256'] not in seen)
        seen.add(row['sha256'])
        if not(row['from']<=now<row['until'] and row['processing'] and row['retention']):continue
        _check(conditions.link('https://'+row['host']+'/') and '/' not in row['host'])
        _label(row['publisher']);_label(row['written_reference'])
        approved[digest([VERSION,row])]=row
    return approved

def _extract(text):
    # Only short, complete affirmative clauses. Reject rather than deleting negation,
    # scores or uncertainty. No free text leaves this function.
    _check(type(text) is str and text.isprintable() and len(text)<=240)
    n=unicodedata.normalize('NFKC',text).casefold().replace('-',' ')
    parts=[' '.join(x.split()) for x in n.strip().removesuffix('.').split(';')]
    _check(1<=len(parts)<=5)
    tags={}
    for phrase in parts:
        _check(phrase in PHRASES)
        field=PHRASES[phrase]
        _check(tags.setdefault(field,phrase)==phrase)
    return tags

def _entry(r,grant,received):
    _check(type(r) is dict and set(r)=={'fixture','venue','competition','date','team','player_id',
           'url','source_type','speaker','observed','published','text'})
    link=conditions.link(r['url'])
    u=urlsplit(link)
    _check(u.hostname==grant['host'] and len(u.path)>1 and not re.search(r'%0[da]|[<>]',u.path,re.I))
    published=r['published'];observed=r['observed']
    _check(_clock(published) and _clock(observed) and observed<=published<=received)
    category=r['source_type'];kind=SOURCES[category]
    if kind in ('quotation','opinion') or r['speaker']!='':_label(r['speaker'])
    fixture=r['fixture']
    _check(type(fixture) is str and re.fullmatch('[a-zA-Z0-9_]{1,32}',fixture))
    g=world.game(fixture)
    _check(g['vid'] and g['competition'] and g['date'] and g['end'])
    _check(r['date']==g['date'] and r['venue']==g['vid'] and r['competition']==g['competition'])
    # Day-precision archive metadata is insufficient to certify any same-day report.
    day=date.fromisoformat(g['date']);end=date.fromisoformat(g['end'])
    stamp=datetime.fromtimestamp(published,timezone.utc).date()
    event=datetime.fromtimestamp(observed,timezone.utc).date()
    _check(-7<=(event-day).days and (stamp-end).days<=14)
    _check(category!='postmatch' or stamp>=end)
    _check(category not in ('innings break','commentary') or stamp>=day)
    tags=_extract(r['text'])
    pid=r['player_id']; team=r['team']
    if pid or any(field in PLAYER for field in tags):
        _check(type(pid) is str and re.fullmatch('[a-f0-9]{8}',pid) and team in (g['team1'],g['team2']))
        info=world.raw(fixture)['info']
        teams=[side for side,players in info['players'].items() for name in players
               if info['registry']['people'].get(name)==pid]
        _check(teams==[team])
    else:
        _check(pid is None and team is None)
    # Team and competition keys are local exact-label namespaces. Player and venue keys
    # are existing Cricsheet registry / Crease archive keys.
    ident=dict(fixture=fixture,venue=g['vid'],date=g['date'],end=g['end'],format=g['format'],category=g['gender'],
          competition=g['competition'],competition_id=digest([g['gender'],g['format'],g['competition']]),
          team=team,team_id=digest([g['gender'],team]) if team else None,player_id=pid)
    rows=[]
    for field,value in tags.items():
        obj=dict(ident,source=grant['publisher'],reference=link,source_type=category,kind=kind,
             speaker=r['speaker'],field=field,value=value,claimed=observed,published=published,
             received=received,expires=grant['until'],model=VERSION,training_rights=grant['training'],
             confidence='Source statement, unverified',origin=digest(link),
             content=digest(r),cluster=digest([fixture,pid,field,value,kind]))
        rows.append(obj)
    return rows

def _exists(c):
    return bool(c.execute("select 1 from sqlite_master where type='table' and name='pitch_text_cursor'").fetchone())
def _init(c):
    c.execute("""create table if not exists pitch_text_cursor(
        grant_id text primary key, position integer, rejected integer, done integer)""")
    c.execute("""create table if not exists pitch_text_claim(
        grant_id text,proof text,content text,fixture text,person text,received real,body text,
        primary key(grant_id,content))""")
    c.execute("create index if not exists pitch_text_person on pitch_text_claim(person,received)")
    c.execute("create index if not exists pitch_text_fixture on pitch_text_claim(fixture,received)")
def tick(c,now=None):
    """At most 12 lines per invocation, one transaction, no work when unconfigured."""
    now=time.time() if now is None else now
    _check(not c.in_transaction and _clock(now) and now<=time.time())
    report=dict(status='No authorised archive',processed=0,rejected=0,inserted=0,pending=0,purged=0)
    try:allowed=_rights(time.time())
    except (ValueError,OSError,TypeError,KeyError,RecursionError,OverflowError):
        return dict(report,status='Invalid archive permissions')
    if not allowed and not _exists(c):return report
    _init(c)
    states={k:(offset,done) for k,offset,done in c.execute('select grant_id,position,done from pitch_text_cursor')}
    for key in states.keys()-allowed.keys():
        with c:
            report['purged']+=c.execute('delete from pitch_text_claim where grant_id=?',(key,)).rowcount
            c.execute('delete from pitch_text_cursor where grant_id=?',(key,))
    if not allowed:return report
    queue=[k for k in allowed if not states.get(k,(0,0))[1]]
    report.update(status='Indexed',pending=len(queue))
    for key in queue:
        grant=allowed[key]
        try:
            raw=_bytes(core.DATA/'pitch-text'/(grant['sha256']+'.jsonl'),MAX_BYTES)
            _check(hashlib.sha256(raw).hexdigest()==grant['sha256'])
            lines=raw.splitlines()
            _check(1<=len(lines)<=MAX_LINES)
        except (ValueError,OSError):
            report.update(status='Missing or invalid approved batch')
            continue
        start=states.get(key,(0,0))[0]
        end=min(len(lines),start+BATCH)
        entries=[]
        for line in lines[start:end]:
            try:
                _check(0<len(line)<=4096)
                entries.extend(_entry(_json(line),grant,time.time()))
                report['processed']+=1
            except (ValueError,KeyError,TypeError,IndexError,AttributeError,RecursionError,OverflowError):
                report['rejected']+=1
        try:_check(key in _rights(time.time()))
        except (ValueError,OSError,TypeError,KeyError,RecursionError,OverflowError):
            return dict(report,status='Permission changed')
        with c:
            c.execute('begin immediate')
            c.execute('insert or ignore into pitch_text_cursor values(?,0,0,0)',(key,))
            changed=c.execute("""update pitch_text_cursor set position=?,rejected=rejected+?,done=?
                    where grant_id=? and position=?""",(end,report['rejected'],int(end==len(lines)),key,start))
            if not changed.rowcount:return dict(report,status='Resumed by another worker')
            for obj in entries:
                signature=digest([obj['content'],obj['field']])
                report['inserted']+=c.execute('insert or ignore into pitch_text_claim values(?,?,?,?,?,?,?)',
                    (key,digest([key,obj]),signature,obj['fixture'],obj['player_id'],obj['received'],conditions.dump(obj))).rowcount
        report['pending']-=int(end==len(lines))
        break
    return report

def history(c,cut,*,fixture=None,player=None,training=False):
    """Use receipt as actual availability. A training grant alone never backdates a claim."""
    _check(_clock(cut) and cut<=time.time() and (player is None)!=(fixture is None))
    if not _exists(c):return []
    allowed=_rights(time.time());past=_rights(cut)
    field='person' if player is not None else 'fixture'
    value=player if player is not None else fixture
    rows=c.execute('select grant_id,proof,body,received from pitch_text_claim where '+field+
                  '=? and received<=? order by received,proof limit 4097',(value,cut)).fetchall()
    _check(len(rows)<=4096)
    seen=set();out=[];values=defaultdict(set)
    for key,proof,body,received in rows:
        if key not in allowed or key not in past:continue
        obj=json.loads(body)
        _check(digest([key,obj])==proof and obj['received']==received and obj['published']<=received
               and obj['player_id' if field=='person' else 'fixture']==value)
        if training and (not allowed[key]['training'] or
                datetime.fromtimestamp(cut,timezone.utc).date()<=date.fromisoformat(obj['end'])):continue
        if obj['cluster'] in seen:continue
        seen.add(obj['cluster'])
        if obj['kind']!='opinion':values[obj['fixture'],obj['player_id'],obj['field']].add(obj['value'])
        out.append(dict(obj,proof=proof))
    for row in out:
        row['status']='Opinion' if row['kind']=='opinion' else (
            'Conflict' if len(values[row['fixture'],row['player_id'],row['field']])>1 else 'Reported')
    return [r for r in out if not training or r['status']=='Reported' and r['source_type']!='postmatch']

def player_years(c,registry_id,cutoff):
    _check(re.fullmatch('[0-9a-f]{8}',registry_id))
    years=defaultdict(list)
    for r in history(c,cutoff,player=registry_id):
        if r['field'] in PLAYER:years[r['date'][:4]].append(r)
    return dict(sorted(years.items()))

def training_features(c,registry_id,cutoff):
    """Sparse, unweighted past report exposure for an experimental player model.
    Missing statements remain absent. Never infer present fitness from a prior report.
    """
    _check(re.fullmatch('[0-9a-f]{8}',registry_id))
    counts=defaultdict(set)
    proof=[]
    for r in history(c,cutoff,player=registry_id,training=True):
        if r['field'] not in PLAYER or r['kind'] not in ('observation','report'):continue
        season=r['date'][:4]
        counts[season,r['field'],r['value']].add(r['fixture'])
        proof.append(r['proof'])
    return dict(features={'/'.join(key):len(games) for key,games in sorted(counts.items())},
                proofs=sorted(proof),version=VERSION,cutoff=cutoff)

def _labels(title):
    import news_labels,situation_evidence
    if situation_evidence.LEAK.search(title) or news_labels.PROSPECT.search(news_labels.norm(title)):return ()
    return tuple(sorted(set(x['claim'] for x in news_labels.extract(title)
                  if x['category']=='Pitch' and x['kind']=='report' and x['claim']!='unknown')))

def _leads(c,f,now):
    """Current, explicitly machine-readable RSS metadata only. No unreviewed values."""
    import major_context as ctx,rss_live as rss
    if f.get('status') not in ('Upcoming','Live') or f.get('gender') not in ('female','male'):return []
    if not f.get('start') or abs(f['start']-now)>86400:return []
    rows=[];seen=set();games=None
    with rss.LOCK:
        for source in rss.SOURCES:
            cfg=rss._cfg(core.DATA,source)
            if not cfg['enabled'] or not cfg['ai'] or not cfg['ref']:continue
            for item in rss._fresh(core.DATA,source,rss._read(core.DATA,source),cfg,now):
                if now>=item['published']+86400:continue
                if games is None:games=ctx._games(c,f)
                if [i for i,m in games if rss._matches(m,item)]!=[f['id']]:continue
                sig=rss._sig(item['title'])
                if sig in seen:continue
                seen.add(sig)
                for val in _labels(item['title']):
                    rows.append(dict(source=rss.SOURCES[source]['label'],reference=item['url'],field='pitch',
                        value=val,kind='report',claimed=None,published=item['published'],received=item['received'],
                        expires=item['published']+86400,confidence='Unverified headline',status='Review only',
                        player_id=None,proof=digest([VERSION,source,f['id'],sig,val,item['published']])))
                if len(rows)>=8:return rows[:8]
    return rows

def snapshot(c,f,now,ev=None):
    """Return bounded owner-facing metadata. Never persist the display payload or assign a vote."""
    out=dict(status='No eligible text',version=digest([VERSION,f.get('id')]),reports=[],values={},conflicts=[],
             training_count=0,opinion_count=0,exclusions=['No trained news effect'])
    if f.get('status') not in ('Live','Upcoming') or not _clock(now) or now>time.time():return out
    try:
        if ev is None and f['status']=='Live':
            import situation_evidence
            ev=situation_evidence.snapshot(c,f,now)
        ev=ev or {}
        rows=[]
        for r in ev.get('reports',[])+ev.get('references',[]):
            scope=r['scope']
            if (scope['fixture']!=f['id'] or scope['venue']!=f['venue_id'] or scope['date']!=f['date'] or
                scope['competition']!=f['league_id'] or scope['innings']!=f.get('innings') or
                not r['published']<=r['received']<=now<r['expires'] or r.get('processed',0)>now):continue
            rows.append(dict(proof=r['proof'],source=r.get('publisher') or r['source'],reference=r['reference'],
                field=r.get('field') or r['category'],value=r.get('value',r.get('claim')),kind=r['kind'],
                claimed=r['claimed'],published=r['published'],received=r['received'],expires=r['expires'],
                confidence=r['confidence'],player_id=(r.get('player') or {}).get('player_id'),
                status=r.get('status','Corroborated'),speaker=r.get('speaker')))
        intact=len(rows)==len(ev.get('reports',[]))+len(ev.get('references',[]))
        try:rows.extend(_leads(c,f,now))
        except (ValueError,OSError,sqlite3.Error,TypeError,KeyError):out['exclusions'].append('RSS input unavailable')
        if rows:
            out.update(status='Research only',reports=rows[:16],opinion_count=sum(r['kind']=='opinion' for r in rows))
            if len(rows)>16:out['exclusions'].append('Showing 16 of '+str(len(rows))+' source references')
        if intact and rows and ev.get('binding'):
            out.update(values=dict(ev.get('values',{})),conflicts=list(ev.get('conflicts',[])))
        out['version']=digest([VERSION,f['id'],ev.get('version'),[(r['proof'],r['status']) for r in rows]])
        return out
    except (ValueError,TypeError,KeyError,AttributeError,sqlite3.Error):
        return dict(out,status='Evidence withheld',reports=[],values={},conflicts=[])
