"""Never index accounts, private feeds, forecast data or invented matches."""
from html import escape as h
import re,json,hashlib,time
import core,beta23
from audience40 import check,get,save,expiry
DEFAULT={'title':'Crease Global','description':'Follow cricket with match scores, forecasts and ground conditions where available.',
'home':'Cricket match centre','public':'Match information','sharing':'/stadium.jpg','canonical':'','verification':'','index':False,'og':True,'fixtures':False}
def settings(c,obj,host):
    check(type(obj)==dict and set(obj)==set(DEFAULT))
    for k,v in obj.items():
        check(type(v)is type(DEFAULT[k]))
        if type(v)is str:check(len(v)<=200 and all(x.isprintable() for x in v))
    check(all(obj[k].strip()for k in ('title','description','home','public')))
    check(obj['canonical']==''or (host and obj['canonical']=='https://'+host))
    check(obj['sharing']in ('','/stadium.jpg')and re.fullmatch('[A-Za-z0-9_-]{0,100}',obj['verification']))
    if obj['index']:check(host and obj['canonical'])
    if obj['fixtures']:check(obj['index'] and beta23.policy(c)['live'])
    save(c,'seo',obj)
def permitted(c,o):
    if not o['fixtures'] or not beta23.policy(c)['live']:return {}
    # Only titles of fixtures still inside the licensed active cache may be shared.
    import major_live
    state=major_live.status(c,1,'Live',0)
    if not state.get('enabled') or state.get('last_error') or state.get('status')!='Connected' or state.get('feed',{}).get('stale'):return {}
    out={}
    for i,raw in c.execute('select id,summary from major_fixtures order by start desc limit 1500'):
        v=json.loads(raw)
        if v.get('status')not in ('Live','Upcoming','Completed'):continue
        section='Results' if v['status']=='Completed'else v['status']
        for typ,key,name in [('match',str(i),v.get('title')),('competition',None,v.get('league'))]:
            if type(name)is not str or not name.strip() or len(name)>150:continue
            slug=key or hashlib.sha256(name.encode()).hexdigest()[:20]
            out.setdefault('/'+typ+'/'+slug,(name,section))
    return out
def page(path,env,respond,template,host):
    with core.db()as c:
        o=get(c,'seo',DEFAULT);days=expiry(c)
        if path=='/privacy':
            import accounts40
            offer=accounts40.terms(c)
        public=bool(host and o['index'] and 'https://'+host==o['canonical'])
        routes=permitted(c,o) if public and path not in ('/','/privacy','/robots.txt') else {}
    base=o['canonical']
    if path=='/robots.txt':
        body='User-agent: *\nDisallow: /api\nSitemap: '+base+'/sitemap.xml\n' if public else 'User-agent: *\nDisallow: /\n'
        return respond('200 OK',body.encode(),'text/plain')
    if path=='/sitemap.xml':
        pages=['/','/privacy',*routes]if public else []
        body='<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'+''.join('<url><loc>'+h(base+k)+'</loc></url>'for k in pages)+'</urlset>'
        return respond('200 OK',body.encode(),'application/xml')
    name,section=routes.get(path,('',''))
    if path not in ('/','/privacy') and not name:return respond('404 Not Found',{})
    env['crease.index']=public
    title=h(('Privacy' if path=='/privacy'else name or o['home'])+' · '+o['title'])
    desc=h((o['public']+' · '+name)if name else o['description'])
    head='<title>'+title+'</title><meta name="description" content="'+desc+'">'
    if public:
        head+='<link rel="canonical" href="'+h(base+path)+'">'
        if o['verification']:head+='<meta name="google-site-verification" content="'+h(o['verification'])+'">'
        if o['og']:
            for k,v in [('type','website'),('url',h(base+path)),('title',title),('description',desc),('image',h(base+o['sharing']) if o['sharing']else '')]:
                if v:head+='<meta property="og:'+k+'" content="'+v+'">'
    if path=='/privacy':
        body='<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'+head+'''<link rel="stylesheet" href="/publicbase41.css"><main class="shell"><h1>Privacy at Crease Global</h1><article>
        <h2>Your account</h2><p>We use your email, name, password verifier, match unlocks, access history and payment references to run your account. Secure session cookies are essential. Use My Account to request deletion. Security, anti-abuse and required financial records can survive account closure.</p>
        <h2>Security and optional visits</h2><p>Security logs record time, IP, route category, browser family, device type, account ID and status. We use this information to identify unusual activity. Request, account access and optional visit logs expire after '''+str(days)+''' days. Blocks last until expiry or removal.</p>
        <p>Optional measurements use a random first-party browser cookie for up to 30 days. We count pages, browser and device categories and broad referral groups. No precise location or ad tracking. Change your choice under Privacy options in the footer. Declining deletes measurements linked to the current cookie.</p>
        <h2 id="terms">Access and subscriptions</h2><p>Scores and permitted commentary are free. You can unlock predictions for '''+str(int(offer['free']))+''' different matches. Reopening the same match costs no additional unlock. You choose when to unlock.</p>
        <p>'''+('Premium checkout is disabled during this beta. 'if env.get('crease.plan')!='commercial'else '')+'''When available, Premium costs ₹'''+str(int(offer['price']))+''' for one calendar month. Access starts after verified payment or at the end of an existing pass. Renewal is manual. There is no automatic charge. Cancellation keeps access until expiry. A confirmed full refund ends the corresponding pass.</p>
        <p>Only pay through the hosted checkout. Never enter payment details into a Crease Global form. The payment provider handles your payment details. We retain payment references to reconcile access and refunds. Our mail provider delivers verification and password recovery messages.</p>
        <h2>Prediction limits</h2><p>Forecasts are estimates, not guarantees. Experimental analyses may change. An unavailable feed, a score correction or insufficient evidence can pause predictions, including for paid accounts. This service provides cricket analysis only.</p>
        '''+('<p>For account, privacy, cancellation or refund requests, email '+h(env['crease.support'])+'.</p>' if env.get('crease.support')else '')+'''<a href="/">Return to Crease Global</a></article></main></html>'''
    else:
        body=re.sub('<title>.*?</title>',lambda m:head,template.decode(),count=1)
        if name:body=body.replace('<body>',f'<body data-name="{h(name)}" data-section="{section}">').replace('Opening the match centre…',h(name)+' · '+section)
    return respond('200 OK',body.encode(),'text/html')
