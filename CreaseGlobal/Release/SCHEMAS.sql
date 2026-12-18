-- crease.db | DDL only. Separate database.
CREATE TABLE access_rules(name TEXT PRIMARY KEY,tier TEXT NOT NULL CHECK(tier IN ('Standard','Research','Suspended')),expires REAL,changed REAL NOT NULL);
CREATE TABLE account40(id integer primary key,verified real,activity real,
        granted real,cancelled real);
CREATE TABLE assist41_audit(id integer primary key,stamp real,verb text,draft text,reason text);
CREATE TABLE assist41_control(id integer primary key check(id=1),cap integer not null check(cap between 0 and 500));
CREATE TABLE assist41_drafts(id text primary key,at real,base integer,source text,request text,reason text,delta text,task text,state text,finished real,result text,seal text);
CREATE TABLE assist41_images(sha text primary key,body blob not null,stamp real);
CREATE TABLE assist41_meter(attempt integer primary key,month text not null,stamp real,milli integer,settled integer,code text);
CREATE TABLE assist41_versions(id integer primary key,at real,draft text unique,body text,hash text,backup blob,previous text);
CREATE TABLE attempts35(at real,topic text,subject text,peer text);
CREATE TABLE audit(stamp REAL,user TEXT,action TEXT,detail TEXT);
CREATE TABLE audit43(at real,verb text,detail text);
CREATE TABLE beta_accounts(id integer primary key autoincrement,name text,email text unique,salt text,verifier text,state text,joined real,last real,generation integer default 1);
CREATE TABLE beta_codes(email text primary key,purpose text,proof text,expires real);
CREATE TABLE beta_events(at real,account integer,event text);
CREATE TABLE beta_policy(k integer primary key,capacity integer,auto integer,live integer,weather integer,experimental integer);
CREATE TABLE blocks40(ip text primary key,until real,at real);
CREATE TABLE call_costs(
 month TEXT NOT NULL,service TEXT NOT NULL,calls INTEGER NOT NULL,
 milli_inr INTEGER NOT NULL,peak_commitment INTEGER NOT NULL,PRIMARY KEY(month,service));
CREATE TABLE chain(seq INTEGER PRIMARY KEY,kind TEXT,id TEXT,pos INTEGER,hash TEXT, UNIQUE(kind,id,pos));
CREATE TABLE component_studies23(
            revision integer primary key, created real, config text, evidence text);
CREATE TABLE condition_journal(
 seq INTEGER PRIMARY KEY,
 kind TEXT NOT NULL CHECK(kind IN ('revision','settlement')),
 id TEXT NOT NULL,
 innings INTEGER NOT NULL CHECK(innings IN(1,2)),
 pos INTEGER NOT NULL CHECK(pos>=0),
 revision INTEGER NOT NULL CHECK(revision>=0),
 condition_version TEXT NOT NULL,
 model_version TEXT NOT NULL,
 cutoff REAL NOT NULL,
 created REAL NOT NULL,
 parent TEXT NOT NULL,
 payload BLOB NOT NULL,
 seal TEXT NOT NULL,
 UNIQUE(id,innings,pos,kind,revision,condition_version,model_version),
 UNIQUE(id,pos,kind,revision));
CREATE TABLE context19_charge(attempt INTEGER PRIMARY KEY,usage_id INTEGER,
                  started REAL,month TEXT,milli INTEGER,settled INTEGER,version TEXT);
CREATE TABLE cost_records(
 seq INTEGER PRIMARY KEY,month TEXT NOT NULL,service TEXT NOT NULL,committed INTEGER NOT NULL,
 actual INTEGER,per_thousand INTEGER NOT NULL,recorded REAL NOT NULL);
CREATE TABLE edits40(at real,reason text);
CREATE TABLE entries(user TEXT,id TEXT,pos INTEGER,event TEXT,stake INTEGER,price REAL,PRIMARY KEY(user,id,pos));
CREATE TABLE gemini_http20(attempt INTEGER PRIMARY KEY,status INTEGER NOT NULL,
                  reason TEXT NOT NULL,retry REAL NOT NULL);
CREATE TABLE gemini_pending22(digest text primary key,added real,expires real);
CREATE TABLE gemini_probe22(attempt integer primary key,checked text not null);
CREATE TABLE gemini_quota22(attempt integer primary key,day text not null);
CREATE TABLE ground_observations(
       proof TEXT PRIMARY KEY, fixture TEXT NOT NULL, received REAL NOT NULL, expires REAL NOT NULL,
       identity_hash TEXT NOT NULL, signature TEXT UNIQUE NOT NULL, event TEXT UNIQUE, payload TEXT NOT NULL);
CREATE TABLE ground_refresh(channel TEXT PRIMARY KEY, attempted REAL NOT NULL);
CREATE TABLE invoice_checkpoint20(seq INTEGER PRIMARY KEY,milli INTEGER NOT NULL);
CREATE TABLE limits43(
 id INTEGER PRIMARY KEY CHECK(id=1),
 ceiling INTEGER NOT NULL CHECK(ceiling BETWEEN 0 AND 100000000),
 gemini INTEGER NOT NULL CHECK(gemini BETWEEN 0 AND 100000000));
CREATE TABLE live_controls(
 id INTEGER PRIMARY KEY CHECK(id=1),cap INTEGER NOT NULL,alert INTEGER NOT NULL,
 target INTEGER NOT NULL,paused INTEGER NOT NULL);
CREATE TABLE live_decisions(
 seq INTEGER PRIMARY KEY,created REAL NOT NULL,cohort TEXT NOT NULL,
 approval TEXT NOT NULL,decision TEXT NOT NULL,through_day TEXT NOT NULL,
 report TEXT NOT NULL,artifact TEXT NOT NULL,proof TEXT NOT NULL);
