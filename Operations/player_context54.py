"""Build the offline profile supplement from the same pinned aggregates and attributed calendars."""
import gzip,hashlib,json,re,sqlite3,sys
from collections import Counter,defaultdict,deque
from contextlib import closing
from datetime import date,datetime
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'CreaseGlobal'))
import archive29,open_match43,player54 as profile
from atlas54 import handle,PAT

def ground(s):
    k=re.sub('[^a-z0-9]','',s.lower().split(',')[0].split('<')[0])
    return {'optusstadium':'perthstadium','thegabba':'brisbanecricketground','marvelstadium':'docklandsstadium',
        'ninjastadium':'belleriveoval','kardiniastadium':'gmhbastadium','engiestadium':'sydneyshowgroundstadium',
        'coffsharbourinternationalstadium':'internationalsportsstadium',
        'rajivgandhiinternationalcricketstadium':'rajivgandhiinternationalstadium',
        'assamcricketassociationstadium':'barsaparacricketstadium','hpcastadium':'himachalpradeshcricketassociationstadium',
        'hpcacricketstadium':'himachalpradeshcricketassociationstadium',
        'acavdcacricketstadium':'andhracricketassociationvisakhapatnamdistrictcricketassociationstadium',
        'ekanacricketstadium':'bharatratnashriatalbiharivajpayeeekanacricketstadium',
        'brsabvekanacricketstadium':'bharatratnashriatalbiharivajpayeeekanacricketstadium'}.get(k,k)

def fixture(day,a,b,name,league):
    return (day,tuple(sorted([a,b])),ground(name),league)

def calendars(folder):
    table=defaultdict(list);sources=[];stats=Counter()
    for file in sorted(folder.glob('*League*.html')):
        if not re.fullmatch(r'202[456](?:_Indian_Premier_League|%E2%80%932[567]_Big_Bash_League_season)\.html',file.name):continue
        bbl='Big_Bash' in file.name
        body=file.read_text('utf8')
        zone='Australian Eastern Daylight Time' if bbl else 'Indian Standard Time'
        if not re.search(r'All times.{0,110}'+zone,body):continue
        parser=open_match43.Matches();parser.feed(body);parser.close()
        ref=len(sources)
        sources.append({'url':'https://en.wikipedia.org/wiki/'+file.stem,'attribution':'Wikipedia contributors, scheduled start classification adapted under CC BY-SA 4.0',
            'revision':(re.findall(r'"dateModified"\s*:\s*"([0-9T:-]+Z)"',body) or [None])[0],
            'sha256':hashlib.sha256(body.encode()).hexdigest()})
        for r in parser.rows:
            stats['read']+=1
            try:
                a,b=[open_match43.plain(r['team'+n]).removesuffix(' (H)') for n in '12']
                if not a or not b or a==b or 'TBC' in (a,b):continue
                d=r['date'].strip()
                m=re.fullmatch(r'\{\{[Ss]tart date\|(\d{4})\|(\d\d?)\|(\d\d?)(?:\|df=y)?\}\}',d)
                day=date(*map(int,m.groups())) if m else datetime.strptime(d,'%d %B %Y').date()
                v=open_match43.plain(r['venue'])
                clock=datetime.strptime(r['time'].strip(),'%H:%M')
                # BBL schedules use AEDT even for grounds in other time zones.
                delta=({'perthstadium':180,'adelaideoval':30,'brisbanecricketground':60,
                    'heritagebankstadium':60,'belleriveoval':0,'docklandsstadium':0,'gmhbastadium':0,
                    'internationalsportsstadium':0,'manukaoval':0,'sydneycricketground':0,'sydneyshowgroundstadium':0,
                    'junctionoval':0,'melbournecricketground':0}[ground(v)] if bbl else 0)
                minute=clock.hour*60+clock.minute-delta
                if not 0<=minute<1440:continue
                key=fixture(day.isoformat(),a,b,v,'Big Bash League' if bbl else 'Indian Premier League')
                table[key].append([minute,ref])
            except (KeyError,ValueError):continue
    stats['unique']=sum(len(t)==1 for t in table.values())
    return table,sources,stats

