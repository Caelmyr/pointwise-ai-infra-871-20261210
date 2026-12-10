import unittest
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from press_tally.http import dispatch
from press_tally.shift_board.service import Application,benchmark,replay

SAMPLE=json.loads((Path(__file__).resolve().parents[1]/'sample_data'/'press-s19.json').read_text())


class TestCases(unittest.TestCase):
    def test_normal_dispatch_receives_one_face(self):
        with TemporaryDirectory() as folder:
            app=Application(Path(folder)/'press.db')
            result=app.demo(SAMPLE)
            self.assertEqual(len(result['slip']['faces']),2)
            self.assertEqual(result['slip']['withdrawn'][0]['sheet'],'C4')
            self.assertEqual(result['receipt']['status'],'received')
            self.assertEqual(len(result['status']['received']),1)

    def test_bad_scope_cannot_issue_a_slip(self):
        with TemporaryDirectory() as folder:
            app=Application(Path(folder)/'press.db')
            req={'job':'S19','edition':1,'bag':'m7','run':SAMPLE['run'],'request_id':'one','source':SAMPLE}
            status,result=dispatch(app,'POST','/api/proof',req)
            self.assertEqual(status,400)
            self.assertIn('differs from',result['error'])

    def test_record_faults_visible_at_http_route(self):
        with TemporaryDirectory() as folder:
            app=Application(Path(folder)/'press.db')
            from base64 import b64encode
            result=dispatch(app,'POST','/api/scan',{'wire':b64encode(b'bad bytes').decode()})
            self.assertEqual(result[0],200)
            self.assertEqual(result[1]['faults'][0]['reason'],'unexpected_bytes')

    def test_bench_measures_records(self):
        measured=benchmark(SAMPLE,15)
        self.assertEqual(measured['summary']['records'],15)
        self.assertGreater(measured['p95_ms'],0)
        self.assertGreater(measured['peak_bytes'],0)

    def test_replay_matches_packet_ranges(self):
        result=replay(SAMPLE,3,9)
        self.assertEqual(result['reports'],3)
        self.assertEqual(result['defects'],0)
        self.assertEqual(result,replay(SAMPLE,3,9))

    def test_receiving_status_is_readable_before_first_issue(self):
        with TemporaryDirectory() as folder:
            path=Path(folder)/'press.db'
            app=Application(path)
            self.assertEqual(app.status({'run':'new'}),{'run':'new','revision':0,'received':[]})
            with self.assertRaises(LookupError):
                app.read_slip({'run':'new'})

