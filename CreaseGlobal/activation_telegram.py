"""Owner-approved, current-account Telegram reader settings and an isolated getMe check."""
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit
import hashlib,json,os,re,secrets
import vault

POLICY='telegram-access.dpapi'
TOKEN='telegram.dpapi'
MAX_ID=(1<<52)-1
MAX_RECIPIENTS=100
TOKEN_PATTERN=re.compile(r'[1-9][0-9]{0,15}:[A-Za-z0-9_-]{1,256}')
INVALID='Use 1 to 100 distinct positive numeric private Telegram IDs, separated by commas.'

def _ids(values):
    if type(values) is str and len(values)<=3000:
        fields=[s.strip() for s in values.split(',')]
        if not all(re.fullmatch(r'[1-9][0-9]{0,15}',s) for s in fields):raise ValueError(INVALID)
        values=[int(s) for s in fields]
    if (type(values) is not list or not 1<=len(values)<=MAX_RECIPIENTS
            or any(type(n) is not int or not 1<=n<=MAX_ID for n in values)
            or len(set(values))!=len(values)):
        raise ValueError(INVALID)
    return sorted(values)

def valid_token(value):
    return (type(value) is str and TOKEN_PATTERN.fullmatch(value) is not None
            and int(value.partition(':')[0])<=MAX_ID)

def _protected(path):
    if (path.is_symlink() or path.is_junction() or not path.is_file()
            or path.stat().st_nlink!=1 or not 0<path.stat().st_size<=16384):
        raise ValueError('Invalid protected settings file.')
    return path.read_bytes()

def _folder(data):
    root=Path(data)
    if not root.is_dir() or root.is_junction() or root.is_symlink():
        raise ValueError('Initialize private storage first.')
    return root

def _credential(root):
    folder=root/'providers'
    if folder.is_symlink() or folder.is_junction():raise ValueError('Invalid protected folder.')
    blob=_protected(folder/TOKEN)
    token=vault.transform(blob,False).decode('ascii')
    if not valid_token(token):raise ValueError('Invalid Telegram token format.')
    # Bind approval to the specific encrypted file. Re-saving even the same token needs new consent.
    return token,hashlib.sha256(blob).hexdigest()

def _policy(root):
    p=root/POLICY
    if not os.path.lexists(p):return None
    raw=json.loads(vault.transform(_protected(p),False))
    if (not isinstance(raw,dict) or set(raw)!={'schema','approved','enabled','ids','pin','revision'}
            or raw['schema']!='telegram-private-1' or type(raw['enabled']) is not bool
            or raw['approved'] is not raw['enabled']
            or not re.fullmatch('[a-f0-9]{32}',raw['revision'])):
        raise ValueError('Invalid Telegram approval.')
    if raw['enabled']:
        if raw['ids']!=_ids(raw['ids']) or not re.fullmatch('[a-f0-9]{64}',raw['pin']):
            raise ValueError('Invalid Telegram recipients.')
    elif raw['ids']!=[] or raw['pin'] is not None:raise ValueError('Invalid Telegram off state.')
    return raw

def _offline(root):
    return os.getenv('CREASE_OFFLINE')=='1' or (root/'restore-review.pending').exists()

def status(data):
    """Local configuration only. Never query Telegram or return token, recipient or identity values."""
    out=dict(enabled=False,approved=False,configured=False,token_saved=False,recipient_count=0,
             state='Off',reason='Messaging is off. Save a token and approve private recipients to enable it.')
    try:
        root=_folder(data)
        if os.path.lexists(root/'providers'/TOKEN):
            _,pin=_credential(root)
            out['token_saved']=True
        cfg=_policy(root)
        if cfg and cfg['enabled']:
            if not out['token_saved'] or cfg['pin']!=pin:
                return dict(out,state='Blocked',reason='The token was removed or changed. Approve recipients again.')
            out.update(enabled=True,approved=True,configured=True,recipient_count=len(cfg['ids']),
                       state='Ready',reason='Configured locally. Start Telegram.cmd runs the separate reader.')
        elif out['token_saved']:
            out['reason']='Token saved. Access is off until you approve private recipients.'
        if _offline(root):
            out.update(state='Blocked',reason='Offline mode or pending restore review prevents Telegram access.')
        return out
    except Exception:
        return dict(out,state='Blocked',reason='Check protected Telegram settings under the original Windows account.')

