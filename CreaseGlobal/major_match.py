"""Sportmonks Cricket v2 fixture snapshots for private, single-source research.

Pure transformation of one fixture. Never writes to the verified delivery inbox.
Only expose allowlisted facts. A fixture update, a delivery edit, the local clock
and the occurrence of a delivery are different events.
"""
from datetime import datetime, timezone
from math import isfinite
import re

import engine_rules
import providers

TTL = providers.TTL
LIMIT = 420
MAX_ID = (1 << 53) - 1
PLAY = {'1st innings':1, '2nd innings':2, '3rd innings':3, '4th innings':4}
FINISHED = {'finished', 'completed', 'result', 'abandoned', 'aban.', 'no result', 'draw', 'drawn', 'tied', 'tie', 'no-result', 'no result.', 'nr', 'n/r', 'abandon'}
PAUSED = {'rain_interrupted','rain interrupted','innings_break','innings break', 'tea', 'tea break', 'lunch', 'lunch break', 'rain', 'rain delay',
          'dinner', 'int.', 'stumps', 'stump', 'interrupted', 'drinks', 'break', 'suspended',
          'delayed', 'live', 'rain interruption', 'bad light', 'end of day', 'innings interval', 'super over', 'super-over', *(f'stump day {n}' for n in range(1,5))}


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _id(value):
    _require(type(value) is int and 0 < value <= MAX_ID, 'Invalid provider ID')
    return value


def _count(value, high=10000):
    _require(type(value) is int and 0 <= value <= high, 'Invalid score value')
    return value


def _possible(value, high=10000):
    if type(value) is int and 0 <= value <= high:
        return value
    return None


def _flag(value):
    if type(value) in (int, bool) and value in (0, 1):
        return bool(value)
    return None


def _text(value, limit=120):
    if not isinstance(value, str) or len(value) > limit or not value.isprintable():
        return ''
    if re.search(r'[<>]|(?:api[_-]?token|authorization|https?:|[a-z0-9_-]{36})', value, re.I):
        return ''
    return value.strip()


def _epoch(value):
    try:
        stamp = providers.instant(value)
        if 0 < stamp < 4102444800:
            return stamp
    except (ValueError, TypeError, OverflowError, OSError):
        pass
    return None


def _rows(d, field, limit):
    rows = d.get(field)
    if rows is None:
        return []
    _require(type(rows) is list and len(rows) <= limit and all(type(x) is dict for x in rows),
             'Invalid or excessive fixture array')
    return rows


def _entity(d, field, foreign=None):
    data = d.get(field)
    if data is None:
        data = {}
    _require(type(data) is dict, 'Invalid included object')
    key = d.get(foreign or field + '_id')
    if foreign=='player_id' and d.get(field+'_id') is not None:
        alt=_id(d[field+'_id'])
        _require(key is None or _id(key)==alt, 'Player reference conflict')
        key=alt
    if key is not None:
        key = _id(key)
    if data:
        related = data.get('id')
        if related is None and field in ('batsman','bowler'):related=key
        related = _id(related)
        _require(key is None or key == related, 'Included object does not match its ID')
        key = related
    return key, data


def _format(value):
    value = _text(value, 32) or 'Unknown'
    try:
        return engine_rules.canonical(value)
    except ValueError:
        return {'test':'Test', 'test/5day':'Test', 'test match':'Test', 'first class':'First-class',
                'fc':'First-class', 'list a':'List A'}.get(value.lower().replace('-', ' '), value)


def _status(raw, live):
    if raw in FINISHED or raw=='no_result':
        return 'Completed'
    if raw in ('ns', 'not started', 'scheduled','pre_match','pre-match','toss','toss completed'):
        return 'Upcoming'
    if raw in ('postp.', 'postponed', 'cancl.', 'cancl', 'cancelled', 'canceled'):
        return 'Other'
    if raw in PLAY or raw in PAUSED or raw in ('in_play','in play','rain_interrupted','innings_break','suspended','rain interrupted') or live or re.fullmatch(r'(?:stumps?|lunch|tea|rain) day [1-6]',raw):
        return 'Live'
    return 'Other'


def _inning(value):
    if type(value) is str and re.fullmatch(r'S?[1-4]', value):
        return int(value[-1])
    _require(type(value) is int and 1 <= value <= 4, 'Unsupported innings')
    return value


