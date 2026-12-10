from contextlib import closing,contextmanager
from pathlib import Path
import json
import sqlite3

from ..encoding import canonical
from .contracts import identity

SCHEMA = """
CREATE TABLE IF NOT EXISTS slips(run TEXT, revision INTEGER, submission TEXT, token TEXT UNIQUE, slip TEXT,
    PRIMARY KEY(run,revision), UNIQUE(run,submission));
CREATE TABLE IF NOT EXISTS receipts(run TEXT, revision INTEGER, job TEXT, edition INTEGER, bag TEXT, stock TEXT,
    sheet TEXT, side TEXT, request TEXT, token TEXT UNIQUE, receipt TEXT,
    PRIMARY KEY(job,edition,bag,stock,sheet,side), UNIQUE(run,request),
    FOREIGN KEY(run,revision) REFERENCES slips(run,revision));
"""


class ReceivingBook:
    def __init__(self,path):
        self.filename = Path(path)
        self.filename.parent.mkdir(parents=True,exist_ok=True)
        with self.session() as sql:
            sql.execute('PRAGMA journal_mode=WAL')
            sql.executescript(SCHEMA)

    @contextmanager
    def session(self):
        with closing(sqlite3.connect(self.filename,timeout=3)) as sql:
            sql.row_factory = sqlite3.Row
            sql.execute('PRAGMA foreign_keys=ON')
            with sql:
                yield sql

    @staticmethod
    def current(sql,run):
        return sql.execute('SELECT MAX(revision) FROM slips WHERE run=?',(run,)).fetchone()[0] or 0

    @staticmethod
    def document(row):
        if row is None:
            raise LookupError('handoff slip does not exist')
        body = json.loads(row['slip'])
        if identity(body) != row['token']:
            raise RuntimeError('handoff slip has changed in storage')
        return dict(body,token=row['token'])

    def issue(self,key,details):
        with self.session() as sql:
            sql.execute('BEGIN IMMEDIATE')
            same = sql.execute('SELECT * FROM slips WHERE run=? AND submission=?',(key.run,key.request)).fetchone()
            body = dict(details,run=key.run,revision=key.expected+1,request_id=key.request)
            token = identity(body)
            if same is not None:
                if same['token'] != token:
                    raise RuntimeError('handoff request belongs to another slip')
                return self.document(same)
            actual = self.current(sql,key.run)
            if actual != key.expected:
                raise RuntimeError(f'handoff is at revision {actual}; expected {key.expected}')
            sql.execute('INSERT INTO slips VALUES (?,?,?,?,?)',(key.run,key.expected+1,key.request,token,canonical(body)))
            return dict(body,token=token)

    def accept(self,claim):
        with self.session() as sql:
            sql.execute('BEGIN IMMEDIATE')
            archived = sql.execute('SELECT * FROM receipts WHERE run=? AND request=?',(claim.run,claim.request)).fetchone()
            if archived is not None:
                receipt = json.loads(archived['receipt'])
                if receipt['claim'] != claim.record():
                    raise RuntimeError('receiving request already binds a different physical face')
                return dict(receipt,token=archived['token'])
            slip = self.document(sql.execute('SELECT * FROM slips WHERE run=? AND token=?',(claim.run,claim.slip)).fetchone())
            if slip['revision'] != self.current(sql,claim.run):
                raise RuntimeError('receiving requires current handoff slip')
            scope = slip['material']
            allowed = {(item['sheet'],item['side']) for item in slip['faces']}
            if (claim.sheet,claim.side) not in allowed:
                raise ValueError('requested face is not on this handoff slip')
            physical = (scope['job'],scope['edition'],scope['bag'],scope['stock'],claim.sheet,claim.side)
            occupied = sql.execute('SELECT token FROM receipts WHERE job=? AND edition=? AND bag=? AND stock=? AND sheet=? AND side=?',physical).fetchone()
            if occupied is not None:
                raise RuntimeError('this physical face has already been received')
            body = {'claim':claim.record(),'face':dict(scope,sheet=claim.sheet,side=claim.side),
                    'revision':slip['revision'],'status':'received'}
            token = identity(body)
            sql.execute('INSERT INTO receipts VALUES (?,?,?,?,?,?,?,?,?,?,?)',
                        (claim.run,slip['revision'],*physical,claim.request,token,canonical(body)))
            return dict(body,token=token)

    def inspect(self,run,token):
        with self.session() as sql:
            if token is None:
                row = sql.execute('SELECT * FROM slips WHERE run=? ORDER BY revision DESC LIMIT 1',(run,)).fetchone()
            else:
                row = sql.execute('SELECT * FROM slips WHERE run=? AND token=?',(run,token)).fetchone()
            return self.document(row)

    def receipt(self,run,token):
        with self.session() as sql:
            row = sql.execute('SELECT * FROM receipts WHERE run=? AND token=?',(run,token)).fetchone()
            if row is None:
                raise LookupError('press receipt does not exist')
            body = json.loads(row['receipt'])
            if identity(body) != token:
                raise RuntimeError('press receipt has changed in storage')
            return dict(body,token=token)

    def status(self,run):
        with self.session() as sql:
            sql.execute('BEGIN')
            revision = self.current(sql,run)
            rows = sql.execute('SELECT revision,sheet,side,stock,token FROM receipts WHERE run=? ORDER BY revision,sheet,side',(run,))
            return {'run':run,'revision':revision,'received':[dict(row) for row in rows]}
