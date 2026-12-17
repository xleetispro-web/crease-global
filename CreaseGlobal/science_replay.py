"""Read only precomputed, first-innings checkpoint estimates. No match outcomes here."""
from functools import lru_cache
from pathlib import Path
import gzip
import json


@lru_cache(maxsize=1)
def _data():
    path = Path(__file__).with_name('science_replay.json.gz')
    if not path.is_file():
        return {}, {}
    with gzip.open(path, 'rt', encoding='utf8') as f:
        data = json.load(f)
    return data['matches'], data['groups']


@lru_cache(maxsize=256)
def lookup(match_id, legal, innings_number=1):
    """Most recent *past* checkpoint. The caller must suppress finished innings."""
    if innings_number != 1 or type(legal) is not int or legal < 0:
        return None
    if Path(__file__).with_name('deliveries.sqlite').exists():
        import make_data
        points=make_data.study(match_id) or []
        groups=make_data.groups()
    else:
        matches, groups = _data()
        points=matches.get(str(match_id), [])
    for point in reversed(points):
        if point[0] <= legal:
            mark, runs, lost, estimate, low, high, group = point
            return dict(legal=mark, score=runs, wickets=lost, estimate=estimate, low=low, high=high,
                        **groups[group])
    return None
