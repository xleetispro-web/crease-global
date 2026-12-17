"""Bounded-memory extraction of regulation innings with compact ordered event records."""
import contextlib
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
import zipfile
import history
from horizons import THROUGH
from engine_rules import rules

ROOT=Path(__file__).resolve().parent

def digest(path):
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()

def extract(dest):
    dest.mkdir(parents=True,exist_ok=True)
    archive=ROOT/"all_json.zip"
    database=ROOT/"world.db"
    counts={}
    omitted=0
    with contextlib.ExitStack() as stack:
        z=stack.enter_context(zipfile.ZipFile(archive))
        db=stack.enter_context(contextlib.closing(sqlite3.connect(database.as_uri()+"?immutable=1&mode=ro",uri=True)))
        outputs={}
        for ident,day,fmt,gender in db.execute("select id,date,format,gender from games where reason='' order by date,id"):
            if day>THROUGH:break
            # No observations on the last two calendar dates before a split.
            if "2022"<=day[:4]<"2026" and day[5:]>="12-30":
                omitted+=1
                continue
            key=fmt.replace(" ","")+"_"+gender
            raw=json.loads(z.read(ident+".json"))
            rows=history.parse(raw,ident)
            assert len(rows)==2
            if key not in outputs:
                outputs[key]=stack.enter_context((dest/(key+".jsonl")).open("w",encoding="utf8"))
                counts[key]=[0,0]
            for row in rows:
                assert row["format"]==fmt and row["date"]==day and row["gender"]==gender
                events=[[b["runs"],int(b["legal"]),int(b["wicket"]),int(bool(b["noball"]))] for b in row.pop("balls")]
                assert len(events)>0 and (sum(b[1] for b in events)==rules(fmt)[0] or sum(b[2] for b in events)==10
                    or row["target"] and sum(b[0] for b in events)>=row["target"])
                outputs[key].write(json.dumps([row,events],separators=(",",":"))+"\n")
                counts[key][0]+=1
                counts[key][1]+=len(events)
    manifest=dict(source=digest(archive),catalogue=digest(database),counts=counts,omitted_for_lag=omitted,
                  partitions={k:digest(dest/(k+".jsonl")) for k in counts})
    (dest/"manifest.json").write_text(json.dumps(manifest,indent=2))
    print(counts,flush=True)

if __name__=="__main__":extract(Path(sys.argv[1]))