def _overs(value):
    _require(type(value) in (int, float, str) and re.fullmatch(r'[0-9]{1,3}(?:\.[0-6])?', str(value)),
             'Invalid over notation')
    whole, _, part = str(value).partition('.')
    return 6 * int(whole) + int(part or '0')


def _board(d, fixture, teams):
    by_number = {}
    for rec in _rows(d, 'runs', 16):
        _require(_id(rec.get('fixture_id')) == fixture, 'Foreign innings')
        team = _id(rec.get('team_id'))
        _require(team in teams, 'Foreign batting team')
        n = _inning(rec.get('inning'))
        _require(n not in by_number, 'Duplicate innings')
        _overs(rec.get('overs'))
        by_number[n] = dict(innings=n,team=teams[team],team_id=team,runs=_count(rec.get('score')),
                            wickets=_count(rec.get('wickets'),10),overs=rec['overs'])
    return [by_number[k] for k in sorted(by_number)]


def _person(person):
    return _text(person.get('fullname')) or _text(' '.join(
        filter(None, (_text(person.get('firstname')), _text(person.get('lastname'))))))


def _division(local, visitor, league, lineup):
    """Use explicit provider evidence. A league lacking 'Women' never defaults to men."""
    team_flags = [_flag(t.get('women')) for t in (local,visitor)]
    assertions = {'female' if flag else 'male' for flag in team_flags if flag is not None}
    sources = []
    if None not in team_flags:
        sources.append('teams')
    for word, division in ((r'\b(?:women|female)\b','female'),(r'\b(?:men|male)\b','male')):
        if re.search(word,league,re.I):
            assertions.add(division)
            sources.append('competition')
    values = {'female':'female','f':'female','male':'male','m':'male'}
    roster, covered = set(), {}
    for p in lineup:
        label = values.get(_text(p.get('gender'),12).lower())
        if not label:
            continue
        roster.add(label)
        side = p.get('lineup') or p.get('pivot') or p
        if type(side) is dict and type(side.get('team_id')) is int and type(p.get('id')) is int:
            covered.setdefault(side['team_id'],set()).add(p['id'])
    if (len(covered)==2 and all(len(side)>=11 for side in covered.values())
            and sum(map(len,covered.values())) == len(lineup)):
        sources.append('lineup')
    assertions.update(roster)
    if sources and len(assertions)==1:
        return assertions.pop(), '+'.join(sources)
    return 'Unknown','conflict' if len(assertions)>1 else 'insufficient'


