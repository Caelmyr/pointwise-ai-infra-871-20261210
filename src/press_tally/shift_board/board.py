from base64 import b64encode
from random import Random

from ..encoding import integer
from ..face_tally.service import faces
from ..handoff_book import service as book
from ..packet_framing.service import pieces,trace,transport_report
from ..plant_desks.service import stations
from ..press_reports.service import author_feed,find_face,read_reports,sequence_board,summarize_bag
from ..stock_dockets.service import stock
from .contracts import ACTIONS,BoardScope


def assess(observed,source):
    material = stock(source)
    if not material['ready']:
        raise ValueError('material docket unavailable for handoff')
    docket = material['docket']
    reviewed = faces(dict(source,records=observed['records'],docket=docket))
    if reviewed['conflicting']:
        raise ValueError('conflicting face inspection must be reviewed')
    station = stations(dict(source,records=reviewed['current'],docket=docket))
    if not station['accepted']:
        raise ValueError('no approved faces at the selected station')
    scope = {field:docket[field] for field in ('job','edition','bag','stock','press')}
    return {'material':scope,'desk':station['station'],'desk_fingerprint':station['contract'],
            'faces':station['accepted'],'withdrawn':station['held'],'excluded':reviewed['excluded']}


def analyze(source):
    observed = read_reports(source)
    if observed['faults']:
        raise ValueError('resolve damaged press packets before issuing a handoff')
    return assess(observed,source)


def analyze_correction(source):
    observed = read_reports(source,repairs=True)
    return dict(assess(observed,source),gaps=observed['faults'],repairs=observed['repairs'])


class Application:
    name = 'Press Tally'
    actions = ACTIONS

    def __init__(self,filename):
        self.book = book.start(filename)
        self.operations = {
            'scan':read_reports,'trace':trace,'report-face':find_face,'proof':self.proof,
            'correct':self.correct,'accept':self.accept,'read-slip':self.read_slip,'receipt':self.receipt,'status':self.status,
            'stock':stock,'faces':faces,'stations':stations, 'prepare-feed':author_feed,
            'material-summary':summarize_bag,'transport-report':transport_report,'sequence-board':sequence_board,
        }

    def call(self,name,request):
        operation = self.operations.get(name)
        if operation is None:
            raise LookupError(f'press board has no operation called {name}')
        return operation(request)

    def proof(self,request):
        scope = BoardScope.parse(request)
        scope.require_match()
        return book.issue(self.book,request,analyze(scope.source))

    def correct(self,request):
        scope = BoardScope.parse(request)
        scope.require_match()
        return book.issue(self.book,request,analyze_correction(scope.source))

    def accept(self,request):
        return book.accept(self.book,request)

    def read_slip(self,request):
        return book.read_slip(self.book,request)

    def receipt(self,request):
        return book.read_receipt(self.book,request)

    def status(self,request):
        return book.status(self.book,request)

    def demo(self,source):
        run = source['run']
        revisions = self.status({'run':run})
        slip = self.proof({**{field:source[field] for field in ('job','edition','bag','run')},
                           'request_id':f"proof-{revisions['revision']+1}",
                           'expected':revisions['revision'],'source':source})
        faces_already_received = {(face['stock'],face['sheet'],face['side']) for face in revisions['received']}
        ready = next((face for face in slip['faces']
                      if (face['stock'],face['sheet'],face['side']) not in faces_already_received),None)
        receipt = None
        if ready is not None:
            receipt = self.accept({'run':run,'slip':slip['token'],'sheet':ready['sheet'],'side':ready['side'],
                                   'clerk':'receiving-clerk','request_id':f"receipt-{slip['revision']}"})
        return {'slip':slip,'receipt':receipt,'intake':read_reports(source),'status':self.status({'run':run})}


def replay(source,seed,rounds):
    size = integer(rounds,'rounds',1,10000)
    raw = b''.join(pieces(source))
    rng = Random(seed)
    canonical_report = read_reports(source)
    total_splits = 0
    for index in range(size):
        cursor = 0
        chunks = []
        while cursor < len(raw):
            past = cursor + rng.randint(1,40)
            chunks.append(b64encode(raw[cursor:past]).decode())
            cursor = past
        request = {key:value for key,value in source.items() if key not in {'wire','pieces'}}
        actual = read_reports(dict(request,pieces=chunks))
        if actual != canonical_report:
            raise RuntimeError(f'press packet outcome changed at replay {index}')
        total_splits += len(chunks)
    return {'seed':seed,'rounds':size,'split_pieces':total_splits,
            'reports':len(canonical_report['records']),'defects':len(canonical_report['faults'])}
