"""Local-only cricket news. Never issues requests, fetches article text or produces an offset."""
from collections import defaultdict
from datetime import datetime,timezone
import json
import math
import re
import sqlite3
import time
from urllib.parse import urlsplit
from contextlib import closing

import conditions
import contextual
import news_labels as labels
import sports_news as sports

TAGS={'Form':{'up':'form_up','down':'form_down'},'Injury':{'out':'injured','available':'fit'},
      'Availability':{'available':'available','unavailable':'unavailable'},
      'XI':{'in':'xi_in','out':'xi_out','confirmed':'xi_confirmed'},
      'Strategy':{'attack':'attack','defend':'defend'},'Batting order':{'up':'moved_up','down':'moved_down'}}
PITCH=('dry','spin','seam','flat','slow','bounce','grass','used','damp','balanced')
WEATHER=('rain','clear','dew','wind','hot','humidity','cloud')
VOICES={'Former player':'retired','Commentator':'commentator','Expert':'expert'}
FEATURES=tuple(prefix+'_'+tag for prefix in ('bat','bowl') for names in TAGS.values() for tag in names.values())+\
         tuple('pitch_'+tag for tag in PITCH)+tuple('weather_'+tag for tag in WEATHER)
OPINIONS=tuple(role+'_'+tag for role in VOICES.values() for tag in ('batting','bowling','neutral'))
LIMIT=250
SCHEMA='cricket-news-1'
digest=conditions.digest
norm=labels.norm


def init(c):
    c.execute("""create table if not exists news_research(
      proof TEXT PRIMARY KEY, origin TEXT NOT NULL, fixture TEXT NOT NULL, identity_hash TEXT NOT NULL,
      mode TEXT NOT NULL, processed REAL NOT NULL, expires REAL NOT NULL, payload TEXT NOT NULL,
      unique(fixture,origin))""")
    c.execute("create index if not exists news_research_cut on news_research(fixture,processed,expires)")
    c.execute("create index if not exists news_research_expiry on news_research(expires)")
    for event in ("update","delete"):
        c.execute(f"""create trigger if not exists news_fixed_{event} before {event} on news_research
                      begin select raise(abort,'append only');end""")


def capture(c,number,provenance):
    """Store only digests of the contemporaneous source policy and original evidence row."""
    channel,policy=provenance
    if channel not in ("RSS","GNews") or type(policy) is not dict:
        raise ValueError("Unknown source")
    raw=c.execute("select * from reports where rowid=?",(number,)).fetchone()
    c.execute("""create table if not exists news_lineage(
        report integer primary key, channel text, approval text, evidence text)""")
    c.execute("insert into news_lineage values(?,?,?,?)",(number,channel,digest(policy),digest(list(raw))))


def identity(key,meta):
    return digest(conditions.identity(key,meta))


def check_review(c,key,now,category,claim,text,url):
    row=c.execute("select meta from matches where id=?",(key,)).fetchone()
    if not row:
        raise ValueError("Review a fresh live fixture.")
    conditions.current(c,key,json.loads(row[0]),now)
    check_text(json.loads(row[0]),category,claim,text,url)

def check_text(rowmeta,category,claim,text,url):
    conditions.link(url)
    if category not in VOICES and labels.PROSPECT.search(norm(text)):
        raise ValueError("Keep uncertain, negated or prospective reports unverified.")
    if category in ('Pitch','Weather') and claim in ('dew','dry','damp','flat','spin','seam','slow','balanced'):
        vals={'ground_dew':True} if claim=='dew' else {'pitch':claim}
        conditions.check_summary(text,vals,'reported')
    if category in ('Pitch','Weather'):
        if not labels.contains(norm(text),rowmeta['venue']):
            raise ValueError("Name the exact ground in the verified summary.")
    try:
        contextual.clean(text)
    except ValueError:
        raise ValueError("Use a short factual summary without links, commands or identifiers.") from None
    findings=labels.extract(text)
    for entry in findings:
        if entry['category']==category and entry['claim'] not in ('unknown',claim):
            raise ValueError("The structured answer conflicts with the supplied summary.")
        if entry['category'] in VOICES and category not in VOICES:
            raise ValueError("Separate attributed opinions from factual reports.")


