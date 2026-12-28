"""Bounded updates to the two attributed open calendars. No supplier data in this store."""
from datetime import datetime,timezone,timedelta
from html.parser import HTMLParser
from contextlib import closing
import re,json,hashlib,time,sqlite3
import core,open_results40 as archive
DAY=86400
END={k:datetime.fromisoformat(day+'T00:00:00Z').timestamp() for k,day in (('tour','2027-01-02'),('bbl','2027-02-15'))}
TEAMS=('Adelaide Strikers','Brisbane Heat','Hobart Hurricanes','Melbourne Renegades','Melbourne Stars',
       'Perth Scorchers','Sydney Sixers','Sydney Thunder')
VENUES={'Junction Oval':'Melbourne','Melbourne Cricket Ground':'Melbourne','Sydney Cricket Ground':'Sydney',
        'Sydney Showground Stadium':'Sydney','Perth Stadium':'Perth','Adelaide Oval':'Adelaide',
        'The Gabba':'Brisbane','Manuka Oval':'Canberra','Bellerive Oval':'Hobart','York Park':'Launceston',
        'Niranjan Shah Stadium':'Rajkot','Barabati Stadium':'Cuttack','Maharashtra Cricket Association Stadium':'Pune'}
def digest(v):return hashlib.sha256(json.dumps(v,sort_keys=True).encode()).hexdigest()
def plain(s):
    return re.sub(r'\[\[(?:[^|\[\]]+\|)?([^\[\]]+)\]\]',r'\1',s.strip())
def team(s):
    t=plain(s).removesuffix(' (H)')
    if t in TEAMS:return t
    m=re.fullmatch(r'\{\{cr(?:-rt)?\|(IND|SL)\}\}',t)
    return {'IND':'India','SL':'Sri Lanka'}[m[1]] if m else ''
class Matches(HTMLParser):
    def __init__(self):
        super().__init__();self.rows=[]
    def handle_starttag(self,tag,attrs):
        if tag!='div':return
        data=dict(attrs).get('data-mw','')
        if len(data)>64000 or 'Single-innings cricket match' not in data:return
        for part in json.loads(data).get('parts',[]):
            if not isinstance(part,dict):continue
            t=part.get('template',{})
            if t.get('target',{}).get('wt','').strip()=='Single-innings cricket match':
                self.rows.append({k:v['wt'] for k,v in t['params'].items()})
                if len(self.rows)>80:raise ValueError('Row limit')
def stamp(date,clock,src):
    # These particular published tables use AEDT (including Perth) and IST respectively.
    months='January February March April May June July August September October November December'.split()
    d,m,y=date.split()
    if (y,m) not in (('2026','December'),('2027','January'),('2027','February')):raise ValueError()
    tz=timezone(timedelta(minutes=660 if src=='bbl' else 330))
    day=datetime(int(y),months.index(m)+1,int(d),tzinfo=tz)
    when=datetime.strptime(clock or '00:00','%H:%M')
    return day.date().isoformat(),day.replace(hour=when.hour,minute=when.minute).timestamp()
def parse(src,body,now):
    if src not in archive.SOURCES or len(body)>2500000:raise ValueError()
    text=body.decode('utf8')
    m=re.search(r'"dateModified"\s*:\s*"([0-9T:-]+Z)"',text)
    revision=datetime.fromisoformat(m[1]).timestamp() if m else None
    if not revision or revision>now+60:raise ValueError('Source revision')
    doc=Matches();doc.feed(text);doc.close()
    cards={};notes=[];seen=set()
    for raw in doc.rows:
        a,b=(team(raw.get('team'+n,'')) for n in '12')
        if not a or not b or a==b:continue
        if src=='tour' and {a,b}!={'India','Sri Lanka'} or src=='bbl' and not {a,b}<=set(TEAMS):continue
        ground=plain(raw.get('venue','')).split(',')[0]
        if ground not in VENUES:continue
        day,start=stamp(raw['date'],raw.get('time',''),src)
        if src=='tour' and not ('2026-12-22'<=day<='2026-12-27'):continue
        k='w'+hashlib.sha256((day+a+b).encode()).hexdigest()[:12]
        if k in seen:raise ValueError('Duplicate fixture')
        seen.add(k)
        result=plain(raw.get('result',''))
        final=False
        if result:
            if start>=now or not (re.fullmatch('(?:'+re.escape(a)+'|'+re.escape(b)+r') (?:win|won) by \d{1,3} (?:runs?|wickets?)',result)
                or result.lower() in ('no result','match abandoned','match tied')):continue
            final=True
        elif start<=now:
            if not raw.get('time') or now-start>=5*3600:continue
        elif any(raw.get(s) for s in ('score1','score2','toss')):continue
        cards[k]=dict(id=k,title=a+' vs '+b,teams=[a,b],origin=src,article=archive.SOURCES[src],
            venue=ground+', '+VENUES[ground],format='T20',gender='male',start=start,dateOnly=day if not raw.get('time') else None,
            status='Completed' if final else 'Scheduled' if start<=now else 'Upcoming',league='Big Bash League' if src=='bbl' else 'India vs Sri Lanka · T20I',
            result=result,received=now,sourceRevision=revision,scheduleOnly=not final)
        if not final or now-start>7*DAY:continue
        # A prior-game milestone requires a matching team innings, batter and field in the same report.
        for line in raw.get('notes','').splitlines()[:10]:
            text=plain(line.lstrip('* '))
            hit=re.fullmatch(r"([A-Za-z .'-]{4,60}) broke the record for the fastest century in (?:BBL|Big Bash League) history \(100 \(([1-9][0-9])\)\)\.",text)
            if not hit or src!='bbl':continue
            for i,side in enumerate((a,b),1):
                perf=plain(raw.get('runs'+str(i),''))
                if not re.fullmatch(re.escape(hit[1])+r' 1\d\d\*? \(\d{2,3}\)',perf):continue
                notes.append(dict(player=hit[1],team=side,at=start,title=text,balls=int(hit[2]),prior=k,day=day))
    if len(seen)<(12 if src=='bbl' else 2):raise ValueError('Incomplete source')
    return dict(calendarSchema=2,cards=cards,notes=notes,revision=revision,at=now,source=src,next=now+10800)
