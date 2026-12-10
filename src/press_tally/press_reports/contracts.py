from dataclasses import dataclass
from ..encoding import integer,object_value,text

SIDES = {'front','back'}
VERDICTS = {'passed','returned','unknown'}


@dataclass(frozen=True)
class PressReport:
    job: str
    edition: int
    bag: str
    stock: str
    sheet: str
    side: str
    sequence: int
    verdict: str
    note: str

    @classmethod
    def parse(cls,raw):
        obj = object_value(raw,'press report')
        side = text(obj.get('side'),'side',6)
        if side not in SIDES:
            raise ValueError('unrecognized printing side')
        verdict = text(obj.get('verdict'),'verdict',20)
        if verdict not in VERDICTS:
            raise ValueError('unrecognized inspection verdict')
        return cls(text(obj.get('job'),'job',64),integer(obj.get('edition'),'edition',1,10**9),
                   text(obj.get('bag'),'bag',120),text(obj.get('stock'),'stock',120),
                   text(obj.get('sheet'),'sheet',64),side,integer(obj.get('seq'),'sequence',0,10**9),
                   verdict,text(obj.get('note'),'note',2000))

    def face(self):
        return self.sheet,self.side

    def fields(self):
        return {'job':self.job,'edition':self.edition,'bag':self.bag,'stock':self.stock,
                'sheet':self.sheet,'side':self.side,'seq':self.sequence,'verdict':self.verdict,'note':self.note}


@dataclass(frozen=True)
class LocatedReport:
    scope: PressReport
    bounds: dict

    def fields(self):
        return dict(self.scope.fields(),range=self.bounds)