def _players(d, row, teams):
    names, sides, by_name = {}, {}, {}

    def remember(pid, person, team=None):
        name = _person(person)
        if name:
            _require(names.setdefault(pid, name) == name, 'Player name conflict')
            _require(by_name.setdefault(name.casefold(), pid) == pid, 'Ambiguous player name')
        if team is not None:
            _require(team in teams and sides.setdefault(pid, team) == team, 'Player team conflict')
        return names.get(pid, '')

    seen = set()
    regular = dict.fromkeys(teams, 0)
    explicit = True
    for p in _rows(d, 'lineup', 80):
        detail = p.get('lineup') or p.get('pivot') or p
        _require(type(detail) is dict, 'Invalid lineup')
        refs=[_id(v) for v in (p.get('id'),p.get('player_id'),detail.get('player_id')) if v is not None]
        if not refs:
            # Current display text only. An unresolved row cannot confirm an XI
            # or supply a participant to the history link or forecast path.
            _require(_id(detail.get('fixture_id', row['id'])) == row['id'], 'Foreign lineup')
            side=detail.get('team_id');name=_person(p)
            if name and type(side) is int and side in teams:
                row.setdefault('reported60',[]).append(dict(player=name,team=teams[side],
                    substitute=_flag(detail.get('substitution')),captain=_flag(detail.get('captain')),
                    keeper=_flag(detail.get('wicketkeeper'))))
            explicit=False
            continue
        _require(len(set(refs))==1,'Lineup ID mismatch')
        pid=refs[0]
        _require(pid not in seen, 'Duplicate lineup player')
        seen.add(pid)
        _require(_id(detail.get('fixture_id', row['id'])) == row['id'], 'Foreign lineup')
        position=p.get('position')
        role=position.get('name') if isinstance(position,dict) else None
        if role not in ('Batsman','Batter','Bowler','Allrounder','All-rounder','Wicketkeeper','Wicket-keeper'):role=''
        side = detail.get('team_id')
        if side is not None:
            side = _id(side)
        name = remember(pid, p, side)
        substitute = _flag(detail.get('substitution'))
        if not name or side is None or substitute is None:
            explicit = False
        elif not substitute:
            regular[side] += 1
        if name:
            row['lineup'].append(dict(player=name,player_id=pid,team=teams.get(side, ''),team_id=side,substitute=substitute,
                                      role60=role,battingstyle=_text(p.get('battingstyle'),80) or None,
                                      bowlingstyle=_text(p.get('bowlingstyle'),80) or None,
                                      position_id=_possible(p.get('position_id'),MAX_ID),
                                      captain=_flag(detail.get('captain')), keeper=_flag(detail.get('wicketkeeper'))))
    row['xi_confirmed'] = (explicit and len(regular)==2 and all(teams.values())
                           and all(count==11 for count in regular.values()))
    for section, role in [('batting','batsman'),('bowling','bowler')]:
        current = []
        seen = set()
        for card in _rows(d, section, 150):
            _require(_id(card.get('fixture_id',row['id'])) == row['id'], 'Foreign scorecard')
            side = _id(card.get('team_id'))
            pid, person = _entity(card, role, 'player_id')
            if pid is None:
                pid = _id(card.get(role+'_id'))
            name = remember(pid, person, side)
            n = _inning(card.get('scoreboard'))
            period = next((p for p in row['periods'] if p['innings']==n),None)
            if period:
                _require((side==period['team_id']) == (section=='batting'), 'Scorecard side conflict')
            _require((pid,n) not in seen,'Duplicate scorecard row')
            seen.add((pid,n))
            out = dict(team=teams[side], player=name, player_id=pid, innings=n)
            if section == 'batting':
                out.update(runs=_possible(card.get('score')), balls=_possible(card.get('ball', card.get('balls'))),
                           fours=_possible(card.get('four_x')), sixes=_possible(card.get('six_x')))
            else:
                if card.get('overs') is not None:
                    _overs(card['overs'])
                out.update(overs=card.get('overs'), runs=_possible(card.get('runs')),
                           wickets=_possible(card.get('wickets'),10))
            row[section].append(out)
            if (n == row['innings'] and n == PLAY.get(row['provider_status'].lower())
                    and _flag(card.get('active')) is True and name):
                current.append(name)
        if len(current) == 1:
            row['scorer_batter' if section == 'batting' else 'scorer_bowler'] = current[0]
    return remember


def _score(d):
    score = d.get('score')
    _require(type(score) is dict and _id(d.get('score_id')) == _id(score.get('id')), 'Missing or conflicting score')
    name = _text(score.get('name')).lower()
    _require(name and not re.search('penalty|dead ball|retired|timed out',name), 'Unresolved scoring rule')
    wicket = _flag(score.get('is_wicket'))
    _require(wicket is not None, 'Missing wicket flag')
    bye, leg = (_count(score.get(k),25) for k in ('bye','leg_bye'))
    raw = _count(score.get('runs'),25)
    no_ball = _flag(score.get('noball'))
    _require(no_ball is not None and not (bye and leg), 'Extra type conflict')
    nb = _count(score.get('noball_runs',int(no_ball)),25)
    _require(bool(nb) == no_ball, 'No-ball penalty conflict')
    wide_text = re.search(r'\b(?:(\d+)\s*)?wides?\b',name)
    wide = _count(score.get('wide',score.get('wides',int(wide_text.group(1) or 1) if wide_text else 0)),25)
    if wide_text:
        _require(wide and (not wide_text.group(1) or wide == int(wide_text.group(1))), 'Wide conflict')
    _require(not (wide and (bye or leg or nb)), 'Mixed extras')
    if wide:
        _require(raw in (0,wide), 'Unknown wide total')
        bat = 0
    elif bye or leg:
        # Observed Sportmonks Cricket score 15. The runs field repeats
        # the single no-ball penalty. Four byes are additional team runs.
        # Retain innings, legal delivery and batter reconciliation below.
        penalty_only=(score['id']==15 and name=='1 no ball + 4 byes'
                      and raw==nb==1 and bye==4 and not leg and not wicket
                      and _flag(score.get('four')) is False and _flag(score.get('six')) is False)
        _require(raw == 0 or penalty_only, 'Ambiguous bye total')
        bat = 0
    elif (nb==2 and score['id']==33 and name=='2 no balls' and raw==2
          and not wicket and _flag(score.get('four')) is False and _flag(score.get('six')) is False):
        # Sportmonks aggregate 33. One attempt with two provider-coded
        # extras. The card and the next striker must confirm it below.
        bat=0
    elif nb:
        _require(nb == 1, 'Unknown no-ball total')
        # Aggregate score codes sometimes include the penalty in runs.
        # Sportmonks scores 13/16 encode a boundary in words and include
        # the one-run penalty in the total. Require the matching flag as well.
        if name in ('1 no ball + four','1 no ball + six'):
            boundary=4 if name.endswith('four') else 6
            _require(raw==boundary+1 and _flag(score.get('four' if boundary==4 else 'six')) is True
                     and not wicket, 'Conflicting no-ball boundary')
            name='1 no ball + '+str(boundary)+' runs'
        explicit = re.fullmatch(r'(?:1 )?no[ -]?ball(?: \+ (\d+) runs?)?', name)
        _require(explicit, 'Unresolved no-ball score')
        bat = int(explicit.group(1) or 0)
        _require(raw in (bat,bat+nb), 'No-ball total conflict')
    else:
        _require(not re.search(r'\bno[ -]?ball|\bbyes?\b',name), 'Extra type conflict')
        bat = raw
    extra = wide + nb + bye + leg
    _require(bat + extra <= 25, 'Unusual score')
    out = dict(bat=bat,runs=bat+extra,extras=extra,wicket=wicket,legal=not (wide or nb))
    if wide:
        out['wide'] = wide
    if nb:
        out['noball'] = nb
    for label, n in (('four',4),('six',6)):
        if label in score:
            yes = _flag(score[label])
            _require(yes is not None and (not yes or bat == n), 'Boundary conflict')
            if bat == n and not yes:
                out['non_boundary'] = True
    return out


