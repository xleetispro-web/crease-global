"""CREASE Play v1. Sidecar ledger, never opens a professional data table."""
import contextlib,sqlite3,time,json,secrets,re,threading,os,unicodedata
from pathlib import Path
from playrules import Problem,require,valid,uid,digest,enc,num,choice,rules,initial,replay,revise,event,EDITS
FLAGS=['play_enabled']+['play_'+k+'_enabled' for k in 'create scoring import chat tournament exports voice'.split()]
SCHEMA="""
CREATE TABLE IF NOT EXISTS options(k TEXT PRIMARY KEY,v INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS people(u TEXT PRIMARY KEY,account TEXT UNIQUE,adult INTEGER,blocked INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS objects(id TEXT PRIMARY KEY,uuid TEXT UNIQUE,kind TEXT,name TEXT,owner TEXT,public INTEGER,d TEXT,created INTEGER);
CREATE INDEX IF NOT EXISTS discover ON objects(kind,public,created DESC);
CREATE INDEX IF NOT EXISTS mine ON objects(owner,kind);
CREATE TABLE IF NOT EXISTS games(id TEXT PRIMARY KEY,rev INTEGER,status TEXT,start INTEGER,ground TEXT,until INTEGER,
 epoch INTEGER DEFAULT 0,writer TEXT,session TEXT,lease INTEGER DEFAULT 0,state TEXT,events TEXT,undo TEXT,redo TEXT);
CREATE INDEX IF NOT EXISTS calendar ON games(ground,until,start);
CREATE TABLE IF NOT EXISTS ledger(id TEXT,rev INTEGER,cmd TEXT,actor TEXT,role TEXT,epoch INTEGER,stamp REAL,reason TEXT,
 operation TEXT,signature TEXT,delta TEXT,hash TEXT,PRIMARY KEY(id,rev),UNIQUE(id,cmd));
CREATE TABLE IF NOT EXISTS checkpoints(id TEXT,rev INTEGER,state TEXT,events TEXT,PRIMARY KEY(id,rev));
CREATE TABLE IF NOT EXISTS roles(id TEXT,u TEXT,role TEXT,PRIMARY KEY(id,u));
CREATE TABLE IF NOT EXISTS tickets(hash TEXT PRIMARY KEY,ref TEXT UNIQUE,id TEXT,u TEXT,role TEXT,expires INTEGER,status TEXT);
CREATE TABLE IF NOT EXISTS roster(id TEXT,u TEXT,player TEXT,joined INTEGER,left_at INTEGER);
CREATE UNIQUE INDEX IF NOT EXISTS active_member ON roster(id,u) WHERE left_at IS NULL;
CREATE TABLE IF NOT EXISTS audit(seq INTEGER PRIMARY KEY,stamp REAL,actor TEXT,action TEXT,id TEXT,reason TEXT);
CREATE TABLE IF NOT EXISTS outbox(n INTEGER PRIMARY KEY,id TEXT,rev INTEGER,at REAL,UNIQUE(id,rev));
CREATE TABLE IF NOT EXISTS submissions(id TEXT PRIMARY KEY,kind TEXT,actor TEXT,target TEXT,status TEXT,stamp REAL,d TEXT);
CREATE INDEX IF NOT EXISTS pending ON submissions(status,stamp);
CREATE TABLE IF NOT EXISTS external(source TEXT,game TEXT,player TEXT,team TEXT,ref TEXT,stats TEXT,PRIMARY KEY(source,game,player));
CREATE TABLE IF NOT EXISTS mail(seq INTEGER PRIMARY KEY,room TEXT,sender TEXT,body TEXT,at REAL);
CREATE INDEX IF NOT EXISTS messages ON mail(room,seq);
CREATE TABLE IF NOT EXISTS prefs(u TEXT,room TEXT,muted INTEGER DEFAULT 0,seen INTEGER DEFAULT 0,PRIMARY KEY(u,room));
CREATE TABLE IF NOT EXISTS blocks(u TEXT,other TEXT,PRIMARY KEY(u,other));
CREATE TABLE IF NOT EXISTS verified(id TEXT,subject TEXT,rev INTEGER,d TEXT,PRIMARY KEY(id,subject));
CREATE INDEX IF NOT EXISTS records ON verified(subject,id);
CREATE TABLE IF NOT EXISTS limiter(k TEXT PRIMARY KEY,n INTEGER,until INTEGER);
CREATE TABLE IF NOT EXISTS draft(u TEXT PRIMARY KEY,d TEXT);
CREATE TABLE IF NOT EXISTS aliases(old TEXT PRIMARY KEY,new TEXT);
CREATE TABLE IF NOT EXISTS requests(actor TEXT,k TEXT,signature TEXT,result TEXT,PRIMARY KEY(actor,k));
PRAGMA user_version=1;
"""
init_lock=threading.Lock()
def connect(path):
    c=sqlite3.connect(path,timeout=2,isolation_level=None)
    c.row_factory=sqlite3.Row
    try:
        if c.execute('pragma user_version').fetchone()[0]!=1:
            with init_lock:
                valid(c.execute('pragma user_version').fetchone()[0] in (0,1),'Unsupported Play database')
                c.execute('pragma journal_mode=wal')
                c.executescript('BEGIN IMMEDIATE;\n'+SCHEMA+''.join(
                    f"CREATE TRIGGER IF NOT EXISTS lock_{t}_{a} BEFORE {a} ON {t} BEGIN SELECT raise(abort,'Immutable'); END;"
                    for t in ('audit','ledger','checkpoints') for a in ('update','delete'))+'COMMIT;')
        return c
    except BaseException:c.close();raise

