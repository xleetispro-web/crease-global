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
            config=viewer_edge34.config(p,'a'*45,9765,h)
            self.assertEqual(b'disable_http_challenge' in config,not redirect)
            self.assertEqual(b'disable_tlsalpn_challenge' in config,redirect)
            self.assertEqual(b'http://' in config,redirect)
            self.assertNotIn(b'tls internal',config)
            self.assertIn(b'format json',config)
            if os.getenv('CG_CADDY'):
                result=subprocess.run([os.environ['CG_CADDY'],'validate','--config','-','--adapter','caddyfile'],
                                      input=config,capture_output=True,timeout=12)
                self.assertEqual(result.returncode,0)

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