def init(c):
    c.execute('create table if not exists cg_ext_open43 (id text primary key,v_body TEXT,v_end REAL)')
def get(c,key,now):
    row=c.execute('select v_body from cg_ext_open43 where id=? and v_end>?',(key,now)).fetchone()
    return json.loads(row[0]) if row else {}
def put(c,key,v,end):
    c.execute('insert or replace into cg_ext_open43 values(?,?,?)',(key,json.dumps(v,allow_nan=False),end))
def enabled():
    import hosting44
    p=hosting44.read()['policy']
    return archive.permit(p) and (core.DATA/'server35.flag').is_file()
def due(k,old,now):
    if now>=END[k]:return False
    if now>=old.get('next',0):return True
    # Earlier releases dropped timed games that started before a refresh.
    # Revalidate only an affected source. Preserve retries and cancellations.
    if old.get('calendarSchema',0)>=2 or old.get('error') or old.get('source')!=k:return False
    return any(f['origin']==k and f['status']=='Scheduled' and
               f['start']<=old.get('at',0) and i not in old.get('cards',{})
               for i,f in archive.diary(now).items())

def tick():
    import worker
    if not enabled() or not worker.enabled():return {'status':'Off'}
    now=time.time()
    with core.db() as c:
        init(c)
        c.execute('delete from cg_ext_open43 where v_end<=?',(now,))
        keys=[k for k in archive.SOURCES if due(k,get(c,k,now),now)]
    for k in keys:
        with core.db() as c:
            c.execute('begin immediate')
            old=get(c,k,now)
            if not due(k,old,now):continue
            old.update(next=now+1800,attempt=now,error='No validated response')
            put(c,k,old,now+2*DAY)
        try:
            data=worker.free_get(worker.endpoint(archive.SOURCES[k]),{
                'Accept':'text/html','User-Agent':'CreaseGlobal/20.43 (https://github.com/xleetispro-web/crease-global)'},2500000)
            value=parse(k,data,time.time())
            if value['revision']<old.get('revision',0) or not enabled():continue
            with core.db() as c:put(c,k,value,time.time()+2*DAY)
        except (Exception,) as exc:
            with core.db() as c:put(c,k,dict(old,error=type(exc).__name__),now+2*DAY)
    return {'status':'Checked','sourcesDue':len(keys)}
def current(c,k,now):
    v=get(c,k,now)
    return v if v.get('source')==k and 0<=now-v['at']<DAY else {}
def snapshot(now):
    cards=archive.diary(now);sources={}
    try:
        url=(core.DATA/'crease.db').absolute().as_uri()+'?mode=ro'
        with closing(sqlite3.connect(url,uri=True,timeout=.2)) as c:
            c.execute('pragma trusted_schema=off')
            for k in archive.SOURCES:
                v=current(c,k,now)
                if not v:continue
                cards={i:f for i,f in cards.items() if f['origin']!=k}
                for i,f in v['cards'].items():
                    if f['scheduleOnly'] and f['start']<=now:
                        if f.get('format')!='T20' or f.get('dateOnly') or now-f['start']>=5*3600:continue
                        f=dict(f,status='Scheduled')
                    if f.get('status')=='Completed' and k=='bbl':
                        linked=[dict(player=r['player'],balls=r['balls'],team=r['team'],checked=v['at'],revision=v['revision'])
                                for r in v.get('notes',[]) if r.get('prior')==i and r.get('day') and
                                r.get('team') in f['teams'] and r.get('at')==f['start'] and f['start']<=v['at']<=now]
                        if linked:f=dict(f,milestones=linked[:3])
                    cards[i]=f
                sources[k]=dict(checked=v['at'],revision=v['revision'])
            # List teasers use the same authorised open calendar connection.
            # No private provider lookups and no outbound requests on this path.
            import match_weather49 as met
            starts=sorted((f['start'],i) for i,f in cards.items()
                          if f.get('status')=='Upcoming' and f.get('start') and now<f['start']<=now+172800)
            for _,i in starts[:6]:
                packet=met.attach(c,cards[i],now).get('weather49') or {}
                if packet.get('source')!='MET Norway' or packet.get('until',0)<=now:continue
                h=next((v for v in packet.get('hours',[]) if v['slot']==0
                        and v['issued']<=v['fetched']<=now<v['valid']+3600),None)
                if h:cards[i]=dict(cards[i],mini54=dict(temp=h['air'],until=min(packet['until'],h['valid']+3600)))
    except (sqlite3.Error,OSError,KeyError,ValueError):pass
    return cards,sources