def _write(c,key,meta,item):
    item.update(schema=SCHEMA,identity=identity(key,meta),fixture=key)
    proof=digest(item)
    cur=c.execute("insert or ignore into news_research values(?,?,?,?,?,?,?,?)",
        (proof,item["origin"],key,item["identity"],item["mode"],item["processed"],item["expires"],
         conditions.dump(item)))
    return cur.rowcount


def record(c,key,proof,now,reviewed,channel,legacy=False):
    """Bind the signed-in owner's decision to the current score identity, independent of headline triage."""
    if not c.execute("select 1 from sqlite_master where name='matches'").fetchone():
        return
    row=c.execute("select meta,status from matches where id=?",(key,)).fetchone()
    if not row or row[1]!='Live':
        return
    m=json.loads(row[0])
    rec=c.execute("""select category,subject,claim,side,speaker,summary,url,published,source_group
                     from news where proof=?""",(proof,)).fetchone()
    category,subject,claim,side,speaker,summary,url,published,family=rec
    until=published+3600*sports.TTL[category]
    mode='reviewed' if reviewed else ('bulletin' if channel else ('legacy' if legacy else 'manual'))
    if channel:
        until=min(until,conditions.stamp(channel["expires"]))
    voice=category in VOICES
    item=dict(category=category,claim=claim,subject=subject,speaker=speaker,side=side,summary=summary,
              published=published,received=now,processed=now,expires=until,link=url,publisher=family,
              region="Unspecified",mode=mode,opinion=voice,kind="opinion" if voice else "report",
              confidence="medium" if reviewed else "low",language=contextual.language(summary),
              origin=proof,classifier="Owner" if not channel else "Publisher")
    _write(c,key,m,item)


def _rules(data):
    """Only current first-party approved configurations may authorize new local triage."""
    import worker,gnews
    permits={}
    folder=data/'sources'
    if not folder.is_symlink() and not folder.is_junction():
        for path in sorted(folder.glob("*.json"))[:100]:
            try:
                cfg=worker.read_config(path)
                if cfg.get('owner_approved') is not True:
                    continue
                worker.approve_news(cfg["url"],cfg)
                label,routes=worker.evidence.news_details(cfg)
                permits['RSS',digest(cfg)]=(cfg,label,routes)
            except Exception:
                continue
    try:
        pin,profiles=gnews._read(data)
        if profiles and pin==gnews._credential(data)[1]:
            for key,cfg in profiles.items():
                worker.permission(cfg,news=True)
                permits['GNews',digest(cfg)]=(cfg,"Unverified headline via GNews",{key:cfg["terms"]})
    except Exception:
        pass
    return permits


def _records(db,key,m,permits,now):
    """Read at most the newest 100 candidate rows per innings, excluding untraceable legacy labels."""
    if not db.execute("select 1 from sqlite_master where name='news_lineage'").fetchone():
        return
    rows=db.execute("""select r.*,l.channel,l.approval,l.evidence from reports r
            join news_lineage l on l.report=r.rowid where r.fixture=? and r.kind='news'
            order by r.published desc,r.rowid desc limit 100""",(key,))
    for raw in rows:
        try:
            channel,approval,proof=raw[-3:]
            cfg,expected,routes=permits[(channel,approval)]
            _,_,title,url,pub,seen,label,_=raw[:-3]
            if digest(list(raw[:-3]))!=proof or label!=expected or key not in routes:
                continue
            if channel=='GNews' and cfg["identity"]!=conditions.identity(key,m):
                continue
            if not all(labels.contains(norm(title),term) for term in routes[key]):
                continue
            published,received=conditions.stamp(pub),conditions.stamp(seen)
            until=min(conditions.stamp(cfg["expires"]),published+48*3600)
            if not published<=received<=now<until:
                continue
            conditions.link(url)
            host=urlsplit(url).hostname
            for result in labels.extract(title):
                cat=result["category"]
                expiry=min(until,published+3600*sports.TTL[cat])
                scope=labels.scope(m,title,cat)
                if not scope or expiry<=now:
                    continue
                side,subject=scope
                yield dict(**result,side=side,subject=subject,speaker="",summary=title,
                    published=published,received=received,processed=now,expires=expiry,link=url,
                    publisher=cfg.get("publisher",host),region=cfg.get("region","Unspecified"),
                    mode=channel,opinion=cat in VOICES,origin=digest([proof,cat]),source_proof=proof,
                    approval=approval)
        except (ValueError,TypeError,KeyError,AttributeError,OverflowError,IndexError):
            continue


