"""Private Caddy TLS gateway. Does not provision or install certificates."""
from contextlib import contextmanager
from pathlib import Path
import ctypes, hashlib, http.client, json, os, re, secrets, socket, ssl, subprocess, sys, time
import vault
ROOT=Path(__file__).resolve().parent
LOOPBACK='127.0.0.1'
INTERNAL=8765
EXTERNAL=8443
REVIEW='restore-review.pending'
CONFIG='gateway.dpapi'

# Through stdin only. No command-line, environment or persistent proxy secret.
CADDYFILE="""{
    admin off
    auto_https off
    persist_config off
    skip_install_trust
    ocsp_stapling off
    default_sni 127.0.0.1
    servers {
        protocols h1 h2
        timeouts {
            read_header 5s
            read_body 12s
            idle 60s
        }
    }
}
https://:8443 {
    bind 127.0.0.1
    @otherhost not host 127.0.0.1
    respond @otherhost 403
    tls "__CERT__" "__KEY__" {
        protocols tls1.2 tls1.3
    }
    reverse_proxy 127.0.0.1:8765 {
        header_up -Forwarded
        header_up -X-Forwarded-*
        header_up -X-Real-IP
        header_up X-Crease-Gateway __TOKEN__
    }
}
"""

def safe_file(name,*,template=True):
    p=Path(name)
    if (not p.is_absolute() or not re.fullmatch('[a-zA-Z]:',p.drive)
            or any(':' in part for part in p.parts[1:]) or '..' in p.parts
            or p.is_symlink() or not p.is_file() or p.resolve().drive.lower()!=p.drive.lower()
            or (template and any(c in str(p.resolve()) for c in '"\r\n{}$'))):
        raise ValueError('Use a normal absolute local file without placeholders.')
    return p.resolve()

def sha(p):
    with p.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()

def memory_handshake(cert,key,hostname=LOOPBACK):
    """Test certificate/key, trust, expiry and IP identity with no listener."""
    server=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    server.minimum_version=ssl.TLSVersion.TLSv1_2
    server.load_cert_chain(cert,key,password=lambda:b'')
    client=ssl.create_default_context()
    cin,cout,sin,sout=[ssl.MemoryBIO() for _ in range(4)]
    incoming=server.wrap_bio(sin,sout,server_side=True)
    outgoing=client.wrap_bio(cin,cout,server_hostname=hostname)
    for _ in range(20):
        complete=True
        for channel,src,dst in ((outgoing,cout,sin),(incoming,sout,cin)):
            try:
                channel.do_handshake()
            except ssl.SSLWantReadError:
                complete=False
            if src.pending:
                dst.write(src.read())
        if complete:
            return hashlib.sha256(outgoing.getpeercert(binary_form=True)).hexdigest()
    raise ValueError('TLS handshake did not complete.')

def free_port(port):
    with socket.socket() as s:
        if os.name=='nt':
            s.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
        try:s.bind((LOOPBACK,port))
        except OSError as exc:raise ValueError(f'Port {port} is busy. Stop other instances first.') from exc

@contextmanager
def job(process):
    """Windows x64 JOBOBJECT_EXTENDED_LIMIT_INFORMATION, JobObjectExtendedLimitInformation=9."""
    from ctypes import wintypes as w
    k=ctypes.WinDLL('kernel32',use_last_error=True)
    k.CreateJobObjectW.restype=w.HANDLE
    k.SetInformationJobObject.argtypes=[w.HANDLE,ctypes.c_int,ctypes.c_void_p,w.DWORD]
    k.AssignProcessToJobObject.argtypes=[w.HANDLE,w.HANDLE]
    k.CloseHandle.argtypes=[w.HANDLE]
    if ctypes.sizeof(ctypes.c_void_p)!=8:
        raise ValueError('Windows x64 required.')
    limits=ctypes.create_string_buffer(144)
    ctypes.c_uint32.from_buffer(limits,16).value=0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    handle=k.CreateJobObjectW(None,None)
    if not handle:raise ctypes.WinError(ctypes.get_last_error())
    try:
        if (not k.SetInformationJobObject(handle,9,ctypes.byref(limits),ctypes.sizeof(limits))
                or not k.AssignProcessToJobObject(handle,int(process._handle))):
            raise ctypes.WinError(ctypes.get_last_error())
        yield
    finally:k.CloseHandle(handle)

