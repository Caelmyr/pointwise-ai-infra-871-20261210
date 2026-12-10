import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from press_tally.shift_board.service import Application
from press_tally.http import dispatch
from press_tally.__main__ import main
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
import json

SAMPLE = Path(__file__).resolve().parents[1] / "sample_data" / 'press-s19.json'


def load():
    return json.loads(SAMPLE.read_text(encoding="utf-8"))


def cli(app, action, payload, folder):
    path = Path(folder) / (action + ".json")
    path.write_text(json.dumps(payload), encoding="utf-8")
    stdout, stderr = StringIO(), StringIO()
    with redirect_stdout(stdout), redirect_stderr(stderr):
        status = main(["--db", str(app), action, str(path)])
    raw = stdout.getvalue() if status == 0 else stderr.getvalue()
    return status, json.loads(raw)


class TestCases(unittest.TestCase):
    def test_physical_front_receipt_remains_after_reopening_book(self):
        source=load()
        with TemporaryDirectory() as folder:
            path=Path(folder)/'press.db'
            report=Application(path).demo(source)
            front={'run':source['run'],'slip':report['slip']['token'],'sheet':'Q1','side':'front','clerk':'Amy','request_id':'front-1'}
            status,receipt=cli(path,'accept',front,folder)
            self.assertEqual(status,0)
            self.assertEqual(receipt['face']['side'],'front')
            self.assertEqual(receipt['face']['stock'],'ry-45')
            repeated=cli(path,'accept',front,folder)
            self.assertEqual(repeated,(0,receipt))
            lookup={'run':source['run'],'token':receipt['token']}
            self.assertEqual(cli(path,'receipt',lookup,folder),(0,receipt))
            status,result=dispatch(Application(path),'POST','/api/status',{'run':source['run']})
            self.assertEqual(status,200)
            self.assertEqual([item['side'] for item in result['received']],['back','front'])

    def test_damaged_back_and_valid_foreign_bag_do_not_authorize_back(self):
        from base64 import b64encode,b64decode
        from press_tally.press_reports.service import wire_record
        source=load()
        with TemporaryDirectory() as folder:
            path=Path(folder)/'press.db'
            app=Application(path)
            initial=app.call('scan',source)
            front,back,_=initial['records']
            raw=b64decode(source['wire'])
            original_front=raw[:front['range']['end']]
            damaged=bytearray(raw[back['range']['start']:back['range']['end']])
            damaged[-1]^=1
            foreign=wire_record({**{key:value for key,value in back.items() if key!='range'},'bag':'m6','stock':'ry-46'})
            distinct={'wire':b64encode(original_front+damaged+foreign).decode()}
            report=app.call('scan',dict(distinct,read_size=1))
            self.assertEqual([item['side'] for item in report['records']],['front','back'])
            self.assertEqual(report['faults'][0]['reason'],'checksum_mismatch')
            self.assertEqual(report['faults'][0]['range'],back['range'])
            material=app.call('stock',source)['docket']
            tally=app.call('faces',{'records':report['records'],'docket':material})
            self.assertEqual(tally['passed'],1)
            self.assertEqual(tally['excluded'][0]['stock'],'ry-46')
            public={**source,**distinct}
            req={**{key:source[key] for key in ('job','edition','run','bag')},'source':public,'request_id':'bad-back'}
            status,error=cli(path,'proof',req,folder)
            self.assertEqual(status,2)
            self.assertIn('damaged press packets',error['error'])
            self.assertEqual(app.status({'run':source['run']})['received'],[])

    def test_verified_face_cannot_be_added_to_an_old_slip(self):
        source=load()
        with TemporaryDirectory() as folder:
            path=Path(folder)/'press.db'
            app=Application(path)
            original=app.demo(source)['slip']
            req={**{key:source[key] for key in ('job','edition','run','bag')},'expected':1,'source':source,'request_id':'correction'}
            status,second=cli(path,'proof',req,folder)
            self.assertEqual(status,0)
            self.assertEqual(second['revision'],2)
            response=cli(path,'accept',{'run':source['run'],'slip':original['token'],'sheet':'Q1','side':'front','clerk':'Aya','request_id':'stale'},folder)
            self.assertEqual(response[0],2)
            self.assertIn('current handoff',response[1]['error'])
            req={'run':source['run'],'slip':second['token'],'sheet':'Q1','side':'front','clerk':'Aya','request_id':'valid'}
            status,received=cli(path,'accept',req,folder)
            self.assertEqual(status,0)
            self.assertEqual(received['revision'],2)
            self.assertEqual(len(app.status({'run':source['run']})['received']),2)

    def test_both_crc_valid_and_crc_bad_frames_preserve_real_byte_ranges(self):
        from base64 import b64decode,b64encode
        source=load()
        with TemporaryDirectory() as folder:
            path=Path(folder)/'press.db'
            app=Application(path)
            expected=app.call('scan',source)
            raw=bytearray(b64decode(source['wire']))
            bad_end=expected['records'][1]['range']['end']
            raw[bad_end-1]^=4
            normalized=app.call('scan',{'wire':b64encode(raw).decode()})
            self.assertEqual(normalized['faults'][0]['range'],expected['records'][1]['range'])
            for block in (1,2,3,4,7,13,63):
                pieces=[b64encode(raw[offset:offset+block]).decode() for offset in range(0,len(raw),block)]
                self.assertEqual(app.call('scan',{'pieces':pieces}),normalized)
            recovered=normalized['records'][-1]
            self.assertEqual(recovered['range']['start'],bad_end)
            self.assertEqual(recovered['sheet'],'C4')


    def test_plant_receives_exactly_one_copy_under_concurrent_submission(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        source=load()
        with TemporaryDirectory() as folder:
            db=Path(folder)/'press.db'
            app=Application(db)
            order=app.demo(source)['slip']
            incoming={'run':source['run'],'slip':order['token'],'sheet':'Q1','side':'front','clerk':'Mo'}
            stage=Barrier(2)

            def receive(key):
                station=Application(db)
                stage.wait(timeout=2)
                return dispatch(station,'POST','/api/accept',dict(incoming,request_id=key))

            with ThreadPoolExecutor(max_workers=2) as crew:
                slots=[crew.submit(receive,key) for key in ('press-a','press-b')]
                replies=[slot.result(timeout=3) for slot in slots]
            self.assertEqual(sorted(status for status,_ in replies),[200,409])
            accepted=next(result for status,result in replies if status==200)
            denied=next(result for status,result in replies if status==409)
            self.assertIn('already been received',denied['error'])
            statement=Application(db).status({'run':source['run']})
            self.assertEqual(len(statement['received']),2)
            tokens=[item['token'] for item in statement['received'] if item['side']=='front']
            self.assertEqual(tokens,[accepted['token']])
