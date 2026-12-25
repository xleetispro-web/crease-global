"""Run from a private, provisioned staging application directory with its runtime.
Use one of archive, tour, packets or receipts in a fresh process. The output directory
must be new. No production accounts, HTTP calls, model fitting or grant writes.
"""
import json,os,sys,hashlib,tempfile,argparse
from pathlib import Path
if __name__!='__main__' or not __debug__:raise SystemExit('Run with assertions enabled')
parser=argparse.ArgumentParser()
parser.add_argument('check',choices=('archive','tour','packets','receipts'))
parser.add_argument('output',type=Path)
parser.add_argument('--index',type=Path)
args=parser.parse_args()
if args.check in ('archive','packets') and not (args.index and args.index.is_file()):parser.error('Private research index required')
os.environ['CREASE_OFFLINE']='1'
sys.path.insert(0,os.getcwd())
def local(kind,items):
    if kind=='socket.connect':raise PermissionError('Offline fixtures only')
sys.addaudithook(local)
args.output.mkdir(exist_ok=False)
def save(name,body):
    (args.output/name).write_text(json.dumps(body,ensure_ascii=False,allow_nan=False,indent=2),encoding='utf8')

if args.check=='archive':
    import time,contextlib
    with contextlib.ExitStack() as stack:
        os.environ['CREASE_DATA']=stack.enter_context(tempfile.TemporaryDirectory())
        import matrix53_archive as ar,circuit53 as ci,world
        with ar.read(args.index) as d:
         d.execute('pragma temp_store=MEMORY')
         cut='2026-12-14'
         proof=[]
         for sex,leagues in [('male',('Big Bash League','Indian Premier League')),('female',("Women's Big Bash League","Women's Premier League"))]:
          q="""select p.bat,p.bowl,sum(case when g.scope='International' then p.attempts else 0 end) as i,
            sum(case when g.scope='Domestic' and g.league=? then p.attempts else 0 end) as b, sum(case when g.scope='Domestic' and g.league=? then p.attempts else 0 end) as l
            from pair p join game g on g.id=p.id where g.gender=? and g.fmt='T20' and g.available<? and g.day<? and g.hold='' and (g.scope='International' or g.league in (?,?)) group by p.bat,p.bowl having min(i,b,l)>0 order by min(i,b,l) desc, p.bat,p.bowl"""
          raw=d.execute(q,(*leagues,sex,cut,cut,*leagues)).fetchall()
          print(sex,len(raw))
          if not raw:continue
          a,b,i,bb,ip=raw[0]
          names=[d.execute('select alias from person where pid=? group by alias order by count(*) desc,alias limit 1',(p,)).fetchone()[0]for p in (a,b)]
          ground,game,ga=d.execute("""select g.venue,max(g.id),sum(p.attempts) as n from game g join pair p using(id) where p.bat=? and p.bowl=? and g.gender=? and g.fmt='T20' and g.scope='Domestic' and g.league=? and g.venue<>'' and g.available<? and g.day<? and g.hold='' group by g.venue order by n desc,g.venue limit 1""",(a,b,sex,leagues[0],cut,cut)).fetchone()
          place=world.game(game)['venue']
          results=dict(sample=names,withEvidenceInAllThree=len(raw),gender=sex,venue=place,asOf=cut)
          for scope in ['International','Domestic']:
           f=dict(scope=scope,competition=leagues[0] if scope=='Domestic' else 'T20I',gender=sex,format='T20',id='comparison',date=cut,vid=ground)
           c=ci.build(d,f,[a,b]);v=ci.project(c,a,b,f)
           assert not ci.project(c,a,b,dict(f,scope='Domestic' if scope=='International' else 'International'))
           seen={q['league']:q for q in v['duels']}
           if scope=='Domestic':
            assert 'T20I' not in seen and seen[leagues[0]]['total']['attempts']==bb and seen[leagues[1]]['total']['attempts']==ip and seen[leagues[0]]['ground']['attempts']==ga
           else: assert set(seen)=={'T20I'} and seen['T20I']['total']['attempts']==i
           results[scope]=v
          print(names,leagues,bb,ip,i,place,ga)
          proof.append(results)
         save('Same-pair.json',dict(source='Archived T20. Selected by largest minimum attempts in three contexts for an identity test, never accuracy selection. SQL totals verified against isolated projections. No forecast.',comparisons=proof))


