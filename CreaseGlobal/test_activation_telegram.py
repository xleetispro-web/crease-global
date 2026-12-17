"""Real current-user DPAPI, isolated settings, fake HTTPS. No Telegram calls."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from urllib.error import HTTPError
import io
import json
import os
import time

import activation_telegram as a
import core
import telegram_bot as bot
import vault
import worker

TOKEN='928172:offline_only_synthetic_fixture'
UID=112347891097
VALID=dict(enabled=True,approved=True,ids=str(UID))
ENV=dict(CREASE_TELEGRAM_TOKEN='1:fake',CREASE_TELEGRAM_IDS='22')

def ok_payload():
    return json.dumps(dict(ok=True,result=dict(id=928172,is_bot=True,first_name='Private',username='Hidden'))).encode()

def event(uid=UID,scope='private'):
    return dict(update_id=7,message={'chat':dict(type=scope,id=uid),'text':'/help','date':int(time.time()),
             'from':dict(id=uid,is_bot=False)})

def reply(result):
    return io.BytesIO(json.dumps(dict(ok=True,result=result)).encode())

class ActivationTelegramTests(TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(TemporaryDirectory()))
        self.directory=self.root/'providers'
        self.directory.mkdir()
        self.token=self.directory/'telegram.dpapi'
        self.enterContext(patch.object(core,'DATA',self.root))
        self.enterContext(patch.dict(os.environ,CREASE_OFFLINE='0',CREASE_TELEGRAM_TOKEN='',CREASE_TELEGRAM_IDS=''))
        # Any missed transport mock must fail locally before DNS.
        self.enterContext(patch('socket.getaddrinfo',side_effect=AssertionError('Unexpected network attempt')))

    def secret(self,value=TOKEN):
        vault.write(self.token,value)

    def assert_private(self,result):
        text=json.dumps(result)
        for item in (TOKEN,str(UID),'Hidden','api.telegram.org','offline_only_synthetic_fixture'):
            self.assertNotIn(item,text)

    def test_access_storage_and_rotation(self):
        self.assertEqual(a.status(self.root)['state'],'Off')
        self.assertFalse(a.worker_access(self.root))
        with self.assertRaises(ValueError):a.save(self.root,VALID)
        self.secret()
        info=a.status(self.root)
        self.assertTrue(info['token_saved'])
        self.assertFalse(info['configured'])
        self.assertIsNone(a.worker_access(self.root))
        with patch.object(worker,'checked_get') as request,patch.object(bot,'build_opener') as transport:
            result=a.save(self.root,dict(VALID,ids=str(UID)+', 18'))
            self.assertEqual(result['state'],'Ready')
            self.assertEqual(result['recipient_count'],2)
            self.assert_private(result)
            request.assert_not_called()
            transport.assert_not_called()
        self.assertEqual(a.worker_access(self.root)[1],(18,UID))
        for f in self.root.rglob('*'):
            if f.is_file():
                self.assertNotIn(str(UID).encode(),f.read_bytes())
                self.assertNotIn(TOKEN.encode(),f.read_bytes())
        self.secret()
        self.assertFalse(a.status(self.root)['configured'])
        self.assertIsNone(a.worker_access(self.root))
        a.save(self.root,VALID)
        self.token.unlink()
        with patch.dict(os.environ,ENV):
            self.assertIsNone(a.worker_access(self.root))
            self.assertFalse(a.status(self.root)['enabled'])

    def test_invalid_or_ambiguous_recipients(self):
        self.secret()
        for raw in ('','0','-123','+5','1e5','123,','3,3','04','٠١','a,b','1\n2','@name',
                  [True],[4.0],[5,-2],[2**52],[5,5],[str(UID)],list(range(1,102))):
            with self.subTest(raw=raw),self.assertRaises(ValueError):
                a.save(self.root,dict(VALID,ids=raw))
        for invalid in (dict(VALID,approved=1),dict(VALID,approved=False),dict(VALID,enabled='true'),
                        dict(VALID,token=TOKEN),{},None):
            with self.assertRaises(ValueError) as error:a.save(self.root,invalid)
            self.assertNotIn(TOKEN,str(error.exception))
        self.assertIsNone(a.worker_access(self.root))
        self.assertTrue(a.save(self.root,dict(VALID,ids=[UID]))['enabled'])

    def test_token_syntax_and_invalid_dpapi(self):
        for value in ('abc','-3:fake','4:fake/other','5:key?next','6:key\n','7:token#x','8:token%20',
                      '09:wrong','１:wrong','1:','1:'+'X'*257,[],None):
            self.assertFalse(a.valid_token(value))
        self.assertTrue(a.valid_token(TOKEN))
        self.token.write_bytes(b'not encrypted')
        with patch.object(worker,'checked_get') as request:
            self.assertFalse(a.probe(self.root)['ok'])
            self.assertFalse(a.status(self.root)['token_saved'])
            request.assert_not_called()
        self.secret()
        a.save(self.root,VALID)
        (self.root/a.POLICY).write_bytes(b'not encrypted')
        self.assertEqual(a.status(self.root)['state'],'Blocked')
        self.assertIsNone(a.worker_access(self.root))
        self.assertFalse(a.save(self.root,{'enabled':False})['enabled'])

    def test_legacy_mode_cannot_bypass_off_or_saved_token(self):
        with patch.dict(os.environ,ENV):
            self.assertEqual(a.worker_access(self.root)[1],(22,))
            self.secret()
            self.assertIsNone(a.worker_access(self.root))
            a.save(self.root,VALID)
            self.assertEqual(a.worker_access(self.root)[1],(UID,))
            a.save(self.root,dict(enabled=False,ids='invalid',approved=True))
            self.token.unlink()
            self.assertFalse(a.status(self.root)['recipient_count'])
            self.assertIsNone(a.worker_access(self.root))
            with patch.object(bot,'build_opener') as opener,self.assertRaises(SystemExit):
                bot.run()
            opener.assert_not_called()

    def test_probe_is_getme_only_and_never_activates_messaging(self):
        self.secret()
        original=self.token.read_bytes()
        with patch.object(worker,'checked_get',return_value=ok_payload()) as request,patch.object(bot,'build_opener') as reader:
            result=a.probe(self.root)
        self.assertTrue(result['ok'])
        self.assert_private(result)
        reader.assert_not_called()
        self.assertEqual(request.call_count,1)
        params=request.call_args.args
        self.assertEqual(params[0].geturl(),'https://api.telegram.org/bot'+TOKEN+'/getMe')
        self.assertEqual(params[1],{'Accept':'application/json'})
        self.assertEqual(params[2],16384)
        self.assertEqual(original,self.token.read_bytes())
        self.assertFalse((self.root/a.POLICY).exists())
        self.assertFalse(a.worker_access(self.root))

    def test_probe_bad_response_offline_and_revoked(self):
        self.secret()
        bad=[b'{}',b'{"ok":true,"ok":false}',b'null',b'{"ok":true,"result":{"id":928172,"is_bot":0}}',
             b'{"ok":true,"result":{"id":9,"is_bot":true}}',b'{"ok":false,"description":"Hidden"}',
             OSError('https://api.telegram.org/bot'+TOKEN+'/getMe')]
        for value in bad:
            args={'side_effect':value} if isinstance(value,Exception) else {'return_value':value}
            with patch.object(worker,'checked_get',**args):
                result=a.probe(self.root)
                self.assertFalse(result['ok'])
                self.assert_private(result)
        a.save(self.root,VALID)
        with patch.object(worker,'checked_get') as req:
            with patch.dict(os.environ,CREASE_OFFLINE='1'):
                self.assertFalse(a.probe(self.root)['ok'])
                self.assertIsNone(a.worker_access(self.root))
            (self.root/'restore-review.pending').touch()
            self.assertFalse(a.probe(self.root)['ok'])
            self.assertIsNone(a.worker_access(self.root))
            req.assert_not_called()
        (self.root/'restore-review.pending').unlink()
        def revoked_during_address_check(_):
            self.token.unlink()
            return ['203.0.113.17']
        with patch.object(worker,'addresses',side_effect=revoked_during_address_check),\
             patch.object(worker,'DirectTLS') as conn:
            self.assertFalse(a.probe(self.root)['ok'])
            conn.return_value.request.assert_not_called()

    def test_only_authorized_private_chats(self):
        msg=event()['message']
        self.assertTrue(bot.authorized(msg,{UID}))
        self.assertFalse(bot.authorized(event(scope='group')['message'],{UID}))
        self.assertFalse(bot.authorized(event(uid=UID+1)['message'],{UID}))
        self.assertFalse(bot.authorized(dict(msg,chat=dict(type='private',id=float(UID))),{UID}))

    def test_revoke_in_flight_blocks_reply(self):
        self.secret()
        a.save(self.root,VALID)
        def cut(req,timeout):
            self.assertTrue(req.full_url.endswith('/getUpdates'))
            a.save(self.root,dict(enabled=False))
            return reply([event()])
        with patch.object(bot,'build_opener') as transport,patch.object(bot,'reader') as reader:
            transport.return_value.open.side_effect=cut
            with self.assertRaises(SystemExit):bot.run()
            self.assertEqual(transport.return_value.open.call_count,1)
            reader.assert_not_called()

    def test_change_recipients_during_render_blocks_send(self):
        self.secret()
        a.save(self.root,VALID)
        def render(*_):
            a.save(self.root,dict(VALID,ids='19'))
            return 'never send'
        with patch.object(bot,'build_opener') as transport,patch.object(bot,'reader'),\
             patch.object(bot.Session,'reply',side_effect=render) as generated:
            transport.return_value.open.return_value=reply([event()])
            with self.assertRaises(SystemExit):bot.run()
            self.assertTrue(generated.called)
            self.assertEqual(transport.return_value.open.call_count,1)

    def test_rejected_remote_credential_stops_worker(self):
        self.secret()
        a.save(self.root,VALID)
        with patch.object(bot,'build_opener') as transport,patch.object(bot.time,'sleep') as retry:
            transport.return_value.open.side_effect=HTTPError('https://example.invalid/'+TOKEN,401,'rejected',{},None)
            with self.assertRaises(SystemExit) as error:bot.run()
            self.assert_private(str(error.exception))
            retry.assert_not_called()
