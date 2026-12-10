from collections import defaultdict
from ..encoding import integer,text


def discover(rows):
    index = {}
    for item in rows:
        key = item.job,item.edition,item.bag
        if not item.sheets or len(set(item.sheets)) != len(item.sheets):
            raise ValueError(f'invalid sheet inventory in bag {item.bag}')
        baseline = index.setdefault(key,item)
        if baseline != item:
            raise ValueError(f'conflicting material docket {item.bag}')
    return index


def stock(rows,request):
    job = text(request.get('job'),'job')
    edition = integer(request.get('edition'),'edition',1)
    bag = text(request.get('bag'),'bag')
    dockets = discover(rows)
    material = dockets.get((job,edition,bag))
    if material is None:
        raise LookupError(f'no material docket for {job} edition {edition} bag {bag}')
    docket = material.record()
    represented = defaultdict(list)
    for other in dockets.values():
        if (other.job,other.edition) == (job,edition):
            represented[other.stock].append(other.bag)
    docket['sheets'] = sorted(docket['sheets'])
    return {'docket':docket,'scopes':len(dockets),'ready':material.enabled,
            'other_bags':[{"stock":stock,"bags":sorted(bags)} for stock,bags in sorted(represented.items())
                          if stock != material.stock]}
