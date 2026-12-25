"""Offline capacity evidence checks. Never generates traffic or declares deployment safe.

preflight54 samples are serial diagnostics. Never pool them into an active-user
result. Pass a separate recovery sample to record recovery without erasing the
initial failure. A matching public script only proves that static asset.

An optional isolated test driver export uses one JSON object per 10-second
interval of sustained load after warm-up. Omit ramp gaps, but never omit a
window in a stage. Merge generator histograms only within a synchronized
window. Members/guests are counts of distinct useful sessions, not sockets,
registrations, cumulative user IDs or requests. readMs and lagMs are lists of
individual milliseconds, never averages or provider polling delay. Server
health, crash/oom, memory growth and backlog flags come from an independent
monitor. Receipt to client clocks must be synchronized. The final line is
a separate recovery summary covering reconnects, deauthorization and service
recovery. No cookies, credentials, request bodies or customer IDs in any row.

Example field names and negative contracts are in check_qualification54.py.
Statistics are admissibility checks only. The deployment reviewer must also
verify original telemetry, driver identities and representative fixtures.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from preflight54 import held, quantiles

STAGES=(25,50,100,250,500)

def number(value):
    return type(value) in (float,int) and math.isfinite(value) and value>=0

def require(condition,reason):
    if not condition:raise ValueError(reason)

def analyze(serial,recovery):
    rows=serial['readings']
    sample=serial.get('stop')
    worst=max(rows,key=lambda r:r['total'])
    root={k:worst[k] for k in ('view','dns','tcp','tls','ttfb','body','bytes','total') if k in worst}
    phases={k:root[k] for k in ('dns','tcp','tls','ttfb','body') if k in root}
    if phases:root['largestObservedPhase']=max(phases,key=phases.get)
    rr=recovery['readings']
    recovered=(len(rr)==5 and not recovery.get('stop') and recovery['origin']==serial['origin']
               and recovery['start']>serial['end']
               and all(not held(rr[:n]) for n in range(1,len(rr)+1))
               and all(r.get('encoding')=='gzip' for r in rr)
               and all(any(r['view']==k and r.get('idMatched') is True for r in rr) for k in ('scheduled','completed')))
    reasons=[]
    if sample or not rows or any(held(rows[:n]) for n in range(1,len(rows)+1)):
        reasons.append(sample or 'Latency or identity guard')
    if not recovered:reasons.append('No separate clean gzip recovery with both detail IDs')
    if not serial.get('viewer',{}).get('matchesStaging'):reasons.append('Candidate viewer does not match public viewer')
    if not serial.get('counts',{}).get('Live'):reasons.append('No actual public live fixture in sample')
    sizes={enc:[r['bytes'] for r in rows+rr if r.get('view')=='directory' and r.get('encoding')==enc and r.get('http')==200] for enc in ('gzip','identity')}
    return dict(serialOnly=True,initialStop=sample,slowest=root,recoveryClean=recovered,
                recoveryMs=quantiles([r['total'] for r in rr]),directoryBodySizes=sizes,
                unresolved=reasons,qualifiedUsers=None,
                additionalProof='A matching protected deployment, approved member/guest test mix, synchronized load generators, resource telemetry and sustained stage receipts are still required.')

def audit(rows):
    it=iter(rows)
    first=next(it,None)
    require(isinstance(first,dict) and first.get('scope') in ('isolated-replay','approved-https','offline-test'),'Unknown run scope')
    for field in ('authenticatedMix','sameBuild','sameAdmission','monitored','clockSync','https','approved'):
        require(first.get(field) is True,'Missing prerequisite '+field)
    result={'scope':first['scope'],'stages':[]}
    sample=next(it,None)
    lastEnd=None
    for target in STAGES:
        reads=[];updates=[]
        sums=dict.fromkeys(('reads','errors','switches','profileOpens','providerCalls','bytes','disconnects','homeReads','matchReads','insightOpens','insightCloses','streamUpdates','streamReconnects'),0)
        peaks=dict.fromkeys(('hostCpuPct','processMiB','dbWaitMs','queued','connections'),0)
        minimum=None
        n=0
        while sample and sample.get('target')==target:
            require(type(sample['utcSecond']) is int and sample['utcSecond']>=0,'Invalid timestamp')
            require(lastEnd is None or (sample['utcSecond']==lastEnd if n else sample['utcSecond']>=lastEnd),'Incomplete or duplicate telemetry')
            for k in (*sums,'members','guests','connections'):
                require(type(sample.get(k)) is int and sample[k]>=0,'Invalid count '+k)
            require(sample['members']>0 and sample['guests']>0 and sample['members']+sample['guests']==target,'Sessions were not all useful')
            require(sample['connections']>0,'Missing stream activity')
            for field in ('cacheWaitMs','tlsMs'):
                require(number(sample.get(field)),'Missing '+field)
                peaks[field]=max(peaks.get(field,0),sample[field])
            for k in ('memoryGrowth','saturated','backlogGrowth','oom','crashed','customerErrors'):
                require(sample.get(k) is False,'Stop on '+k)
            for k in peaks:
                require(number(sample.get(k)),'Invalid host telemetry')
                peaks[k]=max(peaks[k],sample[k])
            require(sample['hostCpuPct']<=100 and sample['processMiB']>0,'Invalid resource sample')
            free=sample['freeMiB']
            require(number(free) and free>=1024,'Insufficient RAM')
            minimum=free if minimum is None else min(minimum,free)
            for k in sums:sums[k]+=sample[k]
            for k in ('readMs','lagMs'):
                require(isinstance(sample[k],list) and all(number(x) for x in sample[k]),'Bad latency sample')
            require(len(sample['readMs'])+sample['errors']==sample['reads'],'Incomplete read accounting')
            reads.extend(sample['readMs']);updates.extend(sample['lagMs'])
            lastEnd=sample['utcSecond']+10
            n+=1
            sample=next(it,None)
        require(n>=1 and (target!=500 or n>=180),'Incomplete stage '+str(target))
        require(reads and updates and sums['switches'] and sums['profileOpens'],'Missing workload')
        require(all(sums[k]>0 for k in ('homeReads','matchReads','insightOpens','insightCloses','streamUpdates')),'Missing match, panel or stream activity')
        require(sums['homeReads']+sums['matchReads']<=sums['reads'],'Duplicate read attribution')
        require(sums['streamUpdates']>=len(updates),'More update samples than delivered updates')
        require(peaks['connections']>0,'Missing concurrent stream sessions')
        require(100*sums['errors']<sums['reads'],'Request error rate at least 1%')
        http=quantiles(reads);lag=quantiles(updates)
        require(http['95']<=1000 and http['99']<=2500 and lag['95']<=2000,'Latency gate failed')
        result['stages'].append(dict(users=target,duration=n*10,httpMs=http,receiptMs=lag,
                ratesPerSec=dict(reads=sums['reads']/(10*n),bytes=sums['bytes']/(10*n)),totals=sums,peak=peaks,minFreeMiB=minimum))
    require(sample and sample.get('kind')=='recovery' and next(it,None) is None,'Missing recovery or extra windows')
    for field in ('recovered','reconnected','accessRevoked','staleSuppressed'):
        require(sample.get(field) is True,'Missing recovery control '+field)
    result['status']='Threshold evidence complete for stated scope only. Requires independent review.'
    return result

def main():
    parser=argparse.ArgumentParser(description='Offline 500-user gate audit. No load generation.')
    parser.add_argument('preflight',type=Path)
    parser.add_argument('recovery',type=Path)
    parser.add_argument('--windows',type=Path,help='Optional independent controlled load-test JSONL')
    cfg=parser.parse_args()
    result=analyze(json.loads(cfg.preflight.read_bytes()),json.loads(cfg.recovery.read_bytes()))
    if cfg.windows:
        digest=hashlib.sha256()
        with cfg.windows.open('rb') as inp:
            def records():
                for raw in inp:
                    require(len(raw)<=5_000_000,'Oversized telemetry row')
                    digest.update(raw)
                    yield json.loads(raw)
            result['separateRun']=audit(records())
            result['runSHA256']=digest.hexdigest()
    print(json.dumps(result,indent=2))
    # Serial diagnostic evidence alone can never certify the active-user gate.
    if not cfg.windows or result.get('separateRun',{}).get('scope')!='approved-https':return 2
    return 0

if __name__=='__main__':
    try:raise SystemExit(main())
    except (ValueError,KeyError,TypeError,OSError,OverflowError,AttributeError) as error:
        print('HOLD. Invalid or insufficient capacity evidence.',type(error).__name__,file=sys.stderr)
        raise SystemExit(2)