CREATE TABLE live_issues(
 id TEXT NOT NULL,pos INTEGER NOT NULL,revision INTEGER NOT NULL,available REAL NOT NULL,
 seal TEXT NOT NULL,proof TEXT NOT NULL,PRIMARY KEY(id,pos,revision));
CREATE TABLE live_receipts(
 id TEXT NOT NULL,pos INTEGER NOT NULL,received REAL NOT NULL,age REAL NOT NULL,
 missed INTEGER NOT NULL,PRIMARY KEY(id,pos));
CREATE TABLE logins40(id integer primary key,account integer,at real,ip text,
        browser text,os text,device text,status text);
CREATE TABLE major_audit(id integer primary key, fixture integer, received real, stamp real, deliveries integer, gaps integer, corrections integer, reason text, calc real, ms integer);
CREATE TABLE major_backfill(fixture integer, at real);
CREATE TABLE major_calls(id integer primary key,kind text,resource text,started real,finished real,
        http integer,elapsed integer,remaining integer,reset real,retry real,n integer,reason text);
CREATE TABLE major_ctl (k integer primary key check(k=1),pin text,until real,enabled integer,
        last_ok real, last_error text, next_live real, next_schedule real, next_leagues real, last_live real, mode text);
CREATE TABLE major_fixtures (id integer primary key,start real,status text,league text,received real,summary text,detail text);
CREATE TABLE major_leagues(id integer primary key,name text,received real);
CREATE TABLE major_pacing(
        id integer primary key,period integer,other real,reason text,delay real);
CREATE TABLE major_pages(
        kind text primary key,page integer,started real,dates text,errors integer);
CREATE TABLE major_poll(
        k integer primary key check(k=1),success real,n integer,total integer default 0,
        aux_error text default '',aux_at real,warning text default '');
CREATE TABLE major_queue(id integer primary key,requested real,attempted real);
CREATE TABLE major_quota(day text,host text,n integer not null,primary key(day,host));
CREATE TABLE major_recovery(
        fixture integer primary key, good blob, since real, issue text, attempted real,
        last_result text, restored real, evidence text, innings integer, floor integer, seen integer);
CREATE TABLE major_results(
        seq integer primary key, fixture integer, received real, score text, result text, provider_status text,
        periods text, source text);
CREATE TABLE major_watch(
        id integer primary key,due real, failures integer default 0,reason text default '',
        lineup_at real,experiment text default '',prepare real,brief text);
CREATE TABLE major_windows(first integer primary key,days integer,due real);
CREATE TABLE matches(id TEXT PRIMARY KEY, meta TEXT, balls TEXT, pos INTEGER, stamp REAL, status TEXT);
CREATE TABLE news(
      number INTEGER PRIMARY KEY,match TEXT,category TEXT,subject TEXT,claim TEXT,side TEXT,speaker TEXT,
      summary TEXT,url TEXT,published REAL,received REAL,source_group TEXT,proof TEXT UNIQUE);
CREATE TABLE news_research(
      proof TEXT PRIMARY KEY, origin TEXT NOT NULL, fixture TEXT NOT NULL, identity_hash TEXT NOT NULL,
      mode TEXT NOT NULL, processed REAL NOT NULL, expires REAL NOT NULL, payload TEXT NOT NULL,
      unique(fixture,origin));
CREATE TABLE nw_attempts(
      id INTEGER PRIMARY KEY,account TEXT,kind TEXT,started REAL,finished REAL,code TEXT,
      input_tokens INTEGER DEFAULT 0,output_tokens INTEGER DEFAULT 0);
CREATE TABLE nw_decisions(
      digest TEXT,ordinal INTEGER,decision TEXT,recorded REAL,PRIMARY KEY(digest,ordinal));
CREATE TABLE nw_dispatch(
      digest TEXT PRIMARY KEY,attempt INTEGER UNIQUE,started REAL);
CREATE TABLE nw_extract(
      digest TEXT PRIMARY KEY,fixture TEXT,original TEXT,received REAL,processed REAL,
      packet TEXT,seal TEXT);
CREATE TABLE orderprices41(ref text primary key,paise integer check(paise between 100 and 499900));
CREATE TABLE orders40(ref text primary key,account integer,merchant text,
        link text unique,created real,deadline real,status text,url blob,payment text unique,paid real,
        start real,expires real,refunded integer default 0);
CREATE TABLE outcomes(id TEXT,pos INTEGER,created REAL,ball TEXT,PRIMARY KEY(id,pos));
CREATE TABLE pitch_scan(fixture integer primary key,checked real,
        fingerprint text,changed real,revisions integer,profile text,observations integer);
CREATE TABLE portal40(k text primary key,body text);
CREATE TABLE predictions(id TEXT,pos INTEGER,created REAL,model TEXT,result TEXT,PRIMARY KEY(id,pos));
CREATE TABLE radar_trial_quota(day text primary key,n integer not null);
CREATE TABLE refunds40(merchant text,id text,payment text,amount integer,at real,
        primary key(merchant,id)) without rowid;
CREATE TABLE request43(
        id integer primary key, provider text, model text, version integer, task text, kind text,
        started real, month text, milli integer, status text, retry real,
        ms real, tin integer, tout integer, challenge text, gemini integer);
CREATE TABLE review17_glossary(
            approval text primary key,attempt integer unique not null,body text not null,seal text not null);
CREATE TABLE route43(
        provider text primary key, cfg text not null, pin text not null, version integer not null);
CREATE TABLE settings(key TEXT PRIMARY KEY,value INTEGER);
CREATE TABLE situation_issue(id integer primary key,issued real,proof text);
CREATE TABLE situation_log(
        id integer primary key,fixture integer,base integer,revision integer,cut real,built real,
        fingerprint text,payload text,previous text,proof text,unique(fixture,base,revision));
