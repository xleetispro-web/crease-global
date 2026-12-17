"""Windows current-account DPAPI for persistent credentials. No plaintext fallback."""
import ctypes, os
from ctypes import wintypes
class Blob(ctypes.Structure):
    _fields_=[('size',wintypes.DWORD),('data',ctypes.c_void_p)]
def transform(raw,encrypt):
    if os.name!='nt':raise OSError('Windows account protection required')
    buf=ctypes.create_string_buffer(raw)
    inp=Blob(len(raw),ctypes.addressof(buf)); out=Blob()
    fn=(ctypes.windll.crypt32.CryptProtectData if encrypt else ctypes.windll.crypt32.CryptUnprotectData)
    if not fn(ctypes.byref(inp),None,None,None,None,1,ctypes.byref(out)):
        raise ctypes.WinError()
    try:return ctypes.string_at(out.data,out.size)
    finally:ctypes.windll.kernel32.LocalFree(ctypes.c_void_p(out.data))
def write(path,value):
    tmp=path.with_suffix('.new')
    tmp.write_bytes(transform(value.encode(),True))
    tmp.replace(path)
def read(path):
    return transform(path.read_bytes(),False).decode()
if __name__=='__main__':
    import core,subprocess
    print('Copying key to clipboard. Use only on the local sign-in page. Clear clipboard history after use.')
    subprocess.run(['clip.exe'],input=read(core.DATA/'owner.dpapi').encode('ascii'),check=True)
