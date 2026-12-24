"""Restricted to open, attributed, prior-match reporting. No lineup or training grant."""
import time,json
from datetime import datetime,timezone
import open_match43 as src, conditions

def candidates(c,now):
    import news_weather as nw,intel38 as it,major_context as ctx
    cfg=nw._config()
    if not cfg.get('enabled') or not cfg.get('major') or not it.enabled(c):return []
    auth=it.access(c,now)
    if not auth or not c.execute("select 1 from sqlite_master where name='cg_ext_open43'").fetchone():return []
    doc=src.current(c,'bbl',now)
    if not doc or doc['at']<cfg.get('major_since',0) or not src.enabled():return []
    items=[]
    for raw,summary in c.execute("""select i.v_body,m.summary from cg_ext_intel38 i join major_fixtures m
        on i.id=cast(m.id as text) where m.status in ('Upcoming','Live') and i.v_end>?""",(now,)):
        v=json.loads(raw);f=json.loads(summary)
        if v['scope']!=it.digest(['private38',*auth]) or v['stale'] or v['source']!='Sportmonks':continue
        if f.get('gender') not in ('male','Unknown') or f.get('format')!='T20' or f.get('league')!='Big Bash League':continue
        if any(v['fixture'].get(k)!=f.get(k) for k in ('id','teams','start','venue_id','venue','league')):continue
        site=ctx.site(f)
        if not site or not f.get('venue_id') or not 0<=now-f['received']<86400:continue
        matches=[m for m in doc['cards'].values() if m['start']==f['start'] and m['venue']==site['venue']
                 and sorted(m['teams'])==sorted(f['teams']) and m['scheduleOnly']]
        if len(matches)!=1 or not now-21600<=f['start']<=now+172800:continue
        key='open43-'+str(f['id'])
        for note in doc['notes']:
            if note['team'] not in f['teams'] or not f['start']-7*86400<note['at']<min(now,f['start']):continue
            if not note['at']<doc['revision']<=doc['at']<=now:continue
            meta=dict(name=' vs '.join(f['teams']),venue=f['venue'],venue_id=f['venue_id'],match_id=f['id'],
                team=note['team'],competition=f['league'],format='T20',gender='male',start=f['start'],
                date=datetime.fromtimestamp(f['start'],timezone.utc).date().isoformat(),prior43=True,priorPlayer=note['player'])
            proof='form43-'+src.digest([key,meta,note])
            items.append(dict(key=key,id=note['prior'],family='wiki-bbl',url=src.archive.SOURCES['bbl'],
                source='Wikipedia contributors · BBL · CC BY-SA 4.0',meta=meta,received=doc['at'],
                published=doc['revision'],proof=proof,title=meta['name']+'. '+note['title'],note=note))
    return items

def valid(c,s,now):
    return any(x==s for x in candidates(c,now))

def run(cfg):
    import core,news_weather as nw,gemini_live as g
    with core.db() as c:items=candidates(c,time.time())
    for s in items:
        if nw._duplicate(s) or not g.eligible(s['title'],s['meta']):continue
        code=nw._call(cfg,s)
        return dict(status='Checked' if code=='ok' else 'Held',saved=int(code=='ok'))
    return dict(status='Checked',saved=0)

def read(c,now):
    import news_weather as nw
    found=[]
    if not c.execute("select 1 from sqlite_master where name='nw_extract'").fetchone():return []
    for s in candidates(c,now):
        row=c.execute('select packet,seal from nw_extract where digest=?',(nw._fingerprint(s),)).fetchone()
        if not row:continue
        v=json.loads(row[0]);m=s['meta']
        if (conditions.digest(v)!=row[1] or v['identity']!=conditions.identity(s['key'],m) or v['proof']!=s['proof']
            or v['title']!=s['title'] or not v['published']<=v['received']<=v['processed']<=now<v['received']+86400):continue
        for x in v['claims']:
            if x.get('subject')!=s['note']['player'] or x.get('side')!='prior':continue
            if (x['category'],x['claim'],x['kind'],x['certainty'],x['polarity'])!=('Prior milestone','fastest century','report','stated','affirmative'):continue
            n=s['note']
            found.append(dict(entity=m['match_id'],kind=x['kind'],field='Prior milestone',
                value=f"{n['player']} · {n['team']} · reported BBL century in {n['balls']} balls on {n['day']}. Selection today unknown.",
                url=s['url'],publisher=s['source'],published=v['published'],received=v['received'],available=v['processed'],
                expires=v['received']+86400,model=v['model'],proof=v['proof'],quality='prior report only',weight=0))
    return found