def ordered(items):
    """Legal slot numbers can invert when provider rows are edited.
    A single illegal attempt always precedes the legal one at its slot.
    Preserve intact multi-illegal sequences. Withhold ambiguous inversions.
    """
    if not items:return [],False
    src=items[:]
    if _overs(src[0].get('ball')) > _overs(src[-1].get('ball')):
        src.reverse()
    groups={}
    for i,b in enumerate(src):
        _require(re.fullmatch(r'[0-9]{1,3}\.[1-6]',str(b.get('ball'))),'Invalid delivery number')
        groups.setdefault(_overs(b['ball']),[]).append((i,b,_score(b)['legal']))
    out=[]
    for k in sorted(groups):
        g=groups[k]
        _require(sum(t[2] for t in g)<=1,'Repeated or out-of-order delivery')
        if sum(not t[2] for t in g)>1:
            _require(all(t[0]==len(out)+j for j,t in enumerate(g)) and not any(t[2] for t in g[:-1]),
                     'Ambiguous order within repeated delivery')
        out.extend(t[1] for t in sorted(g,key=lambda t:t[2]))
    if out!=src:
        # Only repair displacement of a slot repeated for an extra. An
        # ordinary pair of inverted legal balls remains a feed incident.
        singles=[i for k in sorted(groups) if len(groups[k])==1 for i,b,l in groups[k]]
        _require(singles==sorted(singles),'Repeated or out-of-order delivery')
        for k,g in groups.items():
            if len(g)>1:
                _require(max(t[0] for t in g)-min(t[0] for t in g)<=len(g),
                         'Ambiguous order within repeated delivery')
    return out,out!=src


