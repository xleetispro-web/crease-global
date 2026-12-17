"""Conservative, local extraction of review suggestions from short licensed cricket reports."""
import re
import unicodedata
import contextual

SIDES={'Injury','Team','Form','Availability','XI','Strategy','Batting order'}
VOICES={'Former player','Commentator','Expert'}
EXTRA={'Form':{'up','down'},'Availability':{'available','unavailable','doubtful'},
       'XI':{'in','out','confirmed'},'Strategy':{'attack','defend'},
       'Batting order':{'up','down'},'Commentator':{'batting','bowling','neutral'}}
# First match in a category wins only when other matches agree.
RULES={
 'Form':{'up':r'\b(?:in form|red hot form|good form|fine form|returns? to form|back in form|rich vein of form|third consecutive fifty)\b|शानदार फॉर्म|দারুণ ফর্ম',
         'down':r'\b(?:out of form|poor form|form slump|struggling for runs|lean run|run drought|lost form)\b|खराब फॉर्म|ফর্মহীন'},
 'Injury':{'out':r'\b(?:injured|injury|hamstring strain|fractured|sidelined|unfit|injuries)\b|चोट|انجری|চোট|காயம்',
           'available':r'\b(?:declared fit|passed (?:a |the )?fitness test|cleared to play|back to full fitness|fully fit|recovers? from)\b|फिट घोषित|ফিট ঘোষণা',
           'doubtful':r'\b(?:fitness doubt|fitness concern|doubtful|late fitness test)\b'},
 'Availability':{'available':r'\b(?:available for|returns? to (?:the )?squad|returns? from suspension)\b|उपलब्ध हैं',
                 'unavailable':r'\b(?:unavailable|ruled out|withdraws?|to miss|suspended|pulls out|will miss)\b|बाहर हुए|دستیاب نہیں|ছিটকে',
                 'doubtful':r'\b(?:availability (?:in doubt|uncertain)|late call)\b'},
 'XI':{'in':r'\b(?:included in|named in|returns? to|enters?|comes into|joins?) (?:the )?(?:playing |starting )?(?:xi|eleven|11)\b',
       'out':r'\b(?:omitted|dropped|left out|excluded|rested) (?:from|of) (?:the )?(?:playing |starting )?(?:xi|eleven|11)\b',
       'confirmed':r'\b(?:confirms?|announces?|names?|unchanged|confirmed) (?:an? |the |its |their )?(?:playing |starting )?(?:xi|eleven|11)\b|\b(?:xi|playing eleven) (?:confirmed|announced|unchanged)\b|प्लेइंग इलेवन घोषित'},
 'Team':{'selected':r'\b(?:included|named|selected) (?:in|for) (?:the )?squad\b',
         'omitted':r'\b(?:left out|dropped|omitted) (?:of|from) (?:the )?squad\b',
         'replacement':r'\b(?:replacement|replaces)\b','captain':r'\b(?:named captain|new captain|takes over as captain)\b'},
 'Pitch':{'dry':r'\bdry\b|सूखी पिच','flat':r'\bflat\b','slow':r'\bslow\b|धीमी पिच',
          'seam':r'\b(?:seam(?:ers?|ing)?|pace friendly)\b','spin':r'\b(?:turning|spinners?|spin|turn)\b|स्पिन',
          'grass':r'\b(?:green|grass|grassy)\b','bounce':r'\b(?:bounce|bouncy)\b',
          'used':r'\b(?:used|reused)\b','balanced':r'\bbalanced\b','damp':r'\b(?:damp|moist)\b',
          'two-paced':r'\btwo paced\b','deteriorating':r'\bdeteriorat\w*\b'},
 'Weather':{'rain':r'\b(?:rain|raining|showers?|downpour|drizzle)\b|बारिश|بارش|বৃষ্টি|மழை',
            'dew':r'\bdew\b|ओस|شبنم|শিশির|பனி','wind':r'\b(?:gusts?|windy|wind)\b',
            'humidity':r'\b(?:humidity|humid)\b','hot':r'\b(?:heatwave|hot weather)\b',
            'clear':r'\bclear (?:sky|skies|weather)\b','cloud':r'\b(?:cloudy|cloud cover|overcast)\b'},
 'Strategy':{'attack':r'\b(?:aggressive intent|attack from the start|attacking (?:plan|strategy|approach)|target the powerplay|go on the attack)\b',
             'defend':r'\b(?:defensive (?:plan|strategy|approach)|play it safe|consolidate|bat cautiously|preserve wickets)\b'},
 'Batting order':{'up':r'\b(?:moved up|moves up|promoted|will open (?:the )?(?:batting|innings)|new opener)\b',
                  'down':r'\b(?:moved down|moves down|demoted|drops down|lower down the order)\b'}}