if args.check=='packets':
    import time,contextlib
    with contextlib.ExitStack() as stack:
        os.environ['CREASE_DATA']=stack.enter_context(tempfile.TemporaryDirectory())

        import tour47,world,open_results40 as ar,matrix53_archive as arc,matrix53 as mx,transfer53 as t,pulse38
        from unittest.mock import patch
        ar.files()
        db=stack.enter_context(arc.read(args.index))
        samples=[]
        for k in tour47.GAMES:
         g=world.game(k);m=world.replay(k,1);o=world.raw(k)['info'];r={a:[o['registry']['people'][v]for v in b] for a,b in o['players'].items()}
         f={a:g[a]for a in ('format','date','competition','gender','vid','scope')};f.update(teams=list(r),id=k)
         if any(len(v)!=11 for v in r.values()):
          try:mx.identity(f,r)
          except ValueError:samples.append(dict(game=k,hold="roster not XI",size=list(map(len,r.values()))));continue
          raise AssertionError
         x=dict(identity=mx.identity(f,r),fixture=f,roster=r)
         t0=time.perf_counter();v=mx.prepare(db,f,r,display=True);ms=round(1000*(time.perf_counter()-t0),2)
         t.checked(v,x,dict(ids=[int(k)],display=True))
         stats=dict(game=k,scope=v['scope'],cutoff=v['cutoff'],through=v['through'],time_ms=ms,bytes=len(t.enc(v)),pairs=len(v['contacts']),players=len(v['players']),prior_duels=sum(any(x['attempts']for x in u.values())for u in v['contacts'].values()),both_roles=sum(p['career']['both']>0 for p in v['players'].values()),passes=0)
         ref=pulse38.population(m)
         if not ref:
          stats['hold']='no reference';samples.append(stats);continue
         for n in (33,57,64,67):
          p=m['balls'][:[i+1 for i,y in enumerate(m['balls'])if y['legal']][n-1]]
          s=pulse38.prefix(m,p,ref)
          if not all(s['pair']):continue
          with patch.object(t,'read_matrix',return_value=v):
           q=mx._live(m,s,{'matrixXi53':x},r[s['team']],p)
           assert q['status']=='Descriptive',q.get('why')
           assert mx.public(q)['weight']==0
           stats['passes']+=1
          with patch.object(t,'read_matrix',return_value=None):assert mx.public(q) is None
          with patch.object(t,'read_matrix',return_value=dict(v,scope='Domestic')):assert mx._live(m,s,{'matrixXi53':x},r[s['team']],p)['status']=='Withheld'
         samples.append(stats)
        print(samples);save('Matrix-confirmation.json',dict(type='Historical roster reconstruction. Local permission gate simulated, no real grant or transport.',rows=samples))

