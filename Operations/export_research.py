"""Offline export of exact model blobs and numerical reports for an owner-reviewed private snapshot."""
import sqlite3,sys,json
from pathlib import Path
from contextlib import closing
sys.path.insert(0,str(Path(__file__).resolve().parent))
from model_archive import SOURCES,check,canonical,decode,screen,sha,write,PIN
def run(root,snap,output):
    check(sha((root/'FILES.sha256').read_bytes())==PIN)
    inventory=json.loads((snap/'inventory.json').read_bytes())
    check(sha((snap/'inventory.json').read_bytes())==snap.name and inventory['release']==PIN)
    refs={};scores={}
    for db,table,col,fields in SOURCES:
        if db in ('learning28','meta42'):continue
        with closing(sqlite3.connect((root/'private'/(db+'.db')).as_uri()+'?mode=ro',uri=True)) as c:
            c.execute('pragma trusted_schema=off');c.execute('begin')
            for row in c.execute(f'select {fields},{col} from {table} where {col} is not null'):
                blob=row[-1]
                check(isinstance(blob,bytes))
                codec,obj=decode(blob)
                raw=canonical(dict(metadata=dict(zip(fields.split(','),row[:-1])),codec=codec,parameters=obj))
                name='research/'+db+'/'+sha(raw)+'.json.gz'
                check(name in inventory['files'])
                check(sha((snap/name).read_bytes())==inventory['files'][name])
                check(canonical(decode((snap/name).read_bytes())[1])==raw)
                check(codec in ('zlib','gzip','json'))
                # Reject concatenated or trailing content in stored compressed streams.
                if codec!='json':
                    import zlib
                    parser=zlib.decompressobj(31 if codec=='gzip' else 15)
                    expanded=parser.decompress(blob)
                    check(parser.eof and not parser.unused_data and not parser.unconsumed_tail)
                else:expanded=blob
                screen(expanded)
                if db=='research34':check(row[1]==sha(blob))
                refs[name]=sha(blob)
                write(output/'blobs'/(sha(blob)+'.model'),blob)
            if db=='research34':
                for g,s in c.execute('select g,summary from selected join results using(g,ver)'):
                    o=json.loads(s)
                    scores[g]={k:o[k]for k in ('trained','test','metrics','split','support','weights')}
    for name,data in [('blobs.json',refs),('historical-validation.json',scores)]:
        raw=canonical(data);screen(raw);write(output/name,raw)
    print('Byte-exact model rows',len(refs),'historical reports',len(scores))
if __name__=='__main__':run(*(Path(a) for a in sys.argv[1:]))