CREATE TABLE sm_cursor(
        fixture integer primary key, seq integer not null, seen real not null,
        eligible integer not null, reason text not null, metrics text not null);
CREATE TABLE sm_highwater(
        fixture integer not null, inning integer not null, pos integer not null,
        closed integer not null, primary key(fixture, inning));
CREATE TABLE sm_publication(
        seq integer primary key, issued real not null, witness text not null);
CREATE TABLE sm_shadow(
        seq integer primary key, fixture integer not null, episode integer not null,
        inning integer not null, pos integer not null, received real not null,
        built real not null, valid_until real not null, body text not null,
        proof text not null unique);
CREATE TABLE unlocked40(account integer,fixture integer,at real,
        primary key(account,fixture)) without rowid;
CREATE TABLE usage(day TEXT,host TEXT,micros INTEGER,stamp REAL);
CREATE TABLE users(token TEXT PRIMARY KEY,name TEXT UNIQUE,role TEXT);
CREATE TABLE util35_jobs(
        token text primary key,kind text,attempts integer,due real,at real,status text);
CREATE TABLE verified40(merchant text,event text,sha text unique,at real,
        primary key(merchant,event)) without rowid;
CREATE TABLE weather_location(
         location text primary key, scope text, attempted real, sample text, proof text, error text);
CREATE INDEX assist41_month on assist41_meter(month);
CREATE INDEX assist41_recent on assist41_drafts(at desc);
CREATE INDEX attempts_date35 on attempts35(at);
CREATE INDEX audit_kind ON audit(action,stamp);
CREATE INDEX backfill_time on major_backfill(at);
CREATE INDEX budget_day ON usage(day);
CREATE INDEX challenge43 on request43(provider,version,task,kind,id);
CREATE INDEX charge_month20 ON context19_charge(month,settled);
CREATE INDEX condition_window ON condition_journal(kind,created,id,pos);
CREATE INDEX cost_month ON cost_records(month,service,seq);
CREATE INDEX entries_owner ON entries(user,id,pos);
CREATE INDEX events40_account on beta_events(account,at);
CREATE INDEX gem22_day on gemini_quota22(day);
CREATE INDEX ground_cut ON ground_observations(fixture,received DESC,expires);
CREATE INDEX live_decisions_latest ON live_decisions(cohort,seq);
CREATE INDEX live_issues_time ON live_issues(available);
CREATE INDEX live_receipts_time ON live_receipts(received);
CREATE INDEX live_settlement_index ON condition_journal(kind,id,pos,revision);
CREATE INDEX logins40_account on logins40(account,at);
CREATE INDEX logins40_expiry on logins40(at);
CREATE INDEX major_audit_fixture on major_audit(fixture, received);
CREATE INDEX major_audit_time on major_audit(received);
CREATE INDEX major_call_retry on major_calls(retry) where retry is not null;
CREATE INDEX major_call_route on major_calls(kind,resource,id);
CREATE INDEX major_calls_started on major_calls(started);
CREATE INDEX major_due on major_watch(due,id);
CREATE INDEX major_final on major_results(fixture,seq);
CREATE INDEX major_prepare on major_watch(prepare,id);
CREATE INDEX major_start on major_fixtures(start);
CREATE INDEX major_status on major_fixtures(status,start);
CREATE INDEX matches_recent ON matches(stamp DESC);
CREATE INDEX matches_status ON matches(status,id);
CREATE INDEX news_match ON news(match,received);
CREATE INDEX news_research_cut on news_research(fixture,processed,expires);
CREATE INDEX news_research_expiry on news_research(expires);
CREATE INDEX nw_fixture ON nw_extract(fixture,processed);
CREATE INDEX nw_proof ON nw_extract(json_extract(packet,'$.proof'));
CREATE INDEX nw_time ON nw_attempts(started);
CREATE UNIQUE INDEX only_settlement ON condition_journal(id,pos) WHERE kind='settlement';
CREATE INDEX paid43 on orders40(status,expires,account,start);
CREATE INDEX pay40_account on orders40(account,status,expires);
CREATE INDEX prediction_created ON predictions(created);
CREATE INDEX recent43 on request43(provider,started);
CREATE INDEX refunds40_item on refunds40(merchant,payment);
CREATE INDEX situation_recent on situation_log(fixture,id);
CREATE INDEX sm_shadow_match on sm_shadow(fixture, episode, seq);
CREATE INDEX spend43 on request43(provider,month);
CREATE INDEX state43 on beta_accounts(state,id,generation);
CREATE INDEX status43 on major_fixtures(status,start,id);
CREATE INDEX unlocked_match43 on unlocked40(fixture,account);
CREATE TRIGGER audit43_delete before delete on audit43
                      begin select raise(abort,'append only');end;
CREATE TRIGGER audit43_update before update on audit43
                      begin select raise(abort,'append only');end;
CREATE TRIGGER condition_journal_d BEFORE DELETE ON condition_journal BEGIN SELECT RAISE(ABORT,'immutable condition journal'); END;
CREATE TRIGGER condition_journal_u BEFORE UPDATE ON condition_journal BEGIN SELECT RAISE(ABORT,'immutable condition journal'); END;
CREATE TRIGGER ground_no_DELETE BEFORE DELETE ON ground_observations
            BEGIN SELECT RAISE(ABORT,'append only'); END;
CREATE TRIGGER ground_no_UPDATE BEFORE UPDATE ON ground_observations
            BEGIN SELECT RAISE(ABORT,'append only'); END;
