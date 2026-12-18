"""Read-only Telegram client. No inference, admin endpoints or web session keys."""
import json
import os
import re
import time
import sqlite3
from urllib.error import HTTPError
from collections import Counter
from contextlib import closing
from urllib.request import Request, build_opener, HTTPRedirectHandler, ProxyHandler

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args):
        return None

import core
import evidence
import world
import activation_telegram

HELP = """Crease Global · private reader
/matches • /select ID • /score
/find India • /find format=ODI; gender=women; country=India
/format T20 • /competition Premier League • /more
/results Ranji • /seasons T10 • /player name • /venue name
/archive ID • /card 1 • /ground • /matchup
/ball • /over • /nextover • /projection • /innings
/match • /engines • /verify • /accuracy • /report
/major • Sportmonks connection status
/conditions • /pitch • /weather • /news • /expert
/alerts on | over | wicket | off
Archive shows final scores. Website replays use stored forecasts only."""
READ = set("/conditions /score /ball /over /nextover /projection /innings /match /engines /verify /accuracy /ground /matchup /pitch /weather /news /expert".split())


def authorized(message, allowed):
    if not isinstance(message,dict):
        return False
    chat = message.get("chat")
    who = message.get("from")
    if not isinstance(chat,dict) or not isinstance(who,dict) or who.get("is_bot"):
        return False
    uid = who.get("id")
    return (chat.get("type")=="private" and type(uid) is int and uid in allowed and type(chat.get("id")) is int
            and uid==chat.get("id") and isinstance(message.get("text"),str))


def filters(arg):
    q = {}
    for part in arg.split(";"):
        if not part.strip():
            continue
        k,eq,v = part.strip().partition("=")
        k,v = (k.strip().lower(),v.strip()) if eq else ("term",k.strip())
        if k not in (*world.FILTERS,"term") or k in q or not v or len(v)>120:
            raise ValueError
        if k=="gender":
            v={"women":"female","men":"male"}.get(v.lower(),v)
        if k=="format" and v.lower() in ("t20i","it20"):
            if q.get("scope","International")!="International":
                raise ValueError
            q["scope"]="International"
            v="T20"
        if k not in ("term","competition"):
            v=next((x for x in world.facets()[k] if x.casefold()==v.casefold()),None)
            if not v:
                raise ValueError
        q[k]=v
    return q


def matches(row,q):
    for k,v in q.items():
        if k=="term":
            value=" ".join(str(row.get(name) or "") for name in
                ("name","team1","team2","competition","venue","city","date","code","id","status"))
        elif k=="competition":
            value=row.get("competition","")
        else:
            if row.get(k)!=v:
                return False
            continue
        if v.casefold() not in value.casefold():
            return False
    return True


def listings(c,q,archive):
    if archive:
        criteria=dict(q)
        # Push filters down to the immutable archive. Look up competition fragments
        # in the indexed catalogue, then select only the rows needed for this page.
        if "competition" in q:
            term=q["competition"].casefold()
            names=[name for name in world.facets()["competition"] if term in name.casefold()]
            if not names:
                return
            if len(names)==1:
                criteria["competition"]=names[0]
            else:
                criteria.pop("competition")
                if q["competition"].isascii():
                    criteria.setdefault("term",q["competition"])
        for n in range(4001):
            result=world.search(dict(criteria,page=n))
            for row in result["items"]:
                if matches(row,q):
                    yield row
            if (n+1)*24>=result["total"]:
                return
    else:
        for key,status,meta in c.execute("select id,status,meta from matches order by stamp desc,id"):
            row=dict(json.loads(meta),id=key,status=status)
            if matches(row,q):
                yield row


def report(fmt=None,gender=None):
    data=world.research()
    out=["Historical evaluation · separate from live results",
         "Openings split T20 and T20I. Wicket evaluation pools both."]
    for row in data["science"].get("groups",[]):
        if (fmt and row["format"]!=fmt) or (gender and row["gender"]!=gender):
            continue
        k=row["format"]+"/"+row["gender"]
        out.append(f"{k} · opening MAE {row['mae']:.1f} runs · 80% interval coverage {row['coverage']:.1%} · {row['n']} matches")
        result=data["engines"].get("partitions",{}).get(k.replace("T20I/","T20/") if fmt else k,{})
        p=result.get("scores",{}).get("ensemble")
        if p:
            out.append(f"  Next-ball wicket Brier {p['brier']:.5f} · log loss {p['logloss']:.5f} · {result['test_events']} attempts")
    if len(out)==2:
        out.append("No matching evaluation.")
    return "\n".join(out)