if args.check=='receipts':
    import time,contextlib
    with contextlib.ExitStack() as stack:
        os.environ['CREASE_DATA']=stack.enter_context(tempfile.TemporaryDirectory())
        from contextlib import ExitStack

        import test_stream43 as bench,stream43 as s,core,major_research, major_live
        with ExitStack() as stack:
         x=bench.Isolated(stack)
         auth=s.AccountView();v=s.LiveView();stack.callback(auth.close);stack.callback(v.close)
         flags=auth.read()[3];k=bench.GAME
         seen=v.read({k},flags);before=json.loads(seen[k][1][True][1])
         records=[]
         for n in (40,41,42,43):
          if n!=40:x.step(n)
          flag=auth.read()[3];frame=v.read({k},flag)[k][1]
          yes=json.loads(frame[True][1]);no=json.loads(frame[False][1]);forecast=yes['review']
          assert 'review' not in no and yes['score']==no['score']
          with core.db() as db:
           a=major_research.latest(db,k,time.time())
           b=major_research.latest(db,k,a['expires']+1)
           assert a['position']==n and a['credit']==0 and not a['independent']
           assert not b.get('forecast') and a['issued']>=yes['received']
           import review17,situation_state
           snapshot=json.loads(db.execute('select detail from major_fixtures where id=?',(k,)).fetchone()[0])
           saved=major_research._valid(major_research._row(db,k))
           assert a['forecast']['review_id'][:16]==forecast['forecast_id']
           assert db.execute('select count(*) from sm_publication').fetchone()[0]==n-39
           assert db.execute('select count(*) from live_receipts').fetchone()[0]==0
          assert x.fetch.call_count==n-39
          doc=review17.deliver(saved,a['issued'],time.time(),k,situation_state.capture(snapshot)['id']);assert doc['forecast_id']==a['forecast']['review_id'] and a['issued']==forecast['published']
          assert doc['state']['fixture']==k
          r=dict(attempts=n,score=yes['score'],id=doc['forecast_id'],viewerId=forecast['forecast_id'],news=a['forecast']['news_used'],weather=a['forecast']['weather_used'],published=a['issued'],received=yes['received'],expires=a['expires'],elapsed_ms=a['calculation_ms'],reviewKeys=list(forecast.keys()),state=doc['state']['id'],wicket=doc['joint']['wicket'],credit=0)
          if records:assert records[-1]['published']<r['received']
          print(r['attempts'],r['score'],r['wicket'],r['state'])
          records.append(r)
         assert len(set(q['id']for q in records))==4
         save('Replay-witness.json',dict(label='Recorded IPL. Synthetic HTTP and shifted replay timestamps. No live or independently verified result.',upstream=0,mock=x.fetch.call_count,credit=0,records=records))


if args.check=='tour':
    import time,contextlib
    with contextlib.ExitStack() as stack:
        os.environ['CREASE_DATA']=stack.enter_context(tempfile.TemporaryDirectory())

        import tour47,open_results40 as ar,world,duel53 as du,statistics as st
        from time import perf_counter
        ar.files();rows=[]
        for k in tour47.GAMES:
         for inn in (1,2):
          m=world.replay(k,inn)
          for n in (tour47.POINTS if inn==1 else (33,57,64,67)):
           p=perf_counter();d=tour47.sample(*ar.files(),k,n,inn);ms=round((perf_counter()-p)*1000,3)
           if not d:print(k,inn,n,'withheld');continue
           p=perf_counter();assert tour47.sample(*ar.files(),k,n,inn) is d;hit=round((perf_counter()-p)*1000,4)
           match=d['match'];a=match["forecast"];x=a.get("pulse",{});v=x.get("matrix53") or {}
           assert a['id']==x['id'] and match['innings']==inn==a['innings']
           if inn==2:
            assert match['equation']['target']==m['target'] and match['equation']['remaining']==120-n and m['target']-a['basis']['score']==match['equation']['required']
            assert x["chase53"]["need"]==match["equation"]["required"] and x["chase53"]["lost"]==a["basis"]["wickets"]
           if v:
            assert v['weight']==0 and v['circuit']['division']==m['scope']==x['division']
            assert not v.get('through') or v['through']<m['date']
            assert all((i['league']=='T20I')==(m['scope']=='International') for group in ('batter','bowler','duels') for i in v['circuit'][group])
           pos=[i for i,e in enumerate(m['balls']) if e['legal']][n-1]+1
           assert a['basis']['score']==sum(e['runs']for e in m['balls'][:pos]) and d['actual']['runs']==m['balls'][pos]['runs']
           row=dict(game=k,n=n,innings=inn,ms=ms,warm=hit,division=m['scope'],chase=x.get('chase53'),roles=x.get('roles'),direct=v.get('direct'),cut=v.get('cutoff'),through=v.get('through'),state=a['basis']['snapshot'],forecast=a.get('id'),wicket=a['wicket'],score=a['basis']['score'],phase=v.get('phase'),summary=v.get('why'),roleCounts=[len(v.get('circuit',{}).get(t,[]))for t in ('batter','bowler','duels')],windows=sorted(a.get('windows',{})))
           rows.append(row)
           save('replay-prefixes.json',rows)
        print('replay',len(rows),len({r['state']for r in rows}),sum(bool(r['direct'])for r in rows),sum(bool((r['direct']or{}).get('attempts'))for r in rows))
        print('cold',st.median(r['ms']for r in rows),'warm',st.median(r['warm']for r in rows),du._eligible.cache_info())
