"""Bounded private RSS reader. A reader subscription never authorizes AI transmission."""
from contextlib import suppress
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import json
import re
import secrets
import threading
import time
from urllib.parse import urlsplit, urlunsplit, parse_qsl
from xml.etree import ElementTree as XML

import activation_sources as source
import conditions
import contextual
import core
import news_labels
import worker

SOURCES={
 "cricinfo":dict(label="Cricinfo",url="https://www.cricinfo.com/rss/content/story/feeds/0.xml",
    title="Cricket news from Cricinfo.com",host="www.cricinfo.com",path="/ci/content/story/",
    rights="Private RSS reader only. Separate written permission for AI, retention and reuse.",
    terms="https://www.cricinfo.com/ci/content/rss/feeds_rss_cricket.html",region="International"),
 "akashvani":dict(label="Akashvani News · All India Radio",url="https://newsonair.gov.in/category/sports/feed/",
    title="Sports | Akashvani News",host="newsonair.gov.in",path="/",
    rights="Personal, non-commercial sports reader only. Separate written permission for AI and reuse.",
    terms="https://newsonair.gov.in/copyright-policy/",region="India"),
 "hindustan":dict(label="Hindustan Times · Cricket",url="https://www.hindustantimes.com/feeds/rss/cricket/rssfeed.xml",
    title="Cricket News Today, Cricket Match Today Updates, Live Cricket Score | Cricket News | Hindustan Times",
    host="www.hindustantimes.com",path="/cricket/",
    rights="Personal, non-commercial reader only. Separate written permission for AI, retention and reuse.",
    terms="https://www.hindustantimes.com/rss",region="India"),
 "bbc":dict(label="BBC Sport · Cricket",url="https://feeds.bbci.co.uk/sport/cricket/rss.xml",
    title="BBC Sport",host="www.bbc.co.uk",path="/sport/cricket/",
    rights="Connection check only. Written permission is required before processing BBC metadata.",
    terms="https://downloads.bbc.co.uk/usingthebbc/bbc_terms_of_use_19September2022english.pdf#page=20",
    region="UK and international")
}
UTC=timezone.utc
TTL=48*3600
LOCK=threading.RLock()
POLL={k:threading.Lock() for k in SOURCES}
digest=conditions.digest
require=conditions.require
CRICKET=re.compile(r'\b(?:cricket(?:er|ers|ing)?|t[ -]?20i?s?|odi(?:s)?|test match|icc|ipl|wpl|bcci|wickets?|innings|ranji trophy|syed mushtaq ali|vijay hazare)\b',re.I)
WIRE=re.compile(r'\b(?:Reuters|Associated Press|AP|PTI|Press Trust of India|AFP|Agence France.Presse|ANI|IANS)\b',re.I)
WIRE_FAMILY={'associated press':'ap','press trust of india':'pti','agence france-presse':'afp'}
STATE={'Connected','No recent items','No items','Connection check only','Limit reached','Blocked or unavailable','Invalid RSS',
       'RSS disabled','Not tested','Offline','Permission changed','Pending'}
def _cfg(data,id):
    require(id in SOURCES)
    v=source.read(data/'reader-rss.json').get(id,{})
    if not v:return dict(enabled=False,interval=60,ai=False,grant='',ref='')
    require(type(v.get('enabled')) is bool and type(v.get('ai')) is bool
            and type(v.get('interval')) is int and 30<=v['interval']<=1440
            and (not v['ai'] or v['enabled'] and re.fullmatch(r'[a-f0-9]{64}',v['ref']))
            and re.fullmatch(r'[a-f0-9]{32}',v['grant']))
    return v

def _cache(data,id):
    require(id in SOURCES)
    return data/('reader-cache-'+id+'.json')

def _read(data,id):
    v=source.read(_cache(data,id))
    if not v:return {}
    pin=v.pop('seal')
    require(pin==digest(v) and v['id']==id and v['state'] in STATE)
    return v

def _save(data,id,v):
    source.commit(_cache(data,id),dict(v,seal=digest(v)))

