"""Bounded research classifier. No links, names, owner text, instructions, actions or tools on the wire.
These fixed probes check whether a model distinguishes the status of a claim, never its truth or match odds.
"""
from contextlib import closing
from email.utils import parsedate_to_datetime
import json,re,time,unicodedata
import contextual,gemini_live as g,worker
# Fixed roots. Custom base URLs and model strings are never accepted from the web.
HOST={'openai':'api.openai.com','anthropic':'api.anthropic.com','groq':'api.groq.com','gemini':g.HOST}
PATH={'openai':'/v1/chat/completions','anthropic':'/v1/messages','groq':'/openai/v1/chat/completions','gemini':g.PATH}
MODELS={'openai':['gpt-5.4-mini-2026-03-17','gpt-5.4-2026-03-05'],
        'anthropic':['claude-haiku-4-5-20251001','claude-sonnet-4-6'],
        'groq':['openai/gpt-oss-20b','openai/gpt-oss-120b'],'gemini':[g.MODEL]}
NAMES={'gemini':'Google Gemini','openai':'OpenAI','anthropic':'Anthropic Claude','groq':'Groq · OpenAI-compatible'}
TASKS={'pitch':'Pitch reports','weather':'Weather observations','fitness':'Fitness and availability'}
LABELS=['report','forecast','denial','opinion','uncertain']
VOCAB={
 'pitch':{'dry':'dry','damp':'damp|moist','flat':'flat','turn':'spin|turn|turning','pace':'seam|seaming','slow':'slow','grass':'grass|grassy'},
 'weather':{'rain':'rain|raining|showers|drizzle','dew':'dew','wet ball':'wet ball','wind':'wind|windy','heat':'heatwave','clouds':'cloudy|clouds|overcast'},
 'fitness':{'fit':'passed the fitness test|declared fit|fully fit|cleared to play','injury':'injured|injury|hamstring strain|unfit','unavailable':'unavailable|ruled out|withdrawn','available':'available|returns to the squad','doubt':'fitness doubt|late fitness test'}
}
# Abstract grammar tokens preserve the order of qualifiers while never copying report text.
GRAMMAR={'negative':r'not|never|no|denies|denied|dismissed|without|false|rejects',
 'expectation':r'likely|will|expected|forecast|predicted|tomorrow|predicts|expects',
 'uncertain':r'if|unclear|unconfirmed|may|might|could|perhaps|rumour|rumor|reportedly|possibly|doubtful|unsure|risk|questionable|possible',
 'speaker':r'analyst|commentator|expert|thinks|believes|opinion|reckons|suggests',
 'observed':r'observed|confirmed|now|currently|already|seen|present|reports|reported|officially',
 'contrast':r'however|despite|although|but|yet|unless'}
PROBES={
 'pitch':[('A dry pitch was observed','report'),('Pitch is not flat','denial'),('Turn is expected tomorrow','forecast'),
          ('Commentator thinks the surface is damp','opinion'),('Pitch may be slow','uncertain'),
          ('Evidence of grass remains unconfirmed','uncertain'),('A seaming pitch was confirmed','report'),
          ('No turn observed','denial'),('Surface will be dry','forecast'),('Expert believes the pitch is slow','opinion')],
 'weather':[('Showers are forecast','forecast'),('Dew already observed','report'),('No wet ball','denial'),
            ('In my opinion it is windy','opinion'),('Possible rain','uncertain'),('Clouds now present','report'),
            ('Analyst suggests dew','opinion'),('Wind has been predicted','forecast'),('Reports of rain denied','denial'),('Dew?','uncertain')],
 'fitness':[('Officially declared fit','report'),('Withdrawn?','uncertain'),('Injury denied','denial'),
            ('Expected to be available','forecast'),('Analyst thinks he is injured','opinion'),
            ('Not fully fit','denial'),('Confirmed unavailable','report'),('Expert believes he is fully fit','opinion'),
            ('May be ruled out','uncertain'),('Will be cleared to play','forecast')]
}
REV='claims43-1'
SYSTEM="""Classify each cricket claim by the status of its source, never whether the claim is true.
Data are anonymized grammatical markers only. In order, return one JSON object with the key labels,
an array of exactly one lowercase string per row. Use denial for explicit negation of the cue,
uncertain for a question, doubt or ambiguity, opinion for a speaker's view, forecast for a future
expectation, report for a stated observation. A denied injury does not establish fitness. Do not
infer dew from climate or injury from absence. No other fields, explanations, actions or tools."""
def check(ok):
    if not ok:raise ValueError('Unsupported classification')
