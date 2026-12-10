from collections import Counter,defaultdict
import json

from .contracts import LocatedReport,PressReport

IDENTITY = ('job','edition','bag','stock','sheet','side','seq')


def unique_pairs(fields):
    obj = {}
    for key,value in fields:
        if key in obj:
            raise ValueError(f'duplicate report field {key}')
        obj[key] = value
    return obj


def interpret(packet):
    if packet.fault:
        return None,{'range':packet.bounds.fields(),'reason':packet.fault}
    try:
        obj = json.loads(packet.payload.decode('utf-8'),object_pairs_hook=unique_pairs)
        record = PressReport.parse(obj)
    except (ValueError,UnicodeError) as error:
        return None,{'range':packet.bounds.fields(),'reason':'invalid_report','detail':str(error)}
    return LocatedReport(record,packet.bounds.fields()).fields(),None


def untrusted_hint(payload):
    try:
        obj = json.loads(payload.decode('utf-8'),object_pairs_hook=unique_pairs)
        return PressReport.parse(obj).fields()
    except (ValueError,UnicodeError):
        return None


def repair_links(defects,hints,records):
    links = []
    for defect,hint in zip(defects,hints):
        if hint is None:
            continue
        match = next((record for record in records
                      if all(record[field]==hint[field] for field in IDENTITY)),None)
        if match is None:
            continue
        links.append({'gap':defect['range'],'by':match['range'],
                      'report':{field:hint[field] for field in IDENTITY}})
    return links


def summaries(rows):
    by_bag = defaultdict(Counter)
    by_verdict = Counter()
    for item in rows:
        key = item['job'],item['edition'],item['bag'],item['stock']
        by_bag[key][item['verdict']] += 1
        by_verdict[item['verdict']] += 1
    bags = [{'job':job,'edition':edition,'bag':bag,'stock':stock,'verdicts':dict(sorted(count.items()))}
            for (job,edition,bag,stock),count in sorted(by_bag.items())]
    return bags,dict(sorted(by_verdict.items()))


def index_by_face(rows):
    located = defaultdict(list)
    for item in rows:
        key = item['job'],item['edition'],item['sheet'],item['side']
        located[key].append({'bag':item['bag'],'stock':item['stock'],'sequence':item['seq'],'range':item['range']})
    return [{'job':job,'edition':edition,'sheet':sheet,'side':side,'reports':sorted(items,key=lambda item:item['range']['start'])}
            for (job,edition,sheet,side),items in sorted(located.items())]