def save(data,config):
    """Save only the recipient policy. The owner's separate credential form writes the token."""
    if (type(config) is not dict or set(config)-{'enabled','approved','ids'}
            or type(config.get('enabled')) is not bool):
        raise ValueError('Select Telegram access on or off.')
    enabled=config['enabled']
    ids=[]
    pin=None
    if enabled:
        if config.get('approved') is not True:
            raise ValueError('Confirm permission to share this data with Telegram and the listed recipients.')
        ids=_ids(config.get('ids'))
        try:_,pin=_credential(_folder(data))
        except Exception:raise ValueError('Save a valid protected Telegram bot token first.') from None
    cfg=dict(schema='telegram-private-1',approved=enabled,enabled=enabled,ids=ids,
             pin=pin,revision=secrets.token_hex(16))
    temp=None
    try:
        root=_folder(data)
        path=root/POLICY
        if path.is_symlink() or path.is_junction():raise ValueError
        encrypted=vault.transform(json.dumps(cfg,sort_keys=True).encode(),True)
        with NamedTemporaryFile(dir=root,prefix='telegram-policy-',delete=False) as handle:
            temp=Path(handle.name)
            handle.write(encrypted)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp,path)
        if _policy(root)!=cfg:raise ValueError
    except Exception:raise ValueError('Telegram settings could not be saved. Stop any running reader.') from None
    finally:
        if temp is not None:temp.unlink(missing_ok=True)
    return status(data)

def probe(data):
    """Explicit owner check only. Fixed getMe endpoint, no message, recipient, poll or state change."""
    try:
        root=_folder(data)
        if _offline(root):return dict(ok=False,status='Blocked',reason='Telegram checks are unavailable while offline or awaiting recovery review.')
        token,pin=_credential(root)
    except Exception:
        return dict(ok=False,status='Blocked',reason='Save a valid protected Telegram token before testing it.')
    try:
        import worker,providers
        url=urlsplit('https://api.telegram.org/bot'+token+'/getMe')
        def still_current():
            if _offline(root) or _credential(root)[1]!=pin:raise ValueError('Approval changed.')
        raw=worker.checked_get(url,{'Accept':'application/json'},16384,authorize=still_current)
        obj=providers.loads(raw)
        result=obj.get('result')
        if (obj.get('ok') is not True or type(result) is not dict or result.get('is_bot') is not True
                or type(result.get('id')) is not int or result['id']!=int(token.partition(':')[0])
                or _offline(root) or _credential(root)[1]!=pin):
            raise ValueError
        return dict(ok=True,status='Verified',reason='Telegram accepted the bot token. No polling or message delivery was tested.')
    except Exception:
        # Error objects and transport exceptions can contain the token-bearing URL.
        return dict(ok=False,status='Failed',reason='Telegram could not verify the token. Check your token and connection.')

def worker_access(data):
    """Internal worker credential. Never serialize, print or include in an HTTP response."""
    try:
        root=_folder(data)
        if _offline(root):return None
        cfg=_policy(root)
        if cfg is not None:
            if not cfg['enabled']:return None
            token,pin=_credential(root)
            if cfg['pin']!=pin:return None
            return token,tuple(cfg['ids']),cfg['revision']
        folder=root/'providers'
        if folder.is_symlink() or folder.is_junction() or os.path.lexists(folder/TOKEN):return None
        # Legacy dedicated-process credentials apply only to an installation without saved settings.
        token=os.getenv('CREASE_TELEGRAM_TOKEN','')
        if valid_token(token):
            ids=_ids(os.getenv('CREASE_TELEGRAM_IDS',''))
            return token,tuple(ids),'environment'
    except Exception:pass
    return None
