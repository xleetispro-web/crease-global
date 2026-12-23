"""One-shot Windows hosting broker. Receives only a loopback proof and expected binding digest."""
import re,subprocess,sys
import bootstrap,core,hosting44 as host,tls_settings as tls
import instance49
instance49.ports()

def run(line):
    token,expected=line.strip().split(' ')
    host.check(re.fullmatch('[A-Za-z0-9_-]{40,128}',token) and re.fullmatch('[0-9a-f]{64}',expected))
    host.check(core.DATA==(core.ROOT/'private').resolve() and (core.DATA/'server35.flag').is_file())
    bootstrap.verify_app(core.ROOT)
    g=tls.load(core.DATA)
    host.check(g.secure and not g.beta_host)
    g._proof=token
    p=host.read()['policy']
    host.attach(g,p)
    host.check(host.key(p)==expected and p['online'] and host.authorize(g,p))
    host.preflight(g,p)
    host.check(all(host.ownership(p,h) for h in host.names(p)))
    import viewer_edge34
    if viewer_edge34.mode(p):
        viewer_edge34.ports(p['bind'],p['domains'][p['primary']]['viewer34']['redirect'])
    else:host.beta_edge.available(p['bind'])
    host.check(host.read()['policy']==p and host.authorize(g,p))
    args,body=host.command(g,p,'run')
    import os
    env=os.environ.copy()
    if viewer_edge34.mode(p):
        directory=core.DATA/'viewer-certs34'
        directory.mkdir(exist_ok=True)
        host.check(directory.is_dir() and not directory.is_symlink() and not directory.is_junction())
        env.update(APPDATA=str(directory),XDG_DATA_HOME=str(directory),XDG_CONFIG_HOME=str(directory))
        import certificate36
        return certificate36.run(args,body,env,expected)
    # The parent has already attached this process to its kill-on-close Windows job.
    return subprocess.run(args,input=body,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                          creationflags=subprocess.CREATE_NO_WINDOW).returncode

if __name__=='__main__':
    try:raise SystemExit(run(sys.stdin.readline(220)))
    except Exception:raise SystemExit(1) from None