CREATE TRIGGER lock_assist41_audit_delete before delete on assist41_audit begin select raise(abort,'append only'); end;
CREATE TRIGGER lock_assist41_audit_update before update on assist41_audit begin select raise(abort,'append only'); end;
CREATE TRIGGER lock_assist41_versions_delete before delete on assist41_versions begin select raise(abort,'append only'); end;
CREATE TRIGGER lock_assist41_versions_update before update on assist41_versions begin select raise(abort,'append only'); end;
CREATE TRIGGER lock_conditions BEFORE INSERT ON condition_journal WHEN NEW.kind='revision' AND
(EXISTS(SELECT 1 FROM outcomes WHERE id=NEW.id AND pos=NEW.pos) OR
 NOT EXISTS(SELECT 1 FROM matches WHERE id=NEW.id AND status='Live' AND pos=NEW.pos))
 BEGIN SELECT RAISE(ABORT,'delivery already closed'); END;
CREATE TRIGGER lock_cost_records_DELETE before DELETE on cost_records
                        begin select raise(abort,'append only'); end;
CREATE TRIGGER lock_cost_records_UPDATE before UPDATE on cost_records
                        begin select raise(abort,'append only'); end;
CREATE TRIGGER lock_live_decisions_DELETE before DELETE on live_decisions
                        begin select raise(abort,'append only'); end;
CREATE TRIGGER lock_live_decisions_UPDATE before UPDATE on live_decisions
                        begin select raise(abort,'append only'); end;
CREATE TRIGGER lock_live_issues_DELETE before DELETE on live_issues
                        begin select raise(abort,'append only'); end;
CREATE TRIGGER lock_live_issues_UPDATE before UPDATE on live_issues
                        begin select raise(abort,'append only'); end;
CREATE TRIGGER lock_live_receipts_DELETE before DELETE on live_receipts
                        begin select raise(abort,'append only'); end;
CREATE TRIGGER lock_live_receipts_UPDATE before UPDATE on live_receipts
                        begin select raise(abort,'append only'); end;
CREATE TRIGGER lock_nw_decisions_delete before delete on nw_decisions
                          begin select raise(abort,'append only'); end;
CREATE TRIGGER lock_nw_decisions_update before update on nw_decisions
                          begin select raise(abort,'append only'); end;
CREATE TRIGGER lock_nw_extract_delete before delete on nw_extract
                          begin select raise(abort,'append only'); end;
CREATE TRIGGER lock_nw_extract_update before update on nw_extract
                          begin select raise(abort,'append only'); end;
CREATE TRIGGER news_d BEFORE DELETE ON news BEGIN SELECT RAISE(ABORT,'append only');END;
CREATE TRIGGER news_fixed_delete before delete on news_research
                      begin select raise(abort,'append only');end;
CREATE TRIGGER news_fixed_update before update on news_research
                      begin select raise(abort,'append only');end;
CREATE TRIGGER news_u BEFORE UPDATE ON news BEGIN SELECT RAISE(ABORT,'append only');END;
CREATE TRIGGER protect_audit_DELETE BEFORE DELETE ON audit BEGIN SELECT RAISE(ABORT,'append only'); END;
CREATE TRIGGER protect_audit_UPDATE BEFORE UPDATE ON audit BEGIN SELECT RAISE(ABORT,'append only'); END;
CREATE TRIGGER protect_chain_DELETE BEFORE DELETE ON chain BEGIN SELECT RAISE(ABORT,'append only'); END;
CREATE TRIGGER protect_chain_UPDATE BEFORE UPDATE ON chain BEGIN SELECT RAISE(ABORT,'append only'); END;
CREATE TRIGGER protect_entries_DELETE BEFORE DELETE ON entries BEGIN SELECT RAISE(ABORT,'append only'); END;
CREATE TRIGGER protect_entries_UPDATE BEFORE UPDATE ON entries BEGIN SELECT RAISE(ABORT,'append only'); END;
CREATE TRIGGER protect_outcomes_DELETE BEFORE DELETE ON outcomes BEGIN SELECT RAISE(ABORT,'append only'); END;
CREATE TRIGGER protect_outcomes_UPDATE BEFORE UPDATE ON outcomes BEGIN SELECT RAISE(ABORT,'append only'); END;
CREATE TRIGGER protect_predictions_DELETE BEFORE DELETE ON predictions BEGIN SELECT RAISE(ABORT,'append only'); END;
CREATE TRIGGER protect_predictions_UPDATE BEFORE UPDATE ON predictions BEGIN SELECT RAISE(ABORT,'append only'); END;
CREATE TRIGGER sm_publication_delete before delete on sm_publication
                begin select raise(abort,'append only'); end;
CREATE TRIGGER sm_publication_update before update on sm_publication
                begin select raise(abort,'append only'); end;
CREATE TRIGGER sm_shadow_delete before delete on sm_shadow
                begin select raise(abort,'append only'); end;
CREATE TRIGGER sm_shadow_update before update on sm_shadow
                begin select raise(abort,'append only'); end;

-- cycle31.db | DDL only. Separate database.
CREATE TABLE state(k text primary key,v blob);

-- deep36.db | DDL only. Separate database.
CREATE TABLE eval36(g,rev,data,primary key(g,rev));
CREATE TABLE events(game,schema,day,end,g,stamp,n,sha,body,primary key(game,schema));
CREATE TABLE forward(game primary key,g,day,schema,id,sha,body,n,at);
CREATE TABLE gates(g,day,id,decision,stamp,primary key(g,day,id));
CREATE TABLE horizons(id primary key,stamp,body);
CREATE TABLE jobs(g primary key,stamp,state);
CREATE TABLE latest(g primary key,sig,stamp,through,n,count);
CREATE TABLE ledger(id,game,n,sha,body,primary key(id,game));
CREATE TABLE models(id primary key,g,signature,stamp,through,model,report);
CREATE TABLE nextwindows(id,game,src,sha,body,primary key(id,game));
CREATE TABLE priors(g primary key,signature,stamp,n,sha,body);
CREATE TABLE profiles(g,k,v,primary key(g,k)) without rowid;
CREATE TABLE seal(rev primary key,stamp,versions,decision);
CREATE TABLE shadow(g primary key,id,prior);
CREATE TABLE weather(venue,day,attempt,received,sha,body,status,primary key(venue,day));
CREATE TABLE weather_pairs(game primary key,src,day,g,n,sha,body);