def ladder(people,score,sample,minimum):
    eligible=sorted(((s[score],p,s[sample]) for p,s in people.items() if s[sample]>=minimum),reverse=True)
    last=None;res={}
    for i,(v,p,n) in enumerate(eligible,1):
        if v!=last:rank=i;last=v
        res[p]=[rank,len(eligible),v,n]
    return res

def context(games,conn):
    """First innings scoring tendency. Only earlier available games, no surface or weather inference."""
    priors=defaultdict(deque);result={};events=[]
    for k,summary in conn.execute("select id,summary from game where hold=''"):
        g=games.get(k)
        if not g or not g[7] or g[2] not in ('T20','ODI'):continue
        group=(*g[2:5],g[5] if g[4]=='Domestic' else None)
        events.append((g[0],0,k,group,None))
        innings=archive29.unpack(summary)['innings']
        if not innings:continue
        r=innings[0]
        if r['legal']>=(60 if g[2]=='T20' else 120):
            events.append((max(g[1],g[10]),1,k,group,(g[0],r['score'],r['legal'])))
    for d,completed,k,group,row in sorted(events):
        g=games[k];keys=[(group,None),(group,g[7])]
        if completed:
            for key in keys:priors[key].append(row)
            continue
        floor=profile.years(d,3);v=[]
        for key in keys:
            seq=priors[key]
            while seq and seq[0][0]<floor:seq.popleft()
            valid=[r for r in seq if floor<=r[0]<d]
            n=len(valid);v.extend([n,round(sum(r[1] for r in valid)*6/sum(r[2] for r in valid),4) if n else None])
        if v[0]>=30 and v[2]>=5:result[k]=v
    return result

def build(matrix,atlas,folder,dest,cut):
    rev=profile.revision(atlas,profile.PIN)
    meta,games,names=profile.directory(rev)
    if cut!=meta['updated']:raise ValueError('use the same atlas date')
    table,sources,stats=calendars(folder);schedule={};mapping=defaultdict(list);cohorts={}
    doc=dict(version=1,base=profile.PIN,cut=cut,credits=sources)
    with closing(sqlite3.connect(matrix.resolve().as_uri()+'?mode=ro',uri=True))as db:
        db.execute('pragma query_only=on')
        for k,a,b in db.execute("select id,team1,team2 from game where hold=''"):
            if k not in games:continue
            g=games[k]
            if g[1]>=cut or g[10]>=cut:continue
            mapping[fixture(g[0],a,b,g[8],g[5])].append(k)
            if g[4]=='Domestic' and g[5] and g[6]:cohorts[k]=tuple(g[2:7])
            if g[4]=='International' and g[0]>=profile.years(cut,1):cohorts[k]=(*g[2:5],'','12m')
        for ref,starts in table.items():
            if len(starts)==1 and len(mapping.get(ref,[]))==1:schedule[mapping[ref][0]]=starts[0]
        doc['start']=schedule
        doc['ground']=context(games,db)
        groups=defaultdict(lambda:defaultdict(Counter))
        for p,k,buf in db.execute('select pid,id,stats from person'):
            if k not in cohorts or not PAT.fullmatch(p):continue
            key=handle(p)
            if key not in names:continue
            s=archive29.unpack(buf)
            groups[cohorts[k]][key].update({f:s.get(f,0) for f in ('runs','balls','wickets','legal')})
    boards={}
    for group,people in groups.items():
        bat=ladder(people,'runs','balls',30)
        bowl=ladder(people,'wickets','legal',24)
        if bat or bowl:boards['|'.join(group)]=[bat,bowl]
    doc['boards']=boards
    body=gzip.compress(json.dumps(doc,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode(),mtime=0)
    with dest.open('xb') as f:f.write(body)
    return dict(bytes=len(body),digest=hashlib.sha256(body).hexdigest(),boards=len(boards),
        bat=sum(len(p[0]) for p in boards.values()),bowl=sum(len(p[1]) for p in boards.values()),
        grounds=len(doc['ground']),matched=len(schedule),calendar=stats,
        times=Counter('day' if x[0]<1020 else 'evening' if x[0]<1140 else 'night' for x in schedule.values()),
        leagues=Counter(games[k][5] for k in schedule),sources=sources,asOf=cut)
