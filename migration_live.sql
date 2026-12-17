-- Append-only issue witnesses and the independent evaluation and spend records.
CREATE TABLE IF NOT EXISTS live_receipts(
 id TEXT NOT NULL,pos INTEGER NOT NULL,received REAL NOT NULL,age REAL NOT NULL,
 missed INTEGER NOT NULL,PRIMARY KEY(id,pos));
CREATE TABLE IF NOT EXISTS live_issues(
 id TEXT NOT NULL,pos INTEGER NOT NULL,revision INTEGER NOT NULL,available REAL NOT NULL,
 seal TEXT NOT NULL,proof TEXT NOT NULL,PRIMARY KEY(id,pos,revision));
CREATE INDEX IF NOT EXISTS live_issues_time ON live_issues(available);
CREATE INDEX IF NOT EXISTS live_receipts_time ON live_receipts(received);
CREATE TABLE IF NOT EXISTS live_controls(
 id INTEGER PRIMARY KEY CHECK(id=1),cap INTEGER NOT NULL,alert INTEGER NOT NULL,
 target INTEGER NOT NULL,paused INTEGER NOT NULL);
INSERT OR IGNORE INTO live_controls VALUES(1,9000,80,75,0);
-- Apply the new maximum once without disturbing lower limits, pauses or the study.
UPDATE live_controls SET cap=9000,alert=80 WHERE cap>9000;
CREATE TABLE IF NOT EXISTS context19_charge(attempt INTEGER PRIMARY KEY,usage_id INTEGER,
                  started REAL,month TEXT,milli INTEGER,settled INTEGER,version TEXT);
CREATE INDEX IF NOT EXISTS charge_month20 ON context19_charge(month,settled);
CREATE TABLE IF NOT EXISTS gemini_http20(attempt INTEGER PRIMARY KEY,status INTEGER NOT NULL,
                  reason TEXT NOT NULL,retry REAL NOT NULL);
CREATE TABLE IF NOT EXISTS cost_records(
 seq INTEGER PRIMARY KEY,month TEXT NOT NULL,service TEXT NOT NULL,committed INTEGER NOT NULL,
 actual INTEGER,per_thousand INTEGER NOT NULL,recorded REAL NOT NULL);
CREATE INDEX IF NOT EXISTS cost_month ON cost_records(month,service,seq);
CREATE TABLE IF NOT EXISTS invoice_checkpoint20(seq INTEGER PRIMARY KEY,milli INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS call_costs(
 month TEXT NOT NULL,service TEXT NOT NULL,calls INTEGER NOT NULL,
 milli_inr INTEGER NOT NULL,peak_commitment INTEGER NOT NULL,PRIMARY KEY(month,service));
CREATE TABLE IF NOT EXISTS live_decisions(
 seq INTEGER PRIMARY KEY,created REAL NOT NULL,cohort TEXT NOT NULL,
 approval TEXT NOT NULL,decision TEXT NOT NULL,through_day TEXT NOT NULL,
 report TEXT NOT NULL,artifact TEXT NOT NULL,proof TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS live_decisions_latest ON live_decisions(cohort,seq);
CREATE INDEX IF NOT EXISTS live_settlement_index ON condition_journal(kind,id,pos,revision);