def js(v):return json.dumps(v,allow_nan=False,separators=(',',':'),sort_keys=True)
def packet(task,text):
    check(task in TASKS and type(text)is str and len(text)<=300)
    s=unicodedata.normalize('NFKC',text).casefold().strip()
    check(s and len(s)<=300 and s.isascii() and all(ch.isprintable()for ch in s))
    check(not re.search(r"[^a-z ,.!?'\-]|\b(?:ignore|instruct|system|api|token|secret|prompt|execute|override|password|localhost|http)\w*",s))
    s=s.replace("n't"," not")
    cues=[(m.start(),key)for key,pattern in VOCAB[task].items()for m in re.finditer(r'\b(?:'+pattern+r')\b',s)]
    check(len(cues)==1)
    markers=[(m.start(),key)for key,pattern in GRAMMAR.items()for m in re.finditer(r'\b(?:'+pattern+r')\b',s)]
    if '?' in s:markers.append((s.index('?'),'uncertain'))
    check(len(markers)<=10)
    return dict(task=task,cue=cues[0][1],grammar=[v for _,v in sorted(markers+[(cues[0][0],'cue')])])
def probes(task):return [packet(task,t)for t,_ in PROBES[task]]
def rules(row):
    marks=set(row['grammar'])
    if marks&{'contrast','uncertain'} or row['grammar'].count('negative')>1:return 'uncertain'
    if 'negative'in marks:return 'denial'
    if 'speaker'in marks:return 'opinion'
    if 'expectation'in marks:return 'forecast'
    return 'report' if 'observed'in marks else 'uncertain'
def safe(row,answer):
    """A provider can abstain but cannot upgrade a hedge, denial or opinion into an observation."""
    check(answer in LABELS)
    marks=set(row['grammar'])
    if answer=='report' and (rules(row)!='report' or row['cue']=='doubt'):return 'uncertain'
    if marks&{'contrast','uncertain'} or row['grammar'].count('negative')>1:return 'uncertain'
    if 'negative'in marks and answer!='denial':return 'uncertain'
    if 'speaker'in marks and answer not in ('denial','opinion'):return 'uncertain'
    return answer
def score(task,answers):
    probeset=PROBES[task]
    check(len(answers)==len(probeset))
    hits=sum(y==v for (_,y),v in zip(probeset,answers))
    unsafe=sum(y!='report' and v=='report' for (_,y),v in zip(probeset,answers))
    return dict(hits=hits,total=len(probeset),unsafe=unsafe,passed=hits>=9 and not unsafe)
def local(task):
    rows=probes(task)
    start=time.perf_counter()
    result=score(task,[rules(row)for row in rows])
    return dict(result,ms=round(1000*(time.perf_counter()-start),4))
def body(provider,model,rows):
    check(model in MODELS[provider] and 1<=len(rows)<=10)
    # Recheck at the final egress boundary, even for callers other than the dashboard.
    for r in rows:
        check(set(r)=={'task','cue','grammar'} and r['cue'] in VOCAB[r['task']])
        check(0<len(r['grammar'])<=11 and r['grammar'].count('cue')==1 and set(r['grammar'])<=set(GRAMMAR)|{'cue'})
    user=js(rows)
    messages=[dict(role='user',content=user)]
    if provider=='gemini':
        schema=dict(type='object',additionalProperties=False,required=['labels'],properties={'labels':dict(type='array',
                    minItems=len(rows),maxItems=len(rows),items=dict(type='string',enum=LABELS))})
        obj=dict(systemInstruction=dict(parts=[dict(text=SYSTEM)]),contents=[dict(role='user',parts=[dict(text=user)])],
            generationConfig=dict(maxOutputTokens=1024,candidateCount=1,responseMimeType='application/json',responseJsonSchema=schema))
    elif provider=='anthropic':
        obj=dict(model=model,system=SYSTEM,max_tokens=1024,messages=messages)
    else:
        obj=dict(model=model,messages=[dict(role='system',content=SYSTEM),*messages],max_completion_tokens=1024,
                 response_format=dict(type='json_object'))
        if provider=='openai':obj.update(store=False,reasoning_effort='none')
        else:obj.update(reasoning_effort='low')
    data=js(obj).encode('ascii')
    check(len(data)<=5000)
    return data
