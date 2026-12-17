"""Local operations data. No external calls."""
import json, time, shutil, os
from pathlib import Path
import discovery

def manual(data):
    f=data/'fixtures.json'
    if not f.exists():return []
    try:
        if f.is_symlink() or f.stat().st_size>100000:raise ValueError
        rows=json.loads(f.read_bytes())
        if not isinstance(rows,list):raise ValueError
        return sorted([dict(start=x['start'],name=x['name'],venue=x['venue'],competition=x['competition'],
                            source='Manual',provider_id='',format='Unknown',gender='Unknown',
                            status='Scheduled',synced_at=None)
            for x in rows if isinstance(x,dict) and type(x.get('start')) is int and
            time.time()<x['start']<4102444800 and all(isinstance(x.get(k),str) and 0<len(x[k])<=160
               and x[k].isprintable() and not set('<>').intersection(x[k])
               for k in ('name','venue','competition'))],key=lambda x:x['start'])[:100]
    except (OSError,ValueError,RecursionError):return []

def fixtures(data):
    """Merge only identical names, time, venue and competition. Never auto-map live identities."""
    data=Path(data)
    groups={}
    for item in discovery.read(data)+manual(data):
        key=(item["start"],*(item[k].casefold() for k in ("name","venue","competition")))
        groups.setdefault(key,[]).append(item)
    rows=[]
    for key in sorted(groups):
        group=groups[key]
        # Two events from a single source or conflicting divisions can be distinct games.
        known={k:{r[k] for r in group if r[k]!="Unknown"} for k in ("format","gender")}
        if len({r["source"] for r in group})!=len(group) or any(len(v)>1 for v in known.values()):
            rows.extend(group)
            continue
        row=dict(group[0])
        row["source"]=" + ".join(r["source"] for r in group)
        row["provider_id"]=" + ".join(r["provider_id"] for r in group if r["provider_id"])
        row["synced_at"]=min((r["synced_at"] for r in group if r["synced_at"]),default=None)
        row.update({k:next(iter(v),"Unknown") for k,v in known.items()})
        rows.append(row)
    return rows[:500]

def health(data):
    result={'Logical CPUs':os.cpu_count(),'Free disk':f'{shutil.disk_usage(data).free/2**30:.1f} GiB'}
    if os.name=='nt':
        import ctypes
        fields=(ctypes.c_ulonglong*8)()
        fields[0]=64
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(fields)):
            result['System memory used']=f'{fields[0]>>32}%'
            result['Available memory']=f'{fields[2]/2**30:.1f} GiB'
    return result

