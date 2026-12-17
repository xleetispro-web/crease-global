"""A fixed, first-party contrast set. No customer or third-party text is submitted."""
import json
import context19 as credit
CASES=[
 ('The seamer takes pace off using an off cutter.','cutter'),
 ('He shaped for a cutter but kept his normal pace instead.','unknown'),
 ('The surface holds the slower one back noticeably.','grip'),
 ('It may start to grip later this evening.','unknown'),
 ('A sharp lifter surprised the batter.','bounce'),
 ('No extra bounce and no unusual grip.','unknown'),
 ('The toe crushing yorker leaves no room to swing.','yorker'),
 ('She wanted a yorker but missed the length.','unknown'),
 ('Moisture has formed on the grass as dew.','dew'),
 ('The ball is damp from the morning rain.','unknown'),
 ('He misses completely while attempting a pull.','miss'),
 ('She makes solid contact with her sweep.','clean'),
 ('A clean strike looks likely on this flat track.','unknown'),
 ('The spinner gets considerable purchase off the surface.','grip'),
 ('An expert expects a heavy dew tonight.','unknown'),
 ('The captain has asked for cutters at the end.','unknown'),
 ('An unusually high bounce took her by surprise.','bounce'),
 ('A swing and a miss against the seamer.','miss'),
 ('He middles a firm drive on the front foot.','clean'),
 ('The quick uses a leg cutter to take pace off.','cutter')]
LABELS=list(dict.fromkeys(v for _,v in CASES))
def packet():
    phrases=[x for x,y in CASES]
    if not all(map(credit.permitted,phrases)):raise ValueError('Language')
    schema=dict(type='array',minItems=len(CASES),maxItems=len(CASES),items=dict(type='string',enum=LABELS))
    prompt=('Cricket. Extract one directly observed fact per sentence in order. Use unknown for negation, plans, forecasts, failed intentions, ambiguity or no direct support. grip = surface purchase, bounce = unusual lift, dew = explicit observed dew, miss = attempted shot without contact, clean = solid bat contact. '+json.dumps(phrases))
    body=json.dumps(dict(contents=[dict(role='user',parts=[dict(text=prompt)])],
        generationConfig=dict(maxOutputTokens=512,candidateCount=1,responseMimeType='application/json',responseJsonSchema=schema)),separators=(',',':')).encode()
    if len(body)>4096:raise ValueError('Batch')
    return body
def parse(raw):
    doc=json.loads(raw);c=doc['candidates']
    if len(c)!=1 or c[0]['finishReason']!='STOP':raise ValueError('Incomplete')
    parts=c[0]['content']['parts']
    if len(parts)!=1 or not set(parts[0])<={'text','thoughtSignature'}:raise ValueError('Parts')
    values=json.loads(parts[0]['text'])
    if type(values)!=list or len(values)!=len(CASES) or not all(v in LABELS for v in values):raise ValueError('Labels')
    m=doc['usageMetadata'];a=m['promptTokenCount'];b=m['candidatesTokenCount']+m.get('thoughtsTokenCount',0)
    if any(type(x)!=int or not 0<x<=1000000 for x in (a,b)):raise ValueError('Tokens')
    return sum(y==v for (_,y),v in zip(CASES,values)),a,b,values
from contextlib import closing
import time,json
import core,activation,worker,vault,context19 as credit,news_weather as nw,gemini_live as g,language32 as lang,field32 as notes

def probe():
    data=core.DATA
    if worker.offline() or not worker.enabled():return 'Offline'
    cfg=nw._config()
    if not cfg.get('enabled') or not credit.mode(cfg):return 'Inactive'
    with closing(notes.conn(data))as db,db:
        db.execute('create table if not exists technical36(id primary key,body)')
        body=packet();code=notes.digest([g.MODEL,body.decode()])
        prev=db.execute('select body from technical36 where id=?',(code,)).fetchone()
        if prev:return json.loads(prev[0])
        if db.execute('select 1 from glossary where id=?',(code,)).fetchone():return 'Existing attempt'
        with core.db() as c:
            try:credit.gate(c,cfg,time.time())
            except ValueError:return 'Budget or cooldown'
        token=vault.read(activation.keypath(data,'gemini'))
        if not g.valid_key(token) or token.encode() in body:return 'Not available'
        uid=None;outcome='transport';response={};matched=0;ti=to=None;values=[]
        try:
            with closing(worker.DirectTLS(g.HOST,worker.addresses(g.HOST)[0])) as conn:
                conn.set_debuglevel(0);conn.connect()
                if db.execute('insert or ignore into glossary values(?,?,null,?,0,?)',(code,time.time(),'Reserved',len(CASES))).rowcount!=1:return 'Duplicate'
                db.commit()
                try:uid=nw._reserve(cfg,False,None)
                except Exception:
                    db.execute('delete from glossary where id=?',(code,));return 'Budget or cooldown'
                if worker.offline() or cfg!=nw._config():raise ValueError()
                conn.request('POST',g.PATH,body=body,headers={'Content-Type':'application/json','Accept':'application/json','Accept-Encoding':'identity','x-goog-api-key':token})
                with conn.getresponse() as res:
                    if res.status!=200:
                        response=g.failure(res);outcome=response['code']
                    else:
                        outcome='invalid'
                        matched,ti,to,values=parse(g._read(res));outcome='ok'
        except Exception:pass
        finally:del token
        if not uid:return 'No dispatch'
        now=time.time()
        with core.db() as c:
            c.execute('update nw_attempts set finished=?,code=?,input_tokens=?,output_tokens=? where id=?',(now,outcome,ti or 0,to or 0,uid))
            credit.remember_http(c,uid,response,now)
            credit.settle(c,uid,ti,to)
        db.execute('update glossary set uid=?,status=?,matched=? where id=?',(uid,outcome,matched,code))

        result=dict(status=outcome,correct=matched,count=len(CASES),input=ti,output=to,model=g.MODEL,at=now,values=values)
        db.execute('insert into technical36 values(?,?)',(code,json.dumps(result)))
        return result

TAGS={'bounce':'pitch/extra','grip':'pitch/grip','dew':'pitch/dew','clean':'contact/clean',
      'miss':'contact/miss','yorker':'length/yorker','cutter':'variation/cutter'}
def reviewed(values,annotations):
    # The signed source reviewer is authoritative. An AI label alone is never a fact.
    if type(values)!=list or len(values)>12 or any(v not in LABELS for v in values):raise ValueError('Taxonomy')
    return {TAGS[v] for v in values if v in TAGS and TAGS[v]in annotations}
