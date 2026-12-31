"""Scoped cricket evidence. Shared public fields, laptop history, prospective samples."""
import datetime,math,sqlite3,time
from collections import defaultdict
import roanuz66 as r
from roanuz66 import day,digest,get,put,listing

# Official series identifiers checked against the two dated fixtures, never by venue alone.
SERIES='a-rz--cricket--icc--tour-fsafricablwkep-findiavlaxld-T20--2026-1eLX'
VENUE='c__stadium__senwes_park__53594'
NATIONS={'indw':('India Women','India'),'rsaw':('South Africa Women','South Africa')}
NEWS=[
 ('2026-12-28','Shafali Verma finished the Benoni chase unbeaten on 61. India lead the T20I series 1–0.',
  'https://www.icc-cricket.com/tournaments/icc-women-s-champions-trophy-2027/news/focus-on-champions-trophy-as-india-look-to-seal-south-africa-t20is'),
 ('2026-12-25','South Africa · Kayla Reyneke and Eliz-Mari Marx ruled out of the series. Suné Luus and Caitlin Wyngaard joined the squad.',
  'https://www.icc-cricket.com/news/south-africa-lose-duo-to-injury-on-eve-of-india-t20i-series')]
def listed(m):
    return (m.get('tour')==SERIES and m.get('format')=='T20' and m.get('gender')=='female'
        and set(m.get('ids',()))==set(NATIONS) and m['ground']==VENUE
        and day(m['start']) in ('2026-12-29','2026-12-30'))
def news(m,t,c=None):
    # Preserve the dated reports only on their original fixture. Provider-confirmed
    # team changes use separate, exact match and team IDs, never fuzzy text joins.
    rows=[dict(date=d,source='ICC',text=txt,link=url) for d,txt,url in NEWS
          if listed(m) and d<day(min(m['start'],t))]
    if c is not None:
        entry=get(c,'bulletin72:'+m['mid'],{})
        if (entry and entry['at']<=t<entry['expires'] and entry['identity']==identity72(m)
            and entry['signature']==digest([m.get('squad'),m.get('xi'),m.get('toss')])):
            rows.insert(0,dict(date=day(entry['at']),source='Roanuz · team update',text=entry['text'],
                at=entry['at'],link='',kind='squad'))
    return rows
def identity72(m):
    return digest([m.get(k) for k in ('mid','ids','tour','start','format','gender')])
def bulletin(c,m,t,end):
    if not m.get('mid') or not m.get('teams') or not m.get('squad'):return
    text=[];sides=m['squad'];xi=m.get('xi')
    if xi and len(xi)==2 and len(set(xi[0]+xi[1]))==22 and all(len(v)==11 for v in xi):
        text.append('Playing XI confirmed for both teams.')
    elif len(sides)==2 and all(sides):
        text.append('Squads listed · '+' · '.join(n+' '+str(len(set(p))) for n,p in zip(m['teams'],sides))+'. Playing XI not announced.')
    if m.get('toss'):text.append(m['toss']+'.')
    if not text:return
    key='bulletin72:'+m['mid'];sig=digest([sides,xi,m.get('toss')]);prev=get(c,key,{})
    if prev.get('signature')==sig and prev.get('identity')==identity72(m):return
    put(c,key,dict(at=t,expires=end,identity=identity72(m),signature=sig,text=' '.join(text)),end)
def canonical(m):
    ids=m.get('ids') or []
    return (m.get('gender')=='female' and len(ids)==2 and set(ids)==set(NATIONS)
        and all(NATIONS[k][0]==n for k,n in zip(ids,m['teams'],strict=True)))
def outcome_inputs(m,row):
    if not canonical(m):
        import league76
        return league76.inputs(m,row)
    # Canonical team names are internal to the women's model partition.
    idx=dict(NATIONS.values())
    meta=dict(row,teams=[idx[x] for x in m['teams']],scope='International')
    if row.get('team'):meta['team']=idx[row['team']]
    if m.get('ground')==VENUE:meta['venue']='Senwes Park, Potchefstroom'
    return meta
def restore(m,w):
    if not w or not canonical(m):
        import league76
        return league76.original(m,w)
    aliases={b:a for a,b in NATIONS.values()}
    return {k:(aliases.get(v,v) if k in ('team1','team2','chaser') else v) for k,v in w.items()}