-- evolution35.db | DDL only. Separate database.
CREATE TABLE candidates(id primary key,g,stamp,base,cut,signature,sha,model,summary);
CREATE TABLE faults(id,game,stamp,n,sha,body,primary key(id,game));
CREATE TABLE progress(g primary key,stamp,state);
CREATE TABLE samples(id primary key,game,cohort,day,end,source,stamp,n,sha,body);
CREATE TABLE selected(g primary key,id,prior);

-- learning28.db | DDL only. Separate database.
CREATE TABLE actions(stamp real primary key,model text,action text);
CREATE TABLE alerts(game text primary key,stamp real,reason text);
CREATE TABLE cycles(stamp real primary key,summary blob);
CREATE TABLE events(game text,inn int,pos int,batter text,bowler text,runs int,bat int,legal int,y int,actual blob,
            primary key(game,inn,pos)) without rowid;
CREATE TABLE fits(version text primary key,stamp real,data blob,decision blob);
CREATE TABLE form28(game text,role text,pid text,other text,features blob,
       primary key(game,role,pid,other)) without rowid;
CREATE TABLE games(id text primary key,sha text,day text,cohort text,venue text,feed text,received real,loaded real,
            version text,total int,blocked text,diagnostic text);
CREATE TABLE jobs(name text primary key,stamp real,state text,detail text);
CREATE TABLE profiles(kind text,cohort text,label text,n int,runs int,outs int,through text,primary key(kind,cohort,label));
CREATE TABLE ranks28(day text,gender text,format text,pid text,
       runs int,wickets int,bat_rank int,bowl_rank int,primary key(day,gender,format,pid)) without rowid;
CREATE TABLE reports(month text primary key,stamp real,summary blob);
CREATE TABLE rights(source text primary key,scope text,storage text,training text,display text);
CREATE TABLE scores(game text,inn int,pos int,phase text,seq text,striker text,arm text,free int,base real,prior real,
            v0 real,v1 real,v2 real,v3 real,v4 real,detail blob,primary key(game,inn,pos)) without rowid;
CREATE TABLE windows(game text,inn int,pos int,target text,expected real,actual real,loss real,ref text,cover int,detail blob,
            primary key(game,inn,pos,target)) without rowid;
CREATE INDEX matchups on events(batter,bowler);

-- library.db | DDL only. Separate database.
CREATE TABLE additions(id TEXT PRIMARY KEY,sha TEXT,added REAL,body BLOB);
CREATE TABLE games(id TEXT PRIMARY KEY,date TEXT,end TEXT,format TEXT,competition TEXT,code TEXT,gender TEXT,scope TEXT,
        team1 TEXT,team2 TEXT,venue TEXT,vid TEXT,city TEXT,country TEXT,result TEXT,toss TEXT,attempts INT,innings TEXT,reason TEXT,players INT,phases TEXT);
CREATE TABLE revisions(id TEXT,sha TEXT,noticed REAL,PRIMARY KEY(id,sha));
CREATE TABLE stats(pid TEXT,id TEXT,r INT,b INT,bounds INT,outs INT,conceded INT,legal INT,wkts INT,dots INT,attempts INT,PRIMARY KEY(pid,id)) WITHOUT ROWID;
CREATE INDEX comps ON games(competition,format,gender,end);
CREATE INDEX dates ON games(date desc,id desc);
CREATE INDEX venues ON games(vid,format,gender,end);

-- memory37.db | DDL only. Separate database.
CREATE TABLE anchors(g primary key,ver);
CREATE TABLE ask38(g primary key,day,at);
CREATE TABLE batches39(id integer primary key,lane,at,wall,cpu,ok,fail,units,worker);
CREATE TABLE books(id integer primary key,game,version unique,provider,sha,day,end,g,site,ground,comp,n,received,source,quality,hash,body);
CREATE TABLE champions(g primary key,id,prior,stamp,scope);
CREATE TABLE check37(game,version,model,at,n,sha,body,primary key(game,version,model)) without rowid;
CREATE TABLE current37(game primary key,id unique);
CREATE TABLE dead39(lane,k,at,tries,error,primary key(lane,k)) without rowid;
CREATE TABLE errors37(model,g,kind,label,horizon,n,days,bias,mae,uncertainty,primary key(model,g,kind,label,horizon)) without rowid;
CREATE TABLE experiment39(id primary key,ref,g,queued,frozen,finished,sha,artifact,result,decision);
CREATE TABLE facts(id integer primary key,proof unique,kind,game,version,inning,j,delivery,pid,bowler,site,day,observed,published,received,src,quality,permit,features);
CREATE TABLE faults(run,engine,horizon,kind,label,n,diff,bias,evidence,primary key(run,engine,horizon,kind,label)) without rowid;
CREATE TABLE faults39(id primary key,stamp,groups,summary);
CREATE TABLE forward39(job primary key,stamp,state,report);
CREATE TABLE horizon38(
        id primary key,rev,started,frozen,finished,model,hash,summary,receipts,sha);
CREATE TABLE inputs38(sig primary key,game,g,version,available,history,sha,body);
CREATE TABLE jobs38(id primary key,g,ref,at,ready,stage,hash,artifact,report,decision);
CREATE TABLE journal(seq integer primary key,stamp,kind,job,detail);
CREATE TABLE league39(
        id integer primary key,league text,season text,site text,g text,end text,eligible integer,
        rules text,reason text,winner text,target integer,chased integer,revision text,stamp real);
