from ..encoding import text
from .contracts import FaceClaim,ProofKey
from .receiving_book import ReceivingBook


def start(path):
    return ReceivingBook(path)


def issue(book,body,artifact):
    return book.issue(ProofKey.parse(body),artifact)


def accept(book,body):
    return book.accept(FaceClaim.parse(body))


def read_slip(book,request):
    run = text(request.get('run'),'run')
    token = request.get('token')
    if token is not None:
        token = text(token,'token',64)
    return book.inspect(run,token)


def read_receipt(book,request):
    return book.receipt(text(request.get('run'),'run'),text(request.get('token'),'token',64))


def status(book,request):
    return book.status(text(request.get('run'),'run'))
