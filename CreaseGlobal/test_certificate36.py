"""Offline tests of guest ACME configuration and restricted certificate diagnostics."""
import json, os, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import core, viewer_edge34, certificate36 as cert

class CertificateChecks(unittest.TestCase):
    def test_challenge_matches_authorized_listener(self):
        ip='9.9.9.9'
        h=viewer_edge34.temporary(ip)
        for redirect in (True,False):
            p={'bind':ip,'domains':{h:{'viewer34':{'redirect':redirect}}}}
            folder=tempfile.TemporaryDirectory(prefix='guest challenge ')
            self.addCleanup(folder.cleanup)
            with patch.object(core,'DATA',Path(folder.name)):
                config=viewer_edge34.config(p,'a'*45,9765,h)
            self.assertIn(b'trusted_roots "',config)
            self.assertIn(b'dir https://acme-v02.api.letsencrypt.org/directory',config)
            self.assertEqual(b'disable_http_challenge' in config,not redirect)
            self.assertNotIn(b'disable_tlsalpn_challenge',config)
            self.assertEqual(b'http://' in config,redirect)
            self.assertNotIn(b'tls internal',config)
            self.assertIn(b'format filter',config)
            self.assertIn(b'wrap json',config)
            self.assertIn(b'request>headers>Rs-Api-Key delete',config)
            if os.getenv('CG_CADDY'):
                result=subprocess.run([os.environ['CG_CADDY'],'validate','--config','-','--adapter','caddyfile'],
                                      input=config,capture_output=True,timeout=12)
                self.assertEqual(result.returncode,0)

    def test_issuer_scope(self):
        import issuer37,ssl
        ctx=issuer37.viewer_context()
        self.assertTrue(ctx.check_hostname)
        self.assertEqual(ctx.verify_mode,ssl.CERT_REQUIRED)
        self.assertEqual(ctx.cert_store_stats()['x509_ca'],1)
        with tempfile.TemporaryDirectory() as tmp,patch.object(core,'DATA',Path(tmp)):
            f=Path(issuer37.root_file())
            self.assertEqual(f.read_bytes(),issuer37.PEM.encode('ascii'))
            self.assertEqual(issuer37.root_file(),f.as_posix())
            f.write_bytes(b'invalid')
            self.assertRaises(ValueError,issuer37.root_file)
        with patch.object(issuer37,'SHA256','0'*64):
            self.assertRaises(ValueError,issuer37.viewer_context)
        if os.name=='nt':
            with patch.object(ssl,'enum_certificates',return_value=[(ssl.PEM_cert_to_DER_cert(issuer37.PEM),'x509_asn',True)]):
                self.assertRaises(ValueError,issuer37.viewer_context)

    def test_known_ca_errors_only(self):
        for text,code in [('HTTP 429 urn:ietf:params:acme:error:rateLimited','quota'),
                          ('dns problem: SERVFAIL','acmedns'),('error:rejectedIdentifier','forbidden'),
                          ('Access is denied','storage'),('x509: signed by unknown authority','trust'),
                          ('Timeout during connect','inbound'),('connectex','connect')]:
            row=dict(logger='tls.obtain',level='error',error=text,msg='could not get certificate from issuer')
            self.assertEqual(cert.classify(json.dumps(row).encode()),code)
        for line in [b'',b'not json',b'[]',b'{"logger":"http.log.access","msg":"rate limited","level":"error"}']:
            self.assertIsNone(cert.classify(line))

    @unittest.skipUnless(os.name=='nt','Windows hosting broker')
    def test_broker_redacts_and_isolates_events(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(core,'DATA',Path(tmp)):
            proc=r"""
import sys,json
s=sys.stdin.buffer.read().decode()
for i in range(2):
    print(json.dumps(dict(logger='tls.issuance.acme',level='info',msg='trying to solve challenge',challenge_type='http-01',value=s)),file=sys.stderr)
print(json.dumps(dict(logger='tls.obtain',level='error',error='too many certificates '+s)),file=sys.stderr)
"""
            target='a'*64
            self.assertEqual(cert.run([sys.executable,'-B','-c',proc],b'synthetic-PRIVATE',os.environ.copy(),target),0)
            self.assertNotIn(b'PRIVATE',(Path(tmp)/'certificate36.json').read_bytes())
            self.assertEqual([s['event'] for s in cert.evidence(target)],[cert.LABELS[c] for c in ('starting','http','quota')])
            self.assertEqual(cert.evidence('b'*64),[])
            (Path(tmp)/'certificate36.json').write_bytes(b'{"binding":"bad"}')
            self.assertEqual(cert.evidence(target),[])
