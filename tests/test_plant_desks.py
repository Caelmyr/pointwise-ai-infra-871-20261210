import unittest
from press_tally.plant_desks.contracts import PressStation, decode
from press_tally.plant_desks.service import stations as operation, inspect, occurrences

REQUEST = {'station': 'desk-west',
 'stations': [{'station': 'desk-west',
               'press': 'secondary-2',
               'job': 'S19',
               'max_issues': 20,
               'print_side': 'both',
               'enabled': True}],
 'docket': {'bag': 'm7',
            'job': 'S19',
            'edition': 2,
            'stock': 'ry-45',
            'sheets': ['Q1', 'C4'],
            'press': 'secondary-2',
            'enabled': True},
 'records': [{'job': 'S19',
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
              'range': {'start': 139, 'end': 277}}]}
RECORD = {'station': 'desk-west',
 'press': 'secondary-2',
 'job': 'S19',
 'max_issues': 20,
 'print_side': 'both',
 'enabled': True}


class TestCases(unittest.TestCase):
    def test_press_station_accepts_front_and_back(self):
        report=operation(REQUEST)
        self.assertEqual(len(report['accepted']),2)
        self.assertEqual(report['station']['press'],'secondary-2')
        self.assertEqual(report['held'],[])

    def test_paper_side_limit_is_local(self):
        report=operation(dict(REQUEST,stations=[dict(RECORD,print_side='front')]))
        self.assertEqual(len(report['accepted']),1)
        self.assertEqual(report['held'][0]['reason'],'station_side')
        self.assertNotEqual(report['contract'],operation(REQUEST)['contract'])

    def test_returned_face_cannot_be_official(self):
        failed=dict(REQUEST['records'][0],verdict='returned')
        report=operation(dict(REQUEST,records=[failed]))
        self.assertFalse(report['accepted'])
        self.assertEqual(report['held'][0]['reason'],'requires_reinspection')

    def test_station_on_wrong_press_rejected(self):
        with self.assertRaisesRegex(ValueError,'outside the material docket scope'):
            operation(dict(REQUEST,stations=[dict(RECORD,press='rotary-8')]))
        with self.assertRaisesRegex(ValueError,'limit exceeded'):
            operation(dict(REQUEST,stations=[dict(RECORD,max_issues=1)]))

    def test_record_round_trip(self):
        item = PressStation.parse(RECORD)
        self.assertEqual(item.record(), RECORD)
        self.assertEqual(item.station, 'desk-west')
        self.assertEqual(decode({'stations': [RECORD]}), (item,))

    def test_invalid_field_identifies_row(self):
        damaged = dict(RECORD)
        del damaged['station']
        with self.assertRaisesRegex(ValueError, r"\[1\].*station"):
            decode({'stations': [RECORD, damaged]})
        self.assertEqual(len(decode({'stations': [RECORD, RECORD]})), 2)

    def test_projection_and_paging(self):
        body = {'stations': [RECORD, RECORD], "view": {"fields": ['station'], "filter": {'press': 'secondary-2'}, "offset": 1, "limit": 1}}
        result = inspect(body)
        self.assertEqual(result["matched"], 2)
        self.assertEqual(result["rows"], [{'station': 'desk-west'}])
        self.assertIn("meaning", result["fields"]['station'])
        with self.assertRaisesRegex(ValueError, "unrecognized filter"):
            inspect(dict(body, view={"filter": {"invalid": True}}))

    def test_input_multiplicity(self):
        table = {'stations': [RECORD, RECORD, RECORD]}
        summary = occurrences(table)
        self.assertEqual(summary["total"], 3)
        self.assertEqual(summary["keys"], 1)
        self.assertEqual(summary["repeated"], [{'station': 'desk-west', "count": 3}])

