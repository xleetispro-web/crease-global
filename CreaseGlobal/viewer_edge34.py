"""Narrow, read-only public origin. A guest grant cannot authorize a customer origin."""
import hashlib, ipaddress, json, os, re, socket, time
import core, tls_settings as tls, beta_edge
from version44 import VERSION

ROUTES=re.compile(r'/(?:|robots\.txt|sitemap\.xml|view34\.(?:js|css)|favicon\.ico|Inter\.ttf|publicbase41\.css|guest/(?:ui50/[a-zA-Z0-9_.-]{1,64}|(?:match|live)/(?:[1-9]\d{0,15}|s[a-f0-9]{20}|c(?:[1-9][0-9]{0,14}|wi_[0-9]{6})|w[a-f0-9]{12})|feed(?:/(?:[1-9]\d{0,15}|s[a-f0-9]{20}|c(?:[1-9][0-9]{0,14}|wi_[0-9]{6})|w[a-f0-9]{12}))?))',re.ASCII)
def sources(p):
    return ['sportmonks','sportradar','opencricket'] if p['domains'][p['primary']]['viewer34'].get('secondary') is True else ['sportmonks']
def allowed(env):
    return env.get('REQUEST_METHOD')=='GET' and ROUTES.fullmatch(env.get('PATH_INFO','')) is not None

def temporary(ip):
    if not ipaddress.IPv4Address(beta_edge.address(ip)).is_global:raise ValueError('Public IPv4 required')
    return 'crease-'+ip.replace('.','-')+'.sslip.io'

def wildcard(p,h):
    return bool(p.get('public') and p['bind']==p['public'] and h==temporary(p['public']))

def ports(ip,redirect):
    for number in ([443,80] if redirect else [443]):
        with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as sock:
            if hasattr(socket,'SO_EXCLUSIVEADDRUSE'):sock.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
            try:sock.bind((beta_edge.address(ip),number))
            except OSError:raise ValueError(f'Port {number} already reserved. Keep the current service and select a dedicated IP.') from None

def mode(p):
    return bool(p.get('primary') and p['domains'].get(p['primary'],{}).get('viewer34'))

def scope(p):
    from hosting44 import names
    fields='primary bind public capacity rpm until fixtures scores forecasts history research canonical guests registration'.split()
    grant=p['domains'][p['primary']]['viewer34']
    v=[[k,p[k]]for k in fields]+[names(p),sources(p),grant['redirect'],grant['rights'],grant['at']]
    if 'connection62' in grant:v.append(grant['connection62'])
    return hashlib.sha256(json.dumps(v,separators=(',',':'),sort_keys=True).encode()).hexdigest()

def ticket(g,p):
    import hosting44 as host
    if not (mode(p) and g.secure and getattr(g,'managed44',False) and g.beta_host==p['primary']
            and g._profile['beta']['bind']==p['bind'] and host.verified(p) and p['guests']
            and not p['registration'] and not p['research'] and p['online'] and time.time()<p['until']
            and host.names(p)==[p['primary']] and (core.DATA/'server35.flag').is_file()
            and not (core.DATA/tls.REVIEW).exists()):return
    a=p['domains'][p['primary']]['viewer34']
    if a['digest']!=scope(p) or time.time()<a['at'] or p['capacity']>32:return
    if (p['fixtures'] or p['scores'] or p['forecasts'] or p['history']) and not a['rights']:return
    if a['tls']!=tls.sha(core.DATA/tls.CONFIG):return
    return dict(mode='viewer',host=g.beta_host,limit=p['capacity'],until=p['until'],contact='',version=VERSION)

