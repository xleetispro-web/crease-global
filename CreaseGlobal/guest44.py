"""Read-only public projection. No user identity, unlock writes, raw provider records or internal evidence."""
from html import escape
import re,time
import core,beta23,public20

def text(v):return escape(str(v if v is not None else '')[:180])

def outlook(review):
    parts=[]
    wicket=(review.get('joint') or {}).get('wicket')
    if type(wicket) in (float,int) and 0<=wicket<=1:
        parts.append('Next delivery wicket probability %.1f%%'%(100*wicket))
    for k,label in [('next','Next over'),('5','Next five overs'),('innings','Innings')]:
        v=review.get('rows',{}).get(k,{}).get('value')
        if type(v) in (float,int) and 0<=v<=2000:parts.append(label+' · %.1f runs'%v)
    return '<p>Experimental forecast · no independent accuracy claim</p>'+'<br>'.join(parts) if parts else ''

def page(env,respond):
    p=env['crease.site']
    if not p['online'] or p['maintenance'] or not p['guests'] or time.time()>=p['until']:
        return respond('503 Service Unavailable',{})
    with core.db() as c:policy=beta23.policy(c)
    path=env['PATH_INFO']
    content=''
    sections=['Live','Upcoming']+(['Completed'] if p['history'] else [])
    if path=='/':
        if policy['live'] and p['fixtures']:
            for section in sections:
                content+='<h2>'+section+'</h2>'
                data=public20.beta(dict(action='matchCentre',filter=section,page=1,fixture=0),live=True)['major']
                if not data.get('enabled') or data.get('status')!='Connected' or not data.get('rows'):
                    content+='<p>No available fixtures.</p>'
                    continue
                for item in data['rows']:
                    title=text(item.get('title'))
                    if p['forecasts'] and policy['experimental'] and section=='Live':
                        title='<a href="/guest/live/'+str(int(item['id']))+'">'+title+'</a>'
                    content+='<article><b>'+title+'</b>'
                    if p['scores']:content+='<p>'+text(item.get('score'))+' '+text(item.get('result'))+'</p>'
                    content+='</article>'
        if p['research'] and p['history'] and policy['experimental']:
            content+='<h2>Historical research</h2>'
            for sample in ('early','late'):
                r=public20.beta(dict(action='reviewCase',sample=sample),experimental=True).get('review')
                if r:content+='<article>Archive replay · '+text(sample)+'<br>'+outlook(r)+'</article>'
        if not content:content='<p>No material cleared for public viewing.</p>'
    elif (m:=re.fullmatch('/guest/live/([1-9][0-9]{0,14})',path)) and p['forecasts'] and p['fixtures'] and policy['experimental'] and policy['live']:
        # A separate, expiring guest publication permission permits this small forecast projection only.
        data=public20.beta(dict(action='matchCentre',filter='Live',page=1,fixture=int(m[1])),
                           live=True,experimental=True,guest=p)
        if data.get('projection'):
            content='<article><h2>'+text(data['title'])+'</h2>'+data['projection']+'</article>'
        else:content='<p>No fresh forecast available.</p>'
    else:return respond('404 Not Found',{})
    html='''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Crease Global · Match centre</title><link rel="stylesheet" href="/publicbase41.css">
<style>body{background:#071822;color:#f1f8f6;font:17px/1.6 system-ui;margin:0}main{max-width:880px;margin:auto;padding:5vw}nav{display:flex;gap:22px}a{color:#77edd3}article{padding:18px 22px;background:#102e3a;border-radius:12px;margin:12px 0}h1{font-size:clamp(34px,6vw,54px)}p{color:#c1d9e2}</style>
<main><nav><a href="/">Crease Global</a><a href="/privacy">Privacy</a><a href="/account">Account</a></nav><h1>Match centre</h1>'''+content+'</main></html>'
    return respond('200 OK',html.encode(),'text/html')
