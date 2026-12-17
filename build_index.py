"""Rebuild the immutable research index from Cricsheet's full JSON download."""
import csv, json, zipfile, sqlite3, hashlib, sys, os
from collections import defaultdict, Counter
from pathlib import Path
from contextlib import closing
import grounds
ROOT=Path(__file__).resolve().parent
# City overrides for ambiguous place names. Country is for browsing only.
PLACES={'India':'Chennai|Bengaluru|Mumbai|Delhi|Kolkata|Hyderabad, India|Visakhapatnam|Ahmedabad|Guwahati|Pune|Bangalore|Jaipur|Dharamsala|Lucknow|Mohali|Indore|Raipur|Rajkot|Ranchi|Kanpur|Nagpur|Cuttack|Navi Mumbai|New Delhi|Chandigarh|Thiruvananthapuram|Patna|Vadodara',
'United Kingdom':'London|Manchester|Birmingham|Leeds|Cardiff|Bristol|Chester-le-Street|Nottingham|Southampton|Belfast|Leicester|Chelmsford|Derby|Brighton|Hove|Worcester|Taunton|Canterbury|Glasgow|Edinburgh|Birmingham, England|Leeds, England|Liverpool|Durham|Sheffield|Scarborough|Northampton',
'Australia':'Melbourne|Adelaide|Hobart|Sydney|Perth|Brisbane|Canberra|Cairns|Darwin|Launceston|Gold Coast|Townsville',
'New Zealand':'Auckland|Hamilton|Wellington|Christchurch|Dunedin|Napier|Queenstown|Tauranga|Mount Maunganui|Nelson|New Plymouth',
'Pakistan':'Karachi|Lahore|Rawalpindi|Peshawar|Multan|Faisalabad','Bangladesh':'Chattogram|Dhaka|Mirpur|Sylhet|Khulna|Chittagong',
'South Africa':'Centurion|Johannesburg|Cape Town|Durban|Gqeberha|East London|Bloemfontein|Paarl|Potchefstroom|Pretoria|Port Elizabeth',
'Sri Lanka':'Colombo|Kandy|Pallekele|Galle|Dambulla|Hambantota','United Arab Emirates':'Abu Dhabi|Dubai|Sharjah|Ajman',
'Ireland':'Dublin|Malahide','United States':'Dallas|Lauderhill|New York|Grand Prairie|Morrisville','Zimbabwe':'Harare|Bulawayo','Nepal':'Kathmandu|Kirtipur'}
def describe(i,code):
    fmt={'MDM':'First-class','ODM':'List A','IT20':'T20'}.get(i['match_type'],i['match_type'])
    if code=='HND' or (i.get('overs')==20 and i['balls_per_over']==5):fmt='Hundred'
    if i.get('overs')==10 and fmt=='T10':fmt='T10'
    intl=i['team_type']=='international'
    comp=i.get('event',{}).get('name') or (fmt+' international' if intl else code or 'Unspecified')
    return fmt,comp,'International' if intl else 'Domestic'
BOWLER={'bowled','caught','caught and bowled','lbw','stumped','hit wicket'}
def aggregate(game,code,key,cities):
    i=game['info']; reg=i.get('registry',{}); people=reg.get('people',{})
    venue=i.get('venue','Unknown'); city=i.get('city','')
    vid=reg.get('venues',{}).get(venue) or 'label:'+venue+'|'+city
    country=cities.get(city.casefold(),'Unknown')
    fmt,comp,scope=describe(i,code)
    players=defaultdict(lambda:[0]*9)
    summary=[]; events=0; phases=Counter()
    limit={'Hundred':100,'T20':120,'T10':60,'ODI':300,'List A':300}.get(fmt)
    reason='Multi-day' if not limit else ''
    if limit and i.get('overs',0)*i['balls_per_over']!=limit:reason='Nonstandard length'
    result=i.get('outcome',{})
    if result.get('method') or (limit and len(i['dates'])!=1):reason='Modified conditions'
    if result.get('result')=='no result':reason='No result'
    target=None
    for inn in game.get('innings',[]):
        superover=inn.get('super_over',False)
        legal=outs=0; runs=sum(inn.get('penalty_runs',{}).values())
        if any(inn.get(k) for k in ('penalty_runs','miscounted_overs','forfeited','declared')):reason=reason or 'Special innings'
        chase=inn.get('target',{})
        if chase.get('runs',target)!=target or chase.get('overs',i.get('overs'))!=i.get('overs'):reason=reason or 'Revised target'
        if superover:reason=reason or 'Super over'
        for ix,o in enumerate(inn.get('overs',[])):
            if o['over']!=ix or legal!=ix*i['balls_per_over']:reason=reason or 'Over gap'
            for d in o['deliveries']:
                events+=1
                r=d['runs'];w=d.get('wickets',[]);e=d.get('extras',{})
                if sum(e.values())!=r['extras'] or r['batter']+r['extras']!=r['total']:reason=reason or 'Run mismatch'
                valid=not (e.get('wides') or e.get('noballs'))
                out=[a for a in w if a['kind']!='retired hurt']
                if len(out)>1 or (limit and (legal>=limit or outs>=10 or target and runs>=target)):reason=reason or 'Irregular innings'
                if not superover:
                    if d['batter'] in people:
                        p=players[people[d['batter']]]
                        p[0]+=r['batter'];p[1]+=not e.get('wides');p[2]+=r['batter'] in (4,6) and not r.get('non_boundary')
                    for a in out:
                        if a['player_out'] in people:players[people[a['player_out']]][3]+=1
                    if d['bowler'] in people:
                        p=players[people[d['bowler']]]
                        p[4]+=r['batter']+e.get('wides',0)+e.get('noballs',0)
                        p[5]+=valid;p[6]+=sum(a['kind'] in BOWLER for a in out)
                        p[7]+=r['total']==0 and valid;p[8]+=1
                    if limit:
                        stage=0 if legal<{60:12,100:25,120:36,300:60}[limit] else 2 if legal>=limit-{60:12,100:20,120:24,300:60}[limit] else 1
                        phases[stage*2]+=r['total'];phases[stage*2+1]+=valid
                legal+=valid;outs+=len(out);runs+=r['total']
        summary.append([inn['team'],runs,outs,legal,superover,inn.get('declared',False)])
        if limit and legal<limit and outs<10 and (not target or runs<target):reason=reason or 'Incomplete'
        target=runs+1
    if len(summary)!=2:reason=reason or 'Nonstandard innings'
    m=(key,i['dates'][0],i['dates'][-1],fmt,comp,code,i['gender'],scope,*i['teams'],venue,vid,city,country,
       result.get('winner') or result.get('result','Unknown'),i.get('toss',{}).get('winner',''),events,json.dumps(summary),reason,
       len(players),json.dumps([phases[i] for i in range(6)]))
    return m,[(k,key,*v) for k,v in players.items()]