def launch(g,p,q):
    import hosting44 as host
    if not g.secure or not (core.DATA/'server35.flag').is_file():raise ValueError('Launch from the protected server installation.')
    if p['online']:raise ValueError('Close the current public listener before changing the launch scope.')
    ip=beta_edge.address(q['bind'])
    if ip not in host.interfaces():raise ValueError('Select a local address on this server.')
    if q.get('temporary') is True:
        h=temporary(ip)
        if any(x['enabled'] and k!=h for k,x in p['domains'].items()):raise ValueError('Keep the current enabled domain or disable it first.')
        p.update(bind=ip,public=ip,primary=h)
        p['domains'].setdefault(h,dict(proof=os.urandom(20).hex(),enabled=False,verified=0))
        p['domains'][h].update(enabled=True)
    else:
        h=p['primary']
        if not h or ip!=p['bind'] or host.names(p)!=[h]:raise ValueError('Enable one verified primary domain first.')
    if not host.ownership(p,h):raise ValueError('DNS does not resolve exclusively to this verified server.')
    x=p['domains'][h]
    x.update(verified=int(time.time()),expiry=0,checked=0,http=None)
    redirect=q.get('redirect') is True
    ports(ip,redirect)
    reference=q.get('reference','').strip()
    categories=('fixtures','scores','forecasts','history')
    grants={k:q.get(k) is True for k in categories}
    if any(grants.values()):
        if not (grants['fixtures'] and q.get('rights') is True and 3<=len(reference)<=180 and reference.isprintable()):
            raise ValueError('Verify written public display scope and enter its reference for the selected categories.')
        if grants['forecasts'] and not grants['scores']:raise ValueError('Forecasts require permission to show scores.')
    until=q.get('until')
    if type(until)is not int or not time.time()<until<=time.time()+366*86400:raise ValueError('Choose a future review date within one year and within actual permissions.')
    p.update(grants,online=True,guests=True,registration=False,maintenance=False,research=False,
             canonical=False,until=until,capacity=min(32,p['capacity']))
    x['viewer34']=a=dict(redirect=redirect,secondary=q.get('secondary') is True,rights=hashlib.sha256(reference.encode()).hexdigest() if any(grants.values()) else '',
                         at=int(time.time()),tls=tls.sha(core.DATA/tls.CONFIG))
    a['digest']=scope(p)
    host.validate(p)
    host.preflight(g,p)

def rescope(g,p,q,*,connection=None):
    """Change publication on the already verified host without changing the proxy or its trust."""
    import hosting44 as h,open_results40
    if not ticket(g,p) or p['maintenance'] or not h.ownership(p,p['primary']):
        raise ValueError('Recheck the running guest site and DNS first.')
    a=p['domains'][p['primary']]['viewer34']
    if q.get('scope')!=a['digest'] or q.get('host')!=p['primary']:raise ValueError('Refresh the hosting page.')
    categories=('fixtures','scores','forecasts','history')
    if not all(type(q.get(k)) is bool for k in categories):raise ValueError('Choose each public category.')
    if (q['scores'] or q['history']) and not q['fixtures'] or q['forecasts'] and not q['scores']:
        raise ValueError('Scores and results need fixtures. Forecasts also need scores.')
    old_open=open_results40.permit(p)
    import members44
    prior=members44.grant(p)
    keep=q.get('keepCustomers',False)
    if type(keep) is not bool:raise ValueError('Review free access.')
    if keep and (not prior or prior.get('at')!=q.get('accessRevision') or not g.ready()):
        raise ValueError('Customer settings changed. Refresh and review again.')
    # Never carry another source along under a primary-only approval.
    rights=''
    if q['fixtures']:
        ref=q.get('reference','').strip()
        if not (q.get('rights') is True and ref.isprintable() and 3<=len(ref)<=180):
            raise ValueError('Supply the applicable agreement or consent reference.')
        if type(q.get('until')) is not int or not time.time()<q['until']<=p['until']:
            raise ValueError('Use an expiry within the current launch approval.')
        rights=hashlib.sha256(ref.encode()).hexdigest()
        p['until']=q['until']
    slots=q.get('requestSlots',p['capacity'])
    if type(slots) is not int or not 1<=slots<=32:
        raise ValueError('Use 1–32 simultaneous HTTP requests for the free viewer.')
    p['capacity']=slots
    p.update({k:q[k] for k in categories})
    a.pop('members44',None)
    a.update(secondary=False,rights=rights,at=int(time.time()))
    a.pop('connection62',None)
    if connection:
        import connections62
        if not rights or not all(q[k]==v for k,v in connections62.fields(connection['kind']).items()):
            raise ValueError('Connection and approved categories differ.')
        a['connection62']=connection
    a['digest']=scope(p)
    if keep:
        # Same host only, with explicit reconfirmation and no extension of access.
        import accounts40,public35,beta23
        mail=public35.settings(g)
        with core.db() as c:
            if (not accounts40.configured(c) or not beta23.policy(c)
                or not mail and (core.DATA/'mail35.dpapi').exists()
                or bool(mail)!=(prior['mode']=='mail') or p['until']>prior['until']):
                raise ValueError('Review customer access separately.')
        a['members44']=dict(prior,scope=a['digest'],until=p['until'],reconfirmed=time.time())
        if not members44.grant(p):raise ValueError('Review customer access separately.')
    if old_open:a['open40'].update(scope=a['digest'],until=p['until'])
    else:a.pop('open40',None)
    h.validate(p)
    if not ticket(g,p):raise ValueError('Invalid publication scope.')
    h.preflight(g,p)