VOICE_PATTERNS={'Former player':r'\b(?:former|retired|ex) (?:test |international |national |india |australia |england )?(?:player|skipper|captain|cricketer|batter|batsman|bowler|all rounder)\b|पूर्व क्रिकेटर|سابق کرکٹر',
                'Commentator':r'\b(?:commentator|broadcaster|commentary panel)\b|कमेंटेटर|ধারাভাষ্যকার',
                'Expert':r'\b(?:expert|pundit|analyst)\b|विशेषज्ञ'}
PROSPECT=re.compile(r'\b(?:may|might|could|should|would|forecast|forecasts|expected|predict\w*|likely|rumou?rs?|unconfirmed|reportedly|doubts?|denies|denied|dismisses|not|no|never|without|fake|unsure|unclear|isn.t|won.t|hasn.t)\b|[?]|नहीं|संभावना|امکان|নয়|সম্ভাবনা|இல்லை')
NEGATIVE=re.compile(r'\b(?:denies|denied|never|not|no|without|fake|dismisses|isn.t|won.t|hasn.t)\b|नहीं|নয়|இல்லை')
PITCH_CONTEXT=re.compile(r'\b(?:pitch|wicket surface|surface|track|strip)\b|पिच|পিচ|ஆடுகளம்')
OFF_TOPIC=re.compile(r'\b(?:soccer|football|tennis|baseball|rugby|hockey|basketball|movie|transfer window|goalkeeper|quarterback)\b')
OPINION={'batting':r'\b(?:batters?|batting|batsmen|batsman|bat first)\b',
         'bowling':r'\b(?:bowlers?|bowling|bowl first)\b','neutral':r'\b(?:even contest|evenly matched|neutral|balanced contest)\b'}


def norm(s):
    return " ".join(unicodedata.normalize("NFKC",s).casefold().replace("-"," ").split())


def contains(text,entity):
    return bool(entity and re.search(r"(?<!\w)"+re.escape(norm(entity))+r"(?!\w)",text))


def extract(text):
    """No external model. Leave uncertainty explicit and do not infer a diagnosis or player identity."""
    try:
        value=norm(contextual.clean(text))
    except (ValueError,TypeError):
        return []
    if OFF_TOPIC.search(value):
        return []
    code=contextual.language(value)
    weak=contextual.suggest(text)
    out=[]
    def label(topic,claim,kind):
        family="Expert" if topic in VOICES else topic
        agreement=weak["category"]==family and weak["kind"]==kind
        out.append(dict(category=topic,claim=claim,kind=kind,language=code,
                        classifier=weak["category"],confidence="medium" if agreement else "low"))
    for topic,pattern in VOICE_PATTERNS.items():
        if re.search(pattern,value):
            choices=[k for k,r in OPINION.items() if re.search(r,value)]
            if NEGATIVE.search(value) or len(choices)!=1:
                label(topic,"unknown","opinion")
            else:
                label(topic,choices[0],"opinion")
            return out
    for topic,options in RULES.items():
        if topic=="Pitch" and not PITCH_CONTEXT.search(value):
            continue
        choices=[k for k,r in options.items() if re.search(r,value)]
        if not choices:
            continue
        if topic=="Injury" and "available" in choices and "out" in choices:
            choices=["available"] if re.search(r'\b(?:recovers? from|after|following)\b',value) else choices
        if (PROSPECT.search(value) or len(choices)!=1 or
                re.search(r"\b(?:says?|believes?|thinks?|expects?|reckons?)\b",value)):
            label(topic,"unknown","unclear")
        else:
            label(topic,choices[0],"report")
    if not out and weak["category"] in ("Pitch","Weather","Injury","Team","Expert"):
        label(weak["category"],"unknown","unclear")
    return out


def scope(meta,text,topic):
    """Both full teams, then venue for ground conditions. No nickname, fuzzy or city fallback."""
    value=norm(text)
    teams=meta['name'].split(' vs ')
    if len(teams)!=2 or norm(teams[0])==norm(teams[1]) or not all(contains(value,t) for t in teams):
        return None
    if topic in ("Pitch","Weather") and not contains(value,meta['venue']):
        return None
    # Two team names alone do not identify which player's status changed.
    if topic in SIDES:
        # Possessive attribution or a direct team action only. This remains an unverified text span.
        candidates=[]
        for team in teams:
            side="batting" if team==meta["team"] else "fielding"
            tagged=re.search(r"(?<!\w)"+re.escape(team)+r"['’]s\s+([A-Z][\w’'-]*(?:\s+[A-Z][\w’'-]*){0,3})(?!\w)",text)
            if tagged:
                candidates.append((side,tagged[1][:90]))
            elif topic in ("XI","Strategy","Team") and re.search(
                    r"(?<!\w)"+re.escape(norm(team))+r"\s+(?:confirm|announce|name|adopt|choose|opt)(?:s|d|ed)?\b",value):
                candidates.append((side,team))
        if len(candidates)==1:
            return candidates[0]
        return "unknown","Unresolved player or team"
    return "ground",meta["venue"] if topic not in VOICES else meta["name"]
