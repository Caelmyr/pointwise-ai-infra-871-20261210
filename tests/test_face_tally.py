import unittest
from press_tally.face_tally.contracts import InspectionFace, decode
from press_tally.face_tally.service import faces as operation, inspect, occurrences

REQUEST = {'records': [{'job': 'S19',
              'edition': 2,
              'bag': 'm7',
              'stock': 'ry-45',
              'sheet': 'Q1',
              'side': 'front',
              'seq': 41,
              'verdict': 'passed',
              'note': '套印通过',
              'range': {'start': 0, 'end': 139}},
             {'job': 'S19',
              'edition': 2,
              'bag': 'm7',
              'stock': 'ry-45',
              'sheet': 'Q1',
              'side': 'back',
              'seq': 42,
              'verdict': 'passed',
              'note': '版心通过',
              'range': {'start': 139, 'end': 277}}],
 'docket': {'bag': 'm7',
            'job': 'S19',
            'edition': 2,
            'stock': 'ry-45',
            'sheets': ['Q1', 'C4'],
            'press': 'secondary-2',
            'enabled': True}}
RECORD = {'job': 'S19',
 'edition': 2,
 'bag': 'm7',
 'stock': 'ry-45',
 'sheet': 'Q1',
 'side': 'front',
 'seq': 41,
 'verdict': 'passed',
 'note': '套印通过',
 'range': {'start': 0, 'end': 139}}


class TestCases(unittest.TestCase):
    def test_replies_must_share_material_docket(self):
        foreign=dict(RECORD,bag='m6',stock='ry-46')
        result=operation(dict(REQUEST,records=[*REQUEST['records'],foreign]))
        self.assertEqual(result['passed'],2)
        self.assertEqual(result['excluded'][0]['reason'],'material_scope')

    def test_replay_same_report_retains_original_byte_location(self):
        copy=dict(RECORD,range={'start':800,'end':990})
        result=operation(dict(REQUEST,records=[copy,*REQUEST['records']]))
        self.assertEqual(result['passed'],2)
        self.assertEqual(result['current'][1]['range']['start'],0)

    def test_conflicting_face_at_current_sequence(self):
        copy=dict(RECORD,verdict='returned',range={'start':800,'end':990})
        result=operation(dict(REQUEST,records=[copy,*REQUEST['records']]))
        self.assertEqual(result['passed'],1)
        self.assertEqual(result['conflicting'][0]['side'],'front')

    def test_later_sequence_replaces_older(self):
        copy=dict(RECORD,seq=80,verdict='returned')
        result=operation(dict(REQUEST,records=[copy,*REQUEST['records']]))
        self.assertEqual(result['passed'],1)
        self.assertEqual(result['current'][1]['seq'],80)

    def test_record_round_trip(self):
        item = InspectionFace.parse(RECORD)
        self.assertEqual(item.record(), RECORD)
        self.assertEqual(item.sheet, 'Q1')
        self.assertEqual(decode({'records': [RECORD]}), (item,))

    def test_invalid_field_identifies_row(self):
        damaged = dict(RECORD)
        del damaged['sheet']
        with self.assertRaisesRegex(ValueError, r"\[1\].*sheet"):
            decode({'records': [RECORD, damaged]})
        self.assertEqual(len(decode({'records': [RECORD, RECORD]})), 2)

    def test_projection_and_paging(self):
        body = {'records': [RECORD, RECORD], "view": {"fields": ['sheet'], "filter": {'side': 'front'}, "offset": 1, "limit": 1}}
        result = inspect(body)
        self.assertEqual(result["matched"], 2)
        self.assertEqual(result["rows"], [{'sheet': 'Q1'}])
        self.assertIn("meaning", result["fields"]['sheet'])
        with self.assertRaisesRegex(ValueError, "unrecognized filter"):
            inspect(dict(body, view={"filter": {"invalid": True}}))

    def test_input_multiplicity(self):
        table = {'records': [RECORD, RECORD, RECORD]}
        summary = occurrences(table)
        self.assertEqual(summary["total"], 3)
        self.assertEqual(summary["keys"], 1)
        self.assertEqual(summary["repeated"], [{'sheet': 'Q1', "count": 3}])