def backup(src,dest):
    # Call from the private maintenance process with writes quiesced.
    valid(Path(src).is_file() and not Path(dest).exists())
    with contextlib.closing(connect(src)) as a,contextlib.closing(sqlite3.connect(dest)) as b:
        a.backup(b)
        valid(b.execute('pragma integrity_check').fetchone()[0]=='ok')
        return b.execute('select count(*) from ledger').fetchone()[0]
def clean(v,n=60,minimum=1):
    valid(type(v)==str and minimum<=len(v.strip())<=n and not any(unicodedata.category(ch) in ('Cc','Cs','Cf') for ch in v),'Check the text and length')
    return v.strip()
def public_name(v):
    v=clean(v,52)
    valid(not re.search(r'@|https?:|[<>{}]|(?:\d[\s().+-]*){7}',v,re.I),'Use a cricket name without contact information')
    return v
def check_id(v):
    valid(type(v)==str and bool(re.fullmatch('[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}',v)),'Missing request ID')
    return v
def flag(k):return 'play_'+k+'_enabled'
def rawflags(c):return dict(dict.fromkeys(FLAGS,False),**{k:bool(v) for k,v in c.execute('select k,v from options')})
def enabled(path):
    if not Path(path).exists():return False
    try:
        with contextlib.closing(sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro',uri=True,timeout=.05)) as c:
            return bool(c.execute("select 1 from options where k='play_enabled' and v=1").fetchone())
    except sqlite3.Error:return False
# Link visibility only. All routes, streams and commands consult live state.
_nav=(None,0,False)
_nav_lock=threading.Lock()
def show_link(path):
    global _nav
    with _nav_lock:
        name,until,result=_nav
        if name!=path or time.monotonic()>=until:
            result=enabled(path)
            _nav=(path,time.monotonic()+1.0,result)
        return result
def code(kind):return 'CR-'+kind+'-'+str(secrets.randbelow(90000000)+10000000)
def load(x):return json.loads(x)
class Play:
    def __init__(self,c,account='',session='',owner=False,step=False,now=None):
        self.c=c;self.account=account;self.session=session;self.owner=owner;self.step=step
        self.now=int(time.time()) if now is None else now
        r=self.one('select * from people where account=?',account) if account else None
        self.u='owner' if owner else r['u'] if r else ''
        self.adult=bool(r and r['adult'])
        self.blocked=bool(r and r['blocked'])
        self.flags=rawflags(c)
    def sql(self,q,*args):return self.c.execute(q,args)
    def one(self,q,*args):return self.sql(q,*args).fetchone()
    def gate(self,k):
        require(self.flags.get(flag(k)),k.capitalize()+' is turned off',403)
    def audit(self,action,i,reason=''):
        self.sql('insert into audit(stamp,actor,action,id,reason) values(?,?,?,?,?)',time.time(),self.u,action,i,reason)
    def obj(self,i,kind=None):
        r=self.one('select * from objects where id=?',i)
        require(r and (not kind or r['kind']==kind),'Record unavailable',404)
        return dict(r,d=load(r['d']))
    def make(self,k,name,d,public=False,owner=None):
        i=code(k)
        self.sql('insert into objects values(?,?,?,?,?,?,?,?)',i,uid(),k,public_name(name),self.u if owner is None else owner,int(public),enc(d),self.now)
        return i
    def role(self,i):
        r=self.one('select role from roles where id=? and u=?',i,self.u)
        return r[0] if r else ''
    def access(self,o):
        return bool(o['public'] or self.owner or self.u and (o['owner']==self.u or self.role(o['id'])))
    def user(self,u,adult=False):
        v=self.one('select adult from people where u=? and blocked=0',u)
        valid(v and (not adult or v[0]),'Verified eligible Play ID required')
    def ask(self,k,target,d):
        ref=uid()
        self.sql('insert into submissions values(?,?,?,?,?,?,?)',ref,k,self.u,target,'waiting',time.time(),enc(d))
        return dict(ref=ref,status='waiting')
    def create_team(self,q,captain=False):
        if captain:require(self.adult)
        i=self.make('T',q['name'],dict(status='captain' if captain else 'provisional'),captain and q.get('public') is True)
        if captain:
            self.sql("insert into roles values(?,?,'captain')",i,self.u)
            self.sql('insert into roster values(?,?,?,?,null)',i,self.u,q.get('player') or '',self.now)
        return i
    def fixture(self,q,challenge=None):
        self.gate('create')
        r=rules(q['rules'])
        vis=choice(q['visibility'],['public','private','unlisted'])
        valid(vis!='public' or q.get('consent') is True,'Confirm roster display permission')
        when=num(q['start'],self.now-900,self.now+2*365*86400)
        zone=clean(q['zone'],48)
        from zoneinfo import ZoneInfo,ZoneInfoNotFoundError
        try:ZoneInfo(zone)
        except ZoneInfoNotFoundError:valid(zone in ('UTC','Asia/Kolkata'),'Unknown time zone')
        until=when+num(q.get('minutes',180),15,1440)*60
        g=q.get('ground','')
        if str(g).startswith('CR-G-'):
            ground=self.obj(g,'G');valid(ground['public'],'Choose an approved ground')
        else:
            name=public_name(g)
            existing=self.one("select id from objects where kind='G' and name=? collate nocase",name)
            if existing:g=existing[0]
            else:
                g=self.make('G',name,dict(city=public_name(q.get('city','Local'))))
                self.ask('ground',g,{})
        clash=self.one("select id from games where ground=? and until>? and start<? and status not in ('locked','complete')",g,when,until)
        require(not clash or q.get('overlap') is True,'Ground already booked. Confirm a separate pitch.',409,clash=True)
        sides=q['teams'];valid(type(sides)==list and len(sides)==2)
        teams=[];squads=[];names={};clubs=[];bench=[];skills={}
        for side in sides:
            team=side.get('id') or self.create_team(side)
            o=self.obj(team,'T')
            require(self.access(o) and (o['owner']==self.u or challenge and team in challenge),'Captain approval required')
            teams.append(team);clubs.append(o['name']);roster=side['players']
            valid(isinstance(roster,list) and r['size']<=len(roster)<=r['size']+5,'Check playing squad size')
            ids=[]
            for item in roster:
                name=item['name'] if isinstance(item,dict) else item
                if name.startswith('CR-P-'):
                    p=self.obj(name,'P')
                    require(self.access(p) and (p['owner']==self.u or p['public'] and self.one('select 1 from roster where id=? and player=? and left_at is null',team,name)))
                    pid=name;name=p['name']
                else:
                    name=public_name(name)
                    pid=self.make('P',name,dict(status='provisional',team=team),vis=='public',owner='')
                valid(pid not in names,'Player already selected')
                skills[pid]=choice(item.get('role','player') if isinstance(item,dict) else 'player',['player','keeper','captain','batter','bowler','all-rounder'])
                names[pid]=name;ids.append(pid)
            valid(len(set(names[x].casefold() for x in ids))==len(ids),'Use distinct roster names')
            squads.append(ids[:r['size']]);bench.append(ids[r['size']:])
        valid(teams[0]!=teams[1] and clubs[0].casefold()!=clubs[1].casefold(),'Choose two distinct sides')
        m=dict(rules=r,version=1,teams=teams,squads=squads,bench=bench,roles=skills,names=names,clubs=clubs,
            visibility=vis,ground=g,zone=zone,start=when,until=until,format=choice(q['format'],['tennis','leather','box','gully','custom']))
        i=self.make('M',' vs '.join(n[:22] for n in clubs),m,vis=='public')
        self.sql("insert into games(id,rev,status,start,ground,until,state,events) values(?,0,'scheduled',?,?,?,?,'[]')",i,when,g,until,enc(initial()))
        self.sql("insert into roles values(?,?,'organizer')",i,self.u)
        self.audit('created',i)
        return dict(id=i,url='/play/matches/'+i,organizer='/play/manage/'+i)
    def game(self,i):
        o=self.obj(i,'M')
        role=self.role(i)
        require(self.access(o),'Match unavailable',404)
        return o,self.one('select * from games where id=?',i),role
    def snap(self,i,compact=False):
        o,g,role=self.game(i)
        st=load(g['state'])
        data=dict(id=i,name=o['name'],status=g['status'],rev=g['rev'],state=st,role=role,epoch=g['epoch'],
          mine=bool(self.u and g['writer']==self.u and self.session==g['session'] and self.now<g['lease']),
          occupied=g['lease']>self.now,updated=self.now)
        if compact:return data
        ground=self.obj(o['d']['ground'],'G')
        data.update(match=o['d'],venue=ground['name'] if ground['public'] or role=='organizer' else 'Venue under review',
            events=[z for z in load(g['events']) if role or z['type']=='ball'])
        if role=='organizer' or self.owner:
            data['roles']=[list(r) for r in self.sql('select u,role from roles where id=?',i)]
            data['invites']=[list(r) for r in self.sql('select ref,u,role,status,expires from tickets where id=? order by expires desc limit 30',i)]
        return data

    def invalidate(self,i):
        self.sql('update games set epoch=epoch+1,writer=null,session=null,lease=0 where id=?',i)
    def invite(self,i,q,role,g):
        require(role=='organizer' and g['status']!='locked')
        target=q['user'];self.user(target,True);valid(self.u!=target)
        self.sql("update tickets set status='revoked' where id=? and u=? and status='waiting'",i,target)
        if self.role_for(i,target):
            self.sql('delete from roles where id=? and u=?',i,target)
            if g['writer']==target:self.invalidate(i)
        if q.get('revoke') is True:
            self.audit('revoke',i,target);return dict(revoked=True)
        kind=choice(q['role'],['umpire','scorer','viewer'])
        token=secrets.token_urlsafe(32)
        ref=uid()
        self.sql("insert into tickets values(?,?,?,?,?,?,'waiting')",digest(token),ref,i,target,kind,self.now+num(q.get('hours',24),1,72)*3600)
        self.audit('invited',i,ref)
        return dict(invite='/play/redeem#'+token,ref=ref)
    def role_for(self,i,u):
        return self.one('select 1 from roles where id=? and u=?',i,u)
    def redeem(self,q):
        secret=clean(q['token'],43,43)
        r=self.one("update tickets set status='used' where hash=? and u=? and expires>? and status='waiting' returning id,role",digest(secret),self.u,self.now)
        require(r,'Invite unavailable',403)
        require(self.one("select 1 from games where id=? and status!='locked'",r[0]))
        self.sql('insert into roles values(?,?,?)',r[0],self.u,r[1])
        self.audit('accepted',r[0],r[1]);return dict(id=r[0])
    def authority(self,i,q,g,role):
        self.gate('scoring')
        require(g['status']!='locked','Verified score is locked',409)
        op=q['op']
        if op=='handover':
            require(role=='organizer' or self.owner and self.step)
            target=q['user']
            valid(self.one("select 1 from roles where id=? and u=? and role in ('scorer','organizer','umpire')",i,target))
            self.invalidate(i)
            self.sql('update games set writer=?,lease=? where id=?',target,self.now+45,i)
            self.audit('handover',i,clean(q['reason'],160,4));return self.snap(i,True)
        require(role in ('scorer','organizer','umpire'))
        if op=='release':
            require(role=='organizer' or self.u==g['writer'] and g['session']==self.session)
            self.invalidate(i);self.audit('released',i);return self.snap(i,True)
        mine=g['writer']==self.u and (not g['session'] or g['session']==self.session)
        if op=='heartbeat':
            require(mine and g['epoch']==q['epoch'] and g['lease']>self.now,'Lease expired',409)
        else:
            require(mine or g['lease']<=self.now,'Another scorer is writing',409)
            require(role!='umpire' or mine,'Request handover from organizer')
        self.sql('update games set writer=?,session=?,lease=?,epoch=epoch+? where id=?',self.u,self.session,self.now+45,int(not mine or g['lease']<=self.now),i)
        if op=='acquire':self.audit('acquire',i)
        return self.snap(i,True)
    def project(self,i,m,s,rev):
        by={k:dict(played=1,won=int(s['winner']==j),runs=0,balls=0,wickets=0) for j,k in enumerate(m['teams'])}
        for inn in s['innings'][:2]:
            team=m['teams'][inn['team']]
            by[team].update(runs=inn['runs'],balls=inn['legal'],wickets=inn['wickets'])
            for k,v in inn['bat'].items():
                if v['status'] not in ('yet to bat','absent'):
                    by.setdefault(k,dict(played=1)).update(runs=v['runs'],balls=v['balls'],fours=v['fours'],sixes=v['sixes'])
            for k,v in inn['bowl'].items():
                by.setdefault(k,dict(played=1)).update(wickets=v['wickets'],conceded=v['runs'],deliveries=v['balls'])
        self.c.executemany('insert into verified values(?,?,?,?)',[(i,k,rev,enc(v)) for k,v in by.items()])
    def command(self,i,q,m,g,role):
        self.gate('scoring')
        op=choice(q['op'],['preview','commit','verify','reopen'])
        privileged=self.owner and self.step
        require(role in ('organizer','scorer','umpire') or privileged)
        key=check_id(q['key'])
        sig=digest(enc({k:v for k,v in q.items() if k!='previewHash'}))
        prior=self.one('select actor,signature,rev from ledger where id=? and cmd=?',i,key)
        if prior:
            require(prior[0]==self.u and sig==prior[1],'Command ID reused',409)
            return dict(self.snap(i,True),duplicate=prior[2])
        verify=op in ('verify','reopen')
        require((g['status']=='locked')==(op=='reopen'),'Check score lock',409)
        if verify:require(role in ('organizer','umpire') or privileged)
        elif not privileged:
            if not (g['writer']==self.u and g['session']==self.session and g['lease']>self.now and g['epoch']==q['epoch']):
                raise Problem('Writer changed',409,snapshot=self.snap(i,True))
        if g['rev']!=q['rev']:raise Problem('Refresh before editing',409,snapshot=self.snap(i,True))
        rev=g['rev']+1
        events=load(g['events']);before=load(g['state'])
        reason=clean(q.get('reason',''),160,0)
        t=op if verify else q['type'];d=q.get('data',{})
        valid(isinstance(d,dict))
        delta={};undo=g['undo'];redo=g['redo']
        if verify:
            valid(op=='reopen' or before['result'],'Finish play before verification')
            state=before
        elif t in EDITS:
            if t in ('undo','redo'):
                snap=undo if t=='undo' else redo
                valid(snap,'No '+t+' available')
                events=load(snap)
            else:revise(m,events,t,d)
            state=replay(m,events)
            old={x['id']:x for x in load(g['events'])};new={x['id']:x for x in events}
            delta=dict(removed=[k for k in old if k not in new],rows=[[n,x] for n,x in enumerate(events) if old.get(x['id'])!=x])
        else:
            entry=event(t,d);events.append(entry);delta=dict(append=entry)
            state=replay(m,[entry],load(g['state']))
        valid(len(events)<=1800,'Match event limit reached')
        status='locked' if op=='verify' else 'complete' if state['result'] else 'paused' if state.get('paused') else 'live' if state['innings'] else 'scheduled'
        review=t in EDITS or t in ('adjust','end','abandon','retire','sub','absent')
        # IDs generated by the server may differ between preview and commit.
        expected=digest(enc([i,g['rev'],t,d,state]))
        if op=='preview':return dict(state=state,before=before,previewHash=expected,status=status)
        if review:require(q.get('previewHash')==expected,'Review corrections first',409)
        if review or verify or privileged:valid(len(reason)>=4,'Record a reason')
        if not verify:
            if t=='undo':undo=None;redo=g['events']
            else:undo=g['events'];redo=None
        self.sql('insert into ledger values(?,?,?,?,?,?,?,?,?,?,?,?)',i,rev,key,self.u,role or 'owner',g['epoch'],time.time(),reason,t,sig,
            enc(dict(schema=1,rules=1,**delta)),digest(enc(state)))
        self.sql('update games set rev=?,status=?,events=?,state=?,undo=?,redo=? where id=?',rev,status,enc(events),enc(state),undo,redo,i)
        if verify or rev%30==0:self.sql('insert into checkpoints values(?,?,?,?)',i,rev,enc(state),enc(events))
        if verify:
            self.invalidate(i)
            self.sql('delete from verified where id=?',i)
            if op=='verify':
                self.project(i,m,state,rev)
                self.sql("update tickets set status='revoked' where id=? and status='waiting'",i)
        self.audit(t,i,reason)
        self.sql('insert into outbox(id,rev,at) values(?,?,?)',i,rev,time.time())
        return self.snap(i,True)
    def history(self,i):
        state=initial();ev=[];count=0
        m=self.obj(i,'M')['d']
        for row in self.sql('select * from ledger where id=? order by rev',i):
            d=load(row['delta']);count+=1
            valid(row['rev']==count,'Ledger gap')
            if 'append' in d:
                ev.append(d['append'])
                replay(m,[ev[-1]],state)
            elif 'rows' in d:
                ev=[x for x in ev if x['id'] not in d['removed']]
                for n,x in d['rows']:
                    if n<len(ev) and ev[n]['id']==x['id']:ev[n]=x
                    else:ev.insert(n,x)
                state=replay(m,ev)
            valid(digest(enc(state))==row['hash'],'Replay mismatch')
        g=self.one('select * from games where id=?',i)
        valid(count==g['rev'] and ev==load(g['events']) and state==load(g['state']),'Projection mismatch')
        return dict(revision=count,consistent=True)

    def request(self,op,q):
        i=q.get('id','')
        if op=='profile':
            self.gate('create')
            require(not self.one("select id from objects where owner=? and kind='P'",self.u),'Existing player profile',409)
            valid(q.get('consent') is True)
            return dict(id=self.make('P',q['name'],dict(role=choice(q['role'],['batter','bowler','all-rounder','keeper']),status='self'),q.get('public') is True and self.adult))
        if op=='team':
            self.gate('create')
            if q.get('player'):require(self.obj(q['player'],'P')['owner']==self.u)
            return dict(id=self.create_team(q,True))
        if op=='join':
            o=self.obj(i,'T');require(o['public'] and o['owner']!=self.u and self.obj(q['player'],'P')['owner']==self.u)
            return self.ask(op,i,dict(player=q['player']))
        if op in ('transfer','inviteMember','remove','leave','challenge'):
            o=self.obj(i,'T')
            require(self.role(i)=='captain' or op=='leave' and self.role(i)=='member')
            if op=='challenge':
                other=self.obj(q['other'],'T')
                require(other['public'] and other['owner']!=self.u and self.role_for(other['id'],other['owner']))
                valid([x.get('id') for x in q['fixture']['teams']]==[i,q['other']])
                return self.ask(op,q['other'],dict(team=i,fixture=q['fixture']))
            u=self.u if op=='leave' else q['user'];self.user(u,True)
            valid(u!=o['owner'])
            if op=='inviteMember':
                require(not self.role_for(i,u))
                return self.ask(op,u,dict(team=i))
            require(self.role_for(i,u))
            if op=='transfer':return self.ask(op,u,dict(team=i))
            self.sql('update roster set left_at=? where id=? and u=? and left_at is null',self.now,i,u)
            self.sql('delete from roles where id=? and u=?',i,u)
            self.audit(op,i,u);return dict(ok=True)
        if op=='dm':
            self.gate('chat');self.user(i,True)
            require(self.can_contact(i) and not self.one("select 1 from submissions where kind='dm' and status in ('approved','waiting') and ((actor=? and target=?) or (actor=? and target=?))",i,self.u,self.u,i))
            return self.ask('dm',i,{})
        if op in ('claim','correct','delete','report'):
            if op=='claim':require(self.obj(i,'P')['d']['status']=='provisional')
            if op=='report' and q.get('message'):
                r=self.one('select room,body,sender from mail where seq=?',q['message'])
                require(r);self.room(r['room'])
                return self.ask(op,r['sender'],dict(body=r['body'],reason=clean(q['reason'],250,4)))
            return self.ask(op,clean(i),dict(reason=clean(q['reason'],250,4)))
        if op=='import':
            self.gate('import');o=self.obj(i)
            require(o['kind']=='P' and o['owner']==self.u or self.role(i)=='captain')
            data=q['rows'];proof=clean(q['proof'],200,8)
            valid(q.get('consent') is True and type(data)==list and 0<len(data)<=100,'Provide permission and 1–100 structured rows')
            rows=[];seen=set()
            for z in data:
                player=self.obj(z['player'],'P');team=self.obj(z['team'],'T')
                require(i in (player['id'],team['id']))
                valid(self.one('select 1 from roster where id=? and player=?',team['id'],player['id']),'Check team and player identity')
                source=clean(z['source']).casefold();game=clean(z['game']).casefold()
                valid(re.fullmatch('[a-z0-9_.-]+',source) and re.fullmatch('[a-z0-9_.-]+',game) and not game.startswith('cr-') and source!='crease')
                k=(source,game,z['player'])
                valid(k not in seen and not self.one('select 1 from external where source=? and game=? and player=?',*k),'Duplicate verified row')
                seen.add(k)
                rows.append(dict(source=source,game=game,team=team['id'],player=player['id'],runs=num(z['runs'],0,2000),balls=num(z['balls'],0,2000),wickets=num(z['wickets'],0,15)))
            return self.ask(op,i,dict(proof=proof,rows=rows))
        raise Problem('Unknown action')
    def decide(self,q):
        r=self.one('select * from submissions where id=?',q['ref'])
        require(r)
        k,u,i,ref,d=r['kind'],r['actor'],r['target'],r['id'],load(r['d'])
        if k in ('join','challenge'):require(self.role(i)=='captain')
        elif k in ('transfer','inviteMember','dm'):require(self.u==i)
        else:require(self.owner and self.step)
        if q.get('withdraw') is True:
            require(k=='import' and r['status']=='approved')
            self.sql('delete from external where ref=?',ref);status='withdrawn'
        else:
            require(r['status']=='waiting','Already reviewed',409)
            status=choice(q['status'],['approved','rejected'])
        result={}
        if status=='approved':
            self.user(u)
            if k in ('inviteMember','join'):
                team=d.get('team',i);member=u if k=='join' else i
                if k=='inviteMember':
                    require(self.obj(team)['owner']==u)
                    require(self.obj(q['player'],'P')['owner']==member)
                valid(not self.role_for(team,member))
                self.sql("insert into roles values(?,?,'member')",team,member)
                self.sql('insert into roster values(?,?,?,?,null)',team,member,d.get('player') or q['player'],self.now)
            if k=='transfer':
                team=d['team']
                require(self.obj(team)['owner']==u and self.role(team)=='member')
                self.sql("update roles set role=case when u=? then 'captain' else 'member' end where id=? and u in (?,?)",i,team,i,u)
                self.sql('update objects set owner=? where id=?',i,team)
            if k=='challenge':
                require(self.obj(d['team'])['owner']==u)
                result=self.fixture(d['fixture'],[i,d['team']])
            if k=='ground':self.sql("update objects set public=1 where id=? and kind='G'",i)
            if k=='claim':
                require(self.obj(i,'P')['d']['status']=='provisional')
                self.sql("update objects set owner=?,d=? where id=?",u,enc(dict(status='verified')),i)
            if k=='import':
                self.gate('import')
                require(self.obj(i)['owner']==u)
                for z in d['rows']:
                    require(not self.one('select 1 from external where source=? and game=? and player=?',z['source'],z['game'],z['player']),'External record overlaps',409)
                    self.sql('insert into external values(?,?,?,?,?,?)',z['source'],z['game'],z['player'],z['team'],ref,enc({a:z[a] for a in ('runs','balls','wickets')}))
            if k=='dm':self.gate('chat');require(self.can_contact(u))
            if k=='delete':
                self.sql('update objects set public=0 where owner=?',u)
                self.sql('update people set blocked=1 where u=?',u)
        self.sql('update submissions set status=? where id=?',status,ref)
        self.audit(status,ref,clean(q.get('reason',''),200,4 if self.owner else 0))
        return dict(result,status=status)
    def can_contact(self,v):
        return self.u!=v and self.adult and not self.one('select 1 from blocks where (u=? and other=?) or (u=? and other=?)',v,self.u,self.u,v)
    def room(self,r):
        self.gate('chat')
        require(self.adult and not self.owner and not self.blocked)
        if r.startswith('CR-T-'):
            require(self.role(r) in ('captain','member'));return
        row=self.one("select actor,target from submissions where id=? and kind='dm' and status='approved'",r)
        require(row and self.u in tuple(row))
        other=row[0] if row[1]==self.u else row[1]
        self.user(other,True);require(self.can_contact(other))
    def messages(self,r):
        self.room(r)
        prefs=self.one('select * from prefs where u=? and room=?',self.u,r)
        rows=[dict(v) for v in self.sql("""select seq,sender,body,at from mail m where room=? and not exists
            (select 1 from blocks where (u=? and other=m.sender) or (other=? and u=m.sender)) order by seq desc limit 80""",r,self.u,self.u)]
        seen=prefs['seen'] if prefs else 0
        return dict(items=rows[::-1],muted=bool(prefs and prefs['muted']),unread=sum(z['seq']>seen and z['sender']!=self.u for z in rows))
    def chat(self,q):
        op=q['op'];r=q['id'];self.gate('chat')
        if op in ('block','unblock'):
            self.user(r)
            if op=='block':self.sql('insert or ignore into blocks values(?,?)',self.u,r)
            else:self.sql('delete from blocks where u=? and other=?',self.u,r)
            return dict(ok=True)
        self.room(r)
        if op=='send':
            msg=clean(q['body'],600)
            valid(not re.search(r'https?://|www\.|data:|[<>]',msg,re.I) and 'attachment' not in q,'Only plain text is supported')
            require(not self.one('select 1 from mail where room=? and sender=? and body=? and at>?',r,self.u,msg,self.now-30),'Repeated message',429)
            self.sql('insert into mail(room,sender,body,at) values(?,?,?,?)',r,self.u,msg,time.time())
        else:
            self.sql('insert or ignore into prefs(u,room) values(?,?)',self.u,r)
            if op=='mute':self.sql('update prefs set muted=? where u=? and room=?',int(q.get('on') is True),self.u,r)
            if op=='read':self.sql('update prefs set seen=max(seen,?) where u=? and room=?',num(q['seen'],0,2**53-1),self.u,r)
        return self.messages(r)
    def tournament(self,q):
        self.gate('tournament')
        teams=q['teams'];valid(isinstance(teams,list) and 2<=len(teams)<=16 and len(set(teams))==len(teams))
        names=[]
        for k in teams:
            o=self.obj(k,'T');require(o['public'] or o['owner']==self.u and q.get('public') is not True)
            names.append(o['name'])
        matches=q.get('matches',[])
        valid(type(matches)==list and len(matches)<=120 and len(set(matches))==len(matches))
        for i in matches:
            o=self.obj(i,'M')
            require(o['owner']==self.u and set(o['d']['teams'])<=set(teams) and (o['public'] or q.get('public') is not True))
        d=dict(teams=teams,names=names,matches=matches,fixtures=[[a,b] for j,a in enumerate(teams) for b in teams[j+1:]])
        return dict(id=self.make('L',q['name'],d,q.get('public') is True))
    def points(self,d):
        rows={k:dict(team=k,name=n,points=0,played=0,won=0,forRuns=0,against=0,balls=0,bowled=0) for k,n in zip(d['teams'],d['names'])}
        for i in d['matches']:
            o,g,_=self.game(i)
            if g['status']!='locked':continue
            s=load(g['state']);m=o['d']
            for j,k in enumerate(m['teams']):
                z=rows[k];win=s['winner']==j
                z['played']+=1;z['points']+=2 if win else int(s['winner'] is None);z['won']+=int(win)
                if s['result']=='No result' or any(v.get('adjusted') for v in s['innings']):continue
                for v in s['innings'][:2]:
                    own=j==v['team']
                    z['forRuns' if own else 'against']+=v['runs']
                    z['balls' if own else 'bowled']+=(v['limit'] if v.get('reason')=='All out' else v['legal'])*6/m['rules']['balls']
        for z in rows.values():
            z['nrr']=round(6*(z['forRuns']/z['balls']-z['against']/z['bowled']),3) if z['balls'] and z['bowled'] else None
        return sorted(rows.values(),key=lambda v:(v['points'],v['nrr'] if v['nrr']!=None else -999),reverse=True)

    def record(self,i):
        o=self.obj(i)
        require(self.access(o),'Record unavailable',404)
        d=dict(id=i,name=o['name'],kind=o['kind'],mine=o['owner']==self.u,role=self.role(i))
        if o['kind']=='M':return self.snap(i)
        if o['kind']=='L':return dict(d,**o['d'],points=self.points(o['d']))
        if o['kind']=='G':return dict(d,city=o['d']['city'])
        if o['kind']=='T' and d['role']:
            d['roster']=[dict(r) for r in self.sql('select u,player,joined,left_at from roster where id=? order by joined desc limit 200',i)]
        native=[dict(id=r[0],rev=r[1],name=r[2],stats=load(r[3])) for r in self.sql('''select v.id,v.rev,o.name,v.d from verified v join objects o on v.id=o.id
            where v.subject=? and (o.public=1 or o.owner=?) order by o.created desc limit 200''',i,self.u)]
        external=[dict(source=r[0],game=r[1],stats=load(r[2])) for r in self.sql('select source,game,stats from external where player=? or team=? limit 200',i,i)]
        return dict(d,details=o['d'],native=native,external=external)
    def search(self,q):
        term=clean(q,60,0)
        return [dict(r) for r in self.sql("""select o.id,o.kind,o.name,g.start,g.status,g.rev from objects o left join games g on o.id=g.id
            where (o.public=1 or (?!='' and o.owner=?) or exists(select 1 from roles r where r.id=o.id and r.u=?))
            and (?='' or o.id=upper(?) or instr(lower(o.name),lower(?))) order by case g.status when 'live' then 0 when 'scheduled' then 1 else 2 end,o.created desc limit 60""",self.u,self.u,self.u,term,term,term)]
    def home(self):
        d=dict(flags=self.flags,user=self.u,verified=bool(self.account),owner=self.owner,adult=self.adult)
        if not self.u:return d
        if self.owner:
            d['metrics']={k:self.one('select count(*) from '+k)[0] for k in ['games','ledger','verified','people','outbox','external','mail']}
            d['audit']=[dict(r) for r in self.sql('select stamp,action,id,actor,reason from audit order by seq desc limit 35')]
            d['requests']=[dict(r,payload=load(r['d']),d=None) for r in self.sql("""select * from submissions where kind in
                ('ground','claim','correct','delete','report','import') and (status='waiting' or kind='import' and status='approved') order by stamp desc limit 40""")]
        else:
            draft=self.one('select d from draft where u=?',self.u)
            d['draft']=load(draft[0]) if draft else None
            d['requests']=[dict(r) for r in self.sql("""select id,actor,kind,target,status from submissions where
                (target=? or actor=? or target in (select id from roles where u=? and role='captain')) and kind in ('dm','join','transfer','inviteMember','challenge')
                order by stamp desc limit 60""",self.u,self.u,self.u)]
        return d
    def go(self,q):
        op=q['op'];i=q.get('id','')
        require(not self.blocked)
        if op=='home' and self.owner:return self.home()
        if op=='settings':
            require(self.owner and self.step)
            for k,v in q['flags'].items():
                valid(k in FLAGS and type(v)==bool and not(k==flag('voice') and v),'Unsupported flag')
                self.sql('insert or replace into options values(?,?)',k,int(v))
            self.audit('settings','play',clean(q['reason'],180,4));return dict(flags=rawflags(self.c))
        require(self.flags['play_enabled'],'Play is paused',404)
        if op=='home':return self.home()
        if op=='search':return dict(items=self.search(q.get('query','')))
        if op=='record':return self.record(i)
        if op=='revision':
            o,g,_=self.game(i);return dict(id=i,rev=g['rev'],status=g['status'])
        if op=='export':
            self.gate('exports');o=self.obj(i)
            if o['kind']=='M':
                _,g,role=self.game(i)
                require(g['status']=='locked' and (o['public'] or role))
                result=self.snap(i);return {k:result[k] for k in ('id','name','rev','status','match','state','events')}
            require(o['kind']=='P' and self.u and o['owner']==self.u or self.role(i)=='captain')
            result=self.record(i);result.pop('roster',None)
            valid(result['native'] or result['external'],'No verified scores');return result
        require(self.owner or self.account and self.session,'Sign in with a verified Crease account',401)
        if op=='enrol':
            require(not self.u and q.get('consent') is True)
            u=code('U');self.sql('insert into people(u,account,adult) values(?,?,?)',u,self.account,int(q.get('adult') is True))
            return dict(user=u)
        require(self.u,'Complete your Play registration',401)
        if op=='history':require(self.owner or self.role(i)=='organizer');return self.history(i)
        if op=='decide':return self.decide(q)
        if op=='suspend':
            require(self.owner and self.step and type(q.get('blocked'))==bool)
            self.sql('update people set blocked=? where u=?',int(q['blocked']),i)
            for r in self.sql('select id from games where writer=?',i).fetchall():self.invalidate(r[0])
            self.audit(op,i,clean(q['reason'],160,4));return dict(ok=True)
        if op in ('verify','reopen','commit','preview','acquire','release','heartbeat','handover','invite'):
            o,g,role=self.game(i)
            if op=='invite':return self.invite(i,q,role,g)
            if op in ('acquire','release','heartbeat','handover'):return self.authority(i,q,g,role)
            return self.command(i,q,o['d'],g,role)
        require(not self.owner)
        if op in ('profile','report','delete','correct'):return self.request(op,q)
        require(self.adult,'Restricted profile')
        if op=='messages':return self.messages(i)
        if op in ('send','mute','read','block','unblock'):return self.chat(q)
        if op=='redeem':return self.redeem(q)
        if op=='draft':
            self.gate('create');valid(len(enc(q['draft']))<=16000)
            self.sql('insert or replace into draft values(?,?)',self.u,enc(q['draft']))
            return dict(saved=True)
        if op=='fixture':
            key=check_id(q['key']);sig=digest(enc(q))
            prev=self.one('select * from requests where actor=? and k=?',self.u,key)
            if prev:
                require(prev['signature']==sig,'Key reused',409);return load(prev['result'])
            result=self.fixture(q)
            self.sql('insert into requests values(?,?,?,?)',self.u,key,sig,enc(result))
            self.sql('delete from draft where u=?',self.u)
            return result
        if op=='tournament':return self.tournament(q)
        return self.request(op,q)

READ={'home','search','record','revision','messages','export','history'}
def dispatch(path,account,session,q,owner=False,step=False,now=None):
    valid(isinstance(q,dict) and isinstance(q.get('op'),str))
    write=q['op'] not in READ
    if not owner:require(Path(path).is_file() and (not write or enabled(path)),'Play is paused',404)
    with contextlib.closing(connect(path)) as c:
        try:
            if write:
                require(owner and step or account and session and not owner,'Verified sign-in required',401)
                k=q['op'] if q['op'] in ('redeem','invite','send','fixture','import') else 'action'
                limit={'redeem':10,'send':20,'invite':24,'fixture':12,'import':5}.get(k,180)
                tick=now or int(time.time())
                rate=c.execute('''insert into limiter values(?,1,?) on conflict(k) do update set
                    n=case when until<=? then 1 else n+1 end,until=case when until<=? then excluded.until else until end returning n''',
                    (digest((account or 'owner')+k),tick+60,tick,tick)).fetchone()[0]
                require(rate<=limit,'Try again shortly',429)
            c.execute('begin immediate' if write else 'begin')
            answer=Play(c,account,session,owner,step,now).go(q)
            c.commit()
            if q['op']=='settings':
                global _nav
                with _nav_lock:_nav=(None,0,False)
            return answer
        except (TypeError,KeyError,ValueError,IndexError,AttributeError,RecursionError,OverflowError,sqlite3.IntegrityError) as e:
            raise Problem('Invalid request or conflicting record') from e
        finally:c.rollback()