def build(archive,folder):
    cities=grounds.countries(folder) if (folder/'cities.zip').exists() else {}
    cities.update({s.casefold():c for c,a in PLACES.items() for s in a.split('|')})
    if (ROOT/'city_lookup.json').exists():cities.update(json.loads((ROOT/'city_lookup.json').read_bytes()))
    db=ROOT/'index.second'
    with zipfile.ZipFile(archive) as z,closing(sqlite3.connect(db)) as c:
        c.executescript("""PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF;
        DROP TABLE IF EXISTS games;DROP TABLE IF EXISTS stats;
        CREATE TABLE games(id TEXT PRIMARY KEY,date TEXT,end TEXT,format TEXT,competition TEXT,code TEXT,gender TEXT,scope TEXT,
        team1 TEXT,team2 TEXT,venue TEXT,vid TEXT,city TEXT,country TEXT,result TEXT,toss TEXT,attempts INT,innings TEXT,reason TEXT,players INT,phases TEXT);
        CREATE TABLE stats(pid TEXT,id TEXT,r INT,b INT,bounds INT,outs INT,conceded INT,legal INT,wkts INT,dots INT,attempts INT,PRIMARY KEY(pid,id)) WITHOUT ROWID;""")
        codes={a[4]:a[2] for s in z.read('README.txt').decode().splitlines() if len(a:=s.split(' - '))>=6 and a[4].replace('_','').isalnum()}
        counts=Counter()
        for f in z.infolist():
            if not f.filename.endswith('.json'):continue
            key=f.filename[:-5]
            if not key.replace('_','').isalnum() or f.file_size>6000000:raise ValueError(f.filename)
            m,players=aggregate(json.loads(z.read(f)),codes.get(key,''),key,cities)
            c.execute('INSERT INTO games VALUES('+','.join('?'*len(m))+')',m)
            c.executemany('INSERT INTO stats VALUES(?,?,?,?,?,?,?,?,?,?,?)',players)
            counts[m[3],m[6]]+=1
        if len(codes)!=sum(counts.values()):raise ValueError('Manifest count mismatch')
        c.executescript('CREATE INDEX dates ON games(date desc,id desc);CREATE INDEX venues ON games(vid,format,gender,end);CREATE INDEX comps ON games(competition,format,gender,end); ANALYZE;')
        print(counts,c.execute('select sum(attempts),count(distinct vid),count(distinct country),sum(reason="") from games').fetchall())
        print(c.execute('select count(distinct pid) from stats').fetchall())
        lookup={r[0].casefold():r[1] for r in c.execute('select distinct city,country from games where country!="Unknown"')}
        (ROOT/'city_lookup.json').write_text(json.dumps(lookup,indent=1,sort_keys=True))
        with open(ROOT/'coverage.csv','w',encoding='utf-8-sig',newline='') as out:
            w=csv.writer(out);w.writerow('competition code gender format scope first last matches attempts player_records venue_ids replay_candidates live readiness'.split())
            w.writerows(c.execute("""SELECT competition,code,gender,format,scope,min(date),max(end),count(*),sum(attempts),sum(players),count(distinct vid),sum(reason=''),'Unconnected',
            CASE WHEN sum(reason='')=0 THEN 'Archive only' WHEN sum(reason='')<50 THEN 'Sparse' ELSE 'Research only' END
            FROM games GROUP BY competition,code,gender,format,scope ORDER BY count(*) DESC"""))
        import locations
        locations.update(c)
        c.commit()
    os.replace(db,ROOT/'world.db')
    (ROOT/'source.sha256').write_text(hashlib.file_digest(archive.open('rb'),'sha256').hexdigest()+'  all_json.zip\n')
if __name__=='__main__':build(ROOT/'all_json.zip',Path(sys.argv[1]) if len(sys.argv)>1 else ROOT)