CREATE TABLE league_trends39(
      g text,league text,season text,day text,latest text,games integer,summary text,stamp real,
      primary key(g,league)) without rowid;
CREATE TABLE logs(run,game,version,day,stamp,horizon,n,sha,body,primary key(run,game,horizon)) without rowid;
CREATE TABLE matrix(game,sig primary key,g,day,end,version,n,stamp,sha,body);
CREATE TABLE pending(src primary key,stamp,reason,retry);
CREATE TABLE people(pid,id,stats,primary key(pid,id)) without rowid;
CREATE TABLE permits(id primary key,source,stamp,scope,rights,until);
CREATE TABLE phases39(
        id integer,inning integer,phase text,attempts integer,legal integer,runs integer,
        wickets integer,boundaries integer,dots integer,finished integer,
        primary key(id,inning,phase)) without rowid;
CREATE TABLE queue39(lane,k,state,next,tries,error,started,ack,amount,primary key(lane,k)) without rowid;
CREATE TABLE reviews38(stamp primary key,rev,records,games,versions,observations,features,jobs,bytes);
CREATE TABLE revisions(id integer primary key,stamp,game,before,after,reason);
CREATE TABLE runs(id primary key,g,started,updated,phase,trigger,split,model,hash,report,decision);
CREATE TABLE scores38(job,game,sig,stamp,n,sha,body,primary key(job,game)) without rowid;
CREATE TABLE signals39(
        id integer primary key, rev text not null, at real not null,
        sha text not null, body blob not null);
CREATE TABLE states(k primary key,v);
CREATE TABLE support39(fact,i,at,usable,reason,primary key(fact,i)) without rowid;
CREATE TABLE tests37(id primary key,g,run,kind,label,hypothesis,stamp);
CREATE TABLE tests39(job,game,n,stamp,sha,body,primary key(job,game)) without rowid;
CREATE TABLE usage37(run,game,sig,part,n,primary key(run,game)) without rowid;
CREATE TABLE warm38(g primary key,day,rev,at,sha,body);
CREATE TABLE watch37(id primary key,g,stamp,verdict,record);
CREATE TABLE watch38(job primary key,stamp,state,metrics);
CREATE TABLE windows39(id primary key,ref,stamp,sha,body,report);
CREATE TABLE worker39(i integer primary key,label,modules,last_ok,due,received,processed,rejected,missing,
        new,wall,cpu,api,training,error,status,ack);
CREATE INDEX bygame37 on books(game,id);
CREATE INDEX dates37 on books(g,end,game);
CREATE INDEX due39 on queue39(lane,state,next);
CREATE INDEX explore39 on league39(league,g,end,season,site);
CREATE INDEX facttime on facts(game,inning,j,received);
CREATE INDEX history39 on league39(g,end,eligible);
CREATE INDEX jobs37 on runs(g,updated);
CREATE INDEX latest39 on experiment39(g,finished);
CREATE INDEX playerfacts on facts(pid,day);
CREATE INDEX revtime38 on revisions(game,stamp);
CREATE INDEX sample37 on matrix(g,day,game);
CREATE INDEX site37 on books(site,end);
CREATE INDEX snapshot37 on books(provider,g,end,game,day,version,n,site);
CREATE INDEX team37 on people(id);
CREATE INDEX venue37 on books(site,g,end,game);

-- meta42.db | DDL only. Separate database.
CREATE TABLE advice(id text primary key,at real,job text,kind text,body text,status text,until real);
CREATE TABLE artifacts(id text primary key,stamp real,sha text,body text);
CREATE TABLE flags(k text primary key,v integer);
CREATE TABLE grants42(id text primary key,scope text,stamp real);
CREATE TABLE journal(seq integer primary key,at real,kind text,ref text,body text);
CREATE TABLE publications42(id text primary key,at real,version text,action text);
CREATE TABLE r42_current(worker integer primary key,body text);
CREATE TABLE r42_evidence(id text primary key,stream text,verified real,
             body text not null) without rowid;
CREATE TABLE r42_history(worker integer,seq integer,body text,primary key(worker,seq)) without rowid;
CREATE TABLE r42_match(worker integer,game text,id text,primary key(worker,game)) without rowid;
CREATE TABLE r42_reviews(seq integer primary key autoincrement,at real,body text);
CREATE TABLE r42_used(id text primary key,review integer) without rowid;
CREATE TABLE registry(i integer,rev text,body text,primary key(i,rev));
CREATE TABLE reviews(seq integer primary key,kind text,at real,body text);
CREATE TABLE work(id text primary key,src text,grouping text,signature text,created real,
         lead integer,config text,status text,priority integer default 0,attempts integer default 0,
         due real default 0,lease real,finished real,detail text,unique(src));
CREATE INDEX inbox on advice(at desc);
CREATE INDEX queue on work(status,due);
CREATE INDEX r42_time on r42_evidence(verified,stream);
CREATE INDEX schedule on reviews(kind,at desc);
CREATE TRIGGER protect_artifacts_delete before delete on artifacts begin select raise(abort,'immutable');end;
CREATE TRIGGER protect_artifacts_update before update on artifacts begin select raise(abort,'immutable');end;
CREATE TRIGGER protect_journal_delete before delete on journal begin select raise(abort,'immutable');end;
CREATE TRIGGER protect_journal_update before update on journal begin select raise(abort,'immutable');end;
CREATE TRIGGER protect_publications42_delete before delete on publications42 begin select raise(abort,'immutable');end;
CREATE TRIGGER protect_publications42_update before update on publications42 begin select raise(abort,'immutable');end;
CREATE TRIGGER protect_registry_delete before delete on registry begin select raise(abort,'immutable');end;
CREATE TRIGGER protect_registry_update before update on registry begin select raise(abort,'immutable');end;
CREATE TRIGGER protect_reviews_delete before delete on reviews begin select raise(abort,'immutable');end;
CREATE TRIGGER protect_reviews_update before update on reviews begin select raise(abort,'immutable');end;
CREATE TRIGGER r42_evidence_delete before delete on r42_evidence
                      begin select raise(abort,'Independent reward audit is immutable'); end;