def venue(g):
    z=world.context(g["id"])
    line=f"{g['venue']} · {g['city']}\nEarlier eligible {g['gender']} {g['format']} matches at this ground"
    if not z["n"]:
        return line+" · none"
    return (line+f" · {z['n']}\nFirst innings {z['average']:.1f} mean · range {z['minimum']}–{z['maximum']}"
            +f"\nChases won {z['chases']}/{z['n']} · toss winner won {z['won']}/{z['toss']} decisive matches")


def matchup(key,b):
    a,z=b.get("batter_id"),b.get("bowler_id")
    line=f"Last delivery · {b['batter']} v {b['bowler']}\n"
    if not a or not z:
        return line+"No reliable registry match."
    info=world.profiles(key,a,z)
    pair=info["pair"]
    out=[line+f"Earlier head-to-head · {pair['runs']} bat runs in {pair['events']} attempts · {pair['outs']} bowler dismissals"]
    if pair["events"]<30:
        out.append("Small direct sample.")
    for x in info["bat"]:
        out.append(f"Bat · {x['n']} matches · {x['r']} runs off {x['b']} balls")
    for x in info["bowl"]:
        out.append(f"Bowl · {x['n']} matches · {x['wkts']} wickets in {x['legal']} legal balls")
    return "\n".join(out)


def completed(key,cmd,arg):
    g=world.game(key)
    rows=json.loads(g["innings"])
    head=(f"Completed · {g['date']} · {g['format']} {g['gender']}\n"
          f"{g['team1']} v {g['team2']} · {g['competition']}\n")
    if cmd=="/score":
        scores=[f"{j}. {team} {runs}/{lost}{' dec' if declared else ''} · {balls} legal balls{' · super over' if so else ''}"
                for j,(team,runs,lost,balls,so,declared) in enumerate(rows,1)]
        return head+"\n".join(scores)+f"\nResult · {g['result']}\nCricsheet · https://cricsheet.org/licensing/\n/card 1 · /ground · /matchup 1 · /accuracy"
    if cmd=="/ground":
        return head+venue(g)
    if cmd=="/accuracy":
        fmt="T20I" if g["format"]=="T20" and g["scope"]=="International" else g["format"]
        return head+report(fmt,g["gender"])
    if cmd not in ("/card","/matchup"):
        return head+"Historical final score only. Use /matches and /select for a stored forecast."
    if not re.fullmatch("[1-9][0-9]?",arg or "1") or int(arg or 1)>len(rows):
        return "Choose an innings shown in /score."
    n=int(arg or 1)
    balls=world.scorecard(key,n)["balls"]
    if not balls:
        return "No recorded deliveries."
    if cmd=="/matchup":
        b=balls[-1].copy()
        people=world.raw(key)["info"].get("registry",{}).get("people",{})
        b.update(batter_id=people.get(b["batter"]),bowler_id=people.get(b["bowler"]))
        return head+matchup(key,b)
    bat,faces,bowl=Counter(),Counter(),Counter()
    for b in balls:
        bat[b["batter"]]+=b["bat"]
        faces[b["batter"]]+=int(not b["wide"])
        if b["dismissal"] in ("bowled","caught","caught and bowled","lbw","stumped","hit wicket"):
            bowl[b["bowler"]]+=1
    team,runs,lost=rows[n-1][:3]
    details=[head+f"Innings {n} · {team} {runs}/{lost} · runs (balls)"]
    details.extend(f"{player} {r} ({faces[player]})" for player,r in bat.items())
    details.append("Bowler wickets · "+(", ".join(f"{k} {v}" for k,v in bowl.most_common()) or "none recorded"))
    return "\n".join(details)


def estimate(x):
    return f"{x['mean']:.1f} runs · P10–90 {x['low']}–{x['high']}"


