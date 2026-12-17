"""Build Crease's read-only indexed archive from licensed local sources.

Use runtime/python.exe -B make_data.py --build from a staging copy containing
world.db, all_json.zip and science_replay.json.gz. No service should be using
the target while it is replaced. A normal invocation checks stored records.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import date
from functools import lru_cache
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
from tempfile import TemporaryDirectory
import time
import zipfile
import zlib


ROOT=Path(__file__).resolve().parent
DB=ROOT/"deliveries.sqlite"
MAX_RAW=8*1024*1024
KINDS={"country":"country","competition":"competition","venue":"vid"}
SCHEMA="""
pragma user_version=1;
pragma foreign_keys=ON;
pragma cache_size=-8192;
create table records(id TEXT PRIMARY KEY, sha TEXT NOT NULL, body BLOB NOT NULL);
create table notice(name TEXT PRIMARY KEY, sha TEXT NOT NULL, body BLOB NOT NULL);
create table studies(id TEXT PRIMARY KEY REFERENCES records(id), points TEXT NOT NULL);
create table cohorts(id TEXT PRIMARY KEY, stats TEXT NOT NULL);
create table sources(name TEXT PRIMARY KEY, sha TEXT NOT NULL);
create table daily(
 kind TEXT NOT NULL, label TEXT NOT NULL, format TEXT NOT NULL, gender TEXT NOT NULL, day TEXT NOT NULL,
 games INTEGER NOT NULL,total INTEGER NOT NULL,low INTEGER NOT NULL,high INTEGER NOT NULL,
 chases INTEGER NOT NULL,toss INTEGER NOT NULL,won INTEGER NOT NULL,ppr INTEGER NOT NULL,
 ppb INTEGER NOT NULL,mr INTEGER NOT NULL,mb INTEGER NOT NULL,dr INTEGER NOT NULL,db INTEGER NOT NULL,
 primary key(kind,label,format,gender,day)
) without rowid;
"""


def database(path=DB):
    c=sqlite3.connect(Path(path).resolve().as_uri()+"?mode=ro&immutable=1",uri=True)
    c.row_factory=sqlite3.Row
    c.execute("pragma query_only=on")
    c.execute("pragma trusted_schema=off")
    return closing(c)


def decode(sha, body):
    stream=zlib.decompressobj()
    buf=stream.decompress(body,MAX_RAW+1)
    if len(buf)>MAX_RAW or not stream.eof or stream.unused_data or hashlib.sha256(buf).hexdigest()!=sha:
        raise ValueError("Delivery record integrity failure")
    return buf


def raw(key):
    with database() as db:
        row=db.execute("select sha,body from records where id=?",(str(key),)).fetchone()
    if not row:
        raise KeyError(key)
    return decode(*row)


def study(key):
    with database() as db:
        row=db.execute("select points from studies where id=?",(str(key),)).fetchone()
    return json.loads(row[0]) if row else None


@lru_cache(maxsize=1)
def groups():
    with database() as db:
        return {k:json.loads(v) for k,v in db.execute("select id,stats from cohorts")}


def summary(kind,label,fmt,gender,before):
    """Aggregate eligible earlier games using end dates, excluding the current day."""
    if kind not in KINDS or date.fromisoformat(before).isoformat()!=before:
        raise ValueError("Use a known grouping and ISO day")
    with database() as db:
        row=db.execute("""select sum(games) games,sum(total) total,min(low) low,max(high) high,
              sum(chases) chases,sum(toss) toss,sum(won) won,sum(ppr) ppr,sum(ppb) ppb,sum(mr) mr,
              sum(mb) mb,sum(dr) dr,sum(db) db from daily
              where kind=? and label=? and format=? and gender=? and day<?""",
              (kind,label,fmt,gender,before)).fetchone()
    return dict(row) if row["games"] else None


def build_daily(db, index):
    """Derive daily additive summaries using only the world index eligibility rule."""
    with database(index) as source:
        ids={r[0] for r in source.execute("select id from games")}
        if ids!={r[0] for r in db.execute("select id from records")}:
            raise ValueError("Index and delivery ID sets differ")
        n=source.execute("select count(*) from games where reason=''").fetchone()[0]
        for kind,col in KINDS.items():
            # col is selected from a fixed set above, never a user parameter.
            rows=source.execute(f"""with data as (
                select {col} label,format,gender,end day,
                  json_extract(innings,'$[0][1]') a,json_extract(innings,'$[1][1]') b,
                  case when toss<>'' and result in (team1,team2) then 1 else 0 end decisive,
                  case when toss=result then 1 else 0 end won,phases
                from games where reason=''
            )
            select ?,label,format,gender,day,count(*),sum(a),min(a),max(a),sum(b>a),
                sum(decisive),sum(decisive*won),
                sum(json_extract(phases,'$[0]')),sum(json_extract(phases,'$[1]')),
                sum(json_extract(phases,'$[2]')),sum(json_extract(phases,'$[3]')),
                sum(json_extract(phases,'$[4]')),sum(json_extract(phases,'$[5]'))
            from data group by label,format,gender,day""",(kind,))
            db.executemany("insert into daily values(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",rows)
            if db.execute("select sum(games) from daily where kind=?",(kind,)).fetchone()[0]!=n:
                raise ValueError("Missing daily summaries")


def compact(value):
    return json.dumps(value,ensure_ascii=False,separators=(",",":"),allow_nan=False)


def add_study(db,path):
    with gzip.open(path,"rt", encoding="utf8") as f:
        data=json.load(f)
    for key,points in data["matches"].items():
        if not points or any(x[6] not in data["groups"] for x in points):
            raise ValueError("Missing cohort")
        db.execute("insert into studies values(?,?)",(key,compact(points)))
    db.executemany("insert into cohorts values(?,?)",((k,compact(v)) for k,v in data["groups"].items()))


def add_records(db,path):
    with zipfile.ZipFile(path) as archive, ThreadPoolExecutor(max_workers=3) as pool:
        def pack(entry):
            if entry.file_size>MAX_RAW or not re.fullmatch(r"[A-Za-z0-9_]{1,32}\.json",entry.filename):
                raise ValueError("Unexpected match archive entry")
            body=archive.read(entry)
            return entry.filename[:-5],hashlib.sha256(body).hexdigest(),zlib.compress(body,4)
        matches=[]
        for entry in archive.infolist():
            if entry.filename in ("README.txt","LICENSE.txt"):
                notice=archive.read(entry)
                db.execute("insert into notice values(?,?,?)",(entry.filename,hashlib.sha256(notice).hexdigest(),notice))
            else:
                matches.append(entry)
        # Bound outstanding buffers independently of the number of matches.
        for start in range(0,len(matches),48):
            db.executemany("insert into records values(?,?,?)",pool.map(pack,matches[start:start+48]))
            if start%4800==0:
                print("Packed",start+min(48,len(matches)-start),"of",len(matches),flush=True)


def verify(path=DB):
    with database(path) as db:
        if db.execute("pragma integrity_check").fetchone()[0]!="ok" or db.execute("pragma foreign_key_check").fetchone():
            raise ValueError("Database integrity failure")
        names=set()
        for name,sha,body in db.execute("select * from notice"):
            if hashlib.sha256(body).hexdigest()!=sha:
                raise ValueError("Notice integrity failure")
            names.add(name)
        if names!={"README.txt","LICENSE.txt"}:
            raise ValueError("Missing archive notices")
        for sha,body in db.execute("select sha,body from records"):
            decode(sha,body)
        return {t:db.execute(f"select count(*) from {t}").fetchone()[0]
                for t in ("records","notice","studies","cohorts","daily")}


def build():
    archive,index,points=ROOT/"all_json.zip",ROOT/"world.db",ROOT/"science_replay.json.gz"
    with TemporaryDirectory(dir=ROOT) as work:
        staging=Path(work)/DB.name
        with closing(sqlite3.connect(staging)) as db, db:
            db.executescript(SCHEMA)
            for path in (archive,index,points):
                with path.open("rb") as stream:
                    sha=hashlib.file_digest(stream,"sha256").hexdigest()
                db.execute("insert into sources values(?,?)",(path.name,sha))
            add_records(db,archive)
            add_study(db,points)
            build_daily(db,index)
        report=verify(staging)
        os.replace(staging,DB)
        groups.cache_clear()
    return report


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--build",action="store_true")
    started=time.monotonic()
    print(build() if cli.parse_args().build else verify())
    print("Seconds",round(time.monotonic()-started,2))
