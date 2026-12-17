"""Owner-only local index. Recheck permissions and expiry even for cached classifications."""
import re,time,json
from collections import OrderedDict
from threading import RLock
import major_context as ctx
from conditions import digest
lock=RLock()
cache=OrderedDict()
rules={'pitch':'pitch|surface|strip|turner','injury / fitness':'injur\\w*|fitness|ruled out|recover\\w*|hamstring|fit','form':'form|streak|recent scores','captain':'captain|skipper|toss|interview','expert':'analyst|commentator|expert|former|predicts','conditions':'stadium|wind|rain|dew|humidity|weather|outfield'}
def classify(games,item):
    key=digest([games,item['published'],item['title']])
    with lock:
        if key in cache:return cache[key]
        ids=[k for k,m in games if ctx.rss._matches(m,item)]
        tags=[k for k,p in rules.items() if re.search(r'\b(?:'+p+r')\b',item['title'],re.I)]
        answer=(ids[0],tags) if len(ids)==1 and tags else None
        cache[key]=answer
        if len(cache)>512:cache.popitem(last=False)
        return answer
def scan(c,now):
    ctx.net.check(c,now,ctx.net.pin(ctx.core.DATA),False)
    fixtures={}
    days={}
    for raw, in c.execute("""select summary from major_fixtures where (status='Live' and received between ? and ?)
        or (status='Upcoming' and start between ? and ?) order by start limit 128""",(now-180,now,now,now+86400)):
        f=json.loads(raw)
        if f.get('gender') not in ('male','female') or f.get('venue') in ('','Unknown','Unconfirmed',None):continue
        fixtures[f['id']]=f
        if f['date'] not in days:days[f['date']]=ctx._games(c,f)
    seen=set()
    rows=[]
    grants=0
    rss=ctx.rss
    with rss.LOCK:
        for source in rss.SOURCES:
            policy=rss._cfg(ctx.core.DATA,source)
            if not (policy['enabled'] and policy['ai']):continue
            grants+=1
            for item in rss._fresh(ctx.core.DATA,source,rss._read(ctx.core.DATA,source),policy,now):
                if not 0<=now-item['published']<86400:continue
                day=ctx.datetime.fromtimestamp(item['published'],ctx.timezone.utc).date().isoformat()
                if day not in days:continue
                result=classify(days[day],item)
                if not result or result[0] not in fixtures:continue
                k,tags=result
                sig=k,rss._sig(item['title'])
                if sig in seen:continue
                seen.add(sig)
                rows.append(dict(match=fixtures[k]['title'],topics=tags,url=rss._address(rss.SOURCES[source],item['url']),
                    source=rss.SOURCES[source]['label'],published=item['published']))
    return dict(eligible=len(fixtures),grants=grants,items=sorted(rows,key=lambda x:-x['published'])[:20])
def run(detail=False):
    try:
        if ctx.worker.offline():return
        with ctx.core.db() as c:data=scan(c,time.time())
        return data if detail else len(data['items'])
    except Exception:return None
