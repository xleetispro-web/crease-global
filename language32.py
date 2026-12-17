"""Literal English cricket descriptions. Assertions, reported interpretations and hypotheses stay separate."""
import re,collections,functools
GROUPS={
 'line':{'outside off':'outside (?:the )?off(?: stump)?','on leg':'on (?:the )?leg stump','on middle':'on (?:the )?middle stump','on off':'on (?:the )?off stump'},
 'length':{'yorker':'yorker','bouncer':'bouncer','full toss':'full toss','good length':'good length','short':'short (?:of a length|ball|delivery)','full':'full (?:ball|delivery)'},
 'variation':{'slower':'slower (?:one|ball|delivery)','cutter':'(?:off |leg )?cutter','googly':'googly','arm ball':'arm ball','carrom':'carrom ball','knuckle':'knuckle ball'},
 'style':{'off spin':'off spin(?:ner)?','leg spin':'leg spin(?:ner)?','pace':'fast bowl(?:er|ing)','medium pace':'medium pace'},
 'movement':{'reverse swing':'reverse swing(?:ing)?','swing':'swings? (?:in|away|back)|inswinger|outswinger','seam':'seams? (?:in|away|back)|seam movement','turn':'turns? (?:away|in|sharply)|sharp turn'},
 'shot':{'drive':'(?:cover |straight )?drives?|driven','pull':'pulls?|pulled','sweep':'sweeps?|swept','cut':'cut shot|cuts? (?:it |the ball )?(?:away|behind|square)','loft':'lofts?|lofted','hook':'hook shot|hooks|hooked','defence':'defends?|defended|blocks?|forward defensive'},
 'intent':{'attack':'attacks?|attacking shot','defend':'defensive shot|defends?|blocks?','boundary attempt':'(?:goes|aims|tries|looks) for (?:a |the )?(?:six|four|boundary)'},
 'contact':{'edge':'(?:inside |outside |leading |top |bottom )?edge[ds]?','miss':'missed the ball|play and miss|plays? and misses|play and miss|beaten outside off|swings and misses','poor':'mistime[sd]?|mishits?|toe end','clean':'middles it|well timed|timed perfectly'},
 'rotation':{'rotated':'rotates? (?:the )?strike|takes? a single','refused':'turns down (?:the |a )?single'},
 'field':{'slip':'(?:two |a )?slips? in place','deep square':'fielder at deep square leg','long on':'fielder at long on','third':'third man up','fine':'fine leg up','ring':'infield (?:up|back)'},
 'plans':{'body':'target(?:ing|s) the body','stumps':'target(?:ing|s) the stumps','wide':'wide yorker plan','short':'short ball plan'},
 'pressure':{'pressure':'under pressure|pressure building','required':'required rate climbs'},
 'partnership':{'fifty':'fifty (?:run )?(?:stand|partnership)','hundred':'hundred (?:run )?(?:stand|partnership)','broken':'partnership broken'},
 'approach':{'acceleration':'accelerates|changes gears|steps up the tempo','change':'changes? (?:the )?pace|change of angle|around the wicket'},
 'pitch':{'holding':'holds? up (?:on|in) (?:the )?(?:pitch|surface)|stops on the batter','low':'keeps? low|low bounce','uneven':'uneven bounce|inconsistent bounce|variable bounce','extra':'extra bounce|steep bounce','seaming':'seaming (?:surface|pitch)|pitch assists seam','turning':'turning (?:surface|pitch|track)|spin assistance|assists spin','two paced':'two paced','drying':'(?:surface|pitch) (?:is )?drying','deterioration':'(?:pitch|surface) (?:is )?(?:deteriorating|breaking up)','wet ball':'wet ball|ball is wet','dew':'dew (?:on the ground|has settled|is forming|has set in|on the outfield)','grip':'(?:struggles to grip|loses grip on) (?:the )?ball','skid':'skids? (?:on|through)|skidded on','fast outfield':'fast outfield|quick outfield','slow outfield':'slow outfield','slow surface':'slow pitch|slow surface','fast surface':'fast pitch|fast surface'},
 'outcome':{'dot':'dot ball|no run','single':'one run|single','pair':'two runs','boundary':'boundary four|four off the bat','six':'six off the bat','extra':'wide delivery|no ball','wicket':'wicket falls|bowled him|was bowled|being bowled|caught behind|run out|dismissed|given lbw|lost their first wicket|fell for [0-9]+|took out middle stump','survived':'not out'}}
