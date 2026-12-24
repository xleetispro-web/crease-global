"""Owner control contracts on a fresh offline instance. No provider credential or network."""
import json,unittest
import test_owner34 as base,channels44,rss_live

class Switches(unittest.TestCase):
    setUp=base.Dashboard.setUp
    call=base.Dashboard.call
    def change(self,q,status=200,owner=True):
        result=self.app.call(q,status=status,web=True,cookie=self.cookie if owner else None,
                    headers={'PATH_INFO':'/api/activation','HTTP_SEC_FETCH_SITE':'same-origin'})
        self.assertNotIn(self.password,json.dumps(result))
        return result
    def test_sources(self):
        read=dict(action='newsWeather',op='status',args={})
        self.change(read,401,False)
        initial=self.change(read)['setup']['rss']
        self.assertEqual(len(initial),4)
        self.assertIn('radar',self.change(dict(action='radar19',op='status')))
        self.assertTrue({'cricinfo','bbc','hindustan','akashvani','openmeteo','gemini','sportmonks','sportradar'}
                        <={r['name'] for r in self.call(dict(op='provider34',action='status'))['providers']})
        for k in ('bbc','akashvani','cricinfo','hindustan'):
            args=dict(id=k,enabled=True,interval=90,ai=True,ai_ref='')
            save=dict(read,op='rss',args=args,ownerConfirmation=self.password)
            self.change(save,400)
            args['ai_ref']='test-only local fixture'
            if k=='bbc':self.change(dict(save,ownerConfirmation='wrong'),403)
            self.change(save)
            row=next(r for r in self.change(read)['setup']['rss'] if r['id']==k)
            self.assertTrue(row['ai'] and row['enabled'] and row['interval']==90)
            self.assertNotIn(args['ai_ref'],json.dumps(row))
            args.update(enabled=False,ai=False,ai_ref='')
            self.change(save)
            self.assertFalse(next(r for r in rss_live.status() if r['id']==k)['ai'])
    def test_pause(self):
        for k in ('bbc','akashvani','cricinfo','hindustan','openmeteo','sportradar','gemini'):
            base=dict(op='provider34',provider=k,confirm=True,current=self.password)
            for verb in ('pause','resume'):
                got=self.call(dict(base,action=verb))['provider']
                self.assertEqual(got['paused'],verb=='pause')
