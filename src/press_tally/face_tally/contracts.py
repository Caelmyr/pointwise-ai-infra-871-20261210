from dataclasses import dataclass

from ..encoding import array, object_value
from ..table import external, validate

TABLE = 'records'
MAX_ROWS = 200000
COLUMNS = {
    'sheet': ('text', (64,), 'Physical sheet locator'),
    'side': ('text', (10,), 'Face in parent sheet'),
    'job': ('text', (80,), 'Report job'),
    'edition': ('integer', (1, 1000000000), 'Report edition'),
    'bag': ('text', (120,), 'Claimed material revision'),
    'stock': ('text', (120,), 'Claimed paper fingerprint'),
    'seq': ('integer', (0, 1000000000), 'Process sequence number'),
    'verdict': ('text', (30,), 'Observed status'),
    'note': ('text', (2000,), 'Desk inspection text'),
    'range': ('object', (), 'Original transport byte extent'),
}


def read(raw, name):
    kind, limits, _ = COLUMNS[name]
    if name not in raw:
        raise ValueError(f"{TABLE} row is missing {name}")
    return validate(raw[name], name, kind, limits)


@dataclass(frozen=True)
class InspectionFace:
    sheet: str
    side: str
    job: str
    edition: int
    bag: str
    stock: str
    seq: int
    verdict: str
    note: str
    range: dict

    @classmethod
    def parse(cls, raw):
        raw = object_value(raw, TABLE + " row")
        return cls(
            sheet=read(raw, 'sheet'),
            side=read(raw, 'side'),
            job=read(raw, 'job'),
            edition=read(raw, 'edition'),
            bag=read(raw, 'bag'),
            stock=read(raw, 'stock'),
            seq=read(raw, 'seq'),
            verdict=read(raw, 'verdict'),
            note=read(raw, 'note'),
            range=read(raw, 'range'),
        )

    def record(self):
        return {
            'sheet': external(self.sheet, 'text'),
            'side': external(self.side, 'text'),
            'job': external(self.job, 'text'),
            'edition': external(self.edition, 'integer'),
            'bag': external(self.bag, 'text'),
            'stock': external(self.stock, 'text'),
            'seq': external(self.seq, 'integer'),
            'verdict': external(self.verdict, 'text'),
            'note': external(self.note, 'text'),
            'range': external(self.range, 'object'),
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
            result.append(InspectionFace.parse(source))
        except ValueError as exc:
            raise ValueError(f"{TABLE}[{index}]: {exc}") from exc
    return tuple(result)
