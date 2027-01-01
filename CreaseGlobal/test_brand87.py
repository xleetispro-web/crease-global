"""Bundled media checks with no database, network or publisher credentials."""
import json
import unittest
from pathlib import Path
import brand87
import style50


class Brand(unittest.TestCase):
    def fetch(self, name, span=None):
        env={'PATH_INFO':'/guest/ui50/'+name}
        if span is not None:
            env['HTTP_RANGE']=span
        result={}
        def start(code, headers):
            result.update(code=int(code[:3]),headers=dict(headers))
        body=b''.join(style50.asset(env,start))
        self.assertEqual(int(result['headers']['Content-Length']),len(body))
        self.assertEqual(result['headers']['X-Content-Type-Options'],'nosniff')
        return result['code'],result['headers'],body

    def test_marks(self):
        for name in ('small87.webp','crease87.webp','favicon.ico','mark.svg'):
            status,head,data=self.fetch(name)
            self.assertEqual((status,head['Content-Type'],data[:4],data[8:12]),(200,'image/webp',b'RIFF',b'WEBP'))
            self.assertLess(len(data),64000)
        icon=json.loads(self.fetch('manifest.json')[2])['icons'][0]
        self.assertEqual(icon,dict(src='/guest/ui50/small87.webp',sizes='320x320',type='image/webp'))

    def test_video_ranges(self):
        status,headers,clip=self.fetch('energy87.mp4')
        self.assertEqual((status,headers['Content-Type'],clip[4:8]),(200,'video/mp4',b'ftyp'))
        self.assertIn(b'avc1',clip)
        self.assertLess(len(clip),260000)
        for span,a,b in [('0-9',0,10),('-17',len(clip)-17,len(clip)),('10-',10,len(clip))]:
            status,headers,data=self.fetch('energy87.mp4','bytes='+span)
            self.assertEqual((status,headers['Content-Range'],data),(206,f'bytes {a}-{b-1}/{len(clip)}',clip[a:b]))
        for span in ('bytes=4-2','bytes=300000-','bytes=0-2,4-5','bytes=-0'):
            self.assertEqual(self.fetch('energy87.mp4',span)[0],416)

    def test_surface_coverage(self):
        for name in ('guest44.py','customer41.html','index.html','signin41.html'):
            text=Path(__file__).with_name(name).read_text('utf8')
            self.assertIn('class="mark87"',text,name)

    def test_closed_asset_list(self):
        for name in ('brand87.py','unknown.mp4','energy87.webp'):
            self.assertEqual(self.fetch(name)[0],404)
            with self.assertRaises(KeyError):
                brand87.asset(name)
