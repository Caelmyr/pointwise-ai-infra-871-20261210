import json
import unittest
from base64 import b64decode, b64encode
from io import StringIO
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

from press_tally.__main__ import main
from press_tally.press_reports.service import wire_record
from press_tally.shift_board.service import Application

FRONT = {'job': 'S19', 'edition': 2, 'bag': 'm7', 'stock': 'ry-45', 'sheet': 'Q1',
         'side': 'front', 'seq': 41, 'verdict': 'passed', 'note': '套印通过'}
BACK = dict(FRONT, side='back', seq=42, note='版心通过')
C4 = dict(FRONT, sheet='C4', side='back', seq=43, verdict='returned', note='纸张起皱')
SPARE_FRONT = dict(FRONT, bag='m6', stock='ry-46', note='备用袋正面通过')
SPARE_BACK = dict(BACK, bag='m6', stock='ry-46', note='备用袋背面通过')

SAMPLE = Path(__file__).resolve().parents[1] / 'sample_data' / 'press-s19-correction.json'


def damaged(frame):
    raw = bytearray(frame)
    raw[-1] ^= 1
    return bytes(raw)


def scenario():
    seg1 = wire_record(FRONT) + damaged(wire_record(BACK)) + wire_record(C4)
    seg2 = wire_record(SPARE_FRONT) + wire_record(SPARE_BACK)
    seg3 = wire_record(BACK) + wire_record(SPARE_BACK)
    base = {
        'job': 'S19', 'edition': 2, 'bag': 'm7', 'station': 'desk-west', 'run': 'delivery-S19',
        'manifest': [
            {'bag': 'm7', 'job': 'S19', 'edition': 2, 'stock': 'ry-45',
             'sheets': ['Q1', 'C4'], 'press': 'secondary-2', 'enabled': True},
            {'bag': 'm6', 'job': 'S19', 'edition': 2, 'stock': 'ry-46',
             'sheets': ['Q1', 'C4'], 'press': 'rotary-8', 'enabled': True},
        ],
        'stations': [
            {'station': 'desk-west', 'press': 'secondary-2', 'job': 'S19',
             'max_issues': 20, 'print_side': 'both', 'enabled': True},
            {'station': 'desk-east', 'press': 'rotary-8', 'job': 'S19',
             'max_issues': 20, 'print_side': 'both', 'enabled': True},
        ],
    }

    def source(*segments):
        return dict(base, pieces=[b64encode(part).decode() for part in segments])

    return base, (seg1, seg2, seg3), source


def correction(base, source, expected, request_id):
    scope = {key: base[key] for key in ('job', 'edition', 'bag', 'run')}
    return dict(scope, expected=expected, request_id=request_id, source=source)


def cli(db, action, payload, folder):
    path = Path(folder) / (action + '.json')
    path.write_text(json.dumps(payload), encoding='utf-8')
    stdout, stderr = StringIO(), StringIO()
    with redirect_stdout(stdout), redirect_stderr(stderr):
        status = main(['--db', str(db), action, str(path)])
    raw = stdout.getvalue() if status == 0 else stderr.getvalue()
    return status, json.loads(raw)


