"""Admit structured, owner-reviewed facts under the existing permanent-use scope. No source prose."""
import time,json
import memory37 as m
from memory37 import check
TOPICS=('injury','fitness','availability','playing XI','squad','batting order','pitch report','captain interview','expert')
def import_items(c,entries,permit,url):
    check(type(entries)is list and len(entries)<=500)
    cause=c.execute('select source,rights,until from permits where id=?',(permit,)).fetchone()
    check(cause and cause[0]in ('owner-original','open-licensed') and cause[2] is None)
    rights=json.loads(cause[1]);check(rights.get('train')is True and rights.get('retain')is True)
    count=0
    for item in entries:
        check(set(item)==set('game sha site topic player observed published reviewed confidence status'.split()))
        check(item['reviewed'] is True and item['topic']in TOPICS and item['status'] in ('reported','confirmed','opinion','withdrawn'))
        check(item['topic']!='expert' or item['status']in ('opinion','withdrawn'))
        check(type(item['confidence'])in (float,int) and 0<=item['confidence']<=1)
        obs,pub=item['observed'],item['published']
        check(all(type(v)in (int,float)for v in (obs,pub))and 0<obs<=pub<=time.time())
        game=item['game'];pid=item['player']
        check(type(game)is str and game.isnumeric())
        book=c.execute("select b.* from current37 a join books b on b.id=a.id where a.game=? and b.provider='Cricsheet'",(game,)).fetchone()
        check(book and book['site'] and item['sha']==book['sha'] and item['site']==book['site'])
        if pid is not None:check(type(pid)is str and c.execute("select 1 from people where pid=? and id=?",(pid,book['id'])).fetchone())
        if item['topic'] in TOPICS[:4]:check(pid)
        labels={k:item[k]for k in ('topic','confidence','status')}
        labels['conflicts']=item['status']=='withdrawn'
        count+=c.execute("""insert or ignore into facts(proof,kind,game,version,pid,site,day,observed,published,received,src,quality,permit,features)
         values(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",(m.ident([url,item]),'news',game,book['version'],pid,book['site'],book['day'],obs,pub,
               time.time(),url,'Reviewed classification, no model credit',permit,json.dumps(labels))).rowcount
    return count
