"""Run separately on a staging installation before replacing any index."""
import world, history, json,hashlib
from collections import Counter
def check():
    import make_data
    with make_data.database() as store:
        assert store.execute('pragma quick_check').fetchone()[0]=='ok'
        expected=store.execute('select count(*) from records').fetchone()[0]
    if (world.ROOT/'all_json.zip').is_file():
        with (world.ROOT/'all_json.zip').open('rb') as f:
            assert hashlib.file_digest(f,'sha256').hexdigest()==(world.ROOT/'source.sha256').read_text().split()[0]
    checked=Counter()
    errors=[]
    with world.database() as db:
        if world.library().exists():expected+=db.execute('select count(*) from additions').fetchone()[0]
        for g in db.execute('select * from games'):
            try:
                obj=world.raw(g['id'])
                assert len(obj['innings'])==len(json.loads(g['innings']))
                assert all('overs' in inn or inn.get('forfeited') for inn in obj['innings'])
                checked['forfeitures']+=sum(1 for inn in obj['innings'] if inn.get('forfeited'))
                assert obj['info']['gender']==g['gender']
                assert obj['info']['dates'][0]==g['date']
                assert g['attempts']==sum(len(o['deliveries']) for i in obj['innings'] for o in i.get('overs',[]))
                if not g['reason']:
                    parts=history.parse(obj,g['id'])
                    assert len(parts)==2
                    assert parts[0]['format']==g['format']
                    assert parts[1]['target']==json.loads(g['innings'])[0][1]+1
                    checked['replay']+=1
                checked['total']+=1
            except Exception as e:errors.append([g['id'],str(e)])
    print(checked,len(errors),errors[:10])
    assert not errors and checked['total']==expected
if __name__=='__main__':check()