class TestCases(unittest.TestCase):
    def test_original_back_filled_after_spare_bag_completes(self):
        base, (seg1, seg2, seg3), source = scenario()
        run = base['run']
        with TemporaryDirectory() as folder:
            db = Path(folder) / 'press.db'
            desk = Application(db)

            # Stage 1: the interrupted original transport leaves a locatable gap.
            first = desk.call('scan', source(seg1))
            self.assertEqual([row['side'] for row in first['records']], ['front', 'back'])
            self.assertEqual(first['faults'][0]['reason'], 'checksum_mismatch')
            gap = first['faults'][0]['range']
            self.assertEqual(gap, {'start': len(wire_record(FRONT)),
                                   'end': len(wire_record(FRONT)) + len(wire_record(BACK))})
            with self.assertRaisesRegex(ValueError, 'damaged press packets'):
                desk.call('proof', correction(base, source(seg1), 0, 'strict-proof'))
            slip1 = desk.call('correct', correction(base, source(seg1), 0, 'correction-1'))
            self.assertEqual(slip1['revision'], 1)
            self.assertEqual([(f['sheet'], f['side']) for f in slip1['faces']], [('Q1', 'front')])
            self.assertEqual(slip1['gaps'][0]['range'], gap)
            self.assertEqual(slip1['repairs'], [])
            self.assertEqual(slip1['withdrawn'][0]['sheet'], 'C4')

            # The plant signs the front face through the normal entry.
            front_claim = {'run': run, 'slip': slip1['token'], 'sheet': 'Q1', 'side': 'front',
                           'clerk': 'Amy', 'request_id': 'receipt-front-1'}
            front_receipt = desk.call('accept', front_claim)
            self.assertEqual(front_receipt['face']['stock'], 'ry-45')
            self.assertEqual(front_receipt['revision'], 1)

            # Stage 2: the spare bag reports both faces while the original back is missing.
            spare = desk.call('material-summary', dict(source(seg1, seg2), stock='ry-46'))
            self.assertEqual(spare['faces'], [{'sheet': 'Q1', 'side': 'back'},
                                              {'sheet': 'Q1', 'side': 'front'}])
            board = desk.call('sequence-board', dict(source(seg1, seg2), bag='m7'))
            self.assertEqual(board['gaps'], [{'after': 41, 'before': 43, 'unseen': 1}])
            self.assertEqual(desk.call('status', {'run': run})['revision'], 1)

            # Stage 3: the retransmission segment provably seals the original gap.
            full = desk.call('scan', source(seg1, seg2, seg3))
            self.assertEqual(len(full['records']), 6)
            self.assertEqual(full['faults'][0]['range'], gap)
            slip2 = desk.call('correct', correction(base, source(seg1, seg2, seg3), 1, 'correction-2'))
            self.assertEqual(slip2['revision'], 2)
            self.assertEqual([(f['sheet'], f['side']) for f in slip2['faces']],
                             [('Q1', 'back'), ('Q1', 'front')])
            repair, = slip2['repairs']
            self.assertEqual(repair['gap'], gap)
            self.assertEqual(repair['report'], {'job': 'S19', 'edition': 2, 'bag': 'm7',
                                                'stock': 'ry-45', 'sheet': 'Q1', 'side': 'back',
                                                'seq': 42})
            self.assertEqual(repair['by'], {'start': len(seg1) + len(seg2),
                                            'end': len(seg1) + len(seg2) + len(wire_record(BACK))})
            self.assertEqual(len(slip2['excluded']), 3)
            self.assertEqual({(row['bag'], row['stock']) for row in slip2['excluded']},
                             {('m6', 'ry-46')})

            # Identical correction replays are idempotent; a changed source conflicts loudly.
            self.assertEqual(desk.call('correct', correction(base, source(seg1, seg2, seg3), 1, 'correction-2')), slip2)
            with self.assertRaisesRegex(RuntimeError, 'belongs to another slip'):
                desk.call('correct', correction(base, source(seg1, seg2), 1, 'correction-2'))

            # The plant signs the outstanding back face off the correction slip.
            back_claim = {'run': run, 'slip': slip2['token'], 'sheet': 'Q1', 'side': 'back',
                          'clerk': 'Amy', 'request_id': 'receipt-back-2'}
            back_receipt = desk.call('accept', back_claim)
            self.assertEqual(back_receipt['revision'], 2)
            self.assertEqual(desk.call('accept', back_claim), back_receipt)
            with self.assertRaisesRegex(RuntimeError, 'already been received'):
                desk.call('accept', dict(back_claim, request_id='receipt-back-again'))
            with self.assertRaisesRegex(RuntimeError, 'already been received'):
                desk.call('accept', dict(front_claim, slip=slip2['token'], request_id='receipt-front-again'))

            # Switch process: a fresh desk re-checks sign-off, revocation and attribution.
            status, result = cli(db, 'receipt', {'run': run, 'token': front_receipt['token']}, folder)
            self.assertEqual((status, result), (0, front_receipt))
            status, result = cli(db, 'receipt', {'run': run, 'token': back_receipt['token']}, folder)
            self.assertEqual((status, result), (0, back_receipt))
            status, result = cli(db, 'status', {'run': run}, folder)
            self.assertEqual([(row['revision'], row['side'], row['stock']) for row in result['received']],
                             [(1, 'front', 'ry-45'), (2, 'back', 'ry-45')])
            stale = {'run': run, 'slip': slip1['token'], 'sheet': 'Q1', 'side': 'back',
                     'clerk': 'Amy', 'request_id': 'late-back'}
            status, result = cli(db, 'accept', stale, folder)
            self.assertEqual(status, 2)
            self.assertIn('current handoff', result['error'])
            status, result = cli(db, 'read-slip', {'run': run, 'token': slip1['token']}, folder)
            self.assertEqual((status, result), (0, slip1))
            status, latest = cli(db, 'read-slip', {'run': run}, folder)
            self.assertEqual(status, 0)
            self.assertEqual(latest['token'], slip2['token'])
            self.assertEqual(latest['gaps'][0]['range'], gap)

    def test_spare_completion_does_not_fill_the_original_gap(self):
        base, (seg1, seg2, _), source = scenario()
        with TemporaryDirectory() as folder:
            desk = Application(Path(folder) / 'press.db')
            slip = desk.call('correct', correction(base, source(seg1, seg2), 0, 'correction-mid'))
            self.assertEqual([(f['sheet'], f['side']) for f in slip['faces']], [('Q1', 'front')])
            self.assertEqual(len(slip['excluded']), 2)
            self.assertEqual({row['reason'] for row in slip['excluded']}, {'material_scope'})
            self.assertEqual(slip['repairs'], [])

    def test_spare_bag_qualifies_for_whole_bag_adoption(self):
        base, (seg1, seg2, seg3), source = scenario()
        with TemporaryDirectory() as folder:
            desk = Application(Path(folder) / 'press.db')
            full = source(seg1, seg2, seg3)
            docket = desk.call('stock', dict(full, bag='m6'))
            self.assertTrue(docket['ready'])
            records = desk.call('scan', full)['records']
            tally = desk.call('faces', {'records': records, 'docket': docket['docket']})
            self.assertEqual(tally['passed'], 2)
            station = desk.call('stations', dict(full, station='desk-east',
                                                 records=tally['current'], docket=docket['docket']))
            self.assertEqual(len(station['accepted']), 2)

    def test_rechunked_transport_yields_the_same_correction(self):
        base, segments, source = scenario()
        raw = b''.join(segments)
        variants = [source(*segments), dict(base, wire=b64encode(raw).decode()),
                    dict(base, wire=b64encode(raw).decode(), read_size=1),
                    dict(source(*segments), read_size=7)]
        reference = None
        tokens = set()
        for index, variant in enumerate(variants):
            with TemporaryDirectory() as folder:
                desk = Application(Path(folder) / 'press.db')
                observed = desk.call('scan', variant)
                if reference is None:
                    reference = observed
                self.assertEqual(observed, reference)
                slip = desk.call('correct', correction(base, variant, 0, 'correction'))
                tokens.add(slip['token'])
        self.assertEqual(len(tokens), 1)

    def test_conflicting_retransmission_blocks_the_correction(self):
        base, (seg1, _, _), source = scenario()
        clash = dict(BACK, verdict='returned', note='套印错位')
        with TemporaryDirectory() as folder:
            desk = Application(Path(folder) / 'press.db')
            disputed = dict(base, pieces=[b64encode(part).decode() for part in
                                          (seg1, wire_record(clash), wire_record(BACK))])
            with self.assertRaisesRegex(ValueError, 'conflicting face inspection'):
                desk.call('correct', correction(base, disputed, 0, 'correction-clash'))
            self.assertEqual(desk.call('status', {'run': base['run']})['revision'], 0)

    def test_identical_resend_is_idempotent_for_faces_and_repairs(self):
        base, (seg1, _, seg3), source = scenario()
        with TemporaryDirectory() as folder:
            desk = Application(Path(folder) / 'press.db')
            resent = dict(base, pieces=[b64encode(part).decode() for part in (seg1, seg3, seg3)])
            slip = desk.call('correct', correction(base, resent, 0, 'correction-dup'))
            self.assertEqual([(f['sheet'], f['side']) for f in slip['faces']],
                             [('Q1', 'back'), ('Q1', 'front')])
            repair, = slip['repairs']
            self.assertEqual(repair['by'], {'start': len(seg1),
                                            'end': len(seg1) + len(wire_record(BACK))})
            self.assertEqual(len(slip['excluded']), 2)

    def test_correction_sample_file_scans_consistently(self):
        sample = json.loads(SAMPLE.read_text(encoding='utf-8'))
        with TemporaryDirectory() as folder:
            desk = Application(Path(folder) / 'press.db')
            observed = desk.call('scan', sample)
            self.assertEqual(len(observed['records']), 6)
            self.assertEqual(len(observed['faults']), 1)
            raw = b''.join(b64decode(piece) for piece in sample['pieces'])
            self.assertEqual(desk.call('scan', {'wire': b64encode(raw).decode()}), observed)


if __name__ == '__main__':
    unittest.main()