def _deliveries(d, row, teams, remember):
    """Rebuild from the complete innings. IDs are identities, never ball counters."""
    innings = row['innings']
    unique = {}
    incoming = []
    for item in _rows(d, 'balls', 7000):
        _require(_id(item.get('fixture_id')) == row['id'], 'Foreign delivery')
        key = _id(item.get('id'))
        if key in unique:
            row['duplicates'] += 1
            _require(unique[key] == item, 'Conflicting duplicate delivery')
            continue
        unique[key] = item
        n = _inning(item.get('scoreboard'))
        _require(n <= innings, 'Delivery ahead of scoreboard')
        if n == innings:
            _require(_id(item.get('team_id')) == row['periods'][-1]['team_id'], 'Wrong batting side')
            incoming.append(item)
    expected = row['periods'][-1]
    board_legal = _overs(expected['overs'])
    if not incoming:
        if 'balls' in d:
            row['gaps'] = board_legal
        raise ValueError('No deliveries available')
    _require(len(incoming) <= (LIMIT if row['format'] in engine_rules.LIMITS else 3000),
             'Unsupported innings length')
    incoming, row['reordered']=ordered(incoming)
    row['observed_attempts']=len(incoming)
    legal = runs = wickets = 0
    off_bat = {}
    current = row['periods'][-1]['team_id']
    other = next(t for t in teams if t != current)
    free = False
    for seq, item in enumerate(incoming, 1):
        value = item.get('ball')
        _require(re.fullmatch(r'[0-9]{1,3}\.[1-6]',str(value)), 'Invalid delivery number')
        number = _overs(value)
        if number > legal + 1:
            row['gaps'] = number - legal - 1
            row.update(expected_slot=legal+1,found_slot=number)
            raise ValueError('Delivery gap')
        _require(number == legal + 1, 'Repeated or out-of-order delivery')
        _require(wickets < 10 and (row['target'] is None or runs < row['target']), 'Delivery after completion')
        event = _score(item)
        names = {}
        player_ids = {}
        for role, side in [('batsman', current), ('bowler', other)]:
            pid, player = _entity(item, role)
            _require(pid is not None, 'Missing player ID')
            name = remember(pid, player, side)
            _require(name, 'No matching player record')
            names[role] = name
            player_ids[role] = pid
            if role == 'batsman':
                off_bat[pid] = off_bat.get(pid,0) + event['bat']
        event.update(seq=seq, batter=names['batsman'], bowler=names['bowler'])
        # Keep upstream role IDs separate from the original delivery digest.
        batter=player_ids['batsman']
        def crease_id(number):
            fields=['batsman_'+number+'_on_'+suffix+'_id' for suffix in ('creeze','crease')]
            refs=[item[k] for k in fields if item.get(k) is not None]
            if refs and all(type(v) is int and v==refs[0] for v in refs):return refs[0]
        crease=(crease_id('one'),crease_id('two'))
        partner=None
        if (all(type(x) is int and 0<x<=MAX_ID for x in crease) and crease[0]!=crease[1]
            and batter in crease and not event['wicket']):
            partner=crease[1] if crease[0]==batter else crease[0]
        row['last_roles']=[batter,partner,player_ids['bowler']]
        # Local operational cache only. Keep this out of event and model payloads.
        row['role_ids54'].append([batter,player_ids['bowler']])
        _require(event['batter'].casefold() != event['bowler'].casefold(), 'Conflicting player roles')
        if event['wicket'] and (free or not event['legal']):
            dismissal = item['score']['name'].lower()
            exceptions = ('run out','obstructing the field','hit the ball twice')
            if event.get('wide') and not free:
                exceptions += ('stumped','hit wicket')
            _require(any(x in dismissal for x in exceptions), 'Restricted dismissal needs review')
        free = bool(event.get('noball') or (free and not event['legal']))
        legal += int(event['legal'])
        runs += event['runs']
        wickets += int(event['wicket'])
        row['delivery_ids'].append(item['id'])
        row['events'].append(event)
        row['update_times'].append(_epoch(item.get('updated_at')))
        # No occurrence timestamp is documented for balls on Cricket v2.
        # created_at and updated_at would mislabel edit or insertion time.
        row['event_times'].append(None)
    row['gaps'] = max(0, board_legal - legal)
    special=[j for j,e in enumerate(row['events']) if e.get('noball',0)>1]
    if special:
        # This is not a universal two-run penalty or two deliveries. Never
        # guess a bye, completed run, bat credit, or a future striker.
        _require(row['format']=='T20' and row.get('league_id')==5 and row.get('league')=='Big Bash League',
                 'Unconfirmed multi-run no-ball competition')
        card=[q for q in _rows(d,'scoreboards',32) if q.get('type')=='extra'
              and q.get('scoreboard')=='S'+str(innings)]
        _require(len(card)==1 and _id(card[0].get('fixture_id'))==row['id']
                 and _id(card[0].get('team_id'))==current
                 and _count(card[0].get('noball_runs'))==sum(e.get('noball',0) for e in row['events']),
                 'Unconfirmed no-ball extras card')
        for j in special:
            b=incoming[j]
            _require(b['score_id']==33 and j+1<len(incoming)
                     and _overs(incoming[j+1]['ball'])==_overs(b['ball'])
                     and all(_id(incoming[j+1].get(k))==_id(b.get(k)) for k in ('batsman_id','bowler_id')),
                     'Waiting for no-ball strike confirmation')
            batters=[v for v in row['batting'] if v['innings']==innings and v['player_id']==b['batsman_id']]
            _require(len(batters)==1 and batters[0]['runs']==off_bat[b['batsman_id']],
                     'Unconfirmed no-ball batter total')
    _require(legal == board_legal, 'Delivery count disagrees with scoreboard')
    _require((runs,wickets) == (expected['runs'],expected['wickets']), 'Runs or wickets disagree with scoreboard')
    for card in row['batting']:
        if card['innings'] != innings:
            continue
        _require(card['team'] == teams[current], 'Batting card team conflict')
        if card['runs'] is not None and off_bat.get(card['player_id'],0) != card['runs']:
            row['diagnostics'].append('Batter total disagrees with deliveries')
            break
    row['stamp'] = row['update_times'][-1]
    row['extras'] = sum(e['extras'] for e in row['events'])
    row['legal'] = legal