def run():
    """Local-only worker. Bound the read window and acquire the writer lock after extraction."""
    import core,worker
    data=core.DATA
    path=data/"evidence.db"
    out=dict(status="Off",eligible=0,saved=0,duplicates=0,blocked=0)
    if not path.is_file() or worker.offline():
        return out
    try:
        if path.is_symlink() or path.is_junction() or path.stat().st_nlink!=1:
            raise ValueError()
        permits=_rules(data)
        if not permits:
            return out
        now=time.time()
        with core.db() as c:
            matches=c.execute("""select id,meta from matches where status='Live' and stamp between ? and ?
                              order by stamp desc limit 32""",(now-90,now+2)).fetchall()
        out["status"]="Checked"
        with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True,timeout=2)) as db:
            db.execute("pragma trusted_schema=OFF")
            for key,raw in matches:
                try:
                    m=json.loads(raw)
                    if not conditions.identified(key,m):
                        continue
                    out["eligible"]+=1
                    items=list(_records(db,key,m,permits,now))
                    if not items:
                        continue
                    allowed=_rules(data)
                    with core.db() as c:
                        c.execute("begin immediate")
                        at=time.time()
                        conditions.current(c,key,m,at)
                        if worker.offline():
                            raise ValueError()
                        saved=duplicates=blocked=0
                        for item in items:
                            if (item["mode"],item["approval"]) not in allowed or not item["received"]<=at<item["expires"]:
                                blocked+=1
                                continue
                            item["processed"]=at
                            if _write(c,key,m,item):
                                saved+=1
                            else:
                                duplicates+=1
                    out["saved"]+=saved
                    out["duplicates"]+=duplicates
                    out["blocked"]+=blocked
                except Exception:
                    out['blocked']+=1
    except Exception:
        out['blocked']+=1
    if out['blocked']:
        out["status"]="Partial" if out["saved"] else "Blocked"
    return out


def _tag(item):
    cat,claim=item["category"],item["claim"]
    if cat in TAGS and claim in TAGS[cat]:
        return ("bat_" if item["side"]=="batting" else "bowl_")+TAGS[cat][claim]
    if cat in VOICES:
        return VOICES[cat]+"_"+claim
    if cat in ("Pitch","Weather"):
        return cat.lower()+"_"+claim


def _load(c,key,meta,cut):
    rows=c.execute("""select proof,origin,identity_hash,mode,processed,expires,payload from news_research
          where fixture=? and processed<=? and expires>? order by processed desc, proof limit ?""",
                   (key,cut,cut,LIMIT+1))
    expected=identity(key,meta)
    items=[]
    for proof,origin,binding,mode,processed,expires,raw in rows:
        item=json.loads(raw)
        if (digest(item)!=proof or item['origin']!=origin or item["identity"]!=binding or
                item['mode']!=mode or item['processed']!=processed or item['expires']!=expires or
                item["fixture"]!=key or not item["published"]<=item["received"]<=processed<=cut<expires):
            raise ValueError("Invalid news record")
        if binding!=expected:
            continue
        if item.get("rss_proof"):
            import rss_live
            if not rss_live.valid(item["rss_proof"],asof=cut):continue
        item["proof"]=proof
        for field in ("published","received","processed","expires"):
            item[field+"_utc"]=datetime.fromtimestamp(item[field],timezone.utc).isoformat()
        item["status"]="Review only"
        item["age_minutes"]=round((cut-item['published'])/60,1)
        items.append(item)
    return items


def _signature(text):
    return " ".join(re.findall(r"\w+",norm(text)))


def _similar(a,b):
    left,right=set(_signature(a).split()),set(_signature(b).split())
    return not left or not right or len(left&right)>=.85*len(left|right)


def _shared_host(a,b):
    # Without a maintained public-suffix registry, treat shared suffixes conservatively.
    return a.split(".")[-2:]==b.split(".")[-2:]


def _group(item):
    category=item["category"]
    # Do not let different editor spellings of the venue conceal a conflicting report.
    subject="" if category in ("Pitch","Weather") else _signature(item["subject"])
    return category,subject,item['side']


