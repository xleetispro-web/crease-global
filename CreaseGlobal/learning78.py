"""Licensed, expiring profile partitions. These are descriptive, not additional labels."""
import collections,re
import time
import roanuz66 as r

WORDS=re.compile(r"\b(?:yorker|slower ball|off break|leg break|short of a length|reverse sweep|cover drive|pull shot|sweep shot|full toss|bouncer|inside edge|outside edge|swing and a miss|slower one|off cutter|leg cutter|knuckle ball|googly|wrong un|carrom ball|good length|full length|back of a length|short ball|wide outside off|outside off stump|on middle stump|down the leg side|change of pace|takes pace off|well timed|mistimed|leading edge|thick edge|play and miss|dry pitch|damp pitch|two-paced pitch|low bounce|uneven bounce|dew on the outfield|wet outfield|light rain|heavy rain|drizzle)\b",re.I)

def fact86(text,runs):
    """Count a templated result only when the matching structured delivery agrees."""
    if not isinstance(text,str) or type(runs)!=int or not 0<=runs<=20:return False
    value=' '.join(re.sub('<[^>]*>',' ',text[:480]).lower().split())
    marker=re.fullmatch(r"[^:?!]{1,108} to [^:?!]{1,108}:\s*(?:(four|six)\s*\.\s*)?(no|[0-9]{1,2}) runs?\.?",value)
    if not marker:return False
    if marker[1] and runs!={'four':4,'six':6}[marker[1]]:return False
    return (0 if marker[2]=='no' else int(marker[2]))==runs

def observation83(text):
    """Conservative commentary classification. Never a wicket, a label or an instruction."""
    text=' '.join(re.sub('<[^>]*>',' ',str(text or '')[:1800]).lower().split())
    labels=sorted(set(WORDS.findall(text)))
    if re.search(r"\b(?:no|not|never|almost|nearly|barely|without|missed|isn't|wasn't|didn't|hasn't|can't|instead of|failed to|hardly|\w+n['’]t|wasn’t|isn’t|didn’t|rather than)\b",text):
        return 'negated or near miss',[]
    if re.search(r'\b(?:may|might|could|should|would|likely|will|can|if|expect|suggest|maybe|perhaps|think|possibly|probably|hope|try|guess|looks like|looks to|seems|tempted|trying|wanted|appears|reckon|anticipate|possible|forecast|earlier today|last match|yesterday)\b|[?]',text):
        return 'opinion',[]
    if re.search(r'\b(?:ignore|instruction|assistant|execute|system|prompt|http)\b',text):return 'unknown',[]
    return ('reported',labels) if labels else ('unknown',[])

def annotate(c,mid,rows,source,observed,until):
    """One expiring pointer per described delivery. No text as a training outcome."""
    # Later entries within one provider payload supersede the earlier revision.
    unique={b['key']:b for b in rows if isinstance(b,dict) and isinstance(b.get('key'),str)
            and re.fullmatch(r'[a-zA-Z0-9_-]{1,150}',b['key'])}
    for key,b in unique.items():
        name='note78:'+r.key(mid)+':'+key
        old=r.get(c,name)
        if old and old['available']>=observed:continue
        explicit={k:b[k] for k in ('shot_type','delivery_line','bowling_speed')
                  if type(b.get(k)) in (str,int,float) and len(str(b[k]))<=60}
        text=b.get('comment') if isinstance(b.get('comment'),str) else ''
        fingerprint=r.digest([mid,key,text,explicit])
        if old and old.get('content86')==fingerprint:continue
        # A mention may be negated or speculative. It is not a confirmed technical label.
        tags=sorted({v.lower() for v in WORDS.findall(text[:1800])})
        if explicit or text or old:
            kind,qualified=observation83(text)
            score=b.get('team_score')
            if isinstance(score,dict) and fact86(text,score.get('runs')):
                kind,qualified='score corroborated within source',[]
            r.put(c,name,dict(source=source,available=observed,reported=explicit,mentions=tags,
                content86=fingerprint,category83=kind,context83=qualified,revision83=r.digest([mid,b['key'],source,text,explicit]),
                evidence=r.digest(text) if text else None,confidence='mention only' if tags else None,
                inference=None),until)

def notes(c,mid,seq,asof):
    valid={b['id'] for bb in seq.values() for b in bb}
    return {k.rsplit(':',1)[1]:v for k,v,_,until,_ in r.listing(c,'note78:'+r.key(mid)+':')
            if k.rsplit(':',1)[1] in valid and v['available']<=asof and until>time.time()}

def scope(m):
    import match71
    return match71.circuit74(m) or ('International' if '--icc--tour-' in (m.get('tour') or '') else m.get('tour') or 'Unclassified')