def shadow72(meta,balls,cur,held):
    # Frozen Jan–Jun 2026 calibration. Research only. Audit existing held checkpoints once.
    if (held.get('reason')!='Large model disagreement' or held.get('status')!='Withheld'
        or meta.get('format')!='T20' or meta.get('gender')!='female' or meta.get('scope')!='International'
        or not meta.get('target') or cur['legal'] not in (12,30,44,60,90,108)
        or not balls or not balls[-1].get('legal')):return
    try:
        import horizons,oversight
        row=horizons.forecast(meta,balls)['horizons']['chase']
        # A recorded pre-77 hold may depend on an inactive candidate. Keep its
        # all-candidate research measurement, separate from the live veto.
        full=row.get('all_spread',row.get('spread',0))
        if row.get('status')!='Enabled' or full<=.25 or not oversight.check_row('chase',row,cur['runs'],meta['target']):return
        p=row['value']
        z=-.45185027518532106+1.9938016937215506*math.log(max(1e-6,p)/max(1e-6,1-p))
        active=[v for v,w in zip(row['candidates'],row['weights']) if w>0]
        return dict(version='shadow72-2026H1',raw=p,challenger=1/(1+math.exp(-z)),target=meta['target'],
                    spread=full,activeSpread=max(active)-min(active),weight=0)
    except Exception as exc:return dict(error=type(exc).__name__,weight=0)

def rankings(c,m,t,history=None):
    # One most recent release per discipline. Do not resurrect a dropped player from older releases.
    tables={};dated={}
    for _,ds,_,ttl,_ in listing(c,'rankings:'):
        if ttl<=t or ds.get('gender')!=m['gender'] or ds.get('role') not in ('batsman','bowler','all_rounder'):continue
        fmt={'t20':'T20I','oneday':'ODI','test':'Test'}.get(ds.get('format'))
        if not fmt:continue
        at=r.epoch(ds['release_date']);k=(fmt,ds['role'])
        if history is not None and at<=min(t,m['start']):dated[fmt,ds['role'],at]=(ttl,ds['ranks'])
        if at<=min(t,m['start']) and at>tables.get(k,(0,))[0]:tables[k]=(at,ttl,ds['ranks'])
    if history is not None:
        for (fmt,role,at),(ttl,rows) in sorted(dated.items(),key=lambda item:-item[0][2]):
            if at>=tables[fmt,role][0]:continue
            for x in rows:
                p=x['player']['key']
                if p in m['people'] and type(x['rank']) is int and x['rank']>0:
                    history.setdefault(p,[]).append(dict(fmt=fmt,role=role,at=at,until=ttl,rank=x['rank']))
    out=defaultdict(list)
    for (fmt,role),(at,ttl,rows) in tables.items():
        for x in rows:
            p=x['player']['key']
            if p in m['people'] and type(x['rank']) is int and x['rank']>0:
                out[p].append(dict(fmt=fmt,role=role,at=at,until=ttl,rank=x['rank']))
    return dict(out)

def circuit74(m):
    import re
    if canonical(m):return 'International'
    import league76
    if league76.league(m):return 'Domestic'
    league=re.sub(r'\s+20\d\d(?:[-/](?:20)?\d\d)?$','',m.get('league') or '').replace(chr(8217),"'").strip()
    # Classify only named competitions. A player's country or name never assigns a circuit.
    if league in {"Big Bash League","Women's Big Bash League","Super Smash","Women's Super Smash",
                  'Indian Premier League',"Women's Premier League",'Pakistan Super League','SA20',
                  'Caribbean Premier League','International League T20','Syed Mushtaq Ali Trophy',
                  'Major League Cricket','Bangladesh Premier League','The Hundred'}:return 'Domestic'
    return ''