def describe(p,cmd,fmt):
    unit="set" if fmt=="Hundred" else "over"
    if cmd=="/ball":
        totals=" · ".join(f"{key} {p['probs'][key]:.1%}" for key in ("0","1","2","3","4","6","other"))
        events=" · ".join(f"{k.replace('_',' ')} {v:.1%}" for k,v in p["probs"].items()
                          if not k.isdigit() and k!="other" and (v or k in ("wicket","extras")))
        return "Total runs including extras\n"+totals+"\nOverlapping events\n"+events
    if cmd in ("/engines","/verify"):
        x=p.get("engine_spread")
        out=["Next-ball wicket probability"]
        if x is not None:
            out.append(f"Engine spread {100*x:.1f} percentage points")
        for e in p.get("engines",[]):
            detail="unavailable" if e["wicket"] is None else f"{e['wicket']:.2%} · weight {e['weight']:.1%}"
            out.append(e["name"]+" · "+detail)
        if p.get("ensemble_wicket") is not None:
            out.append(f"Raw blend {p['ensemble_wicket']:.2%}" if p.get('wicket_method','ensemble')=='ensemble' else f"Selected {p['wicket_method']} {p['ensemble_wicket']:.2%}")
        out.append(f"Final {p['probs']['wicket']:.2%}")
        if p.get('news'):out.append('News review · '+p['news']['reason'])
        exp=p.get('expanded',{})
        if exp.get('horizons'):
            out.append('Five-engine study · '+exp['scope'])
            for name,item in exp['horizons'].items():
                v=item['value']
                if v is None:continue
                detail=' / '.join(f'{k} {x:.1%}' for k,x in v.items()) if name=='ball' else f'{v:.1%}' if name=='chase' else f'{v:.1f} runs'
                out.append(name+' · '+detail)
        out.append(p.get("warning") or "Legacy model. No fitted engine comparison.")
        return "\n".join(out)
    if cmd in ("/over","/nextover"):
        x=p["over"] if cmd=="/over" else p.get("next_over")
        if not x:
            return "No following "+unit+" forecast."
        tag=("Remaining "+unit) if cmd=="/over" else ("Next "+unit)
        out=f"{tag} · {estimate(x)}\nWicket {x['wicket']:.1%} · boundary {x['boundary']:.1%}"
        if "total" in x:
            out+=f"\nFull {unit} · {estimate(x['total'])} · {x['balls_left']} legal balls left"
        return out
    if cmd=="/projection":
        lines=[]
        for key,label in (("increments","Additional runs"),("checkpoints","Innings totals")):
            d=p.get(key,{})
            if d:
                lines.append(label+" · "+unit+"s")
                lines.extend(f"{k} · {estimate(d[k])}" for k in sorted(d,key=int))
        return "\n".join(lines) or "No further checkpoints."
    if cmd in ("/innings","/match"):
        i=p["innings"]
        line=f"Innings · {estimate(i)}\nExpected wickets left {i['remaining_wickets']:.1f}"
        if i.get("win") is None:
            first=p.get('match',{})
            if first.get('score_interval'):
                z=first['score_interval']
                line+=f"\nScreened innings estimate {z['mean']:.1f} · {z['low']}–{z['high']}"
            if first.get('status')=='Enabled':
                return line+f"\n{first['team1']} {first['win1']:.1%} · tie {first['tie']:.1%} · {first['team2']} {first['win2']:.1%} · regulation"
            return line+"\nNo chase probabilities without a supported target."
        line+=f"\nChasing side win {i['win']:.1%}"
        if i.get("loss") is not None:
            line+=f" · defending side win {i['loss']:.1%} · tie {i['tie']:.1%}\nRegulation only."
        return line
    return "\n".join(f"{k} · {v}" for k,v in p.get("analysis",{}).items()) or "Details unavailable."


