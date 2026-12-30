"""Evidence belongs to the accepted revision. These functions never change a model or a grant."""
from functools import lru_cache
import roanuz66 as r

def roles(m,last,legal):
    # Cross-check ordinary scoring. A wide/no-ball's statutory extra does not change ends.
    if not last or last.get('id')!=m.get('last') or not last.get('bowler'):return []
    end=bool(legal and not legal%6 and last.get('legal'))
    hidden=[]
    if end and m.get('bowler')==last['bowler']:hidden.append('bowler')
    if last.get('wicket'):
        # The provider may retain both old positions after a final-ball dismissal.
        # Never assign a replacement from arithmetic. Wait for confirmed positions.
        if end and (last.get('dismissed') in (m.get('striker'),m.get('partner'))
                    or last.get('kind') in ('caught','bowled','lbw','stumped','hit_wicket')
                    and last.get('dismissed')==last.get('batter') and last.get('runs')==0
                    and m.get('striker')!=last.get('partner')):
            hidden.extend(['striker','non_striker'])
        return hidden
    if not isinstance(last.get('runs'),int):return hidden
    pair=last['batter'],last['partner']
    expected=last['runs']-int(bool(last.get('wide') or last.get('noball')))
    if last.get('boundary'):
        if not (last.get('legal') and last.get('extras')==0 and
                last.get('bat')==last['runs'] and last['runs'] in (4,6)):return hidden
        expected=0
    if expected<0 or expected>3:return hidden
    if set(pair)=={m.get('striker'),m.get('partner')} and m['striker']!=pair[(expected%2)^end]:
        hidden.extend(['striker','non_striker'])
    return hidden

def rank_error(raw):
    """Persist a closed diagnostic vocabulary only, never provider text or URLs."""
    text=raw[:8192].lower()
    for reason,words in (
        ('permission', (b'not subscribed',b'not allowed',b'not authorised',b'not authorized',b'not included')),
        ('parameters',(b'invalid format',b'invalid role',b'invalid gender',b'invalid association')),
        ('table absent',(b'no rankings',b'rankings not found',b'ranking not found',b'no data')),
        ('not found',(b'not found',b'not_found'))):
        if any(w in text for w in words):return reason
    return 'unspecified 404'

@lru_cache(maxsize=16)
def pin(fmt,sex):
    import version44
    if fmt not in ('T20','ODI') or sex not in ('male','female'):return {}
    names=['engine_models.json.gz','match_models.json.gz',f'horizon_{fmt}_{sex}.json.gz',f'over_{fmt}_{sex}.json.gz']
    # Hash the locally verified manifest entries only. No file scans per ball.
    p=r.core.ROOT/'FILES.sha256'
    items={}
    if p.is_file():
        items={z[66:]:z[:64] for z in p.read_text('utf-8').splitlines() if z[66:] in names}
    return dict(build=version44.VERSION,group=fmt+'/'+sex,files=items)

def issue(m,blocked):
    return dict(pin=pin(m['format'],m['gender']),roles={role:'rz:'+m[role] for role in
        ('striker','partner','bowler') if m.get(role) and ('non_striker' if role=='partner' else role) not in blocked},
        withheld=blocked,clock='provider entry only')

def hook(c,s,mid,field,t):
    if not (s.get('transfer') and s.get('forecast')):return
    k='hook79:'+mid
    h=r.get(c,k,{})
    h[field]=h.get(field,0)+1;h['last']=t
    r.put(c,k,h,r.bound(s,t))

def gap(m,seq,t,reason):
    if reason:return reason[:90]
    if m.get('reduced') or (m.get('target') or {}).get('dl_applied'):return 'Revised conditions'
    if t>=m.get('received',t)+75:return 'Stale receipt'
    if m.get('phase')!='in_play':return 'Interval or pause'
    if not seq.get(m.get('current')):return 'Opening delivery'
    if not all(m.get(k) in m.get('people',{}) for k in ('striker','bowler','partner')):return 'Unconfirmed participants'
    if m['periods'][-1].get('done'):return 'Innings complete'
    return 'Outside supported state'

def transfer(c,t):
    """Only small aggregate receipts for matches already included in the paired transfer."""
    rows={}
    for k,v,_,end,_ in r.listing(c,'watch72:'):
        if end<=t or not v.get('start') or not -1800<=t-v['start']<86400:continue
        mid=v['mid'];m=r.get(c,'summary:'+mid)
        if not m or m.get('group')!='MG100':continue
        sub=r.get(c,'websub:'+mid,{})
        rows[m['id']]=dict(hook=r.get(c,'hook79:'+mid,{}),confirmed=sub.get('confirmed75'),
            active=bool(sub.get('ok') and not sub.get('stop') and sub.get('until',0)>t),
            pending=bool(sub.get('pending75') and sub.get('until',0)>t),
            coverage=r.get(c,'coverage71:'+mid,{}),repair=r.get(c,'repair:'+mid,{}).get('n',0))
        if len(rows)>=64:break
    return rows