def _conditions(d, row):
    fmt = row['format']
    _require(fmt in ('ODI','T20','List A','T10'), 'Display only for this format')
    _require(_flag(d.get('super_over')) is False and not d.get('follow_on'), 'Non-standard or unknown innings rules')
    _require(not d.get('rpc_overs') and not d.get('rpc_target'), 'Revised overs or target')
    for field in ('localteam_dl_data','visitorteam_dl_data'):
        obj = d.get(field)
        _require(not obj or (type(obj) is dict and not any(obj.values())), 'Revised match conditions')
    _require(not re.search(r'\b(?:dls?|d/l|rain|revised|shortened|reduced|super over)\b', row['result'], re.I),
             'Review match conditions')
    periods = row['periods']
    n = row['innings']
    _require(n in (1,2) and [p['innings'] for p in periods] == list(range(1,n+1)), 'Incomplete innings history')
    maximum = engine_rules.rules(fmt)[0]
    _require(all(_overs(p['overs']) <= maximum for p in periods), 'Overs outside format')
    if n == 2:
        prev, current = periods
        _require(prev['team_id'] != current['team_id'], 'Batting team repeated')
        _require(prev['wickets']==10 or _overs(prev['overs'])==maximum, 'Unconfirmed chase target')
        _require(prev['runs'] < 2000, 'Unusual chase target')
        row['target'] = prev['runs'] + 1


def _bowling(row):
    """Regular six-ball limits only. Mid-over replacements need a separate review."""
    if row['format'] not in ('T20','ODI','T10','List A'):
        return
    maximum = engine_rules.rules(row['format'])[0] // 30
    assigned, overs = {}, {}
    valid = 0
    for event in row['events']:
        over = valid // 6
        bowler = event['bowler']
        if over not in overs:
            if overs.get(over - 1) == bowler:
                row['diagnostics'].append('Bowler repeated in consecutive overs')
                return
            overs[over] = bowler
            assigned[bowler] = assigned.get(bowler, 0) + 1
            if assigned[bowler] > maximum:
                row['diagnostics'].append('Review bowler quota')
                return
        elif overs[over] != bowler:
            row['diagnostics'].append('Review mid-over replacement')
            return
        valid += int(event['legal'])


