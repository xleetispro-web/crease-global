"""Owner scheduling holds. Every dispatch still needs its existing provider grants."""
import threading
import time
import json
import core
import release31
import vault

CHANNELS = {
    'gating44':'Dynamic Context-Aware Engine Gating (shadow)',
    'providers':'Live providers', 'discovery':'Fixture discovery', 'major':'Sportmonks Major',
    'major_context':'Major context', 'public_rss':'RSS news', 'gemini':'Gemini news and weather',
    'weather':'Open-Meteo weather', 'conditions':'Condition bulletins', 'pitch':'Pitch intelligence',
    'intel':'News intelligence', 'gnews':'Headlines', 'research':'Evidence collection',
    'trial_fields':'Provider field checks', 'trial_history':'Provider history',
    'local_topics':'Local research', 'live_validation':'Independent validation',
    'meta42':'Meta research', 'memory37':'Learning worker', 'offsite38':'Offsite backups',
    'paired_sync':'Paired synchronization', 'outcomes34':'Outcome reconciliation',
    'relay38':'Relay', 'util35':'Resource monitoring', 'feeds':'Commentary and local feeds'
}
LOCK = threading.RLock()
LAST = {}


def settings():
    path = core.DATA/'channels44.dpapi'
    if not path.exists():
        return dict(paused=['gating44'], history=[])
    return json.loads(vault.read(path))


def paused(name):
    if name not in CHANNELS:
        return False
    with LOCK:
        try:
            return name in settings()['paused']
        except (ValueError, KeyError, TypeError, OSError):
            return True


def observed(name, state):
    with LOCK:
        LAST[name] = dict(at=time.time(),state=state)


def control(q):
    with LOCK:
        data = settings()
        if q['op']=='hold44':
            name = q['channel']
            hold = q['hold']
            if name not in CHANNELS or type(hold) is not bool:
                raise ValueError('Unknown channel')
            active = set(data['paused'])
            if hold:
                active.add(name)
            else:
                active.discard(name)
            data['paused'] = sorted(active)
            data['history'] = (data['history']+[dict(at=time.time(),name=name,hold=hold)])[-60:]
            release31.write(core.DATA/'channels44.dpapi',vault.transform(json.dumps(data).encode(),True))
        return dict(history=data['history'],channels=[
            dict(name=name,label=label,hold=name in data['paused'],last=LAST.get(name))
            for name,label in CHANNELS.items()])
