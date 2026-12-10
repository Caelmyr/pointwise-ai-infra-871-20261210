from collections import Counter
from hashlib import sha256

from ..encoding import array, canonical, integer, object_value, text
from ..table import limits_of, project, select_rows
from .contracts import COLUMNS, TABLE, decode, describe
from .receiving import stations as evaluate_stage


def stations(request):
    rows = decode(request)
    return evaluate_stage(rows, request)


def inspect(request):
    rows = decode(request)
    query = object_value(request.get("view", {}), "view")
    filters = object_value(query.get("filter", {}), "filter")
    names = array(query.get("fields", list(COLUMNS)), "fields")
    projection = limits_of(COLUMNS, names)
    offset = integer(query.get("offset", 0), "offset", 0)
    take = integer(query.get("limit", 50), "limit", 0, 1000)
    matches = select_rows((item.record() for item in rows), filters, COLUMNS)
    return {"table": TABLE, "total": len(rows), "matched": len(matches),
            "offset": offset, "fields": describe(),
            "rows": project(matches[offset:offset+take], projection),
            "fingerprint": match_fingerprint(matches),
            "profile": profile(matches, projection)}


def profile(rows, names):
    view = {}
    for name in names:
        kind, _, _ = COLUMNS[name]
        items = [row[name] for row in rows]
        if kind in ("number", "integer"):
            view[name] = {"min": min(items, default=None), "max": max(items, default=None)}
        elif kind in ("counts", "strings", "array", "object"):
            widths = [len(item) for item in items]
            view[name] = {"entries": sum(widths), "max_width": max(widths, default=0)}
        else:
            counts = Counter(items)
            top = sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:5]
            view[name] = {"distinct": len(counts), "common": [{"value": value, "rows": qty} for value, qty in top]}
    return view


def match_fingerprint(rows):
    fingerprints = sorted(canonical(row) for row in rows)
    return sha256(canonical(fingerprints).encode("utf-8")).hexdigest()


def occurrences(request):
    rows = decode(request)
    keys = Counter(item.station for item in rows)
    return {"table": TABLE, "total": len(rows), "keys": len(keys),
            "repeated": [{'station': tag, "count": count}
                         for tag, count in sorted(keys.items()) if count > 1]}
