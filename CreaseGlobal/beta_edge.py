"""Optional second TLS listener. Only controlled-beta routes reach the server."""
import re,ipaddress,socket
def address(value):
    ip=ipaddress.IPv4Address(value)
    if (type(value)is not str or str(ip)!=value or ip.is_loopback or ip.is_link_local
            or ip.is_multicast or ip.is_unspecified or ip.is_reserved or value.startswith('0.')):
        raise ValueError('Use the dedicated local IPv4 interface for this website only.')
    return str(ip)
def available(value):
    """Never take over an existing binding. Test only the exact interface assigned to us."""
    ip=address(value)
    with socket.socket(socket.AF_INET,socket.SOCK_STREAM)as s:
        if hasattr(socket,'SO_EXCLUSIVEADDRUSE'):s.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
        try:s.bind((ip,443))
        except OSError as e:raise ValueError('The dedicated HTTPS endpoint is unavailable. Existing bindings are unchanged.')from e
def host(value):
    if not isinstance(value,str) or len(value)>253 or not re.fullmatch(r'(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}',value):
        raise ValueError('Enter the approved lower-case DNS hostname only.')
    return value
def config(profile,token):
    import tls_settings as t
    name=host(profile['host'])
    ip=address(profile['bind'])
    if not re.fullmatch('[A-Za-z0-9_-]{40,128}',token):raise ValueError('Invalid local proxy proof')
    cert,key=[t.safe_file(profile[x]) for x in ('cert','key')]
    if t.sha(cert)!=profile['cert_hash'] or t.sha(key)!=profile['key_hash'] or t.memory_handshake(cert,key,name)!=profile['leaf']:
        raise ValueError('Check the external certificate, trust, hostname and file pins.')
    return '\nhttps://'+name+''' {
    bind '''+ip+'''
    tls "'''+cert.as_posix()+'" "'+key.as_posix()+'''"
''' + routes(name,token)+'}\n'

def routes(name,token,guest_only=False):
    import tls_settings as t
    host(name)
    if not re.fullmatch('[A-Za-z0-9_-]{40,128}',token):raise ValueError()
    stream='''    @stream {
        path /api/stream/*
        method GET
    }
    handle @stream {
        reverse_proxy 127.0.0.1:'''+str(t.INTERNAL+1)+''' {
            flush_interval -1
            header_up -Forwarded
            header_up -X-Forwarded-*
            header_up -X-Real-IP
            header_up -Authorization
            header_up -X-Crease-Factor
            header_up Host '''+name+'''
            header_up X-Crease-Peer {remote_host}
            header_up X-Crease-Gateway '''+token+'''
        }
    }
'''
    paths='/ /guest/* /privacy /publicbase41.css /Inter.ttf'
    if not guest_only:paths+=' /account /favicon.ico /customer41.js /publicmatch41.js /probability41.js /customer41.css /stadium.jpg /site.json /logo.png /banner.png /api /api/beta /api/matches /api/visit /api/payments/notify /match40.css /robots.txt /sitemap.xml /match/* /competition/*'
    return ('' if guest_only else stream)+'    @allowed path '+paths+'''
    handle @allowed {
        reverse_proxy 127.0.0.1:'''+str(t.INTERNAL)+''' {
            header_up -Forwarded
            header_up -X-Forwarded-*
            header_up -X-Real-IP
            header_up -Authorization
            header_up -X-Crease-Factor
            header_up Host '''+name+'''
            header_up X-Crease-Peer {remote_host}
            header_up X-Crease-Gateway '''+token+'''
        }
    }
    handle {
        respond 403
    }
'''
if __name__=='__main__':
    import tls_settings as t,json,vault
    base=t.ROOT/'private'
    t.free_port(t.INTERNAL)
    gateway=t.load(base)
    if not gateway.secure:raise SystemExit('Configure the private HTTPS gateway first.')
    profile=dict(gateway._profile)
    choice=input('Type ENABLE BETA HTTPS or REMOVE BETA HTTPS > ')
    if choice=='ENABLE BETA HTTPS':
        name=host(input('Authorized DNS name: ').strip())
        ip=address(input('Dedicated local IPv4 address for Crease Global only > ').strip())
        available(ip)
        cert,key=[t.safe_file(input(k+' PEM full path: ').strip().strip('"')) for k in ('Chain','Key')]
        profile['beta']=dict(host=name,bind=ip,cert=str(cert),key=str(key),cert_hash=t.sha(cert),key_hash=t.sha(key),leaf=t.memory_handshake(cert,key,name))
        if input('Confirm this dedicated binding by typing the DNS name again > ')!=name:raise SystemExit('Cancelled')
    elif choice=='REMOVE BETA HTTPS'and input('Type REMOVE to disable the beta listener: ')=='REMOVE':profile.pop('beta',None)
    else:raise SystemExit('Cancelled')
    t.Gateway(profile).validate()
    vault.write(base/t.CONFIG,json.dumps(profile))
    print('Configuration saved. The public listener requires a separate release approval.')
