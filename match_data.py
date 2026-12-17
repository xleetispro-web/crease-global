"""Regulation-only match and first-innings sequence extraction. No user database."""
from collections import Counter
from contextlib import closing,ExitStack
from pathlib import Path
import json,hashlib,sqlite3,sys
import make_data
from engine_rules import rules
from history import parse

ROOT=Path(__file__).resolve().parent
THROUGH="2026-12-14"

def digest(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()

def extract(folder):
    folder.mkdir(parents=True,exist_ok=True)
    files={}
    counts=Counter()
    with ExitStack() as stack:
        games=stack.enter_context(closing(sqlite3.connect((ROOT/"world.db").as_uri()+"?immutable=1&mode=ro",uri=True)))
        archive=stack.enter_context(make_data.database())
        data=games.execute("""select id,date,format,gender,scope,venue,innings,reason,team1,team2
          from games where reason in ('','Super over') and date<=? order by date,id""",(THROUGH,))
        for ident,day,fmt,gender,scope,venue,innings,reason,t1,t2 in data:
            first,second,*extra=json.loads(innings)
            if {first[0],second[0]}!={t1,t2} or len({t1,t2})!=2:raise ValueError("Team identity")
            if first[4] or second[4] or any(not inn[4] for inn in extra):raise ValueError("Regulation innings")
            if extra and first[1]!=second[1]:raise ValueError("Unexpected super over")
            if "2022"<=day[:4]<"2026" and day[5:]>="12-30":
                counts["lag_buffer"]+=1
                continue
            sha,body=archive.execute("select sha,body from records where id=?",(ident,)).fetchone()
            raw=json.loads(make_data.decode(sha,body))
            rows=parse(raw,ident)
            lim=rules(fmt)[0]
            assert len(rows)==2
            for r,summary in zip(rows,(first,second)):
                assert r["date"]==day and r["format"]==fmt and r["gender"]==gender
                assert r["team"]==summary[0] and sum(b["runs"] for b in r["balls"])==summary[1]
                assert summary[3]==lim or summary[2]==10 or r["target"] and summary[1]>=r["target"]
            key=fmt.replace(" ","")+"_"+gender
            if key not in files:files[key]=stack.enter_context((folder/(key+".jsonl")).open("w",encoding="utf8"))
            events=[[b["runs"],int(b["legal"]),int(b["wicket"])] for b in rows[0]["balls"]]
            item=[ident,day,fmt,gender,first[0],second[0],venue,scope,events,first[1],second[1]]
            files[key].write(json.dumps(item,separators=(",",":"))+"\n")
            counts["games"]+=1
            counts["regulation_ties"]+=first[1]==second[1]
            counts["super_over_followed"]+=bool(extra)
            counts["prefixes"]+=len(events)
    manifest=dict(counts=counts,catalogue=digest(ROOT/"world.db"),deliveries=digest(ROOT/"deliveries.sqlite"),
                  groups={key:digest(folder/(key+".jsonl")) for key in sorted(files)})
    (folder/"index.json").write_text(json.dumps(manifest,indent=2))
    print(counts)

if __name__=="__main__":extract(Path(sys.argv[1]))

