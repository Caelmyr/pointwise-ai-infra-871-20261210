from press_tally.press_reports.service import author_feed,sequence_board
import unittest
from base64 import b64encode
import json
from struct import pack
from zlib import crc32
from press_tally.press_reports.service import find_face,read_reports

FRONT={'job':'S19','edition':2,'bag':'m7','stock':'ry-45','sheet':'Q1','side':'front','seq':41,'verdict':'passed','note':'通过'}


def encode(*items):
    blocks=[]
    for row in items:
        data=row if isinstance(row,bytes) else json.dumps(row,ensure_ascii=False).encode()
        blocks.append(b'\xe8PT'+pack('>H',len(data))+data+pack('>I',crc32(data)))
    return {'wire':b64encode(b''.join(blocks)).decode()}


class TestCases(unittest.TestCase):
    def test_valid_multibyte_report(self):
        result=read_reports(dict(encode(FRONT),read_size=1,start=9))
        record,=result['records']
        self.assertEqual(record['note'],'通过')
        self.assertEqual(record['range']['start'],9)
        self.assertEqual(result['verdicts'],{'passed':1})

    def test_duplicate_json_keys_rejected_locally(self):
        result=read_reports(encode(b'{"x":1,"x":2}',FRONT))
        self.assertEqual(result['faults'][0]['reason'],'invalid_report')
        self.assertIn('duplicate report field',result['faults'][0]['detail'])
        self.assertEqual(result['records'][0]['seq'],41)

    def test_invalid_utf8_has_a_report_fault(self):
        result=read_reports(encode(b'{"name":"\xff"}'))
        self.assertFalse(result['records'])
        self.assertEqual(result['faults'][0]['reason'],'invalid_report')

    def test_both_material_bags_remain_distinct(self):
        other=dict(FRONT,stock='ry-46',bag='m6')
        result=read_reports(encode(FRONT,other))
        self.assertEqual([item['stock'] for item in result['bags']],['ry-46','ry-45'])
        self.assertEqual(result['verdicts'],{'passed':2})

    def test_face_locations_keep_bag_and_stock(self):
        other=dict(FRONT,stock='ry-46',bag='m6')
        result=find_face(dict(encode(FRONT,other),sheet='Q1'))
        reports=result['matches'][0]['reports']
        self.assertEqual([row['stock'] for row in reports],['ry-45','ry-46'])
        self.assertLess(reports[0]['range']['end'],reports[1]['range']['end'])

    def test_invalid_side_and_edition_fail_before_reporting(self):
        result=read_reports(encode(dict(FRONT,side='left'),dict(FRONT,edition=True)))
        self.assertEqual(len(result['faults']),2)
        self.assertFalse(result['records'])
        self.assertIn('side',result['faults'][0]['detail'])
        self.assertIn('edition',result['faults'][1]['detail'])

    def test_press_author_feed_round_trips_original_offsets(self):
        back=dict(FRONT,side='back',seq=42,note='装订核对')
        feed=author_feed({'records':[FRONT,back],'start':504})
        report=read_reports(dict(feed,read_size=1))
        self.assertEqual(feed['start'],504)
        self.assertGreater(feed['end'],504)
        for row,location in zip(report['records'],feed['locators']):
            self.assertEqual(row['range'],{'start':location['start'],'end':location['end']})
            self.assertEqual(row['seq'],location['seq'])
        self.assertEqual(report['records'][0]['note'],FRONT['note'])
        self.assertEqual(report['records'][1]['note'],back['note'])
        with self.assertRaisesRegex(ValueError,'unrecognized printing side'):
            author_feed({'records':[dict(FRONT,side='left')]})

    def test_sequence_board_keeps_scope_and_reports_holes(self):
        later=dict(FRONT,side='back',seq=45)
        foreign=dict(FRONT,bag='m6',seq=42)
        result=sequence_board(dict(encode(FRONT,foreign,later,FRONT),bag='m7'))
        self.assertEqual(result['gaps'],[{'after':41,'before':45,'unseen':3}])
        self.assertEqual(result['ignored'],1)
        first,second=result['sequences']
        self.assertEqual(first['seq'],41)
        self.assertEqual(len(first['locators']),2)
        self.assertEqual(second['locators'][0]['side'],'back')
        self.assertEqual(sequence_board(dict(encode(FRONT),bag='absent'))['sequences'],[])

    def test_material_summary_reports_faces_without_cross_lot_rows(self):
        back=dict(FRONT,side='back',seq=42,verdict='returned')
        other=dict(FRONT,stock='ry-46',bag='m6')
        result=summarize_bag(dict(encode(FRONT,back,other),stock='ry-45'))
        self.assertEqual(result['records'],2)
        self.assertEqual(result['verdicts'],{'passed':1,'returned':1})
        self.assertEqual(result['faces'],[{'sheet':'Q1','side':'back'},{'sheet':'Q1','side':'front'}])
        self.assertEqual(result['bags'][0]['bag'],'m7')
        self.assertEqual(result['disputed_intervals'],[])



from press_tally.press_reports.service import summarize_bag