def configure(q):
    require(type(q) is dict and {'id','enabled','interval','ai'}<=set(q)<={'id','enabled','interval','ai','ai_ref'})
    id=q['id']; enabled=q['enabled']; ai=q['ai']; interval=q['interval']
    require(type(id) is str and id in SOURCES and type(enabled) is bool and type(ai) is bool
            and type(interval) is int and 30<=interval<=1440 and (not ai or enabled),
            'Check source, private use and interval of 30 to 1,440 minutes.')
    ref=''
    if ai:
        val=source.text(q.get('ai_ref'),120)
        require(len(val)>=4 and not re.search(r'[A-Za-z0-9_-]{30,}',val),
                'Enter a written permission reference. Never include any credential.')
        ref=digest(val)
    with LOCK:
        data=core.DATA
        path=data/'reader-rss.json'
        rules=source.read(path)
        prior=_cfg(data,id)
        changed=(prior['enabled'],prior['ai'],prior['ref'])!=(enabled,ai,ref)
        grant=secrets.token_hex(16) if changed or not prior['grant'] else prior['grant']
        rules[id]=dict(enabled=enabled,ai=ai,interval=interval,ref=ref,grant=grant)
        source.commit(path,rules)
        if changed:
            old=_read(data,id)
            if old:
                old.update(items=[],grant='',matched=0)
                _save(data,id,old)
    return dict(ok=True,id=id,enabled=enabled,ai=ai)

def _address(spec,url):
    u=urlsplit(url)
    require(type(url) is str and 1<=len(url)<=600 and u.netloc==spec['host'] and
            u.scheme=='https' and not u.fragment and u.path.startswith(spec['path']) and len(u.path)>1
            and not re.search(r'[\s\\<>"\x00-\x1f]|%0[ad]',url,re.I))
    if u.query and spec['host']=='www.cricinfo.com':
        # Only the numeric Cricinfo story route identifies content. Never fetch, return
        # or cache the query. It can contain arbitrary campaign or tracking parameters.
        require(re.fullmatch(r'/ci/content/story/[1-9][0-9]{1,10}\.html',u.path))
        return 'https://www.cricinfo.com'+u.path
    if u.query:
        # BBC adds known referral tags. Never retain arbitrary tracking URLs or follow a redirect.
        q=parse_qsl(u.query,keep_blank_values=True,strict_parsing=True,max_num_fields=12)
        require(all(re.fullmatch(r'(?:at|utm)_[a-z0-9_]+|xtor',k,re.I) and
                    re.fullmatch(r'[a-z0-9_.-]{0,80}',v,re.I) for k,v in q))
    return conditions.link(urlunsplit(('https',u.netloc,u.path,'','')))

def _family(id,title,item):
    credit=(item.findtext('author') or item.findtext('{http://purl.org/dc/elements/1.1/}creator') or '')
    for span in [credit]+re.split(r' [|–-] |^|\s*\:\s+|\s*\((?=[A-Z])',title):
        agency=WIRE.fullmatch(span.strip(' .()').casefold())
        if agency:
            name=agency[0].casefold()
            return WIRE_FAMILY.get(name,name)
    # An organization label does not certify that two articles were independently reported.
    return id

def _sig(title):
    txt=re.sub(r'^\s*'+WIRE.pattern+r'\s*[:|–-]\s*|\s*(?:[|–-]|\()\s*'+WIRE.pattern+r'\)?$','',title,flags=re.I)
    # A question, denial or correction can reverse a prior claim.
    return ' '.join(re.findall(r'\d+(?:\.\d+)?|[\w]+|[?？؟]',news_labels.norm(txt)))