CREATE TRIGGER r42_evidence_update before update on r42_evidence
                      begin select raise(abort,'Independent reward audit is immutable'); end;
CREATE TRIGGER r42_history_delete before delete on r42_history
                      begin select raise(abort,'Independent reward audit is immutable'); end;
CREATE TRIGGER r42_history_update before update on r42_history
                      begin select raise(abort,'Independent reward audit is immutable'); end;
CREATE TRIGGER r42_match_delete before delete on r42_match
                      begin select raise(abort,'Independent reward audit is immutable'); end;
CREATE TRIGGER r42_match_update before update on r42_match
                      begin select raise(abort,'Independent reward audit is immutable'); end;
CREATE TRIGGER r42_reviews_delete before delete on r42_reviews
                      begin select raise(abort,'Independent reward audit is immutable'); end;
CREATE TRIGGER r42_reviews_update before update on r42_reviews
                      begin select raise(abort,'Independent reward audit is immutable'); end;
CREATE TRIGGER r42_used_delete before delete on r42_used
                      begin select raise(abort,'Independent reward audit is immutable'); end;
CREATE TRIGGER r42_used_update before update on r42_used
                      begin select raise(abort,'Independent reward audit is immutable'); end;

-- observed32.db | DDL only. Separate database.
CREATE TABLE glossary(id text primary key,started real,uid integer,status text,matched integer,n integer);
CREATE TABLE observations(feed text,game text,inning integer,attempt integer,delivery text,
       batter text,bowler text,ground text,observed real,published real,day text,received real,expires real,
       source text,proof text,features text,training integer,scope text,primary key(feed,game,inning,delivery));
CREATE TABLE seen32(file text primary key,revision text,stamp real,status text);
CREATE TABLE technical36(id primary key,body);
CREATE TABLE vocabulary32(model text,tag text,result text,stamp real,primary key(model,tag));
CREATE INDEX join32 on observations(game,inning,attempt);
CREATE INDEX role32 on observations(batter,bowler,received);

-- players33.db | DDL only. Separate database.
CREATE TABLE known(id primary key,t);
CREATE TABLE names33(pid,name,games);
CREATE TABLE roster(pid,name,team,id,primary key(pid,id,team));
CREATE INDEX rostername on roster(name collate nocase);

-- provider-quota.db | DDL only. Separate database.
CREATE TABLE attempts(fixture text, stamp real);
CREATE TABLE field31(route text primary key,kind text,at real,code integer,ms real,summary text);
CREATE TABLE meter31(id integer primary key check(id=1),opened real,expires real,pin text,balance int,ceiling int,baseline int);
CREATE TABLE radar_control(id integer primary key,checked real,retry real);
CREATE TABLE radar_receipt24(at real primary key,pin text,packet text);
CREATE TABLE radar_sample20(route text,at real);
CREATE TABLE radar_trial22(at real,day text);
CREATE TABLE scheduled(source text, stamp real);
CREATE INDEX discovered on scheduled(source,stamp);
CREATE INDEX observed on attempts(stamp);
CREATE INDEX recent on attempts(fixture,stamp);

-- research34.db | DDL only. Separate database.
CREATE TABLE audit(stamp,g,ver,action);
CREATE TABLE jobs(g primary key,state,stamp,detail);
CREATE TABLE results(ver primary key,g,stamp,cut,signature,model,summary);
CREATE TABLE selected(g primary key,ver,prior);
CREATE TABLE stage(key primary key,sha,data);

-- shield41.db | DDL only. Separate database.
CREATE TABLE notices(id integer primary key,at real,network text,
           service text,kind text,severity integer,seen integer default 0);
CREATE TABLE state(id integer primary key,seal blob,trim real,days integer);
CREATE TABLE trials(id integer primary key autoincrement,service text,
           addr text,subject text,at real,finished real,success integer,network text);
CREATE TABLE windows(digest text primary key,created real) without rowid;
CREATE INDEX notices_at on notices(at);
CREATE INDEX notices_seen on notices(severity,seen);
CREATE INDEX trials_addr on trials(service,addr,at);
CREATE INDEX trials_at on trials(at);
CREATE INDEX trials_subject on trials(service,subject,at);

-- six29.db | DDL only. Separate database.
CREATE TABLE audited(game text primary key,sha text,semantic text,day text,end text,cohort text,competition text,
            scope text,ground text,attempts int,parsed int,quality text,excluded text,gaps int,unknown int,shard int,stamp real);
CREATE TABLE league(game text,version text,score blob,primary key(game,version));
CREATE TABLE lifecycle(at real,cohort text,version text,decision text);
CREATE TABLE models(cohort text,fold text,version text primary key,stamp real,trained int,cal int,test int,data blob,report blob);
CREATE TABLE shards(id integer primary key,cohort text,cut text,stamp real,rows int,hash text,data blob);
CREATE TABLE state(k text primary key,v blob);
CREATE TABLE surface29(cohort text,feature text,values29 blob,primary key(cohort,feature)) without rowid;
CREATE TABLE validation29(game text,version text,score blob,primary key(game,version));
CREATE INDEX seg29 on audited(cohort,day,end);
CREATE INDEX sig29 on audited(semantic);
CREATE INDEX trained29 on audited(shard);

-- training35.db | DDL only. Separate database.
CREATE TABLE ability(pid,g,role,last,n,balls,rate,uncertainty,run_rate,boundary_or_dot,horizon,primary key(pid,g,role));
CREATE TABLE fitted(g primary key,signature,stamp,through,version,n,support,model);
CREATE TABLE history(g,signature,stamp,through,version,n,primary key(g,signature));
CREATE TABLE learning(g primary key,signature,stamp,through,results);

