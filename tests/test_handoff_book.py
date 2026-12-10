import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from press_tally.handoff_book.service import accept,issue,read_receipt,read_slip,start,status

BODY={'run':'S19','request_id':'proof'}
SLIP={'material':{'job':'S19','edition':2,'bag':'m7','stock':'ry-45'},'faces':[{'sheet':'Q1','side':'front'}]}


class TestCases(unittest.TestCase):
    def test_new_slip_keeps_original_receipt(self):
        with TemporaryDirectory() as folder:
            path=Path(folder)/'desk.db'
            book=start(path)
            old=issue(book,BODY,SLIP)
            action={'run':'S19','slip':old['token'],'sheet':'Q1','side':'front','clerk':'Mo','request_id':'one'}
            first=accept(book,action)
            issue(book,dict(BODY,expected=1,request_id='second'),SLIP)
            self.assertEqual(read_slip(start(path),{'run':'S19'})['revision'],2)
            self.assertEqual(read_receipt(start(path),{'run':'S19','token':first['token']}),first)

    def test_physical_faces_only_received_once(self):
        with TemporaryDirectory() as folder:
            book=start(Path(folder)/'desk.db')
            old=issue(book,BODY,SLIP)
            action={'run':'S19','slip':old['token'],'sheet':'Q1','side':'front','clerk':'Mo','request_id':'one'}
            first=accept(book,action)
            self.assertEqual(accept(book,action),first)
            with self.assertRaisesRegex(RuntimeError,'already been received'):
                accept(book,dict(action,request_id='two'))
            self.assertEqual(len(status(book,BODY)['received']),1)

    def test_old_slip_cannot_receive_new_faces(self):
        with TemporaryDirectory() as folder:
            book=start(Path(folder)/'desk.db')
            old=issue(book,BODY,SLIP)
            issue(book,dict(BODY,expected=1,request_id='supersede'),SLIP)
            action={'run':'S19','slip':old['token'],'sheet':'Q1','side':'front','clerk':'Mo','request_id':'one'}
            with self.assertRaisesRegex(RuntimeError,'current handoff'):
                accept(book,action)
            self.assertEqual(status(book,BODY)['received'],[])

    def test_unlisted_face_cannot_be_received(self):
        with TemporaryDirectory() as folder:
            book=start(Path(folder)/'desk.db')
            slip=issue(book,BODY,SLIP)
            request={'run':'S19','slip':slip['token'],'sheet':'Q1','side':'back','clerk':'Mo','request_id':'one'}
            with self.assertRaisesRegex(ValueError,'not on this handoff'):
                accept(book,request)

    def test_slip_request_replay_matches_exact_content(self):
        with TemporaryDirectory() as folder:
            book=start(Path(folder)/'desk.db')
            first=issue(book,BODY,SLIP)
            self.assertEqual(issue(book,BODY,SLIP),first)
            with self.assertRaisesRegex(RuntimeError,'belongs to another slip'):
                issue(book,BODY,dict(SLIP,faces=[]))
            self.assertEqual(status(book,BODY)['revision'],1)

    def test_stale_handoff_write_rejected(self):
        with TemporaryDirectory() as folder:
            book=start(Path(folder)/'desk.db')
            issue(book,BODY,SLIP)
            with self.assertRaisesRegex(RuntimeError,'at revision 1'):
                issue(book,dict(BODY,request_id='new'),SLIP)
            self.assertEqual(status(book,BODY)['revision'],1)

