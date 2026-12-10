from dataclasses import dataclass

from ..encoding import array, object_value
from ..table import external, validate

TABLE = 'manifest'
MAX_ROWS = 200000
COLUMNS = {
    'bag': ('text', (120,), 'Material docket revision'),
    'job': ('text', (80,), 'Press job identifier'),
    'edition': ('integer', (1, 1000000000), 'Published edition'),
    'stock': ('text', (100,), 'Paper-lot fingerprint'),
    'sheets': ('strings', (64,), 'Physical sheet locators within this bag'),
    'press': ('text', (64,), 'Authorized press'),
    'enabled': ('flag', (), 'Approved for the current handoff'),
}


def read(raw, name):
    kind, limits, _ = COLUMNS[name]
    if name not in raw:
        raise ValueError(f"{TABLE} row is missing {name}")
    return validate(raw[name], name, kind, limits)


@dataclass(frozen=True)
class BagAuthorization:
    bag: str
    job: str
    edition: int
    stock: str
    sheets: tuple[str, ...]
    press: str
    enabled: bool

    @classmethod
    def parse(cls, raw):
        raw = object_value(raw, TABLE + " row")
        return cls(
            bag=read(raw, 'bag'),
            job=read(raw, 'job'),
            edition=read(raw, 'edition'),
            stock=read(raw, 'stock'),
            sheets=read(raw, 'sheets'),
            press=read(raw, 'press'),
            enabled=read(raw, 'enabled'),
        )

    def record(self):
        return {
            'bag': external(self.bag, 'text'),
            'job': external(self.job, 'text'),
            'edition': external(self.edition, 'integer'),
            'stock': external(self.stock, 'text'),
            'sheets': external(self.sheets, 'strings'),
            'press': external(self.press, 'text'),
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
            result.append(BagAuthorization.parse(source))
        except ValueError as exc:
            raise ValueError(f"{TABLE}[{index}]: {exc}") from exc
    return tuple(result)