class Gateway:
    def __init__(self,profile=None):
        self.secure=profile is not None
        self.port=EXTERNAL if self.secure else INTERNAL
        self.host=f'{LOOPBACK}:{self.port}'
        self.origin=('https://' if self.secure else 'http://')+self.host
        self._proof=secrets.token_urlsafe(36) if self.secure else None
        self._profile=profile
        self.beta_host=None
        if profile and 'beta' in profile:
            import beta_edge
            self.beta_host=beta_edge.host(profile['beta']['host'])

    def accepts(self,env):
        external=self.beta_host and env.get('HTTP_HOST')==self.beta_host
        origin='https://'+self.beta_host if external else self.origin
        if ((not external and env.get('HTTP_HOST')!=self.host) or env.get('HTTP_ORIGIN',origin)!=origin
                or env.get('REMOTE_ADDR',None if self.secure else LOOPBACK)!=LOOPBACK):
            return False
        if any(k.startswith('HTTP_X_FORWARDED') or k in
               ('HTTP_FORWARDED','HTTP_X_REAL_IP','HTTP_X_ORIGINAL_URL','HTTP_X_REWRITE_URL') for k in env):
            return False
        token=env.get('HTTP_X_CREASE_GATEWAY')
        if self.secure:
            return isinstance(token,str) and token.isascii() and secrets.compare_digest(token,self._proof)
        return token is None

    def ready(self,timeout=4):
        conn=(http.client.HTTPSConnection if self.secure else http.client.HTTPConnection)(
             LOOPBACK,self.port,timeout=timeout)
        try:
            conn.connect()
            if self.secure and hashlib.sha256(conn.sock.getpeercert(binary_form=True)).hexdigest()!=self._profile['leaf']:
                return False
            conn.request('GET','/health')
            r=conn.getresponse()
            return r.status==200 and json.loads(r.read(512)).get('up') is True
        except (OSError,ValueError,AttributeError,http.client.HTTPException):
            return False
        finally:conn.close()

    def _arguments(self,action):
        files=self._profile['files']
        if set(files)!=set(('proxy','cert','key')):raise ValueError('Invalid HTTPS configuration.')
        paths={}
        for name,(filename,pin) in files.items():
            p=safe_file(filename)
            if sha(p)!=pin:raise ValueError('Pinned gateway files changed. Reauthorize.')
            paths[name]=p
        if paths['proxy'].suffix.lower()!='.exe' or memory_handshake(paths['cert'],paths['key'])!=self._profile['leaf']:
            raise ValueError('Expected a pinned Windows executable and trusted certificate.')
        values={'CERT':paths['cert'].as_posix(),'KEY':paths['key'].as_posix(),'TOKEN':self._proof}
        config=re.sub(r'__(CERT|KEY|TOKEN)__',lambda m:values[m[1]],CADDYFILE)
        if self.beta_host and self._profile['beta'].get('bind'):
            import beta_edge,launch43
            # Always validate candidate syntax. Do not bind a public interface until approval.
            if action=='validate' or launch43.profile(self):
                if action=='run':
                    # Never proxy credentials to a listener already occupying the event stream port.
                    import stream43
                    if stream43.GLOBAL is None:raise ValueError('The approved event stream listener is unavailable.')
                    beta_edge.available(self._profile['beta']['bind'])
                config+=beta_edge.config(self._profile['beta'],self._proof)
        return [str(paths['proxy']),action,'--config','-','--adapter','caddyfile'],config.encode()

    def validate(self):
        args,config=self._arguments('validate')
        status=subprocess.run(args,input=config,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                             timeout=15,creationflags=subprocess.CREATE_NO_WINDOW)
        if status.returncode:raise ValueError('Caddy rejected the HTTPS configuration.')

    @contextmanager
    def service(self):
        free_port(INTERNAL)
        if not self.secure:
            yield
            return
        free_port(EXTERNAL)
        args,config=self._arguments('run')
        child=subprocess.Popen(args,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                               creationflags=subprocess.CREATE_NO_WINDOW)
        try:
            with job(child):
                child.stdin.write(config)
                child.stdin.close()
                until=time.monotonic()+10
                while True:
                    if child.poll() is not None or time.monotonic()>=until:
                        raise ValueError('Authorized HTTPS gateway failed to start.')
                    try:
                        with socket.create_connection((LOOPBACK,EXTERNAL),timeout=1) as sock:
                            with ssl.create_default_context().wrap_socket(sock,server_hostname=LOOPBACK) as secured:
                                if hashlib.sha256(secured.getpeercert(binary_form=True)).hexdigest()!=self._profile['leaf']:
                                    raise ValueError('Unexpected gateway certificate.')
                                break
                    except (ConnectionRefusedError,TimeoutError):time.sleep(.1)
                yield
        finally:
            if child.poll() is None:
                try:child.terminate()
                except PermissionError:pass
            child.wait(timeout=10)
            if not child.stdin.closed:child.stdin.close()

