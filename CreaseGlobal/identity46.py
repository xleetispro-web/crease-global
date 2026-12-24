"""Reviewed Cricsheet (ODC-By) corrections, https://cricsheet.org/downloads/.
Keep immutable raw snapshots. Never merge homonyms or infer a global person from a team.
"""
import copy,json,hashlib,datetime
DUAL={'1130677':'b3a1b7e69fcd922259bd32f069ec39817290abc37fa9dd6d6895de6a7c1d2c05',
      '1229824':'5d3435ed920ba227f949c83bc67ae31bc3bcc12d9b84467cc6161786f33eb2b3'}
GAME='1563762'
OLD='c19332468cca75ead8d1331082db8986bbb9fbe8148e06082a01be9d62577f48'
NEW='0b3ca64b6f4d5849e621f7d4223b6219d65f316f04570411925d01bb2d55cdf0'
DOCUMENT='1ee156f389c1586f691254e9241062e64b2636fdea77aba93d19683656c19dd0'
REVIEW_DAY='2026-12-24'

def digest(doc):
    return hashlib.sha256(json.dumps(doc,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()

def dual(doc,game):
    x=copy.deepcopy(doc)
    info=x['info'];a,b=info['teams'];people=info['registry']['people']
    teams=info['players'];both=set(teams[a]) & set(teams[b])
    if len(both)!=1:raise ValueError('Unexpected shared roster')
    name=both.pop()
    alias={}
    for n,t in enumerate((a,b)):
        if teams[t].count(name)!=1:raise ValueError('Unexpected roster')
        alias[t]=name+' [side '+str(n+1)+']'
        teams[t][teams[t].index(name)]=alias[t]
        people[alias[t]]='local:'+game+':'+str(n+1)
    del people[name]
    for inn in x['innings']:
        bat=inn['team']
        if bat not in alias:raise ValueError('Unknown side')
        bowl=b if bat==a else a
        for ov in inn['overs']:
            for d in ov['deliveries']:
                for role,side in [('batter',bat),('non_striker',bat),('bowler',bowl)]:
                    if d[role]==name:d[role]=alias[side]
                    if d[role] not in teams[side]:raise ValueError('Roster mismatch')
                for w in d.get('wickets',[]):
                    if w['player_out']==name:w['player_out']=alias[bat]
                    for f in w.get('fielders',[]):
                        if f.get('name')==name:f['name']=alias[bowl]
    return x

def corrected(doc):
    # Exact delta verified against the complete revision 2 from recently_added_30_json.zip.
    subs={'Badi':'Mustapha Suwareh','Mansa':'Abubacarr Kuyateh','23fa20f8':'44116edc','a72c41e9':'0ec45a9a'}
    def remap(v):
        if isinstance(v,dict):return {subs.get(k,k):remap(x) for k,x in v.items()}
        if isinstance(v,list):return [remap(x) for x in v]
        return subs.get(v,v)
    x=remap(doc)
    x['meta']['revision']=2
    x['innings'][0]['overs'][7]['deliveries'][0]['non_striker']='Abubacarr Kuyateh'
    if digest(x)!=DOCUMENT:raise ValueError('Unrecognized correction')
    return x

def overlays(src,pin):
    import archive29
    changed={}
    for k,h in src.execute('select id,sha from revisions'):
        changed.setdefault(k,set()).add(h)
    result={}
    for k,old in {**DUAL,GAME:OLD}.items():
        if changed.get(k,set())!=({NEW} if k==GAME else set()):continue
        rec=pin.execute('select sha from records where id=?',(k,)).fetchone()
        if not rec or rec[0]!=old:continue
        _,doc=archive29.source(src,pin,k)
        new=corrected(doc) if k==GAME else dual(doc,k)
        g=src.execute('select * from games where id=?',(k,)).fetchone()
        _,_,gaps,missing,why=archive29.examine(g,new)
        if why or gaps or missing:continue
        key=NEW if k==GAME else digest(new)
        result[k]=(old,key,new)
    return result
