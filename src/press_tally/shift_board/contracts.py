from dataclasses import dataclass
from ..encoding import integer,object_value,text

ACTIONS = {
    'scan':'Read valid and damaged reports from a transport file',
    'proof':'Sign off a material slip for plant reception',
    'correct':'Sign off a correction slip across located transport gaps',
    'accept':'Record the plant receipt of a permitted face',
    'read-slip':'Reopen the current or original proof slip',
    'receipt':'Open the original press reception receipt',
    'status':'List faces received during one handoff run',
    'stock':'Check the material docket',
    'faces':'Reconcile readings against one material scope',
    'stations':'Check which faces can be accepted at the plant desk',
    'prepare-feed':'Encode a set of typed press reports',
    'transport-report':'Reconcile valid and defective byte counts',
    'sequence-board':'Locate observed press sequences and gaps',
    'material-summary':'Summarize decoded reports for one paper lot',
    'trace':'Trace packet ranges and CRC findings',
    'report-face':'Locate all observations for a paper face',
}


@dataclass(frozen=True)
class BoardScope:
    job: str
    edition: int
    bag: str
    run: str
    source: dict

    @classmethod
    def parse(cls,body):
        return cls(text(body.get('job'),'job'),integer(body.get('edition'),'edition',1),
                   text(body.get('bag'),'bag'),text(body.get('run'),'run'),object_value(body.get('source'),'source'))

    def require_match(self):
        seen = (self.source.get('job'),self.source.get('edition'),self.source.get('bag'),self.source.get('run'))
        if seen != (self.job,self.edition,self.bag,self.run):
            raise ValueError('proof scope differs from the inspected handoff')

    def represent(self):
        return {'job':self.job,'edition':self.edition,'bag':self.bag,'run':self.run}