def render(c,key,cmd):
    row,m,all_balls=core.current(c,key)
    i=row["pos"]
    balls=all_balls[:i]
    age=time.time()-row["stamp"]
    status=row["status"]
    head=f"{status} · {m['name']} · {m['competition']}\n"
    runs=sum(b['runs'] for b in balls)
    legal=sum(b['legal'] for b in balls)
    batting=m.get("team") or "Batting"
    head+=f"{batting} {runs}/{sum(b['wicket'] for b in balls)} · {legal} legal balls\n"
    if m.get("target"):
        head+=f"Target {m['target']} · {max(0,m['target']-runs)} needed\n"
    if cmd=="/score" and balls:
        head+=f"Last delivery · {balls[-1]['bowler']} to {balls[-1]['batter']}\n"
        head+="Recent · "+" ".join(("W" if b["wicket"] else str(b["runs"]))+("" if b["legal"] else "+")
                                 for b in balls[-12:])+"\n"
    if status=="Live":
        head+=f"Source age {max(0,int(age))}s\n"
    if status=="Conflict" or (status=="Live" and not -2<=age<=90):
        return head+"Feed stale or disputed. Forecast suspended."
    if cmd=='/conditions' or cmd=='/weather' and status=='Live':
        import condition_ledger,condition_view
        return head+condition_view.telegram(condition_ledger.public(c,key,m,i,status,row['stamp'],time.time(),True))
    if cmd=="/accuracy":
        stats=core.metrics(c,key)
        return head+f"Settled forecasts {stats['n']} · wicket Brier {stats['brier'] if stats['n'] else 'unavailable'}"
    if cmd[1:] in evidence.TTL:
        if status!="Live":
            return head+"Historical evidence unavailable."
        lines=[f"{r['title']}\n{r['credibility']} · {r['published'] or r['retrieved']}\n{r['url']}"
               for r in evidence.read(core.DATA,key) if r["kind"]==cmd[1:]]
        import sports_news
        reports=sports_news.resolve(sports_news.read(c,key,time.time()),time.time())['reports']
        categories={'news':('Injury','Team'),'pitch':('Pitch',),'weather':('Weather',),'expert':('Former player','Expert')}
        approved=[f"{r['category']} · {r['status']} · {r['subject']} {r['speaker']}\n{r['summary']}\n{r['published']} · {r['publisher']}\n{r['link']}" for r in reports if r['category'] in categories.get(cmd[1:],())]
        return head+("\n".join((approved+lines)[:3]) or "No current report")
    if m.get("indexed") and m.get("match_id"):
        if cmd=="/ground":
            return head+venue(world.game(m["match_id"]))
        if cmd=="/matchup" and balls:
            return head+matchup(m["match_id"],balls[-1])
    if cmd=="/ground":
        head+=m["venue"]+"\n"
    saved=c.execute("select model,result from predictions where id=? and pos=?",(key,i)).fetchone()
    if not saved:
        return head+"No stored forecast for this position."
    p=json.loads(saved["result"])
    if not p.get("verified") or p.get("abstained") or not p.get("probs"):
        return head+"Forecast withheld."
    if p.get("prefix")!=core.digest(core.dump(balls)) or p.get("origin")!=status:
        return head+"Forecast withheld. Stored prefix or origin differs."
    import engine_verify
    if (not core.integrity.valid(p,m,balls)
            or not engine_verify.verify(p,sum(b["runs"] for b in balls),sum(b["wicket"] for b in balls),m.get("target"))):
        return head+"Forecast withheld. Arithmetic checks failed."
    head+=f"{saved['model']} · checks passed · research only\n"
    if cmd=="/verify":
        try:
            core.integrity.verify(c)
        except ValueError:
            return head+"Forecast withheld. Ledger error."
        head+="Local ledger chain intact. No external attestation.\n"
    if cmd=="/ground":
        return head+p["analysis"].get("Venue","No indexed ground history.")
    return head+describe(p,cmd,m["format"])


