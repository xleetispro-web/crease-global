"""Optional second TLS listener. Only controlled-beta routes reach the server."""
import re
def host(value):
    if not isinstance(value,str) or len(value)>253 or not re.fullmatch(r'(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}',value):
        raise ValueError('Enter the approved lower-case DNS hostname only.')
    return value
def config(profile,token):
    import tls_settings as t
    name=host(profile['host'])
    cert,key=[t.safe_file(profile[x]) for x in ('cert','key')]
    if t.sha(cert)!=profile['cert_hash'] or t.sha(key)!=profile['key_hash'] or t.memory_handshake(cert,key,name)!=profile['leaf']:
        raise ValueError('Check the external certificate, trust, hostname and file pins.')
    return '\nhttps://'+name+''' {
    tls "'''+cert.as_posix()+'" "'+key.as_posix()+'''"
    @allowed path / /favicon.ico /customer41.js /publicmatch41.js /probability41.js /customer41.css /publicbase41.css /Inter.ttf /stadium.jpg /site.json /logo.png /banner.png /api /api/beta /api/matches /api/visit /api/payments/notify /match40.css /robots.txt /sitemap.xml /privacy /match/* /competition/*
    handle @allowed {
        reverse_proxy 127.0.0.1:8765 {
            header_up -Forwarded
            header_up -X-Forwarded-*
            header_up -X-Real-IP
            header_up -Authorization
            header_up X-Crease-Peer {remote_host}
            header_up X-Crease-Gateway '''+token+'''
        }
    }
    handle {
        respond 403
    }
}
'''
if __name__=='__main__':
    import tls_settings as t,json,vault
    base=t.ROOT/'private'
    t.free_port(t.INTERNAL)
    gateway=t.load(base)
    if not gateway.secure:raise SystemExit('Configure the private HTTPS gateway first.')
    profile=dict(gateway._profile)
    if input('Type ENABLE BETA HTTPS or REMOVE BETA HTTPS: ')=='ENABLE BETA HTTPS':
        name=host(input('Authorized DNS name: ').strip())
        cert,key=[t.safe_file(input(k+' PEM full path: ').strip().strip('"')) for k in ('Chain','Key')]
        profile['beta']=dict(host=name,cert=str(cert),key=str(key),cert_hash=t.sha(cert),key_hash=t.sha(key),leaf=t.memory_handshake(cert,key,name))
        if input('Type the DNS name again to authorize serving beta accounts on port 443: ')!=name:raise SystemExit('Cancelled')
    elif input('Type REMOVE to disable the beta listener: ')=='REMOVE':profile.pop('beta',None)
    else:raise SystemExit('Cancelled')
    t.Gateway(profile).validate()
    vault.write(base/t.CONFIG,json.dumps(profile))
    print('Configuration validated and saved. Restart the supervisor.')