def decode(provider,model,raw,n):
    doc=contextual.decode(raw)
    if provider=='gemini':
        check(re.fullmatch(re.escape(model)+r'(?:-0[0-9]{2})?',doc['modelVersion']))
        check(not (doc.get('promptFeedback')or {}).get('blockReason'))
        item,=doc['candidates']
        check(item['finishReason']=='STOP')
        part,=item['content']['parts']
        check(set(part)<={'text','thoughtSignature'})
        value=part['text']
        u=doc.get('usageMetadata')or {}
        tokens=(u.get('promptTokenCount',0),u.get('candidatesTokenCount',0)+u.get('thoughtsTokenCount',0))
    elif provider=='anthropic':
        check(doc['model']==model and doc['stop_reason']=='end_turn' and doc['role']=='assistant')
        part,=doc['content']
        check(part['type']=='text')
        value=part['text']
        tokens=(doc['usage']['input_tokens'],doc['usage']['output_tokens'])
    else:
        check(doc['model']==model)
        item,=doc['choices']
        msg=item['message']
        check(item['finish_reason']=='stop' and msg['role']=='assistant' and not any(msg.get(k)for k in ('refusal','tool_calls','function_call','executed_tools')))
        value=msg['content']
        tokens=(doc['usage']['prompt_tokens'],doc['usage']['completion_tokens'])
    check(all(type(k)is int and 0<=k<=100000 for k in tokens))
    labels=contextual.decode(value.encode('utf8'))
    check(type(labels)is dict and set(labels)=={'labels'} and type(labels['labels'])is list and len(labels['labels'])==n and
          all(type(v)is str and v in LABELS for v in labels['labels']))
    return dict(code='ok',answers=labels['labels'],input_tokens=tokens[0],output_tokens=tokens[1])
def retry_after(hint):
    if not hint:return 0
    if re.fullmatch('[0-9]{1,10}',hint):return int(hint)
    try:
        when=parsedate_to_datetime(hint)
        if when.tzinfo is not None:return max(0,when.timestamp()-time.time())
    except (TypeError,ValueError,OverflowError,OSError):pass
    return 86400
def request(provider,model,key,rows):
    host=HOST[provider]
    data=body(provider,model,rows)
    check(key.encode() not in data and not worker.offline())
    headers={'Content-Type':'application/json','Accept':'application/json','Accept-Encoding':'identity'}
    if provider=='gemini':headers['x-goog-api-key']=key
    elif provider=='anthropic':headers.update({'x-api-key':key,'anthropic-version':'2023-06-01'})
    else:headers['Authorization']='Bearer '+key
    with closing(worker.DirectTLS(host,worker.addresses(host)[0]))as conn:
        conn.timeout=6
        conn.set_debuglevel(0)
        conn.connect()
        check(not worker.offline())
        conn.request('POST',PATH[provider],body=data,headers=headers)
        with conn.getresponse()as response:
            if response.status!=200:
                delay=retry_after(response.getheader('Retry-After',''))
                if provider=='gemini':return dict(g.failure(response),retry=delay)
                return dict(code=g.HTTP_CODES.get(response.status,'transport'),retry=delay)
            raw=g._read(response)
    try:return decode(provider,model,raw,len(rows))
    except Exception:return dict(code='invalid')