def parse(id,raw,received,retain=True):
    spec=SOURCES[id]
    require(type(raw) is bytes and 0<len(raw)<=1000000)
    text=raw.decode('utf-8-sig')
    require('<!DOCTYPE' not in text.upper() and '<!ENTITY' not in text.upper() and '\x00' not in text)
    xml=XML.fromstring(text)
    require(xml.tag=='rss' and xml.get('version')=='2.0' and len(xml.findall('channel'))==1)
    feed=xml.find('channel')
    require((feed.findtext('title') or '').strip()==spec['title'])
    ttl=int(feed.findtext('ttl') or '0')
    require(0<=ttl<=10080)
    entries=feed.findall('item')
    require(len(entries)<=200)
    out=dict(total=len(entries),fresh=0,cricket=0,rejected=0,duplicates=0,items=[],ttl=ttl)
    if id=='bbc' and not retain:
        out['state']='Connection check only'
        return out
    seen=set()
    for item in entries:
        try:
            require(all(len(item.findall(k))==1 for k in ('pubDate','link','title')))
            url=_address(spec,(item.findtext('link') or '').strip())
            title=conditions.label((item.findtext('title') or '').strip(),350)
            when=parsedate_to_datetime(item.findtext('pubDate') or '')
            require(when.utcoffset() is not None)
            published=when.timestamp()
            require(published<=received)
            if received-published>=TTL:continue
            out['fresh']+=1
            if id=='akashvani' and not CRICKET.search(title):continue
            out['cricket']+=1
            if not retain:continue
            sig=_sig(title)
            require(bool(sig))
            if sig in seen:
                out['duplicates']+=1
                continue
            seen.add(sig)
            out['items'].append(dict(title=title,url=url,published=published,received=received,
                                     family=_family(id,title,item)))
        except (TypeError,ValueError,OverflowError,IndexError,OSError):
            out['rejected']+=1
    require(not entries or out['rejected']<len(entries))
    out['state']='Connected' if out['fresh'] else 'No recent items' if entries else 'No items'
    return out

def _matches(m,item):
    """Never attach a report by locality, one team, a player's surname or inferred year."""
    try:
        title= news_labels.norm(item['title'])
        contextual.clean(item['title'])
        teams=m['name'].split(' vs ')
        if len(teams)!=2 or news_labels.norm(teams[0])==news_labels.norm(teams[1]):return False
        if not all(news_labels.contains(title,t) for t in [*teams,m['venue']]):return False
        if news_labels.OFF_TOPIC.search(title):return False
        published=datetime.fromtimestamp(item['published'],UTC).date().isoformat()
        if published!=m['date']:
            if (not m.get('contextWindow39') or m['date'] not in item['title']
                or not 0<=m['start']-item['published']<=172800):return False
        if re.search(r'\b(?:yesterday|tomorrow|last night|next week|previous|earlier this year)\b',title):return False
        if any(v!=m['date'] for v in re.findall(r'\b\d{4}-\d\d-\d\d\b',item['title'])):return False
        if re.search(r'\b(?:women|girls|female)\b',title) and m['gender']!='female':return False
        if re.search(r'\b(?:men|boys|male)\b',title) and m['gender']!='male':return False
        if re.search(r'\b(?:under |u ?)\d{2}\b',title) and not re.search(r'\b(?:under |u ?)\d{2}\b',
              news_labels.norm(m['competition']+' '+m['name'])):return False
        return True
    except (ValueError,KeyError,TypeError,AttributeError):return False

def _games(now):
    records=[]
    with core.db() as c:
        rows=c.execute("""select id,meta from matches where status='Live' and stamp between ? and ?
                     order by stamp desc limit 65""",(now-90,now+2)).fetchall()
        if len(rows)>64:return []
        for key,raw in rows:
            with suppress(ValueError,KeyError,TypeError,AttributeError):
                m=json.loads(raw)
                conditions.current(c,key,m,now)
                records.append((key,m))
        with suppress(Exception):
            import quality_context
            records.extend(quality_context.games(c,now))
        # Dossiers are not a request for paired scoring or future training rights.
        with suppress(ValueError,KeyError,TypeError,AttributeError,RuntimeError):
            import context39
            ids={int(k.split('-')[2]) for k,m in records if k.startswith('live-major-')}
            if c.execute("select 1 from sqlite_master where name='major_ctl'").fetchone():
                records.extend((k,m) for k,m in context39.research_games(c,now) if m['match_id'] not in ids)
    return records

def _eligible(id,items,grant,games):
    for item in items:
        matches=[(k,m) for k,m in games if _matches(m,item)]
        if len(matches)!=1:continue
        key,m=matches[0]
        proof=digest(['rss-1',id,grant,conditions.identity(key,m),item])
        yield dict(item,id=id,key=key,meta=m,source=SOURCES[id]['label'],proof=proof)

