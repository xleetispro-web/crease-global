"""Private post-receipt comparison. Never supplies official study credit or training data."""
import collections,hashlib,json,math,sqlite3,time
from contextlib import closing
from statistics import fmean
import core
from sync35 import check,sha,enc
from version44 import VERSION
BINS=('0','1','2','3','4','6','other')

def approval(now):
    f=core.DATA/'evaluation34.json'
    try:
        if f.is_symlink() or not f.is_file() or f.stat().st_size>32768:return {}
        p=json.loads(f.read_bytes())
        check(p['source']=='sportmonks' and p['owner'] is True and p['evaluate'] is True and
              p['retain'] is True and p['transfer'] is True and p['training'] is False)
        check(type(p['reference'])==str and 3<=len(p['reference'].strip())<=180)
        check(p['from']<=now<p['delete_by'] and p['from']<p['through']<=p['from']+14400
              and p['through']<p['delete_by'])
        check(type(p['fixtures'])==list and 0<len(p['fixtures'])<=50 and
              all(type(i)==int and i>0 for i in p['fixtures']))
        return dict(p,scope=sha(enc(p)))
    except (OSError,KeyError,TypeError,ValueError):return {}

def project(r):
    import major_research as mr
    v=mr._valid(r)
    if v.get('app34')!=VERSION:return
    f=v.get('forecast') or {};h=f.get('horizons',{})
    # No player names, text, credentials, raw response, power to train or alternate provider.
    pick={k:h[k]['value'] for k in ('next','5','innings','chase') if k in h}
    if 'match' in h:
        m=h['match']
        pick['match']=[m['value'],m['win2'],m['tie'],m['team1']==v['team']]
    if f.get('ball'):pick['ball']=f['ball']
    if f.get('wicket') is not None:pick['wicket']=f['wicket']
    return dict(fixture=r[1],episode=r[2],inning=r[3],pos=r[4],seen=r[5],built=r[6],expires=r[7],
                seal=r[9],published=r[10],model=v['model'],app=v['app34'],state=v['prefix'],previous=v['prev34'],
                revision=v['revision'],clock=v['clock'],terminal=v['terminal'],unit=v['unit'],limit=v['limit'],
                target=v['target'],baseline=v['prior34'],forecast=pick if r[10] is not None else {})

def export(rules,now):
    import relay38 as link
    g=approval(now)
    if not g or g['scope'] not in rules:return
    with closing(link.view(core.DATA/'crease.db')) as db:
        # Bound the release window by original receipt. Never backfill pre-approval outcomes.
        for fid in g['fixtures']:
            cursor=db.execute("select seq,eligible,reason,seen from sm_cursor where fixture=?",(fid,)).fetchone()
            if not cursor:continue
            rows=db.execute("""select s.seq,s.fixture,s.episode,s.inning,s.pos,s.received,s.built,
              s.valid_until,s.body,s.proof,i.issued,i.witness from sm_shadow s
              left join sm_publication i on i.seq=s.seq where s.fixture=? and s.received>=?
              and s.received<=? and s.seq<=? order by s.seq desc limit 1024""",
              (fid,g['from'],min(now,g['through']),cursor[0]))
            for r in rows:
                if r[0]==cursor[0] and r[10] is None and cursor[1] and now<r[7]:continue
                d=project(r)
                if d and (not d['published'] or d['published']<=g['through']):
                    yield link.doc(g['scope'],'forecast34',r[5],[fid,r[0]],d)
            if not cursor[1] and cursor[2]!='Regulation innings complete.' and g['from']<=cursor[3]<=g['through']:
                yield link.doc(g['scope'],'withdraw34',cursor[3],[fid,cursor[0]],dict(fixture=fid,withdraw=True))

def evidence(items):
    rows=collections.defaultdict(dict);withdraw=set()
    for item in items:
        x=item['data'];fid=x['fixture']
        if x.get('withdraw'):withdraw.add(fid);continue
        k=x['episode'],x['inning'],x['pos']
        old=rows[fid].get(k)
        if old and old!=x:withdraw.add(fid)
        rows[fid][k]=x
    for fid,index in rows.items():
        if fid in withdraw or len({key[0] for key in index})>1:yield None;continue
        yield [index[k] for k in sorted(index)]