-- words32.db | DDL only. Separate database.
CREATE TABLE games32(game text primary key,sha text,day text,last text,cohort text,competition text,ground text,scope text,ver text,n integer,eligible integer,stamp real,body blob);
CREATE TABLE people32(pid text,game text,role text,body blob,primary key(pid,game,role));
CREATE TABLE runs32(version text primary key,stamp real,state text,metrics blob);
CREATE TABLE settings32(k text primary key,v text);
CREATE INDEX bygame32 on people32(game);
CREATE INDEX clock32 on games32(day,game);

-- world.db | DDL only. Separate database.
CREATE TABLE games(id TEXT PRIMARY KEY,date TEXT,end TEXT,format TEXT,competition TEXT,code TEXT,gender TEXT,scope TEXT,
        team1 TEXT,team2 TEXT,venue TEXT,vid TEXT,city TEXT,country TEXT,result TEXT,toss TEXT,attempts INT,innings TEXT,reason TEXT,players INT,phases TEXT);
CREATE TABLE stats(pid TEXT,id TEXT,r INT,b INT,bounds INT,outs INT,conceded INT,legal INT,wkts INT,dots INT,attempts INT,PRIMARY KEY(pid,id)) WITHOUT ROWID;
CREATE INDEX comps ON games(competition,format,gender,end);
CREATE INDEX dates ON games(date desc,id desc);
CREATE INDEX venues ON games(vid,format,gender,end);

-- deliveries.sqlite | DDL only. Separate database.
CREATE TABLE attributions(url TEXT PRIMARY KEY,sha256 TEXT) WITHOUT ROWID;
CREATE TABLE cohorts(id TEXT PRIMARY KEY, stats TEXT NOT NULL);
CREATE TABLE daily(
 kind TEXT NOT NULL, label TEXT NOT NULL, format TEXT NOT NULL, gender TEXT NOT NULL, day TEXT NOT NULL,
 games INTEGER NOT NULL,total INTEGER NOT NULL,low INTEGER NOT NULL,high INTEGER NOT NULL,
 chases INTEGER NOT NULL,toss INTEGER NOT NULL,won INTEGER NOT NULL,ppr INTEGER NOT NULL,
 ppb INTEGER NOT NULL,mr INTEGER NOT NULL,mb INTEGER NOT NULL,dr INTEGER NOT NULL,db INTEGER NOT NULL,
 primary key(kind,label,format,gender,day)
) without rowid;
CREATE TABLE grounds(vid TEXT PRIMARY KEY,name TEXT,country TEXT,games INT,first TEXT,last TEXT,coords TEXT,registered TEXT) WITHOUT ROWID;
CREATE TABLE honours(competition,format,gender,season,winner,runner,source);
CREATE TABLE notice(name TEXT PRIMARY KEY, sha TEXT NOT NULL, body BLOB NOT NULL);
CREATE TABLE people(pid TEXT PRIMARY KEY,name TEXT,aliases TEXT,games INT,first TEXT,last TEXT) WITHOUT ROWID;
CREATE TABLE records(id TEXT PRIMARY KEY, sha TEXT NOT NULL, body BLOB NOT NULL);
CREATE TABLE sources(name TEXT PRIMARY KEY, sha TEXT NOT NULL);
CREATE TABLE splits(id TEXT,pid TEXT,pp INT,pr INT,pw INT,mb INT,mr INT,mw INT,db INT,dr INT,dw INT,urgent INT,rush INT,mode TEXT,PRIMARY KEY(pid,id)) WITHOUT ROWID;
CREATE TABLE studies(id TEXT PRIMARY KEY REFERENCES records(id), points TEXT NOT NULL);
CREATE TABLE summaries(competition,format,gender,day,team1,team2,score1,score2,result,venue,source);
CREATE TABLE verified_inputs(file TEXT PRIMARY KEY,digest TEXT,url TEXT);
CREATE INDEX directory_grounds ON grounds(country,name);
CREATE INDEX directory_people ON people(name COLLATE NOCASE);
CREATE INDEX honour_order on honours(season desc,competition);
CREATE UNIQUE INDEX summary_order on summaries(day desc,competition,team1,team2);

-- formats_replay.sqlite | DDL only. Separate database.
CREATE TABLE cards(id TEXT PRIMARY KEY, version TEXT NOT NULL, payload TEXT NOT NULL) WITHOUT ROWID;

-- pitch-profiles.sqlite | DDL only. Separate database.
CREATE TABLE contrasts(id text primary key,
       competition real,batting real,bowling real,batters real,bowlers real) without rowid;
CREATE TABLE exposure(id text primary key,weights text) without rowid;
CREATE TABLE games(id text primary key,day text,end text,fmt text,gender text,vid text,venue text,city text,country text,region text,continent text,competition text,season text,reason text,team1 text,team2 text,result text,attempts int);
CREATE TABLE innings(id text,inn int,batting text,bowling text,score int,n int,legal int,runs int,dots int,boundaries int,wickets int,primary key(id,inn)) without rowid;
CREATE TABLE meta(name text primary key,value text);
CREATE TABLE phases(id text,inn int,phase text,n int,legal int,runs int,dots int,boundaries int,wickets int,primary key(id,inn,phase)) without rowid;
CREATE TABLE stats(pid text,id text,r int,b int,bounds int,outs int,conceded int,legal int,wkts int,dots int,attempts int,primary key(pid,id)) without rowid;
CREATE INDEX country on games(country,fmt,gender,end);
CREATE INDEX players_by_game on stats(id);
CREATE INDEX region on games(region,fmt,gender,end);
CREATE INDEX venue on games(vid,fmt,gender,end);