def comparisons74(m,pid,sides,pairs,cut,lo):
    import player54 as atlas,cross54
    scope=circuit74(m)
    if not scope or not pairs:return {}
    path=r.core.ROOT/'open54.sqlite'
    if not path.exists():path=r.core.ROOT.parent/'Matchup history'/'Player54'/'open54.sqlite'
    book=atlas.revision(path,atlas.PIN)
    _,games,_=atlas.directory(book)
    group=[m['format'],m['gender'],scope]
    rows={}
    def data(token):
        if token not in rows:
            rows[token]=[(games[k],a,b,details) for k,a,b,details in atlas.read_person(book,token)
             if games[k][2:5]==group and lo<=games[k][0] and max(games[k][0],games[k][1],games[k][10])<cut]
        return rows[token]
    out={}
    for p,a in pid.items():
        for q,b in pid.items():
            if a not in sides or b not in sides or sides[a]==sides[b]:continue
            k=digest([p,q]);sample=pairs.get(k,{}).get(scope)
            if not sample:continue
            u,v=atlas.handle(a),atlas.handle(b)
            matched=list(cross54.events(data(u),'B',v))
            counts=cross54.stats(matched)
            if not all(sample[key]==counts[key] for key in ('balls','runs','dismissals')):continue
            edge=cross54.assess(matched,data(u),data(v),u,v,None)
            out[k]=dict(label={'Balanced':'Closely matched','Limited evidence':'Limited data'}.get(edge['label'],edge['label']),
                        why=edge['reason'],games=edge['games'],scope=scope)
    return out

def history(c,m,t):
    # Never open the historical archive on a viewer request. Cache the small squad matrix on the laptop.
    import world
    cutoff=day(min(m['start'],t));pid={}
    for side in (m.get('squad') or [])+(m.get('xi') or []):
        for p in side:
            v=get(c,'link:'+p,{})
            if v.get('permanent') and not v.get('conflict') and v.get('end',0)>t and v.get('asof','')<cutoff:
                pid[p]=v['permanent']
    if not pid or len(set(pid.values()))!=len(pid) or len(pid)>90:return {}
    key='profiles74:'+digest([m['format'],m['gender'],m['ground'],cutoff,pid,m.get('ids'),m.get('squad'),circuit74(m)])
    cached=get(c,key)
    if cached and cached['until']>t:return cached
    un=min(t+3600,*[get(c,'link:'+p)['end'] for p in pid])
    hist=defaultdict(list);pairs={};rev={q:p for p,q in pid.items()}
    lo=datetime.date.fromisoformat(cutoff)
    try:lo=lo.replace(year=lo.year-2)
    except ValueError:lo=lo.replace(year=lo.year-2,day=28)
    scope=circuit74(m)
    ids=sorted(rev);games=defaultdict(set);meta={}
    with world.database() as db:
        sql="""select s.pid,s.r,s.b,s.wkts,s.legal,g.id,g.date,g.scope,g.vid from stats s join games g using(id)
             where s.pid in ("""+','.join('?'*len(ids))+""") and g.format=? and g.gender=? and g.end<? and g.date>=?
             and g.reason='' order by g.end desc,g.id desc"""
        for q in db.execute(sql,(*ids,m['format'],m['gender'],cutoff,lo.isoformat())):
            if scope and q['scope']!=scope:continue
            if not q['scope']:continue
            games[q['id']].add(q['pid']);meta[q['id']]=q['scope']
            hist[rev[q['pid']]].append((q['r'],q['b'],q['wkts'],q['legal']))
    forms={}
    for p,items in hist.items():
        forms[p]={}
        for n in (5,10,20):
            a=items[:n];forms[p][str(n)]=dict(n=len(a),runs=sum(v[0]for v in a),balls=sum(v[1]for v in a),wickets=sum(v[2]for v in a),legal=sum(v[3]for v in a))
    # Restrict head-to-head reads to games containing opponents from this roster.
    sides={pid[p]:i for i,sq in enumerate(m.get('squad') or []) for p in sq if p in pid}
    for game,players in games.items():
        if len({sides[p] for p in players if p in sides})<2:continue
        try:raw=world.raw(game)
        except (KeyError,ValueError,OSError,sqlite3.Error):continue
        registry=raw['info'].get('registry',{}).get('people',{})
        for inn in raw['innings']:
            if inn.get('super_over'):continue
            for over in inn.get('overs',[]):
                for b in over.get('deliveries',[]):
                    a,z=registry.get(b['batter']),registry.get(b['bowler'])
                    if a not in sides or z not in sides or sides[a]==sides[z]:continue
                    row=pairs.setdefault(digest([rev[a],rev[z]]),{})
                    a1=row.setdefault(meta[game],dict(balls=0,runs=0,dismissals=0))
                    a1['balls']+=int('wides' not in b.get('extras',{}))
                    a1['runs']+=b['runs']['batter']
                    a1['dismissals']+=sum(x.get('player_out')==b['batter'] and x['kind'] in ('bowled','caught','caught and bowled','lbw','stumped','hit wicket') for x in b.get('wickets',[]))
    obj=dict(forms=forms,pairs=pairs,until=un,since=lo.isoformat(),before=cutoff,scope=scope or 'Same format')
    try:obj['edges74']=comparisons74(m,pid,sides,pairs,cutoff,lo.isoformat())
    except (TypeError,ValueError,KeyError,IndexError,OSError,sqlite3.Error):pass
    put(c,key,obj,un)
    return obj

