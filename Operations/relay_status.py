"""Report local receipt separately from the server's last authenticated heartbeat."""
import datetime


def stamp(when):
    return datetime.datetime.fromtimestamp(when,datetime.timezone.utc).strftime('%Y-%m-%d %H:%M UTC')


def summarize(state,result,report,now):
    peer=report.get('peer') or {}
    if peer.get('role')=='Server' and 0<peer.get('at',0)<=now+60:
        age=now-peer['at']
        state['contact']=stamp(peer['at'])+(' (stale)' if age>1800 else '')
        state['backlog']=str(peer['pending'])+' awaiting receipt at last server contact'
    channels=result.get('channels',{})
    held=result.get('held',{})
    word_state=channels.get('words','Held' if 'words transfer' in held else 'Waiting for relay check')
    if word_state.startswith('Verified '):
        word_state=word_state[9:]+' new verified rows'
    state['words']=word_state+' | '+str(sum(
        n for side,src,kind,n in report.get('counts',())
        if (side,src,kind)==('in','words','commentary')))+' in local queue, including pending'
    # An unrelated weather feed outage must not strand short-lived verified records.
    # Failed transfer, storage, integrity and clock checks remain fail-closed.
    needed=('sm','sr','words')
    if set(report.get('damaged',())) & set(needed):return False
    if result.get('status')=='Checked':return True
    return (result.get('status')=='Partial' and bool(held)
            and set(held)<={'weather','weather transfer'} and all(k in channels for k in needed))