def _fresh(data,id,v,cfg,now):
    if (not cfg['enabled'] or v.get('grant')!=cfg['grant'] or not v.get('success')
            or not 0<=now-v['success']<TTL):return []
    out=[]
    for row in v.get('items',[]):
        if row['published']<=row['received']<=now<row['published']+TTL:
            conditions.label(row['title'],350)
            _address(SOURCES[id],row['url'])
            out.append(row)
    return out

def snippets():
    now=time.time(); data=core.DATA
    with LOCK:
        active=[]
        for id in SOURCES:
            with suppress(Exception):
                cfg=_cfg(data,id)
                if cfg['ai'] and cfg['enabled']:
                    rows=_fresh(data,id,_read(data,id),cfg,now)
                    active.append((id,cfg['grant'],[r for r in rows if now-r['published']<86400]))
        if not active:return []
    games=_games(now)
    if not games:return []
    candidates=[r for id,grant,rows in active for r in _eligible(id,rows,grant,games)]
    result={}
    for r in sorted(candidates,key=lambda x:(x['received'],x['id'],x['url'])):
        result.setdefault((r['key'],_sig(r['title'])),r)
    return sorted(result.values(),key=lambda x:x['published'],reverse=True)

def valid(proof,asof=None):
    """Recheck authorization and event time, even after a published headline rolls off the feed."""
    try:
        if type(proof) is not str or not re.fullmatch('[0-9a-f]{64}',proof):return False
        now=time.time()
        cut=now if asof is None else asof
        if not 0<cut<=now:return False
        with core.db() as c:
            if c.execute("select 1 from sqlite_master where type='table' and name='nw_extract'").fetchone():
                row=c.execute("""select packet,seal from nw_extract
                       where json_extract(packet,'$.proof')=? limit 1""",(proof,)).fetchone()
                if row:
                    v=json.loads(row[0])
                    cfg=_cfg(core.DATA,v['id'])
                    item={k:v[k] for k in ('title','url','published','received','family')}
                    import quality_context as qc
                    if qc.is_major(v['key']) and (not v.get('major_scope') or
                        v['major_scope']!=qc.scope(c,v['key'],now,cut)):return False
                    return bool(cfg['enabled'] and cfg['ai'] and digest(v)==row[1] and
                        v['published']<=v['received']<=v['processed']<=cut<v['published']+86400 and
                        v['key']==v['identity']['id'] and v['source']==SOURCES[v['id']]['label'] and
                        digest(['rss-1',v['id'],cfg['grant'],v['identity'],item])==proof)
        if asof is not None:return False
        return any(r['proof']==proof and r['published']<=r['received']<=cut<r['published']+86400
                   for r in snippets())
    except Exception:return False

def _row(id,now):
    spec=SOURCES[id]
    result=dict(id=id,test_only=(id=='bbc'),label=spec['label'],url=spec['url'],rights=spec['rights'],terms=spec['terms'],
        enabled=False,interval=60,ai=False,can_ai=True,last=None,success=None,state='Not tested',
        total=0,fresh=0,cricket=0,matched=0,duplicates=0,headlines=[])
    try:
        cfg=_cfg(core.DATA,id)
        v=_read(core.DATA,id)
        result.update({k:cfg[k] for k in ('enabled','ai','interval')})
        result.update({k:v[k] for k in ('last','success','state','total','fresh','cricket','matched','duplicates') if k in v})
        rows=_fresh(core.DATA,id,v,cfg,now)
        if v.get('success') and (now-v['success']>=TTL or now<v['success']):
            result.update(fresh=0,cricket=0,matched=0)
        if not cfg['enabled'] or not cfg['ai'] or not rows:result['matched']=0
        result['headlines']=sorted(rows,key=lambda x:x['published'],reverse=True)[:4]
    except Exception:result.update(state='Blocked or unavailable',enabled=False,ai=False,headlines=[])
    return result

def status():
    with LOCK:return [_row(id,time.time()) for id in SOURCES]

