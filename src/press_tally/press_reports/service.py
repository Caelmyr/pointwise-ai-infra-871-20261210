from ..encoding import text
from ..packet_framing.service import packets
from .interpret import index_by_face,interpret,repair_links,summaries,untrusted_hint


def read_reports(request,*,repairs=False):
    records = []
    defects = []
    hints = []
    for item in packets(request,peek=repairs):
        report,problem = interpret(item)
        if problem is not None:
            defects.append(problem)
            if repairs:
                hints.append(untrusted_hint(item.payload) if item.payload is not None else None)
        else:
            records.append(report)
    bags,outcomes = summaries(records)
    result = {'records':records,'faults':defects,'bags':bags,'verdicts':outcomes}
    if repairs:
        result['repairs'] = repair_links(defects,hints,records)
    return result


def find_face(request):
    view = read_reports(request)
    sheet = text(request.get('sheet'),'sheet',64)
    matches = [item for item in index_by_face(view['records']) if item['sheet']==sheet]
    return {'sheet':sheet,'matches':matches,'defects':len(view['faults'])}


from base64 import b64encode
from struct import pack
from zlib import crc32
from ..encoding import array,canonical,integer
from ..packet_framing.contracts import MAGIC,MAX_PAYLOAD
from .contracts import PressReport


def wire_record(source):
    record = PressReport.parse(source)
    message = canonical(record.fields()).encode('utf-8')
    if len(message)>MAX_PAYLOAD:
        raise ValueError('report exceeds press payload limit')
    return MAGIC+pack('>H',len(message))+message+pack('>I',crc32(message))


def author_feed(request):
    start = integer(request.get('start',0),'start',0)
    position = start
    blocks = []
    locators = []
    for row in array(request.get('records'),'records'):
        wire = wire_record(row)
        after = position+len(wire)
        locators.append({'job':row['job'],'edition':row['edition'],'stock':row['stock'],'sheet':row['sheet'],
                         'side':row['side'],'seq':row['seq'],'start':position,'end':after})
        blocks.append(wire)
        position = after
    return {'wire':b64encode(b''.join(blocks)).decode(),'locators':locators,'start':start,'end':position}


def sequence_board(request):
    scope = text(request.get('bag'),'bag',120)
    parsed = read_reports(request)
    relevant = [item for item in parsed['records'] if item['bag']==scope]
    by_sequence = {}
    for item in relevant:
        locators = by_sequence.setdefault(item['seq'],[])
        locators.append({'sheet':item['sheet'],'side':item['side'],'range':item['range'],'stock':item['stock']})
    ordered = sorted(by_sequence)
    seq_ranges = [{'seq':seq,'locators':by_sequence[seq]} for seq in ordered]
    gaps = [{'after':a,'before':b,'unseen':b-a-1} for a,b in zip(ordered,ordered[1:]) if b-a>1]
    return {'bag':scope,'sequences':seq_ranges,'gaps':gaps,'ignored':len(parsed['records'])-len(relevant),
            'faults':parsed['faults']}


def summarize_bag(request):
    stock = text(request.get('stock'),'stock',120)
    report = read_reports(request)
    rows = [row for row in report['records'] if row['stock']==stock]
    bags,verdicts = summaries(rows)
    faces = sorted({(row['sheet'],row['side']) for row in rows})
    return {'stock':stock,'records':len(rows),'bags':bags,'verdicts':verdicts,
            'faces':[{'sheet':sheet,'side':side} for sheet,side in faces],
            'disputed_intervals':[entry['range'] for entry in report['faults']]}