def contextual(c,m,t):
    context={}
    try:
        dated={}
        context['icc']=rankings(c,m,t,dated)
        if dated:context['dated86']=dated
    except (KeyError,TypeError,ValueError):pass
    if m['format'] in ('T20','ODI') and t-12*3600<=m['start']<=t+12*3600 and m['status'] in ('Upcoming','Live'):
        try:context['profile']=history(c,m,t)
        except (ValueError,KeyError,TypeError,sqlite3.Error,OSError):pass
    return context

def roster(c,m,t):
    # A score-only update or an XI-only update may omit the announced reserves.
    if not m.get('ids'):return m
    mid=m['mid'];k='roster71:'+mid
    v=get(c,k)
    if not v or v['until']<=t or v['who']!=digest(m['ids']):return m
    full=[list(dict.fromkeys([*a,*b])) for a,b in zip(m.get('squad') or m.get('xi') or [[],[]],v['squad'])]
    if len(full)!=2 or set(full[0])&set(full[1]):return m
    return dict(m,squad=full,people={**v['people'],**(m.get('people') or {})})
def remember(c,m,t,end):
    bulletin(c,m,t,end)
    if m['status']=='Upcoming' and m.get('ids') and m.get('squad') and not m.get('xi') and all(m['squad']):
        put(c,'roster71:'+m['mid'],dict(who=digest(m['ids']),squad=m['squad'],people=m['people'],until=end),end)
def performance(c,m,x,t):
    report=get(c,'receipt',{})
    state=report.get('training')
    if state in ('Waiting','Running','Evaluating','Completed') and 0<=t-report.get('at',0)<7200:
        x['lab71']=dict(state=state,at=report['at'],fits=[dict(group=v['group'],added=v['added'])
            for v in report.get('fits71',[]) if v.get('expires',0)>t and type(v.get('added')) is int and
            v.get('group') in ('T20/female','T20/male','ODI/female','ODI/male')])
    a=get(c,'coverage71:'+m['mid'],{})
    if a and m.get('status')=='Completed':
        # Replace the legacy panel only on a full closed-state match. No private
        # engine values or receipt metadata go to the visitor.
        for g in report.get('scores80',[]):
            if (g.get('until',0)>t and g.get('id')==m.get('id') and g.get('attempts')==a.get('attempts')
                    and g.get('revision') and g['revision']==get(c,'summary:'+m['mid'],{}).get('revision')
                    and g['revision']==digest({k:v for k,v in m.items() if k not in ('received','revision')})
                    and g.get('by',{}).get('Ensemble',{}).get('n')==g.get('n') and g.get('n') and 0<g['n']<=g['slots']<=g['attempts']):
                a=dict(a,n=g['n'],descriptive=round(g['by']['Ensemble']['brier'],7),
                       issued=g['slots'],observed=g['slots'],missed=g['attempts']-g['slots'],pending=0,
                       unverified=g['slots'])
                break
    if a:
        x['coverage71']={k:a[k]for k in ('attempts','issued','missed','withdrawn','observed','unverified','pending','descriptive','n') if k in a}
    if x.get('forecast') and x.get('outlook69'):
        x['forecast']['displayVersion71']='match-1' if x['outlook69']['kind']=='regulation' else 'Chase'