def _revision(row, previous):
    """Retain revisions without rewriting earlier evidence or labeling an edit as a new ball."""
    row.update(corrections=0, revision=0, new_deliveries=0, missed_updates=0, changed=False)
    if not previous or previous.get('id') != row['id']:
        return
    row['revision'] = row['corrections'] = _possible(previous.get('revision'),MAX_ID) or 0
    # Official chase changes also supersede a forecast on scoreboard-only edits.
    revision_changed=(row.get('innings')==previous.get('innings') and any(
        str(row.get(k) or '')!=str(previous.get(k) or '') for k in ('rpc_target','rpc_overs','revised','super_over')))
    if not previous.get('events') or not row['events']:
        if revision_changed:
            row.update(changed=True,revision=row['revision']+1,corrections=row['corrections']+1)
            row['diagnostics'].append('Changed target or innings limit. Awaiting confirmation')
        return
    old = previous['events']
    n = len(old)
    same_innings = row['innings'] == previous.get('innings')
    corrected = revision_changed or any(row.get(k) != previous.get(k) for k in
                    ('start','format','gender','team_ids','venue_id','league_id','teams','league','venue'))
    if same_innings:
        if previous.get('role_ids54') and previous['role_ids54']!=row.get('role_ids54',[])[:n]:
            corrected=True
        corrected |= (previous.get('target') != row['target'] or previous.get('batting_team') != row['batting_team']
                      or old != row['events'][:n] or previous.get('delivery_ids') != row['delivery_ids'][:n])
        if not corrected and n == len(row['events']):
            # Ignore response ordering and transient omission of an optional relation.
            for section in ('batting','bowling'):
                if not previous.get(section) or not row[section]:
                    continue
                def values(frame):
                    return {(item['innings'],item['player_id']):item for item in frame[section]}
                corrected |= values(previous) != values(row)
        if not corrected:
            row['new_deliveries'] = len(row['events']) - n
            row['missed_updates'] = max(0, row['new_deliveries'] - 1)
    else:
        corrected |= (row['innings'] != previous['innings']+1 or previous.get('periods') != row['periods'][:-1])
    if corrected:
        row['changed'] = True
        row['revision'] += 1
        row['corrections'] = row['revision']
        row['diagnostics'].append('Changed snapshot. Awaiting confirmation')


def metadata(row):
    return dict(name=row['title'],team=row['batting_team'],date=row['date'],gender=row['gender'],
                competition=row['league'],venue=row['venue'],format=row['format'],target=row['target'])


def _clock(value):
    return type(value) in (float,int) and 0 < value < 4102444800 and isfinite(value)


def witnessed(sweep,received,detail_receipt,now):
    """A recent successful list sweep and either a covered card or a newer exact-ID response."""
    return bool(_clock(sweep) and _clock(received) and -2<=now-sweep<=TTL
                and -2<=now-received<=TTL and (sweep>=received-2 or detail_receipt==received))

def eligible(row, now):
    """Check at point of use. A cached eligible bit alone never permits stale inference."""
    return bool(isinstance(row,dict) and row.get('consistent') is True and row.get('eligible') is True
                and row.get('status') == 'Live' and row.get('events') and not row.get('diagnostics')
                and _clock(now) and all(_clock(row.get(k)) and -2 <= now-row[k] <= TTL
                                        for k in ('received','stamp')))


