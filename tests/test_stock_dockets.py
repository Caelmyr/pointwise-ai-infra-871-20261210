import unittest
from press_tally.stock_dockets.contracts import BagAuthorization, decode
from press_tally.stock_dockets.service import stock as operation, inspect, occurrences

REQUEST = {'job': 'S19',
 'edition': 2,
 'bag': 'm7',
 'manifest': [{'bag': 'm7',
               'job': 'S19',
               'edition': 2,
               'stock': 'ry-45',
               'sheets': ['Q1', 'C4'],
               'press': 'secondary-2',
               'enabled': True},
              {'bag': 'm6',
               'job': 'S19',
               'edition': 2,
               'stock': 'ry-46',
               'sheets': ['Q1', 'C4'],
               'press': 'rotary-8',
               'enabled': False}]}
RECORD = {'bag': 'm7',
 'job': 'S19',
 'edition': 2,
 'stock': 'ry-45',
 'sheets': ['Q1', 'C4'],
 'press': 'secondary-2',
 'enabled': True}


class TestCases(unittest.TestCase):
    def test_declared_material_receives_its_sheet_order(self):
        result=operation(REQUEST)
        self.assertTrue(result['ready'])
        self.assertEqual(result['docket']['sheets'],['C4','Q1'])
        self.assertEqual(result['other_bags'],[{'stock':'ry-46','bags':['m6']}])

    def test_same_bag_name_in_other_edition_is_separate(self):
        extra=dict(RECORD,edition=1,stock='ry-00')
        result=operation(dict(REQUEST,manifest=[extra,*REQUEST['manifest']]))
        self.assertEqual(result['docket']['stock'],'ry-45')
        self.assertEqual(result['scopes'],3)

    def test_conflict_in_current_edition_is_rejected(self):
        with self.assertRaisesRegex(ValueError,'conflicting material'):
            operation(dict(REQUEST,manifest=[*REQUEST['manifest'],dict(RECORD,stock='ry-00')]))

    def test_disabled_docket_still_auditable(self):
        result=operation(dict(REQUEST,bag='m6'))
        self.assertFalse(result['ready'])
        self.assertEqual(result['docket']['press'],'rotary-8')

    def test_record_round_trip(self):
        item = BagAuthorization.parse(RECORD)
        self.assertEqual(item.record(), RECORD)
        self.assertEqual(item.bag, 'm7')
        self.assertEqual(decode({'manifest': [RECORD]}), (item,))

    def test_invalid_field_identifies_row(self):
        damaged = dict(RECORD)
        del damaged['bag']
        with self.assertRaisesRegex(ValueError, r"\[1\].*bag"):
            decode({'manifest': [RECORD, damaged]})
        self.assertEqual(len(decode({'manifest': [RECORD, RECORD]})), 2)

    def test_projection_and_paging(self):
        body = {'manifest': [RECORD, RECORD], "view": {"fields": ['bag'], "filter": {'stock': 'ry-45'}, "offset": 1, "limit": 1}}
        result = inspect(body)
        self.assertEqual(result["matched"], 2)
        self.assertEqual(result["rows"], [{'bag': 'm7'}])
        self.assertIn("meaning", result["fields"]['bag'])
        with self.assertRaisesRegex(ValueError, "unrecognized filter"):
            inspect(dict(body, view={"filter": {"invalid": True}}))

    def test_input_multiplicity(self):
        table = {'manifest': [RECORD, RECORD, RECORD]}
        summary = occurrences(table)
        self.assertEqual(summary["total"], 3)
        self.assertEqual(summary["keys"], 1)
        self.assertEqual(summary["repeated"], [{'bag': 'm7', "count": 3}])