def link80(c,outcome,t):
    """Bind a slot to the first real settlement, never to a later scorecard edit."""
    key='sample71:'+outcome['mid']+':'+outcome['innings']+':'+str(outcome['attempt'])
    row=c.execute('select v_end from cg_ext_roanuz66 where id=?',(key,)).fetchone()
    v=get(c,key)
    if not v or row[0]<=t or v['rev']!=outcome['revision'] or 'link80' in v:return
    if not v['at']==outcome['published']:return
    v['link80']=[outcome['hash'],min(outcome['received'],outcome['entry'])]
    put(c,key,v,row[0])

def account(c,m,seq,t,s,revision,issued,reason):
    # First valid published forecast per target. A later correction voids that target if the prefix changes.
    mid=m['mid'];base='sample71:'+mid+':';end=r.bound(s,t)
    existing={k[len(base):]:v for k,v,_,e,_ in listing(c,base) if e>t}
    total=sum(map(len,seq.values()));pending=withdrawn=observed=0;loss=[]
    exclusions={};revisions=0
    if issued:
        inn=m['current'];bb=seq[inn];stamp=inn+':'+str(len(bb)+1)
        previous=existing.get(stamp);prefix=digest(bb)
        if not previous or previous['rev']!=revision:
            # Keep the first issue on the same input. A materially different prefix
            # can replace a withdrawn, unsettled slot; never overwrite the audit.
            replace=not previous or previous['hash']!=prefix and not previous.get('link80')
            row=dict(inn=inn,n=len(bb),hash=prefix,at=issued.get('published',t),rev=revision,
                     p=issued.get('wicket'),strict80='reference52' in issued) if replace else previous.copy()
            revisionsHere=list((previous or {}).get('revisions80',[]))
            if previous and revision not in revisionsHere and revision!=previous['rev']:
                revisionsHere.append(previous['rev'] if replace else revision)
            row['revisions80']=list(dict.fromkeys(revisionsHere))
            if row!=previous:
                existing[stamp]=row
                put(c,base+stamp,row,end)
    for suffix,v in existing.items():
        balls=seq.get(v['inn'],[]);n=v['n']
        revisions+=len(v.get('revisions80',[]))
        if len(balls)>n:observed+=1
        if len(balls)<n or digest(balls[:n])!=v['hash']:
            withdrawn+=1
            if len(balls)>n:exclusions[suffix]='Changed prefix'
            continue
        if len(balls)==n:
            if m['status']=='Live' and m.get('current')==v['inn'] and not m['periods'][-1]['done']:pending+=1
            continue
        target=balls[n];link=v.get('link80')
        if not link and v.get('strict80'):exclusions[suffix]='No original outcome receipt'
        elif link and link[0]!=digest(target):exclusions[suffix]='Revised outcome'
        elif target['entry']<=v['at'] or link and link[1]<=v['at']:exclusions[suffix]='Late or ambiguous'
        elif v.get('p') is None:exclusions[suffix]='No wicket vote'
        else:loss.append((v['p']-int(target['wicket']))**2)
    issued_count=observed+pending
    # Count the exact uncovered positions. Only attribute holds observed at that prefix.
    if not issued and m.get('current') in seq and m.get('status')=='Live':
        inn=m['current'];prefix=seq[inn]
        put(c,'gap78:'+mid+':'+inn+':'+str(len(prefix)+1),
            dict(reason=(reason or 'Unconfirmed state')[:90],prefix=digest(prefix),at=t),end)
    missing={}
    for inn,bb in seq.items():
        for i,x in enumerate(bb):
            suffix=inn+':'+str(i+1)
            old=existing.get(suffix)
            if old:continue
            gap=get(c,'gap78:'+mid+':'+suffix)
            why=('Opening delivery' if not i else
                 gap['reason'] if gap and gap['prefix']==digest(bb[:i]) and gap['at']<x['entry'] else
                 'No recorded prediction for this prefix')
            missing[why]=missing.get(why,0)+1
    counts=dict(excluded80=exclusions,revisions80=revisions,missing78=missing,attempts=total,issued=issued_count,missed=max(0,total-observed),observed=observed,
                unverified=observed,withdrawn=withdrawn,pending=pending,n=len(loss))
    if loss:counts['descriptive']=round(sum(loss)/len(loss),7)
    put(c,'coverage71:'+mid,counts,end)
    if not issued and not get(c,'withheld71:'+revision):
        put(c,'withheld71:'+revision,dict(mid=mid,observed=t,attempts=total,reason=reason or 'No eligible revision'),end)