def summary(items):
    counts=collections.Counter();target=collections.defaultdict(collections.Counter)
    cat=collections.Counter();calls=collections.Counter();right=collections.Counter()
    losses=collections.defaultdict(list);wins=collections.defaultdict(list)
    for game in evidence(items):
        if game is None:
            counts['withdrawn_or_revised_matches']+=1;continue
        counts['fixtures']+=1
        for i,x in enumerate(game):
            if x['terminal']:continue
            h=x['forecast'];o=x['clock'];u=x['unit'];n=o['legal'];gap=u-n%u
            counts['observed_starts']+=1
            if not h:counts['abstained']+=1
            if i+1<len(game) and game[i+1]['inning']==x['inning']:
                counts['missed_between_receipts']+=max(0,game[i+1]['pos']-x['pos']-1)
            rate=(o['score']+u)/(n+u)
            needed={'ball':0,'wicket':0,'innings':None,'next':gap+u,'5':30,'chase' if x['inning']==2 else 'match':None}
            if u!=6:needed.pop('5')
            running={}
            for k,span in needed.items():
                if span and x['limit']-n<span:continue
                z=target[k];z['eligible']+=1
                if k in h:z['predicted']+=1;running[k]=span
                else:z['withheld']+=1
            if not running:continue
            if not x['published'] or not x['seen']<=x['built']<=x['published']<x['expires']:
                counts['invalid_publication']+=1;continue
            prev=x;start_next=None;first=None;first_total=None;last=None
            for a in game[i+1:]:
                if prev['inning']!=a['inning']:
                    if not (prev['terminal'] and a['inning']==2 and a['pos']==1 and a['target']==prev['clock']['score']+1):break
                elif (a['pos']!=prev['pos']+1 or a['previous']!=prev['state'] or a['revision']!=prev['revision']
                      or a['target']!=prev['target'] or a['clock']['legal']-prev['clock']['legal'] not in (0,1)
                      or a['clock']['score']<prev['clock']['score']):break
                if a['seen']<=prev['seen'] or a['app']!=x['app'] or a['model']!=x['model']:break
                if prev is x:
                    if not x['published']<a['seen']<=x['expires']:break
                    first=a
                prev=a
                if a['inning']==x['inning']:
                    span=a['clock']['legal']-n;score=a['clock']['score']
                    if span==gap and start_next is None:start_next=score
                    for k in ['5','next']:
                        if k in running and span==running[k]:
                            val=score-(o['score'] if k=='5' else start_next)
                            losses[k].append((h[k]-val,rate*(30 if k=='5'else u)-val));del running[k]
                    if a['terminal']:
                        first_total=score
                        if 'innings' in running:
                            losses['innings'].append((h['innings']-score,o['score']+rate*(x['limit']-n)-score))
                if a['inning']==2 and a['terminal']:last=a;break
                if not set(running).intersection(('5','next','innings','match','chase')):break
            if first:
                runs=first['clock']['score']-o['score'];label=str(runs) if str(runs) in BINS else 'other'
                if 'ball'in h:
                    pred=max(BINS,key=h['ball'].__getitem__)
                    cat[label]+=1;calls[pred]+=1;right[label]+=int(pred==label)
                    counts['baseline_correct']+=int(x['baseline']==label)
                if 'wicket'in h:wins['wicket'].append(([h['wicket']],int(first['clock']['lost']>o['lost']),[.05]))
            if last:
                diff=last['clock']['score']-last['target']
                if 'chase' in h:wins['chase'].append(([h['chase']],int(diff>=0),[.5]))
                if 'match' in h and first_total is not None:
                    win=h['match'];result=2 if diff==-1 else int((diff>=0)==win[3])
                    wins['match'].append((win[:3],result,[.49,.49,.02]))
    n=sum(cat.values())
    out=dict(group='Later-receipt agreement only',independently_verified=0,live_accuracy=None,counts=counts,targets=target,
        category=dict(correct=sum(right.values()),n=n,rate=sum(right.values())/n if n else None,baseline=counts['baseline_correct']/n if n else None,
        classes={k:dict(n=cat[k],predicted=calls[k],correct=right[k],recall=right[k]/cat[k] if cat[k] else None)for k in BINS}),runs={},probabilities={})
    for k,l in losses.items():
        out['runs'][k]=dict(n=len(l),mae=fmean(abs(a)for a,b in l),baseline_mae=fmean(abs(b)for a,b in l),
                within_5=sum(abs(a)<=5 for a,b in l),baseline_within_5=sum(abs(b)<=5 for a,b in l))
    for k,l in wins.items():
        def loss(index):
            br=[];ll=[];bins=collections.defaultdict(list)
            for row in l:
                p=row[index];y=row[1];multi=len(p)>1
                br.append(sum((v-(j==y))**2 for j,v in enumerate(p))if multi else (p[0]-y)**2)
                ll.append(-math.log(max(1e-12,p[y]if multi else (p[0]if y else 1-p[0]))))
                bins[min(int(p[0]*10),9)].append((p[0],int(y==0)if multi else y))
            return dict(brier=fmean(br),logloss=fmean(ll),calibration={i:[len(b),fmean(x for x,y in b),fmean(y for x,y in b)]for i,b in bins.items()})
        out['probabilities'][k]=dict(n=len(l),model=loss(0),baseline=loss(2))
    for k,z in target.items():
        z['settled']=n if k=='ball' else len(losses.get(k,wins.get(k,[])))
        z['pending_or_excluded']=z['predicted']-z['settled']
    return out

def refresh(c,now):
    import relay38 as link
    check(not (core.DATA/'server35.flag').exists())
    g=approval(now)
    if not g:return
    items=[i for i in link.as_of('eval',now) if i['scope']==g['scope'] and i['data']['fixture'] in g['fixtures']
           and g['from']<=i['received']<=g['through']]
    result=summary(items)
    return dict(result,as_of=now,expires=g['delete_by'],scope=g['scope'])