class Session:
    def __init__(self):
        self.key=None
        self.archive=None
        self.watch=False
        self.last=None
        self.lines=None
        self.skip=0
        self.q={}

    def page(self,c):
        from itertools import islice
        if self.lines is None:
            return "Start with /find or /matches."
        historical=self.lines is not False
        out=["Completed · Cricsheet · /archive ID" if historical else "Website innings · /select ID"]
        if historical:
            rows=list(islice(self.lines,7))
        else:
            rows=list(islice(listings(c,self.q,False),self.skip,self.skip+7))
            self.skip+=len(rows)
        for r in rows:
            name=r["team1"]+" v "+r["team2"] if historical else r["name"]
            stamp=r["date"] if historical else r["status"]
            out.append(f"{r['id']} · {stamp} · {r['format']} {r.get('gender','')}\n{name[:85]} · {r['competition'][:75]}")
        if len(rows)<7:
            self.lines=None
        if not rows:
            return "No more matching fixtures."
        if self.lines is not None:
            out.append("/more")
        if historical:
            out.append("https://cricsheet.org/licensing/")
        return "\n".join(out)

    def reply(self,c,text):
        if len(text)>400:
            return HELP
        cmd,_,arg=text.strip().partition(" ")
        cmd,arg=cmd.lower(),arg.strip()
        if cmd=="/major":
            # A private bot recipient does not inherit the owner's display rights.
            # Read a local operational summary only, never make a supplier call.
            if arg:return "Use /major for connection status. Fixture details are private to the owner website."
            try:
                import major_live
                return major_live.telegram_status(c)
            except (ImportError,AttributeError,sqlite3.Error,ValueError,KeyError,OSError):
                return "Sportmonks status unavailable. Check the private owner website."
        if cmd in ('/results','/seasons','/player','/venue'):
            import directory
            kind={'/results':'Results','/seasons':'Seasons','/player':'Players','/venue':'Grounds'}[cmd]
            if len(arg)>80:return 'Use up to 80 characters.'
            data=directory.query(dict(directory=kind,term=arg))
            out=[f"{kind} · {data['total']} historical records · up to 6 displayed"]
            for r in data['items'][:6]:
                if cmd=='/results':
                    out.append(f"{r['day']} · {r['competition']} · {r['team1']} {r['score1']} vs {r['team2']} {r['score2']} · {r['result']} · {r['source']}")
                elif cmd=='/seasons':
                    out.append(f"{r['season']} · {r['competition']} · {r['winner']} ahead of {r['runner']} · {r['source']}")
                else:
                    out.append(f"{r['name']} · {r.get('country') or r.get('pid')} · {r['games']} games · {r['first']} to {r['last']}")
            if cmd in ('/results','/seasons'):out.append('Selected facts adapted from Wikipedia contributors · https://creativecommons.org/licenses/by-sa/4.0/ · Listed dates, regulation ties and possible revised targets.')
            return '\n'.join(out)
        if cmd=="/report":
            return report()
        if cmd in ("/matches","/find","/format","/competition"):
            if cmd in ("/format","/competition"):
                arg=cmd[1:]+"="+arg
            try:
                q=filters(arg)
            except ValueError:
                return "Check format, gender, country, scope or competition. Example /find format=T20; gender=women"
            self.q=q
            self.skip=0
            self.lines=listings(None,q,True) if cmd!="/matches" else False
            return self.page(c)
        if cmd=="/more":
            return self.page(c)
        if cmd=="/archive":
            if not re.fullmatch("[0-9a-zA-Z_]{1,32}",arg):
                return "Choose a match ID from /find."
            try:
                answer=completed(arg,"/score","")
            except ValueError:
                return "Unknown archive match. Try /find."
            self.archive,self.key,self.watch=arg,None,False
            return answer
        if cmd=="/select":
            if not c.execute("select 1 from matches where id=?",(arg,)).fetchone():
                return "Unknown innings. Try /matches or /archive ID."
            self.key,self.watch,self.archive,cmd=arg,False,None,"/score"
        if self.archive and cmd in READ|{"/card","/alerts"}:
            return completed(self.archive,cmd,arg)
        if not self.key:
            return HELP
        if cmd=="/alerts" and arg in ("on","off","over","wicket"):
            self.watch=arg if arg!="off" else False
            self.last=self.cursor(c)
            return "Alerts "+arg
        if cmd not in READ:
            return HELP
        return render(c,self.key,cmd)

    def cursor(self,c):
        row,m,balls=core.current(c,self.key)
        label=row["status"]
        if label=="Live" and not -2<=time.time()-row["stamp"]<=90:
            label="Stale"
        pos=row["pos"]
        if self.watch=="over":
            pos=sum(x["legal"] for x in balls[:pos])//(5 if m["format"]=="Hundred" else 6)
        elif self.watch=="wicket":
            pos=sum(x["wicket"] for x in balls[:pos])
        return pos,label