def _fetch(id,manual):
    import channels44
    if channels44.paused('api_'+id):return dict(state='Paused by owner',requests=0)
    if not POLL[id].acquire(blocking=False):return dict(state='Pending',requests=0)
    attempts=0
    try:
        now=time.time(); data=core.DATA; endpoint=worker.endpoint(SOURCES[id]['url'])
        with LOCK:
            cfg=_cfg(data,id)
            old=_read(data,id)
            if worker.offline():return dict(state='Offline',requests=0)
            if not manual and (not cfg['enabled'] or not worker.enabled() or id=='bbc' and not cfg['ai']):
                return dict(state='RSS disabled',requests=0)
            if old.get('last') and now-old['last']<60*max(60 if id=='hindustan' else 30,cfg['interval'],old.get('ttl',0)):
                return dict(_row(id,now),cached=True,requests=0)
        def guard():
            require(data==core.DATA and not worker.offline() and _cfg(data,id)==cfg
                    and (manual or cfg['enabled'] and worker.enabled()))
        stage='reserve'
        try:
            worker.reserve(endpoint.hostname)
            attempts=1
            stage='read'
            headers={'Accept':'application/rss+xml, application/xml, text/xml',
                'User-Agent':'CreaseGlobal/0.5 (private noncommercial RSS reader)'}
            retain=cfg['enabled'] and (id!='bbc' or cfg['ai'])
            conditional=retain and not manual and bool(_fresh(data,id,old,cfg,now)) and old.get('state') in STATE
            if conditional:
                for k,n in [('ETag','If-None-Match'),('Last-Modified','If-Modified-Since')]:
                    val=old.get('validators',{}).get(k)
                    if type(val)==str and re.fullmatch('[ -~]{1,140}',val):headers[n]=val
            blob=worker.checked_get(endpoint,headers,1000000,authorize=guard)
            received=time.time()
            guard()
            stage='parse'
            if getattr(blob,'unchanged',False) is True:
                require(conditional and ('If-None-Match' in headers or 'If-Modified-Since' in headers))
                current=_fresh(data,id,old,cfg,received)
                # A 304 is a new HTTP check only. It never renews permission, a story clock or evidence TTL.
                result=dict(old,items=current,fresh=len(current),cricket=len(current),validators=old.get('validators',{})|blob.validators)
            else:
                import collector34
                start=time.perf_counter()
                result=parse(id,bytes(blob) if isinstance(blob,worker.FeedBody) else blob,received,retain)
                collector34.measured(id,parse=time.perf_counter()-start)
                if retain and isinstance(blob,worker.FeedBody):result['validators']=blob.validators
            prev={(i['url'],_sig(i['title']),i['published']):i['received'] for i in _fresh(data,id,old,cfg,received)}
            for r in result['items']:
                r['received']=prev.get((r['url'],_sig(r['title']),r['published']),received)
            matched=0
            if cfg['ai']:
                matched=len(list(_eligible(id,result['items'],cfg['grant'],_games(received))))
            v=dict(result,id=id,grant=cfg['grant'],last=now,success=old['success'] if getattr(blob,'unchanged',False) is True else received,matched=matched)
        except Exception:
            if stage=='reserve':
                v=dict(old,id=id,state='Limit reached')
            else:
                v=dict(old,id=id,last=now,state='Invalid RSS' if stage=='parse' else 'Blocked or unavailable')
        with LOCK:
            if _cfg(data,id)!=cfg or worker.offline() or data!=core.DATA:
                return dict(state='Permission changed',requests=attempts)
            _save(data,id,v)
            return dict(_row(id,time.time()),cached=False,requests=attempts)
    except Exception:
        return dict(state='Blocked or unavailable',requests=attempts)
    finally:POLL[id].release()

def remove44(id):
    with LOCK:
        require(type(id)is str and id in SOURCES)
        path=core.DATA/'reader-rss.json'
        rules=source.read(path)
        require(id in rules)
        del rules[id]
        source.commit(path,rules)

def probe(id):
    require(type(id) is str and id in SOURCES)
    return _fetch(id,True)

def run():
    if not worker.enabled():return dict(status='Off',requests=0)
    checks=[_fetch(id,False) for id in SOURCES]
    return dict(status='Partial' if any(r['state'] in ('Blocked or unavailable','Invalid RSS','Limit reached')
                        for r in checks) else 'Checked',requests=sum(r['requests'] for r in checks))
