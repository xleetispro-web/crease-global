"""Structural checks independent of the score generator. No claim of external verification."""
from math import isclose, isfinite

def valid(x):
    return type(x) in (int,float) and isfinite(x) and 0<=x<=1

def check_summary(row):
    d=row["distribution"]
    return (d and all(k.isdigit() and valid(p) for k,p in d.items())
            and isclose(sum(d.values()),1.)
            and isclose(sum(int(k)*p for k,p in d.items()),row["mean"],abs_tol=1e-8)
            and min(map(int,d))<=row["low"]<=row["high"]<=max(map(int,d))
            and all(valid(row[k]) for k in ("wicket","boundary","reach") if k in row))

def verify(result,score,wickets,target):
    try:
        p=result["probs"]
        if not (all(valid(x) for x in p.values()) and
                isclose(sum(p[k] for k in ("0","1","2","3","4","6","other")),1.)
                and p["wide"]+p["noball"]<=p["extras"]+1e-8
                and p["other_extras"]<=p["extras"]+1e-8):return False
        innings=result["innings"]
        over=result["over"]
        for row in (innings,over,over["total"],*result["increments"].values(),*result["checkpoints"].values()):
            if not check_summary(row):return False
        if result["next_over"] is not None and not check_summary(result["next_over"]):return False
        if not isclose(over["total"]["mean"],over["scored"]+over["mean"],abs_tol=1e-8):return False
        if min(map(int,innings["distribution"]))<score:return False
        if not 0<=innings["remaining_wickets"]<=10-wickets:return False
        if target:
            if not all(valid(innings[k]) for k in ("win","loss","tie")):return False
            if not isclose(sum(innings[k] for k in ("win","loss","tie")),1.):return False
            if not isclose(sum(p for k,p in innings["distribution"].items() if int(k)>=target),innings["win"]):return False
            if not isclose(innings["tie"],innings["distribution"].get(str(target-1),0)):return False
        return True
    except (KeyError,TypeError,ValueError,OverflowError,AttributeError):return False

