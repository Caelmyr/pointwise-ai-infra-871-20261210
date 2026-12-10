from collections import defaultdict
from ..encoding import integer,object_value


def key(row):
    return row.job,row.edition,row.bag,row.stock,row.sheet,row.side


def compare(rows, authorized):
    accepted = defaultdict(list)
    rejected = []
    sheets = frozenset(authorized['sheets'])
    scope = authorized['job'],authorized['edition'],authorized['bag'],authorized['stock']
    for row in rows:
        first = integer(row.range.get('start'),'first byte',0)
        integer(row.range.get('end'),'end byte',first+1)
        if key(row)[:4] != scope:
            rejected.append(dict(row.record(),reason='material_scope'))
        elif row.sheet not in sheets or row.side not in ('front','back'):
            rejected.append(dict(row.record(),reason='face_scope'))
        elif row.verdict not in ('passed','returned','unknown'):
            rejected.append(dict(row.record(),reason='invalid_verdict'))
        else:
            accepted[row.sheet,row.side].append(row)
    return accepted,sorted(rejected,key=lambda record:record['range']['start'])


def classify(rows,request):
    authorized = object_value(request.get('docket'),'docket')
    ready,rejected = compare(rows,authorized)
    current = []
    disputes = []
    for (sheet,side),candidates in sorted(ready.items()):
        latest = max(item.seq for item in candidates)
        variants = [item for item in candidates if item.seq == latest]
        if len({(item.note,item.verdict) for item in variants}) > 1:
            disputes.append({'sheet':sheet,'side':side,'seq':latest,'ranges':[v.range for v in variants]})
            continue
        current.append(min(variants,key=lambda record:record.range['start']).record())
    return {'current':current,'excluded':rejected,'conflicting':disputes,
            'passed':sum(item['verdict']=='passed' for item in current)}