def reader():
    db=sqlite3.connect((core.DATA/"crease.db").as_uri()+"?mode=ro",uri=True,timeout=6)
    db.row_factory=sqlite3.Row
    db.execute("pragma query_only=ON")
    db.execute("pragma trusted_schema=OFF")
    return closing(db)


def run():
    access=activation_telegram.worker_access(core.DATA)
    if not access:
        raise SystemExit("Telegram access is off or unavailable. See ACTIVATION_TELEGRAM.md.")
    token,ids,_=access
    sessions = {n:Session() for n in ids}
    opener = build_opener(ProxyHandler({}),NoRedirect())

    def check():
        if activation_telegram.worker_access(core.DATA)!=access:
            raise SystemExit("Telegram settings changed or became unavailable. Reader stopped.")

    def api(method, **params):
        if method not in ("getUpdates","sendMessage") or (method=="sendMessage" and params.get("chat_id") not in sessions):
            raise SystemExit("Invalid Telegram operation. Reader stopped.")
        req = Request("https://api.telegram.org/bot"+token+"/"+method,
                      json.dumps(params).encode(), {"Content-Type":"application/json"})
        check()
        import channels44
        if not channels44.due('api_telegram'):raise ValueError('Telegram paused or limited')
        try:
            with opener.open(req,timeout=20) as response:
                raw=response.read(2_000_001)
        except HTTPError as e:
            channels44.observed('api_telegram','HTTP failure')
            e.close()
            if e.code in (401,403,404,409):
                raise SystemExit("Telegram rejected the request or another reader is active. Reader stopped.") from None
            raise
        except Exception:
            channels44.observed('api_telegram','HTTP failure')
            raise
        channels44.observed('api_telegram','HTTP success')
        # Do not process an in-flight response if approval, token or recipient set changed.
        check()
        if not 0<len(raw)<=2_000_000:raise ValueError("Invalid Telegram response size.")
        body=json.loads(raw)
        if body.get("ok",True) is not True:
            if body.get("error_code") in (401,403,404,409):
                raise SystemExit("Telegram rejected access or another reader is active. Reader stopped.")
            raise ValueError("Telegram request failed.")
        result=body["result"]
        if method=="getUpdates" and (type(result) is not list or len(result)>100):
            raise ValueError("Invalid Telegram update batch.")
        return result

    def send(uid,text):
        try:
            api("sendMessage",chat_id=uid,text=text[:3800],protect_content=True,
                link_preview_options={"is_disabled":True})
            return True
        except Exception:
            # Never log transport exceptions. They can contain a Telegram URL with a token.
            print("A Telegram delivery failed.",flush=True)
            sessions[uid].retry_after=time.monotonic()+30
            return False

    offset = 0
    while True:
        try:
            for item in api("getUpdates",timeout=4,offset=offset,limit=10,allowed_updates=["message"]):
                if type(item) is not dict or type(item.get("update_id")) is not int or item["update_id"]<offset:continue
                offset = item["update_id"]+1
                msg = item.get("message",{})
                if authorized(msg,sessions) and type(msg.get("date")) is int and -2<=time.time()-msg["date"]<120:
                    uid = msg["from"]["id"]
                    with reader() as c:
                        c.execute("begin")
                        answer = sessions[uid].reply(c,msg["text"])
                    send(uid,answer)
            for uid,user in sessions.items():
                if user.watch and time.monotonic()>=getattr(user,"retry_after",0):
                    with reader() as c:
                        c.execute("begin")
                        cursor = user.cursor(c)
                        if cursor==user.last:
                            continue
                        answer = render(c,user.key,"/ball")
                    if send(uid,answer):
                        user.last = cursor
        except Exception:
            print("Bot request failed. Retrying in 10 seconds.",flush=True)
            time.sleep(10)


if __name__=="__main__":
    try:run()
    except KeyboardInterrupt:print("Telegram reader stopped.")