def load(data):
    if (data/REVIEW).exists():
        raise ValueError('Complete offline review using Review restore.cmd before starting.')
    path=data/CONFIG
    if not path.exists():return Gateway()
    profile=json.loads(vault.read(path))
    if not isinstance(profile,dict) or set(profile)-{'beta'}!=set(('files','leaf')):
        raise ValueError('Invalid protected HTTPS configuration.')
    return Gateway(profile)

def configure(data,mode):
    if not (data/'owner.dpapi').is_file():raise ValueError('Run Start.cmd once first.')
    if mode=='check':
        gateway=load(data)
        if not gateway.secure:raise ValueError('Private HTTPS has not been authorized.')
        gateway.validate()
        print('Certificate, local trust, IP identity, pins and Caddy configuration passed.')
        return
    free_port(INTERNAL)
    free_port(EXTERNAL)
    if mode=='disable':
        if input('Type DISABLE HTTPS to return to private loopback HTTP. ')=='DISABLE HTTPS':
            (data/CONFIG).unlink(missing_ok=True)
            print('HTTPS profile removed. External certificate files are unchanged.')
        return
    if mode!='enable':raise ValueError('Choose enable, check or disable.')
    files={}
    for name,prompt in [('proxy','Approved Caddy executable'),('cert','Certificate chain PEM'),('key','Private key PEM')]:
        path=safe_file(input(prompt+' full path: ').strip().strip('"'))
        files[name]=[str(path),sha(path)]
    pin=input('Expected SHA-256 of caddy.exe from your verified copy: ').strip().lower()
    if pin!=files['proxy'][1]:raise ValueError('Executable hash does not match.')
    if input('Type AUTHORIZE LOCAL TLS to validate these files and enable private HTTPS. ')!='AUTHORIZE LOCAL TLS':
        return
    profile=dict(files=files,leaf=memory_handshake(files['cert'][0],files['key'][0]))
    Gateway(profile).validate()
    vault.write(data/CONFIG,json.dumps(profile))
    print('Authorized for this Windows account. Use Start.cmd. No trust settings changed.')

if __name__=='__main__':
    try:configure(ROOT/'private',sys.argv[1])
    except (OSError,subprocess.SubprocessError,ValueError,IndexError,KeyError) as exc:
        print('HTTPS setup stopped.',str(exc) if type(exc) is ValueError else type(exc).__name__)
        raise SystemExit(1)