RULES=[(k,t,re.compile(r'\b(?:'+v+r')\b')) for k,r in GROUPS.items() for t,v in r.items()]
NEG=re.compile(r"\b(?:no(?! ball| run)|not(?! out)|never|hardly|didnt|isnt|without|lack of|wasnt|denies|little|nothing)\b")
OP=re.compile(r"\b(?:think|looks|believe|reckon|apparently|might|may|could|perhaps|probably|possible|possibly|potential|would|should|seems?|almost|expect|suggests?|if|nearly|tried to|wanted to|attempted|according to)\b|\?")
@functools.lru_cache(maxsize=256)
def narrated(bat,runs,legal,wicket,boundary,wd,nb):
    s=('Wide delivery' if wd else 'No ball' if nb else 'Dot ball' if not runs else 'Boundary four' if boundary and bat==4 else 'Six off the bat' if boundary and bat==6 else 'One run' if runs==1 else 'Two runs' if runs==2 else str(runs)+' runs')
    return s+('. Wicket falls' if wicket else '')+'.'
def words(b):
    return narrated(b['bat'],b['runs'],int(b['legal']),int(b['wicket']),b.get('boundary',b['bat'] in (4,6) and not b.get('non_boundary')),bool(b.get('wide')),bool(b.get('noball')))
def extract(text):
    if type(text)!=str or not 0<len(text)<=1600:raise ValueError('text bounds')
    direct=set();opinion=set();negated=set();conflicts=set()
    for part in re.split(r'[.!;\n]+',text):
        norm=re.sub(r'\s+',' ',re.sub('[^a-z0-9? ]',' ',part.lower().replace("'",'').replace('’',''))).strip()
        for g,t,p in RULES:
            if not p.search(norm):continue
            tag=g+'/'+t
            if NEG.search(norm):negated.add(tag)
            elif OP.search(norm) or g in ('approach','plans','pressure','intent'):opinion.add(tag)
            else:direct.add(tag)
    conflicts.update(direct&negated)
    for group in ('length','line','contact','style'):
        options={t for t in direct if t.startswith(group+'/')}
        if len(options)>1:conflicts.update(options)
    for pair in (('pitch/low','pitch/extra'),('pitch/slow surface','pitch/fast surface'),('pitch/slow outfield','pitch/fast outfield'),('outcome/survived','outcome/wicket')):
        if set(pair)<=direct:conflicts.update(pair)
    return dict(literal=sorted(direct-conflicts),opinion=sorted(opinion),negated=sorted(negated),conflicts=sorted(conflicts))
@functools.lru_cache(maxsize=256)
def from_words(text):
    tags=extract(text)['literal']
    return next((c for c,name in zip('WXDBB12',('wicket','extra','dot','six','boundary','single','pair')) if 'outcome/'+name in tags),'R')

class Prefix:
    """Online state at the previous completed attempt. No outcome of the target ball is passed here."""
    def __init__(self):
        self.last='';self.stand=0;self.rate=0.;self.j=0;self.hits=0;self.dots=0
    def features(self):
        last=self.last
        return (last[-1:],str(min(2,self.hits*4//max(self.j,1))),last[-2:],str(last.count('D')//2),
              str(min(3,self.stand//20)),str(min(3,int(4*self.rate))))
    def add(self,c,r):
        self.last=(self.last+c)[-6:];self.j+=1
        self.stand=0 if c=='W' else self.stand+r
        self.hits+=c=='B';self.dots+=c=='D'
        self.rate=.8*self.rate+.2*(c=='D')