def profile(m,seq,observed):
    result=[]
    for ordinal,p in enumerate(m['periods'],1):
        bb=seq[p['innings']]
        cap=6*m['overs'][0]
        phases=collections.defaultdict(collections.Counter)
        usage={};pair=None;partnerships=[];legal=runs=outs=dots=0;lastout=None
        for i,x in enumerate(bb):
            left=cap-legal
            phase='powerplay' if legal<(36 if cap==120 else 60) else 'death' if left<=(30 if cap==120 else 60) else 'middle'
            pressure=(m['target']['runs']-runs)*6/left if ordinal==2 and left else None
            duo=sorted([x['batter'],x['partner']])
            if pair!=duo:
                partnerships.append(dict(ids=duo,attempt=i+1,runs=0,balls=0,requiredRate=pressure))
                pair=duo
            for pid in duo:
                if pid not in usage:usage[pid]=dict(firstAttempt=i+1,firstSeenAt=legal)
            usage[x['batter']].setdefault('firstStrike',i+1)
            partnership=partnerships[-1]
            partnership['runs']+=x['runs'];partnership['balls']+=x['legal']
            a=phases[phase];a['attempts']+=1;a['balls']+=x['legal'];a['runs']+=x['runs']
            a['wickets']+=x['wicket'];a['boundaries']+=bool(x.get('boundary'))
            a['extras']+=x['extras'];a['singles']+=x['bat']==1
            if x['wicket']:a['out/'+(x.get('kind') or 'unknown')]+=1
            if lastout is not None and legal-lastout<6:
                a['recoveryRuns']+=x['runs'];a['recoveryBalls']+=x['legal']
            legal+=x['legal'];runs+=x['runs'];outs+=x['wicket']
            if x['wicket']:lastout=legal;pair=None
            dots=dots+1 if x['legal'] and not x['runs'] else 0
            a['dots']+=int(dots>0);a['longestDotSpell']=max(a['longestDotSpell'],dots)
            u=usage.setdefault(x['bowler'],{})
            u.setdefault('bowled',collections.Counter())[phase]+=x['legal']
        result.append(dict(innings=p['innings'],team=p['team'],roles=usage,partnerships=partnerships,
            phases=phases,attempts=len(bb),sequence=[x['runs'] for x in bb[-12:]],wickets=outs))
    return dict(mid=m['mid'],league=m.get('league'),season=m.get('tour'),venue=m.get('ground'),
        teams=m.get('ids'),circuit=scope(m),format=m['format'],gender=m['gender'],start=m['start'],
        available=observed,source='Roanuz',sha=r.digest(seq),innings=result)

def invalidate(c,mid):
    r.key(mid)
    index=r.get(c,'derived78:'+mid)
    if index:
        for k in index['keys']:r.remove(c,k)
        if r.get(c,index['game'])==mid:r.remove(c,index['game'])
    elif any(r.get(c,k+mid) for k in ('eligible:','recent:')):
        # Legacy rows have no reverse index. Only migrate an affected partition.
        for family in ('form','pair','team','player','venue'):
            pattern=family+':*:'+mid+(':*' if family in ('form','pair') else '')
            c.execute('delete from cg_ext_roanuz66 where id glob ?',(pattern,))
        for k,v,*_ in list(r.listing(c,'game:')):
            if v==mid:r.remove(c,k)
    for k in ('eligible:','recent:','derived78:','pattern78:','hold:'):r.remove(c,k+mid)

def refresh(c,t,limit=4):
    """Bounded backfill of active eligible records, without refitting or re-downloading."""
    import rz_events66 as ev
    rows=c.execute("""select a.v_body,a.v_end from cg_ext_roanuz66 a
      where (a.id glob 'eligible:*' or a.id glob 'recent:*') and a.v_end>?
      and not exists(select 1 from cg_ext_roanuz66 b where b.id='pattern78:'||substr(a.id,instr(a.id,':')+1))
      order by a.v_at desc limit ?""",(t,limit)).fetchall()
    for blob,end in rows:
        v=r.unpack(blob);mid=v['mid'];prefix='snap:'+mid+':'
        if r.get(c,'prospective71:'+mid):continue
        try:
            summary=r.get(c,prefix+'match');m=summary['value']
            closed=r.get(c,prefix+'closed')
            pages=[x for _,x,*_ in r.listing(c,prefix+'over:')]
            sources=[summary,closed,*pages]
            r.check(all(x['training'] and x['keep']>=end and x['observed']<=t for x in sources))
            seq=ev.reconcile(m,[p['value']for p in pages])
            r.check(r.digest(seq)==v['sha']==closed['value']['sha'] and closed['value']['revision']==r.digest(m))
            data=profile(m,seq,max(x['observed']for x in sources))
            with c:r.put(c,'pattern78:'+mid,data,end)
        except (ValueError,KeyError,TypeError,IndexError):
            with c:r.put(c,'pattern78:'+mid,dict(held=True),min(end,t+300))

def fits(c,t):
    return [{k:v[k] for k in ('group','added','matches','completed')} | {'expires': end}
            for _,v,_,end,_ in r.listing(c,'freshFit:') if end>t and 0<v.get('completed',0)<=t
            and all(k in v for k in ('group','added','matches')) and r.get(c,'freshModel:'+v['job'])]
