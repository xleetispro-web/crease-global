"""Laptop-only secondary indexes into existing private packets. No raw archive copy."""
from collections import Counter
from datetime import date
from functools import lru_cache
import archive29,core
from pulse_archive38 import REV
from pulse_profiles38 import summarize_rate

def update(db):
    if (core.DATA/'server35.flag').exists():raise ValueError('Training host only')
    db.executescript("""
    create table if not exists idx39(id text primary key, sha text, fmt text, division text, day text, available text, ground text, league text);
    create table if not exists who39(pid text, id text, primary key(pid,id)) without rowid;
    create index if not exists who_gid39 on who39(id);
    create index if not exists ground39 on idx39(ground,fmt,division,day);
    """)
    src=dict(db.execute("select id,sha from source join active using(id,sha) where reason='' and ver=?",(REV,)))
    old=dict(db.execute('select id,sha from idx39'))
    with db:
        for k,v in old.items():
            if src.get(k)!=v:
                db.execute('delete from who39 where id=?',(k,))
                db.execute('delete from idx39 where id=?',(k,))
        for k,h in src.items():
            if old.get(k)==h:continue
            p=archive29.unpack(db.execute('select packet from source where id=? and sha=? and ver=?',(k,h,REV)).fetchone()[0])
            if p['id']!=k or p['sha']!=h:raise ValueError('Source mismatch')
            db.execute('insert into idx39 values(?,?,?,?,?,?,?,?)',(k,h,p['fmt'],p['gender'],p['day'],max(p['available'],p['end']),p['venue'],p['competition']))
            db.executemany('insert into who39 values(?,?)',((i,k) for i in p['players']))
    return dict(indexed=len(src),updated=sum(old.get(k)!=v for k,v in src.items()),subjects=db.execute('select count(distinct pid) from who39').fetchone()[0])

class Index:
    def __init__(self,db):self.db=db
    @lru_cache(768)
    def packet(self,k,h):
        return archive29.unpack(self.db.execute('select packet from source where id=? and sha=? and ver=?',(k,h,REV)).fetchone()[0])
    def __call__(self,key):
        fmt,gender,day,omit,kind,pid=key
        if kind not in ('person','pair'):raise ValueError('Subject type')
        ids=[pid] if kind=='person' else list(pid)
        q=' intersect '.join('select id from who39 where pid=?' for _ in ids)
        rows=self.db.execute('select id,sha from idx39 where id in ('+q+') and fmt=? and division=? and day<? and available<? and id<>? order by day desc,id desc',(*ids,fmt,gender,day,day,omit))
        return [self.packet(*x) for x in rows]

def window(rows,pid,role,cut,ground):
    bat=role!='bowler'
    den,runs,outs=('balls','runs','outs') if bat else ('deliveries','conceded','taken')
    seq=[]
    for r in sorted(rows,key=lambda v:(v['day'],v['id']),reverse=True):
        if max(r['end'],r['available'],r['day'])>=cut:continue
        st=r['players'].get(pid,{})
        if not st.get(den) and not (bat and st.get('outs')):continue
        seq.append(dict(match=r['id'],day=r['day'],opponent=r['teams'][2-st['side']],venue=r['venue'],league=r['competition'],
            runs=st.get(runs,0),attempts=st.get(den,0),wickets=st.get(outs,0),legal=None if bat else st.get('legal'),revision=r['revision']))
    return windows(seq,cut,ground)

def windows(seq,cut,ground):
    def stat(items):
        n=sum(r['attempts'] for r in items);w=sum(r['wickets'] for r in items)
        return dict(games=len(items),attempts=n,runs=sum(r['runs'] for r in items),wickets=w,
                    interval=summarize_rate(w,n,.05,80)['interval'] if w<=n else None)
    return dict(lastFive=seq[:5],recent=stat(seq[:5]),year=stat([r for r in seq if r['day'][:4]==cut[:4]]),
                earlier=stat([r for r in seq if r['day'][:4]!=cut[:4]]),
                sameGround=stat([r for r in seq if r['venue']==ground]) if ground else None,
                groundDates=[r['day'] for r in seq if ground and r['venue']==ground],
                appearances=len(seq),layoffDays=(date.fromisoformat(cut)-date.fromisoformat(seq[0]['day'])).days if seq else None)

