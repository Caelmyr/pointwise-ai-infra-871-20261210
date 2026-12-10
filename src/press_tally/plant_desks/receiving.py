from hashlib import sha256
from ..encoding import array,canonical,object_value,text


def station_index(rows):
    mapped = {}
    for row in rows:
        if row.print_side not in {'front','back','both'}:
            raise ValueError(f'invalid side setting for {row.station}')
        baseline = mapped.setdefault(row.station,row)
        if row != baseline:
            raise ValueError(f'conflicting receiving desk {row.station}')
    return mapped


def stations(rows,request):
    key = text(request.get('station'),'station')
    docket = object_value(request.get('docket'),'material docket')
    station = station_index(rows).get(key)
    if station is None or not station.enabled:
        raise LookupError('receiving station unavailable')
    if (station.job,station.press) != (docket['job'],docket['press']):
        raise ValueError('receiving station is outside the material docket scope')
    records = array(request.get('records'),'records')
    accepted = []
    halted = []
    for item in records:
        if item['verdict'] != 'passed':
            halted.append(dict(item,reason='requires_reinspection'))
        elif station.print_side != 'both' and item['side'] != station.print_side:
            halted.append(dict(item,reason='station_side'))
        else:
            accepted.append(item)
    if len(accepted) > station.max_issues:
        raise ValueError('station acceptance limit exceeded')
    checksum = sha256(canonical(station.record()).encode()).hexdigest()
    return {'station':station.record(),'contract':checksum,'accepted':accepted,'held':halted}