def normalize(data, now, previous=None):
    """Return a bounded, JSON-safe private snapshot. Only current innings events go to research."""
    _require(type(data) is dict and _clock(now), 'Invalid fixture or reception time')
    key = _id(data.get('id'))
    a, local = _entity(data, 'localteam')
    b, visitor = _entity(data, 'visitorteam')
    _require(a is None or a != b, 'Duplicate team ID')
    league_id, league = _entity(data,'league')
    venue_id, venue = _entity(data,'venue')
    start = _epoch(data.get('starting_at'))
    names = [_text(local.get('name')), _text(visitor.get('name'))]
    gender, evidence = _division(local,visitor,_text(league.get('name')),_rows(data,'lineup',80))
    teams = {k:name for k,name in zip((a,b),names) if k is not None}
    raw = _text(data.get('status'), 64) or 'Unknown'
    live = _flag(data.get('live'))
    status = _status(raw.casefold(), live)
    row = dict(id=key,source='Sportmonks',verified=False,independent=False,eligible=False,consistent=False,
               title=' vs '.join(name or 'Unconfirmed' for name in names), start=start, teams=names, team_ids=[a,b],
               date=datetime.fromtimestamp(start,timezone.utc).date().isoformat() if start else '',
               venue=_text(venue.get('name')) or 'Unconfirmed', venue_id=venue_id,
               league=_text(league.get('name')) or 'Unknown', league_id=league_id, gender=gender,gender_evidence=evidence,
               format=_format(data.get('type')), status=status,provider_status=raw,score='',periods=[],
               innings=None,batting_team='',target=None,events=[],delivery_ids=[],role_ids54=[],received=now,
               stamp=None,updated=_epoch(data.get('updated_at')),update_times=[],event_time=None,
               delay_seconds=None,event_times=[],diagnostics=[],duplicates=0,gaps=0,
               lineup=[],xi_confirmed=False,batting=[],bowling=[],toss='',result=_text(data.get('note'),240),
               scorer_batter='',scorer_bowler='',extras=None,legal=None)
    row.update(city=_text(venue.get('city')),country_id=_possible(venue.get('country_id'),MAX_ID))
    # These are provider fields. A revised target, super over or shortened match
    # remains ineligible for the existing regulation model.
    season_id = _possible(data.get('season_id'),MAX_ID) or None
    season = data.get('season')
    season_name = ''
    if type(season) is dict and season_id and season.get('id') == season_id:
        season_name = _text(season.get('name')) or _text(season.get('code'))
    def revision_value(key):
        v = data.get(key)
        if type(v) in (int,float,str) and re.fullmatch(r'[0-9]{1,4}(?:[.][0-6])?',str(v)):
            return v
    row.update(season_id=season_id,season=season_name,
               rpc_overs=revision_value('rpc_overs'),rpc_target=revision_value('rpc_target'),
               super_over=_flag(data.get('super_over')),follow_on=_flag(data.get('follow_on')),
               revised=bool(data.get('rpc_overs') or data.get('rpc_target') or any(
                   obj and (type(obj)!=dict or any(obj.values())) for obj in
                   (data.get('localteam_dl_data'),data.get('visitorteam_dl_data')))))
    problems = row['diagnostics']
    if raw.casefold() in ('aban.', 'abandoned', 'abandon'):
        row['result'] = 'Abandoned' + (' · ' + row['result'] if row['result'] else '')
        problems.append('Abandoned fixture. No research settlement')
    if status=='Completed' and not row['result']:
        row['result']=raw
    if raw.casefold() in ('no result','no-result','no result.','n/r','nr'):
        problems.append('No result. No research settlement')
    if (not start or not all((a,b,league_id,venue_id)) or not all(names) or gender=='Unknown'
            or row['venue']=='Unconfirmed' or row['league']=='Unknown'
            or names[0].casefold()==names[1].casefold() or len(row['title'])>120
            or any(' vs ' in x for x in names)):
        problems.append('Incomplete fixture identity or division')
    try:
        toss, _ = _entity(data,'tosswon','toss_won_team_id')
        if toss is not None:
            _require(toss in teams, 'Invalid toss winner')
            decision = _text(data.get('elected'),40)
            row['toss'] = teams[toss] + (' · ' + decision if decision else '')
        row['periods'] = _board(data,key,teams)
        if row['periods']:
            row['score'] = ' · '.join(f"{p['team']} {p['runs']}/{p['wickets']} ({p['overs']})" for p in row['periods'])
            row['innings'] = row['periods'][-1]['innings']
            row['batting_team'] = row['periods'][-1]['team']
        remember = _players(data, row, teams)
        if row['periods']:
            try:
                _conditions(data,row)
            except ValueError as err:
                problems.append(str(err))
            _deliveries(data,row,teams,remember)
            _bowling(row)
        elif status in ('Live','Completed'):
            problems.append('Missing innings scoreboard')
    except ValueError as err:
        problems.append(str(err))
        row.update(events=[],delivery_ids=[],role_ids54=[],event_times=[],update_times=[],stamp=None,legal=None,extras=None)
    _revision(row, previous)
    row['consistent'] = not problems and bool(row['events'])
    if status == 'Live':
        if live is not True or raw.casefold() not in PLAY or PLAY[raw.casefold()] != row['innings']:
            problems.append('Play or innings unconfirmed')
        if not start or not -2 <= now-start <= 86400:
            problems.append('Outside live fixture window')
        if row['events']:
            clocks = row['update_times']
            # Interior edit times are not event times. The latest slot must
            # still have the newest update and pass the previous snapshot check.
            row['interior_edits']=sum(1 for x,y in zip(clocks,clocks[1:]) if x and y and x>y)
            if (not start or any(not t or t < start-2 or t > now+2 for t in clocks)
                    or max(clocks)!=clocks[-1]):
                problems.append('Missing or inconsistent delivery update clock')
            elif now - clocks[-1] > TTL:
                problems.append('Stale last delivery')
            if previous and previous.get('stamp') and row['stamp'] and row['stamp'] < previous['stamp']:
                problems.append('Delivery clock regressed')
            maximum = engine_rules.LIMITS.get(row['format'],(None,))[0]
            last = row['periods'][-1]
            if (last['wickets'] >= 10 or row['legal']==maximum
                    or (row['target'] and last['runs']>=row['target'])):
                problems.append('Innings complete')
            if row['format']=='T10':
                problems.append('No calibrated T10 model')
        row['eligible'] = row['consistent'] and not problems
    return row