def vector(role,pair):
    # Missing exposures are explicit. Observed rates shrink to the older role prior.
    vals=[]
    for name in ('batter','bowler'):
        x=role.get(name)
        if not x:return None
        old=x['earlier']
        for k in ('recent','year','sameGround'):
            a=x[k] or {}
            n=a.get('attempts',0)
            vals.append(int(n>0))
            for metric,mu in [('wickets',.05),('runs',1.)]:
                base=(old[metric]+80*mu)/(old['attempts']+80)
                vals.append((a.get(metric,0)-n*base)/(n+80))
    return vals+pair['vector'] if pair else None

def compact(db,f,roster,vid=None):
    """Read already indexed per-game summaries only. No event scan on the RDP."""
    cut=f['date'];out={}
    if not f.get('gender') in ('male','female'):return out
    import world
    scope=world.division53(f)
    if not scope:return out
    has_revisions=bool(db.execute("select 1 from sqlite_master where name='revisions'").fetchone())
    for label,pid,side in list(roster.values())[:60]:
        query="""select s.*,g.date,g.venue,g.vid,g.competition,g.team1,g.team2 from stats s join games g using(id)
           where s.pid=? and g.format=? and g.gender=? and g.end<? and g.date<? and g.scope=? and g.reason=''
           and not exists (select 1 from revisions where revisions.id=g.id) order by g.date desc,g.id desc"""
        if not has_revisions:query=query.replace("and not exists (select 1 from revisions where revisions.id=g.id)","")
        items=db.execute(query,(pid,f['format'],f['gender'],cut,cut,scope)).fetchall()
        card=dict(label=label,team=side,source='Indexed match summaries, date-exclusive')
        for key,den,metric,w in [('bat','b','r','outs'),('bowl','attempts','conceded','wkts')]:
            seq=[dict(match=x['id'],day=x['date'],teams=[x['team1'],x['team2']],venue=x['vid'],league=x['competition'],
                      runs=x[metric],attempts=x[den],wickets=x[w]) for x in items if x[den] or x[w]]
            card[key]=windows(seq,cut,vid)
        out[pid]=card
    return out

def prior_sides(f,*,warm=False):
    """When the current XI is missing, show historical rosters, never an expected XI."""
    import world,major_history,intel38,quality_venues
    if f['format'] not in ('T20','ODI') or not all(f['teams']):return {}
    out={}
    choices=[f['gender']] if f.get('gender') in ('male','female') else ['male','female']
    with world.database() as db:
        clean=" and not exists(select 1 from revisions r where r.id=games.id)" if db.execute("select 1 from sqlite_master where name='revisions'").fetchone() else ""
        for gender in choices:
            m=dict(f,gender=gender);roster={};games=[]
            for t in f['teams']:
                label=major_history.archive_team(m,t)
                games0=world.scoped53(db,m,"(team1=? or team2=?) and reason=''"+clean,(label,label),4)
                for g in games0:
                    doc=world.raw(g['id'])
                    if doc['meta']['created']>=f['date']:continue
                    info=doc['info'];players=info.get('players',{}).get(label,[])
                    if not players:continue
                    people=info.get('registry',{}).get('people',{})
                    for name in players:
                        if people.get(name):roster[people[name]]=(name,people[name],t)
                    games.append(dict(id=g['id'],team=t,date=g['date'],league=g['competition']))
                    break
            ground=intel38.descriptive(m) or quality_venues.summary(m)
            if warm and gender==f.get('gender') and len(games)==2:
                import player54
                sides={t:[uid for uid,(_,_,team) in roster.items() if t==team] for t in f['teams']}
                player54.stage_pairs(m,sides,world.division53(m),ground.get('vid'),'prior')
            if games or ground.get('n'):
                out[gender]=dict(games=games,ground=ground.get('summary'),n=ground.get('n'),
                    players=compact(db,m,roster,ground.get('vid')),status='Earlier sides only. Selection unconfirmed.')
    return out

