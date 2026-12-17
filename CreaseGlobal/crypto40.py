"""Small EVP bridge for the pinned Windows OpenSSL runtime. All signing keys stay local."""
import ctypes as ct
from contextlib import contextmanager
from pathlib import Path

ptr=ct.c_void_p
size=ct.c_size_t
out_size=ct.POINTER(size)
lib=ct.CDLL(str(Path(__file__).resolve().parent/'runtime'/'libcrypto-3.dll'))

def bind(name,result,*args):
    f=getattr(lib,name)
    f.restype=result
    f.argtypes=list(args)
    return f
def require(ok):
    if not ok:raise ValueError('Signature operation failed')

new=bind('EVP_MD_CTX_new',ptr)
free=bind('EVP_MD_CTX_free',None,ptr)
release=bind('EVP_PKEY_free',None,ptr)
private=bind('EVP_PKEY_new_raw_private_key_ex',ptr,ptr,ptr,ptr,ptr,size)
public=bind('EVP_PKEY_new_raw_public_key_ex',ptr,ptr,ptr,ptr,ptr,size)
extract=bind('EVP_PKEY_get_raw_public_key',ct.c_int,ptr,ptr,out_size)
sign_init=bind('EVP_DigestSignInit',ct.c_int,ptr,ptr,ptr,ptr,ptr)
verify_init=bind('EVP_DigestVerifyInit',ct.c_int,ptr,ptr,ptr,ptr,ptr)
sign=bind('EVP_DigestSign',ct.c_int,ptr,ptr,out_size,ptr,size)
verify=bind('EVP_DigestVerify',ct.c_int,ptr,ptr,size,ptr,size)
sha=bind('EVP_sha256',ptr)
memory=bind('BIO_new_mem_buf',ptr,ptr,ct.c_int)
close=bind('BIO_free',ct.c_int,ptr)
pem_read=bind('PEM_read_bio_PrivateKey',ptr,ptr,ptr,ptr,ptr)
is_key=bind('EVP_PKEY_is_a',ct.c_int,ptr,ptr)
strength=bind('EVP_PKEY_get_bits',ct.c_int,ptr)
@contextmanager
def using(k):
    require(k)
    ctx=None
    try:
        ctx=new()
        require(ctx)
        yield k,ctx
    finally:
        if ctx:free(ctx)
        release(k)

def attest(seed,message):
    require(type(seed)is bytes and len(seed)==32)
    with using(private(None,b'ED25519',None,seed,len(seed))) as (k,ctx):
        pub=ct.create_string_buffer(32)
        n=size(32)
        require(extract(k,pub,ct.byref(n))==1 and n.value==32)
        require(sign_init(ctx,None,None,None,k)==1)
        out=ct.create_string_buffer(64)
        n=size(64)
        require(sign(ctx,out,ct.byref(n),message,len(message))==1 and n.value==64)
        return pub.raw,out.raw

def authenticate(pub,message,signature):
    require(type(pub)is bytes and type(signature)is bytes and len(pub)==32 and len(signature)==64)
    with using(public(None,b'ED25519',None,pub,len(pub)))as(k,ctx):
        require(verify_init(ctx,None,None,None,k)==1)
        require(verify(ctx,signature,len(signature),message,len(message))==1)

def rs256(pem,message):
    # Only unencrypted PKCS#8 supplied by the dedicated Google service account.
    require(pem.startswith(b'-----BEGIN PRIVATE KEY-----') and b'ENCRYPTED' not in pem and len(pem)<16384)
    bio=memory(pem,len(pem));require(bio)
    try:k=pem_read(bio,None,None,None)
    finally:close(bio)
    with using(k)as(k,ctx):
        require(is_key(k,b'RSA')==1 and 2048<=strength(k)<=4096)
        require(sign_init(ctx,None,sha(),None,k)==1)
        raw=ct.create_string_buffer(512)
        n=size(512)
        require(sign(ctx,raw,ct.byref(n),message,len(message))==1)
        return raw.raw[:n.value]
