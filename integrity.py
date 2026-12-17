"""Transaction-bound hash chain over immutable forecasts, settlements and their origins."""
import json,hashlib,math
def checksum(prev,kind,row):
    return hashlib.sha256(json.dumps([prev,kind,list(row)],ensure_ascii=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
def append(c,kind,key,i):
    assert kind in ('predictions','outcomes')
    prev=c.execute('select hash from chain order by seq desc limit 1').fetchone()
    row=c.execute('select a.*, m.meta from '+kind+' a join matches m using(id) where a.id=? and a.pos=?',(key,i)).fetchone()
    sha=checksum(prev[0] if prev else '0'*64,kind,row)
    c.execute('insert into chain(kind,id,pos,hash) values(?,?,?,?)',(kind,key,i,sha))
def verify(c):
    prev='0'*64
    n=0
    for seq,kind,key,i,sha in c.execute('select * from chain order by seq'):
        if kind not in ('predictions','outcomes'):raise ValueError('Unknown ledger event')
        row=c.execute('select a.*, m.meta from '+kind+' a join matches m using(id) where a.id=? and a.pos=?',(key,i)).fetchone()
        if seq!=n+1 or not row or checksum(prev,kind,row)!=sha:raise ValueError('Broken chain')
        n+=1;prev=sha
    if n!=c.execute('select (select count(*) from predictions)+(select count(*) from outcomes)').fetchone()[0]:raise ValueError('Unsealed records')
    import condition_ledger
    secondary=condition_ledger.verify(c)
    return dict(n=n,head=prev,**({'conditions':secondary} if secondary and secondary['n'] else {}))
def valid(p,m,balls):
    try:
        q=p['probs']
        if not all(math.isfinite(x) and 0<=x<=1 for x in q.values()):return False
        if not math.isclose(sum(q[k] for k in ('0','1','2','3','4','6','other')),1):return False
        inn=p['innings']
        if m['target'] and not math.isclose(sum(inn[x] for x in ('win','tie','loss')),1):return False
        if inn['low']<sum(b['runs'] for b in balls):return False
        for bucket in [inn,p['over'],p['over']['total'],*p['increments'].values(),*p['checkpoints'].values(),p.get('next_over')]:
            if not bucket:continue
            d=bucket['distribution']
            if not math.isclose(sum(d.values()),1) or not all(0<=x<=1 for x in d.values()):return False
            if not math.isclose(sum(int(k)*v for k,v in d.items()),bucket['mean'],abs_tol=1e-8):return False
        return True
    except (ValueError,KeyError,TypeError):return False
if __name__=='__main__':
    import core
    with core.db() as c:
        c.execute('begin')
        print(verify(c))
