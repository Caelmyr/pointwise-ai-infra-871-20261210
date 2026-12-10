from base64 import b64decode
from binascii import Error
from ..encoding import array,integer
from .machine import PacketMachine


def pieces(request):
    if 'pieces' in request:
        if 'wire' in request:
            raise ValueError('provide wire or pieces')
        source = array(request['pieces'],'pieces')
    else:
        source = [request.get('wire')]
    for offset,item in enumerate(source):
        if not isinstance(item,str):
            raise ValueError(f'piece {offset} must be base64 text')
        try:
            yield b64decode(item,validate=True)
        except (Error, ValueError) as error:
            raise ValueError(f'invalid base64 at piece {offset}') from error


def packets(request,*,peek=False):
    reader = PacketMachine(start=request.get('start',0),ceiling=request.get('max_payload',8192),peek=peek)
    width = integer(request.get('read_size',1024),'read size',1,250000)
    for material in pieces(request):
        for offset in range(0,len(material),width):
            yield from reader.feed(material[offset:offset+width])
    yield from reader.finish()


def trace(request):
    frames = [packet.fields() for packet in packets(request)]
    good = sum(item['fault'] is None for item in frames)
    return {'valid':good,'damaged':len(frames)-good,'frames':frames}


def transport_report(request):
    layout = trace(request)
    clean = damaged = 0
    defects = {}
    first_valid = None
    last_valid = None
    for item in layout['frames']:
        if item['fault'] is None:
            clean += item['size']
            first_valid = item['range']['start'] if first_valid is None else first_valid
            last_valid = item['range']['end']
        else:
            damaged += item['size']
            defect = defects.setdefault(item['fault'],{'bytes':0,'hits':0})
            defect['bytes'] += item['size']
            defect['hits'] += 1
    return {'good_bytes':clean,'damaged_bytes':damaged,'span_bytes':clean+damaged,
            'good_first':first_valid,'good_last':last_valid,'defects':dict(sorted(defects.items()))}