def config(p,proof,port,host):
    import issuer37
    if not re.fullmatch('[A-Za-z0-9_-]{40,128}',proof):raise ValueError()
    h=beta_edge.host(host)
    ip=beta_edge.address(p['bind'])
    # ACME validation may use HTTP only when the owner has enabled this exact port-80 host.
    challenge='' if p['domains'][h]['viewer34']['redirect'] else '\n   disable_http_challenge'
    def upstream(n):
        return f"""reverse_proxy 127.0.0.1:{n} {{
   flush_interval -1
   header_up -Forwarded
   header_up -X-Forwarded-*
   header_up -X-Real-IP
   header_up -X-Crease-Client
   header_up -X-Crease-Factor
   header_up -X-Original-URL
   header_up -X-Rewrite-URL
   header_up -Cookie
   header_up -Authorization
   header_up Host {h}
   header_up X-Crease-Peer {{remote_host}}
   header_up X-Crease-Gateway {proof}
   header_down -Set-Cookie
  }}"""
    import members44
    members=''
    if members44.grant(p):
        # Cookies and the client marker are required only for these exact customer requests.
        proxy=upstream(port).replace('header_up -Cookie','').replace('header_down -Set-Cookie','').replace('header_up -X-Crease-Client','')
        members+=f"""
 @playMembers {{
  method GET POST
  path /api/play/v1
 }}
 handle @playMembers {{
  request_body {{
   max_size 65536
  }}
  {proxy}
 }}
"""
        for method,paths in [('GET',members44.READ),('POST',members44.WRITE)]:
            members+=f"""
 @members{method} {{
  method {method}
  path {' '.join(paths)}
 }}
 handle @members{method} {{
  request_body {{
   max_size 8192
  }}
  {proxy}
 }}
"""
    body=f"""{{
 admin off
 persist_config off
 auto_https disable_redirects
 skip_install_trust
 log default {{
  output stderr
  format filter {{
   wrap json
   fields {{
    request>headers>Rs-Api-Key delete
   }}
  }}
 }}
 servers {{
  protocols h1 h2
 }}
}}
https://{h} {{
 bind {ip}
 tls {{
  issuer acme {{
   dir https://acme-v02.api.letsencrypt.org/directory
   trusted_roots "{issuer37.root_file()}"{challenge}
  }}
 }}
 @cricketHook {{
  method POST
  path /push/roanuz
 }}
 handle @cricketHook {{
  request_body {{
   max_size 491520
  }}
  {upstream(port)}
 }}
 @changes {{
  method GET
  path /guest/events /play/change/*
 }}
 handle @changes {{
  {upstream(port+1)}
 }}
{members} @pages {{
  method GET
  path / /play /play/* /api/play/v1 /robots.txt /sitemap.xml /guest/* /view34.js /view34.css /favicon.ico /Inter.ttf /publicbase41.css
 }}
 handle @pages {{
  {upstream(port)}
 }}
 handle {{
  respond 403
 }}
}}
"""
    if p['domains'][h]['viewer34']['redirect']:
        body+=f"""http://{h} {{
 bind {ip}
 redir https://{h}{{uri}} 308
}}
"""
    return body.encode('ascii')
