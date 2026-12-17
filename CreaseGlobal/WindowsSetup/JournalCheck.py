"""Read-only audit of a selected live fixture. No API call, model rerun or study credit."""
import base64,datetime,json,math,sqlite3,sys,time,zlib,collections
from contextlib import closing
from pathlib import Path
sys.path.insert(0,str(Path.cwd()))
import major_research,review17,condition_ledger
def check(ok):
    if not ok:raise ValueError('Publication check failed')
def local(stamp):
    return datetime.datetime.fromtimestamp(stamp,datetime.timezone(datetime.timedelta(hours=5,minutes=30))).isoformat(timespec='seconds')
def run(fid):
    data=Path.cwd()/'private'
    now=time.time()
    count=clocks=0
    delays=[];windows=collections.Counter();models=collections.Counter();first=last=None
    with closing(sqlite3.connect((data/'crease.db').as_uri()+'?mode=ro',uri=True,timeout=4))as db:
        db.execute('pragma query_only=on');db.execute('pragma trusted_schema=off');db.execute('begin')
        record=db.execute('select detail from major_fixtures where id=?',(fid,)).fetchone()
        if not record:raise ValueError('Fixture unavailable')
        f=json.loads(record[0])
        cap,alert,target,paused=db.execute('select cap,alert,target,paused from live_controls').fetchone()
        for r in db.execute("""select s.seq,s.fixture,s.episode,s.inning,s.pos,s.received,s.built,s.valid_until,
           s.body,s.proof,p.issued,p.witness from sm_shadow s join sm_publication p using(seq)
           where s.fixture=? order by p.issued""",(fid,)):
            item=major_research._valid(r)
            check(r[5]<=r[6]<=r[10]<r[7] and r[10]<=now+2)
            if not item.get('review_packet'):continue
            blob=base64.b64decode(item['review_packet'],validate=True)
            z=zlib.decompressobj();payload=z.decompress(blob,2**22)
            check(z.eof and not z.unused_data)
            doc=json.loads(payload)
            check(doc.pop('seal')==review17.digest(doc) and doc['state']['id']==item['state_id'])
            engines=doc['proof']['engines']
            check(len(engines)==5 and len(set(x['id']for x in engines))==5)
            check(all(x['status']=='Executed' and 0<=x['weight']<=1 for x in engines))
            check(math.isclose(sum(x['weight']for x in engines),1))
            models.update(x['id']for x in engines)
            windows.update(doc['rows'].keys())
            count+=1;clocks+=int(item.get('event')is not None)
            delays.append(round((r[10]-r[5])*1000,2))
            first=first or local(r[10]);last=local(r[10])
        traffic=db.execute("select http,elapsed from major_calls where resource='livescores' and finished>0 order by id desc limit 5").fetchall()
    return dict(asof=local(now),fixture=fid,status=f.get('status'),consistent=f.get('consistent'),independent=f.get('independent'),
        receipts=count,first=first,last=last,timed=clocks,windows=dict(windows),executed=dict(models),http=traffic,
        receipt_to_issue_ms=delays,prior_policy=bool(condition_ledger._policy(data,now)),paused=bool(paused),
        target=target,cap=cap,alert=alert)
if __name__=='__main__':
    print(json.dumps(run(int(sys.argv[1])),allow_nan=False))
