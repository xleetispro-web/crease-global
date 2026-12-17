-- Additive v0.5 migration. Existing forecasts, user_version=2 and journal digests are retained.
BEGIN IMMEDIATE;
CREATE TABLE IF NOT EXISTS condition_journal(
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
CREATE INDEX IF NOT EXISTS condition_window ON condition_journal(kind,created,id,pos);
CREATE UNIQUE INDEX IF NOT EXISTS only_settlement ON condition_journal(id,pos) WHERE kind='settlement';
CREATE TRIGGER IF NOT EXISTS condition_journal_u BEFORE UPDATE ON condition_journal BEGIN SELECT RAISE(ABORT,'immutable condition journal'); END;
CREATE TRIGGER IF NOT EXISTS condition_journal_d BEFORE DELETE ON condition_journal BEGIN SELECT RAISE(ABORT,'immutable condition journal'); END;
CREATE TRIGGER IF NOT EXISTS lock_conditions BEFORE INSERT ON condition_journal WHEN NEW.kind='revision' AND
(EXISTS(SELECT 1 FROM outcomes WHERE id=NEW.id AND pos=NEW.pos) OR
 NOT EXISTS(SELECT 1 FROM matches WHERE id=NEW.id AND status='Live' AND pos=NEW.pos))
 BEGIN SELECT RAISE(ABORT,'delivery already closed'); END;
COMMIT;
