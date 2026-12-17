CREATE TABLE IF NOT EXISTS matches(id TEXT PRIMARY KEY, meta TEXT, balls TEXT, pos INTEGER, stamp REAL, status TEXT);
CREATE TABLE IF NOT EXISTS predictions(id TEXT,pos INTEGER,created REAL,model TEXT,result TEXT,PRIMARY KEY(id,pos));
CREATE TABLE IF NOT EXISTS outcomes(id TEXT,pos INTEGER,created REAL,ball TEXT,PRIMARY KEY(id,pos));
CREATE TABLE IF NOT EXISTS entries(user TEXT,id TEXT,pos INTEGER,event TEXT,stake INTEGER,price REAL,PRIMARY KEY(user,id,pos));
CREATE TABLE IF NOT EXISTS users(token TEXT PRIMARY KEY,name TEXT UNIQUE,role TEXT);
CREATE TABLE IF NOT EXISTS audit(stamp REAL,user TEXT,action TEXT,detail TEXT);
CREATE TABLE IF NOT EXISTS chain(seq INTEGER PRIMARY KEY,kind TEXT,id TEXT,pos INTEGER,hash TEXT, UNIQUE(kind,id,pos));
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value INTEGER);
INSERT OR IGNORE INTO settings VALUES ('monthly_cents',0),('viewer_simulator',1),('daily_requests',0);
CREATE TABLE IF NOT EXISTS usage(day TEXT,host TEXT,micros INTEGER,stamp REAL);
PRAGMA user_version=2;

CREATE INDEX IF NOT EXISTS matches_recent ON matches(stamp DESC);
CREATE INDEX IF NOT EXISTS matches_status ON matches(status,id);
CREATE INDEX IF NOT EXISTS budget_day ON usage(day);
CREATE INDEX IF NOT EXISTS audit_kind ON audit(action,stamp);
CREATE INDEX IF NOT EXISTS prediction_created ON predictions(created);

CREATE TABLE IF NOT EXISTS access_rules(name TEXT PRIMARY KEY,tier TEXT NOT NULL CHECK(tier IN ('Standard','Research','Suspended')),expires REAL,changed REAL NOT NULL);
CREATE INDEX IF NOT EXISTS entries_owner ON entries(user,id,pos);