def _resolve(items):
    grouped=defaultdict(list)
    suggestions=defaultdict(list)
    headlines=set()
    for item in items:
        if item["mode"]=="reviewed":
            grouped[_group(item)].append(item)
        elif item['mode'] in ('RSS','GNews'):
            k=item["category"],_signature(item["summary"])
            if k in headlines:
                item["status"]="Duplicate"
            elif (item["kind"]=="report" and item["claim"]!="unknown" and item["side"]!="unknown"):
                suggestions[_group(item)].append(item)
            headlines.add(k)
    for related in suggestions.values():
        if len({r['claim'] for r in related})>1:
            for r in related:
                r['status']="Conflicting headlines"
    features,opinions,refs,conflicts={},{},set(),set()
    for (cat,subject,side),group in grouped.items():
        current={}
        for r in sorted(group,key=lambda a:(a["published"],a["received"]),reverse=True):
            family=_signature(r["publisher"])
            if family in current:
                r["status"]="Superseded"
                if r["published"]==current[family]["published"] and r["claim"]!=current[family]["claim"]:
                    current[r["proof"]]=r
                continue
            current[family]=r
        records=list(current.values())
        if len({r["claim"] for r in records})>1:
            conflicts.add(" | ".join(x for x in (cat,subject,side) if x))
            for r in records:
                r["status"]="Disputed"
            continue
        independent=[]
        for r in records:
            host=urlsplit(r["link"]).hostname.removeprefix("www.")
            if any((_shared_host(host,other)
                    or _similar(r["summary"],prior["summary"])
                    or r["opinion"] and _signature(r["speaker"])==_signature(prior["speaker"]))
                   for other,prior in independent):
                r["status"]="Duplicate"
            else:
                independent.append((host,r))
                r["status"]="Single source"
        if len(independent)<2:
            continue
        tag=_tag(independent[0][1])
        for _,row in independent:
            row["status"]="Corroborated"
            row["confidence"]="medium" if row["opinion"] else "high"
        if tag in FEATURES or tag in OPINIONS:
            (opinions if tag in OPINIONS else features)[tag]=1
            refs.update(row["proof"] for _,row in independent)
    return features,opinions,sorted(refs),sorted(conflicts)


def snapshot(c,key,meta,cut,offset=0):
    """Known-at-cutoff, immutable inputs. No backfill, zeros, model coefficient or automatic promotion."""
    if type(cut) not in (int,float) or not math.isfinite(cut):
        raise ValueError("Use epoch seconds")
    out=dict(features={},opinions={},reports=[],refs=[],conflicts=[],overflow=False,cutoff=cut,
             cutoff_utc=datetime.fromtimestamp(cut,timezone.utc).isoformat(),
             suppressed=False,reason="No corroborated reviewed inputs")
    try:
        if conditions.identified(key,meta):
            items=_load(c,key,meta,cut)
            out["overflow"]=len(items)>LIMIT
            out["reports"]=items[:LIMIT]
            facts,opinions,refs,conflicts=_resolve(out["reports"])
            out["conflicts"]=conflicts
            if out["overflow"] or offset!=0:
                out.update(suppressed=True,reason="Report overflow" if out["overflow"] else "Existing news adjustment")
            elif facts or opinions:
                out.update(features=facts,opinions=opinions,refs=refs,reason="Research only")
    except (sqlite3.Error,ValueError,TypeError,AttributeError,KeyError,OverflowError):
        out.update(suppressed=True,reason="News input unavailable",reports=[],refs=[],features={},opinions={})
    out["version"]=digest([SCHEMA,identity(key,meta),out["features"],out["opinions"],out["refs"],
                           out["conflicts"],out["suppressed"]])
    return out


def approved(c,key,meta,refs,cut):
    snap=snapshot(c,key,meta,cut)
    origins={row["origin"] for row in snap["reports"] if row["proof"] in snap["refs"]}
    return bool(refs and set(refs)<=origins and not snap["suppressed"])


def admin(c):
    now=time.time()
    total,active,manual,headlines,last=c.execute("""select count(*),coalesce(sum(expires>?),0),
        coalesce(sum(mode in ('manual','legacy','reviewed')),0),coalesce(sum(mode in ('RSS','GNews')),0),
        max(processed) from news_research""",(now,)).fetchone()
    return dict(total=total,active=active,manual=manual,headlines=headlines,last=last,
                last_utc=datetime.fromtimestamp(last,timezone.utc).isoformat() if last is not None else None,
                categories={k:sorted(v) for k,v in sports.CATEGORIES.items()})
