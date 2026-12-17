"""Checks a batch of first-party vocabulary with the existing budgeted Gemini transport.
No names, article text, game data, prompts from incoming feeds or outcomes can enter the packet."""
from contextlib import closing
import time,json
import core,activation,worker,vault,context19 as credit,news_weather as nw,gemini_live as g,language32 as lang,field32 as notes
SAFE={'length/yorker':'yorker','movement/reverse swing':'reverse swing','contact/miss':'play and miss',
      'pitch/low':'keeps low','pitch/skid':'skids on','pitch/extra':'extra bounce','length/bouncer':'bouncer',
      'variation/cutter':'off cutter','movement/turn':'sharp turn','pitch/uneven':'variable bounce',
      'pitch/holding':'holds up on the surface','pitch/drying':'surface is drying','pitch/wet ball':'wet ball'}
def packet(labels):
    phrases=[SAFE[k] for k in labels]
    if not 2<=len(phrases)<=12 or any(not credit.permitted(t) for t in phrases):raise ValueError('Blocked vocabulary')
    schema=dict(type='array',minItems=len(labels),maxItems=len(labels),items=dict(type='string',enum=['pitch','movement','variation','length','contact','unknown']))
    v=dict(contents=[dict(role='user',parts=[dict(text='For each cricket phrase identify its literal category. Return the array of categories in input order. Use unknown if ambiguous. '+json.dumps(phrases))])],
         generationConfig=dict(maxOutputTokens=512,candidateCount=1,responseMimeType='application/json',responseJsonSchema=schema))
    b=json.dumps(v,separators=(',',':')).encode()
    if len(b)>4096:raise ValueError('Batch too large')
    return b
def parse(raw,labels):
    doc=json.loads(raw);cand=doc['candidates']
    if len(cand)!=1 or cand[0]['finishReason']!='STOP':raise ValueError()
    parts=cand[0]['content']['parts']
    if len(parts)!=1 or not set(parts[0])<={'text','thoughtSignature'}:raise ValueError()
    values=json.loads(parts[0]['text'])
    if type(values)!=list or len(values)!=len(labels) or any(x not in ('pitch','movement','variation','length','contact','unknown') for x in values):raise ValueError()
    meta=doc['usageMetadata'];ti=meta['promptTokenCount'];to=meta['candidatesTokenCount']+meta.get('thoughtsTokenCount',0)
    if any(type(x)!=int or not 0<x<=1000000 for x in (ti,to)):raise ValueError()
    return sum(a.split('/')[0]==v for a,v in zip(labels,values)),ti,to,values
def run(data):
    if data.resolve()!=core.DATA.resolve() or worker.offline():return 'Offline'
    cfg=nw._config()
    if not cfg.get('enabled') or not credit.mode(cfg) or not worker.enabled():return 'Inactive'
    with closing(notes.conn(data))as db,db:
        db.execute('create table if not exists vocabulary32(model text,tag text,result text,stamp real,primary key(model,tag))')
        available={tag for row, in db.execute("select features from observations where feed='Wikinews' and expires is null")
               for tag in json.loads(row)['literal'] if tag in SAFE}
        known={x[0] for x in db.execute('select tag from vocabulary32 where model=?',(g.MODEL,))}
        labels=sorted(available-known)[:12]
        if len(labels)<2:return 'No new batch'
        body=packet(labels);code=notes.digest([g.MODEL,labels,'v1'])
        if db.execute('select 1 from glossary where id=?',(code,)).fetchone():return 'Already checked'
        with core.db() as c:
            try:credit.gate(c,cfg,time.time())
            except ValueError:return 'Budget or cooldown'
        token=vault.read(activation.keypath(data,'gemini'))
        if not g.valid_key(token) or token.encode() in body:return 'Not available'
        uid=None;outcome='transport';response={};matched=0;ti=to=None;values=[]
        try:
            with closing(worker.DirectTLS(g.HOST,worker.addresses(g.HOST)[0])) as conn:
                conn.set_debuglevel(0);conn.connect()
                if db.execute('insert or ignore into glossary values(?,?,null,?,0,?)',(code,time.time(),'Reserved',len(labels))).rowcount!=1:return 'Duplicate'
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
                        matched,ti,to,values=parse(g._read(res),labels);outcome='ok'
        except Exception:pass
        finally:del token
        if not uid:return 'No dispatch'
        now=time.time()
        with core.db() as c:
            c.execute('update nw_attempts set finished=?,code=?,input_tokens=?,output_tokens=? where id=?',(now,outcome,ti or 0,to or 0,uid))
            credit.remember_http(c,uid,response,now)
            credit.settle(c,uid,ti,to)
        db.execute('update glossary set uid=?,status=?,matched=? where id=?',(uid,outcome,matched,code))
        if values:db.executemany('insert or ignore into vocabulary32 values(?,?,?,?)',[(g.MODEL,k,v,now)for k,v in zip(labels,values)])
        return outcome
