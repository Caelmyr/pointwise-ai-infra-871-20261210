from hashlib import sha256
from dataclasses import dataclass
from ..encoding import canonical,integer,text


def identity(record):
    return sha256(canonical(record).encode('utf-8')).hexdigest()


@dataclass(frozen=True)
class ProofKey:
    run: str
    expected: int
    request: str

    @classmethod
    def parse(cls,body):
        return cls(text(body.get('run'),'run'),integer(body.get('expected',0),'expected',0),
                   text(body.get('request_id'),'request id'))


@dataclass(frozen=True)
class FaceClaim:
    run: str
    slip: str
    sheet: str
    side: str
    clerk: str
    request: str

    @classmethod
    def parse(cls,body):
        fields = ('run','slip','sheet','side','clerk','request_id')
        return cls(*(text(body.get(name),name) for name in fields))

    def record(self):
        return {'run':self.run,'slip':self.slip,'sheet':self.sheet,'side':self.side,
                'clerk':self.clerk,'request_id':self.request}
