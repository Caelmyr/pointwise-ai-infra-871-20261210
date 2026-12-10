from dataclasses import dataclass

from ..encoding import array, object_value
from ..table import external, validate

TABLE = 'stations'
MAX_ROWS = 200000
COLUMNS = {
    'station': ('text', (64,), 'Plant receiving desk'),
    'press': ('text', (80,), 'Physical press installation'),
    'job': ('text', (64,), 'Print job authorized to use this press'),
    'max_issues': ('integer', (1, 100000), 'Most faces on one handoff'),
    'print_side': ('text', (8,), 'Permitted paper face'),
    'enabled': ('flag', (), 'Station authorized to receive handoffs'),
}


def read(raw, name):
    kind, limits, _ = COLUMNS[name]
    if name not in raw:
        raise ValueError(f"{TABLE} row is missing {name}")
    return validate(raw[name], name, kind, limits)


@dataclass(frozen=True)
class PressStation:
    station: str
    press: str
    job: str
    max_issues: int
    print_side: str
    enabled: bool

    @classmethod
    def parse(cls, raw):
        raw = object_value(raw, TABLE + " row")
        return cls(
            station=read(raw, 'station'),
            press=read(raw, 'press'),
            job=read(raw, 'job'),
            max_issues=read(raw, 'max_issues'),
            print_side=read(raw, 'print_side'),
            enabled=read(raw, 'enabled'),
        )

    def record(self):
        return {
            'station': external(self.station, 'text'),
            'press': external(self.press, 'text'),
            'job': external(self.job, 'text'),
            'max_issues': external(self.max_issues, 'integer'),
            'print_side': external(self.print_side, 'text'),
            'enabled': external(self.enabled, 'flag'),
        }


def describe():
    return {name: {"type": kind, "bounds": list(limits), "meaning": meaning}
            for name, (kind, limits, meaning) in COLUMNS.items()}


def decode(request):
    rows = array(request.get(TABLE), TABLE)
    if len(rows) > MAX_ROWS:
        raise ValueError(f"{TABLE} exceeds {MAX_ROWS} rows")
    result = []
    for index, source in enumerate(rows):
        try:
            result.append(PressStation.parse(source))
        except ValueError as exc:
            raise ValueError(f"{TABLE}[{index}]: {exc}") from exc
    return tuple(result)
