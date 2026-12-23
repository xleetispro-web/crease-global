"""Publish only fixed status codes from the managed Caddy child. Never persist its log or config."""
import json,subprocess,time
import core,release31

LABELS={
    'starting':'Certificate manager started. Waiting for a trusted certificate.',
    'http':'The authority is verifying the temporary challenge on TCP 80. Keep the redirect active.',
    'alpn':'The authority is verifying TLS on TCP 443. Keep the listener active.',
    'issued':'The authority issued the certificate. Waiting for the local HTTPS probe.',
    'quota':'The certificate authority reported a rate limit. Allow automatic retries or use your own verified domain.',
    'forbidden':'The authority rejected this name. Check its eligibility or use your own verified domain.',
    'caa':'The issuer is restricted by a CAA record. Ask the domain operator to review CAA.',
    'acmedns':'The authority reported a DNS error. Check public resolution and authoritative DNS.',
    'resolve':'A server DNS lookup failed. Check the resolver used by the service.',
    'challenge':'The authority could not validate the challenge response. Check the public host and challenge route.',
    'inbound':'The authority could not reach the challenge. Check inbound access and upstream filtering.',
    'clock':'The proxy reported a certificate validity or system time error. Verify the server clock.',
    'trust':'The service could not validate an upstream certificate. Check the Windows root store.',
    'storage':'The certificate manager reported a file access or storage error. Check the service profile and free disk.',
    'connect':'The certificate manager reported a connection failure. Verify outbound DNS and HTTPS.',
    'authority':'The certificate authority returned a service error. Automatic retries continue.',
    'other':'Certificate acquisition failed. The proxy did not report a recognized cause. Check CA and network access.'
}
def classify(line):
    try:
        row=json.loads(line)
        if not isinstance(row,dict):return
        logger=str(row.get('logger','')).lower()
        msg=str(row.get('msg','')).lower()
        if not (logger.startswith(('tls.obtain','tls.renew','tls.issuance','tls.cache.maintenance','http.acme_client')) or
                msg in ('trying to solve challenge','challenge failed','validating authorization','could not get certificate from issuer','will retry','certificate obtained successfully')):return
        if msg in ('certificate obtained successfully','certificate renewed successfully'):return 'issued'
        if msg=='trying to solve challenge':return {'http-01':'http','tls-alpn-01':'alpn'}.get(row.get('challenge_type'))
        if row.get('level') not in ('error','warn','fatal'):return
        full=line.decode('utf8','replace').lower()
        for code,checks in [
            ('quota',('rate limited','ratelimited','too many certificates','too many failed','too many requests','too many new orders','rate limit','http 429')),
            ('caa',(':caa','caa record','caa check')),
            ('forbidden',(':rejectedidentifier','forbidden by policy','not permitted to issue','prohibited identifier')),
            ('acmedns',('urn:ietf:params:acme:error:dns','dns problem','nxdomain','servfail')),
            ('clock',('not yet valid','certificate has expired','clock skew')),
            ('trust',('unknown authority','certificate verify failed','untrusted root')),
            ('storage',('access is denied','permission denied','read-only file','no space left','disk space','cannot create directory')),
            ('inbound',('urn:ietf:params:acme:error:connection','timeout during connect','fetching http://')),
            ('challenge',(':unauthorized','incorrect validation','challenge failed','badalpn','acme:error:tls')),
            ('resolve',('no such host','getaddrinfo','server misbehaving')),
            ('connect',('connectex','network is unreachable','connection refused','dial tcp','context deadline exceeded','i/o timeout')),
            ('authority',('serverinternal','service unavailable','http 503'))]:
            if any(term in full for term in checks):return code
        if msg in ('could not get certificate from issuer','challenge failed','will retry'):return 'other'
    except (ValueError,UnicodeError,RecursionError,TypeError):pass

def evidence(binding):
    f=core.DATA/'certificate36.json'
    try:
        if f.is_symlink() or not f.is_file() or f.stat().st_size>8192:return []
        data=json.loads(f.read_bytes())
        if data['binding']!=binding or not isinstance(data['steps'],list):return []
        return [dict(at=t,event=LABELS[k]) for t,k in data['steps'][-8:]
                if type(t)==int and time.time()-86400<t<=time.time()+2 and k in LABELS]
    except (OSError,ValueError,KeyError,TypeError,RecursionError):return []

def run(args,config,env,binding):
    history=[]
    def note(key):
        if key not in LABELS or (history and history[-1][1]==key):return
        history.append([int(time.time()),key])
        del history[:-8]
        try:
            release31.write(core.DATA/'certificate36.json',json.dumps(dict(binding=binding,steps=history)).encode())
        except Exception:pass  # A failure to write diagnostics must never stop hosting.
    note('starting')
    # The broker is already inside the service job. Inherit its lifetime, without a shell.
    with subprocess.Popen(args,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,
                          env=env,creationflags=subprocess.CREATE_NO_WINDOW) as child:
        try:
            child.stdin.write(config)
            child.stdin.close()
            while True:
                line=child.stderr.readline(65536)
                if not line:break
                code=classify(line)
                if code:note(code)
            return child.wait()
        finally:
            if child.poll() is None:child.terminate()
