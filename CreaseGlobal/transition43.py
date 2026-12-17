"""Offline, read-only cutover rehearsal. No row values or identifiers leave RAM."""
import hashlib,math,sqlite3,struct,sys
from contextlib import closing
from pathlib import Path
TABLES=('beta_accounts','account40','unlocked40','orders40','orderprices41','verified40','refunds40',
        'beta_policy','portal40','blocks40','beta_events','edits40','logins40','beta_codes')
TYPES={'INTEGER':'bigint','TEXT':'text','REAL':'double precision','BLOB':'bytea'}
def ident(n):
    if not n.isascii() or not n.replace('_','').isalnum():raise ValueError('unexpected identifier')
    return '"'+n+'"'
def fingerprint(row):
    h=hashlib.sha256()
    for x in row:
        if x is None:b=b'N'
        elif type(x)is bytes:b=b'B'+x
        elif type(x)is int:b=b'I'+struct.pack('>q',x)
        elif type(x)is float and math.isfinite(x):b=b'R'+struct.pack('>d',x)
        elif type(x)is str and '\0'not in x:b=b'T'+x.encode()
        else:raise ValueError('nonportable column')
        h.update(struct.pack('>Q',len(b)));h.update(b)
    return h.digest()
def stage(src,dst,name):
    table=ident(name)
    desc=src.execute('pragma table_info('+table+')').fetchall()
    if not desc:raise ValueError('missing table')
    cols=[ident(d[1])+' '+TYPES[d[2].upper()]+(' not null' if d[3] else '')for d in desc]
    keys=[ident(d[1])for d in sorted(desc,key=lambda r:r[5])if d[5]]
    if keys:cols.append('primary key ('+', '.join(keys)+')')
    sql='create table '+table+' ('+', '.join(cols)+');'
    dst.execute(sql)
    query='select * from '+table
    # Preserve multiplicity even for log tables with no declared primary key.
    expected=[]
    for row in src.execute(query):
        expected.append(fingerprint(row))
        dst.execute('insert into '+table+' values ('+','.join('?'*len(row))+')',row)
    if sorted(expected)!=sorted(fingerprint(row)for row in dst.execute(query)):
        raise ValueError('staging content differs')
    return sql,len(expected)
def rehearse(path,ddl=False):
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True))as src,closing(sqlite3.connect(':memory:'))as dst:
        src.execute('pragma query_only=on');src.execute('begin')
        dst.execute('pragma temp_store=memory');dst.execute('begin')
        result=[stage(src,dst,n)for n in TABLES]
        for a,b in [('account40','id'),('unlocked40','account'),('orders40','account')]:
            if dst.execute('select 1 from '+a+' where '+b+' not in (select id from beta_accounts) limit 1').fetchone():
                raise ValueError('account reconciliation required')
        dst.rollback();src.rollback()
        if dst.execute('select name from sqlite_master').fetchone():raise RuntimeError('rollback failed')
    if ddl:print('BEGIN;\nCREATE SCHEMA crease_stage;\nSET LOCAL search_path=crease_stage;\n'+'\n'.join(r[0]for r in result)+'\nROLLBACK;')
    return len(result),sum(n for _,n in result)
if __name__=='__main__':
    if sys.argv[1:]not in (['--check'],['--ddl']):raise SystemExit('Use --check or --ddl')
    ddl=sys.argv[1]=='--ddl'
    result=rehearse(Path(__file__).parent/'private'/'crease.db',ddl)
    if not ddl:print('RAM copy verified and rolled back. Tables and rows:',*result)
