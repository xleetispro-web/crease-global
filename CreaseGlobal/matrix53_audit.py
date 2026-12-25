"""Private operator audit. Coverage counts only, no raw commentary or names."""
from pathlib import Path
if __name__=='__main__':
    import sys
    sys.path.insert(0,str(Path(__file__).resolve().parent))
import json,time
from collections import Counter,defaultdict
import matrix53 as m
from matrix53_archive import read

def coverage(root,index,out):
    import quality_players,quality_venues
    root=Path(root);out=Path(out)
    if (root/'private/server35.flag').exists() or out.resolve().is_relative_to(root.resolve()):raise ValueError('Laptop only')
    out.mkdir(parents=True,exist_ok=True)
    with read(index) as c:
        if dict(c.execute('select * from meta')).get('ready')!='1':raise ValueError('Index is still building')
        fields=dict(source='Cricsheet derived index',version=m.REV,globalScope='Private replay and method checks only')
        fields['byGroup']=[dict(r) for r in c.execute("""select fmt,gender,scope,count(*) games,sum(hold='') profiles,
            sum(attempts) attempts,sum(case when hold='' then attempts else 0 end) indexedAttempts,
            count(distinct venue) venues,count(distinct league) leagues from game group by 1,2,3""")]
        fields['omitted']=dict(c.execute("select hold,count(*) from game where hold!='' group by hold"))
        fields['league']=[dict(r) for r in c.execute("""select fmt,gender,scope,league,count(*) games,sum(hold='') profiles,
             sum(case when hold='' then attempts else 0 end) indexedAttempts from game
             where scope='Domestic' group by 1,2,3,4 order by games desc""")]
        fields['people']=dict(c.execute("""select count(distinct case when pid not like 'local:%' then pid end) players,count(distinct case when pid like 'local:%' then pid end) gameLocalIdentities,count(*) appearances,count(distinct team) teams,
                 count(distinct alias) aliases from person""").fetchone())
        fields['people']['collidingLabels']=c.execute('select count(*) from (select alias from person group by alias having count(distinct pid)>1)').fetchone()[0]
        fields['pairs']=dict(c.execute('select count(*) phaseGamePairs,sum(attempts) attempts,sum(legal) legal from pair').fetchone())
        v=root/'private/venue-links.json';p=quality_players.stored(root/'private')
        st=v.stat()
        links=quality_venues._read(v,st.st_mtime_ns,st.st_size,st.st_ino)
        ids=defaultdict(set);rev=defaultdict(set);dates=defaultdict(set);freq=Counter()
        for rec in p.values():
            if rec.get('conflict'):continue
            for k,ticket,person,game,end,n in rec['rows']:
                ids[k].add(person);rev[person].add(k);dates[k,ticket,person].add(end);freq[k,ticket,person]+=n
        fields['mappings']=dict(provider='Sportmonks stored records, applies only after fixture-specific verification',
            reviewedVenueLinks=len(links),fixtures=len(p),providerPlayerIds=len(ids),
            supportedPlayerSideTuples=sum(len(ids[k])==len(rev[a])==1 and len(days)>=2 and freq[k,t,a]>=4
                 for (k,t,a),days in dates.items()),conflictingProviderIds=sum(len(v)>1 for v in ids.values()))
        fields['rankings']='No dated authorized international snapshots supplied'
        fields['held']='No supported as-of join for pitch, weather, dew, injury, commentary or timestamped playing XI in replay labels'
        fields['excludedOrigins']='Missing cached snapshot game counts include nonstandard, unavailable and held source rows. No full-archive issuance rate implied.'
        for sample in c.execute("""select * from game where fmt='T20' and gender='male' and league='Indian Premier League'
                                      and hold='' order by day desc,id desc"""):
            roster=defaultdict(list)
            for pid,team in c.execute('select pid,team from person where id=?',(sample['id'],)):roster[team].append(pid)
            if sorted(map(len,roster.values()))!=[11,11]:continue
            f=dict(id=sample['id'],format=sample['fmt'],gender=sample['gender'],date=sample['day'],scope=sample['scope'],
                   teams=[sample['team1'],sample['team2']],competition=sample['league'],season=sample['season'],vid=sample['venue'])
            t=time.perf_counter()
            v=m.prepare(c,f,roster);elapsed=time.perf_counter()-t
            elapsed0=time.perf_counter()
            assert m.validate(v,m.identity(f,roster))
            verify=time.perf_counter()-elapsed0
            fields['fixtureReplay']=dict(scope='Latest indexed IPL fixture with exactly 11 archived participants per side. Availability of XI before toss unknown. Excluded from prediction fit.',
                date=f['date'],through=v['through'],players=len(v['players']),pairs=len(v['contacts']),phases=len(m.STAGES),bytes=len(json.dumps(v).encode()),
                buildSeconds=elapsed,checkSeconds=verify,eligible24=sum(x['month24']['games']>0 for x in v['players'].values()),
                meetings=v['teams'][sample['team1']]['inLeague']['games'],status='offline only',display=False,
                pairsWithData=sum(any(y['attempts'] for y in x.values()) for x in v['contacts'].values()),
                phaseEdges=Counter(y['edge'] for x in v['contacts'].values()for y in x.values()))
            break
        (out/'coverage.json').write_text(json.dumps(fields,indent=1),encoding='utf8')
        print({k:x for k,x in fields.items()if k not in ('league','byGroup')})

if __name__=='__main__':
    import sys
    coverage(*sys.argv[1:])
