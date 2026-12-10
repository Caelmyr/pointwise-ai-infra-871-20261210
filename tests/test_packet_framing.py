import unittest
from base64 import b64encode
from struct import pack
from zlib import crc32
from press_tally.packet_framing.contracts import MAGIC
from press_tally.packet_framing.machine import PacketMachine
from press_tally.packet_framing.service import trace


def wire(content):
    return MAGIC+pack('>H',len(content))+content+pack('>I',crc32(content))


class TestCases(unittest.TestCase):
    def test_checksum_fault_stops_at_original_packet_boundaries(self):
        first=wire(b'good')
        second=bytearray(wire('版心'.encode()))
        second[-1]^=1
        last=wire(b'done')
        data=first+second+last
        reference=trace({'wire':b64encode(data).decode()})
        trial=trace({'pieces':[b64encode(bytes([item])).decode() for item in data]})
        self.assertEqual(trial,reference)
        self.assertEqual([item['fault'] for item in trial['frames']],[None,'checksum_mismatch',None])
        self.assertEqual(trial['frames'][1]['range'],{'start':len(first),'end':len(first)+len(second)})

    def test_garbage_is_bounded_and_covered(self):
        machine=PacketMachine(start=30)
        self.assertEqual(machine.feed(b'x'*10000),[])
        self.assertEqual(machine.progress().buffer_bytes,0)
        self.assertEqual(machine.progress().discarded,10000)
        noise,record=machine.feed(wire(b'ok'))
        self.assertEqual(noise.bounds.fields(),{'start':30,'end':10030})
        self.assertEqual(record.payload,b'ok')

    def test_truncated_record_stays_local(self):
        packet=wire(b'once')
        machine=PacketMachine()
        self.assertEqual(machine.feed(packet[:-1]),[])
        last,=machine.finish()
        self.assertEqual(last.fault,'truncated_packet')
        self.assertEqual(last.bounds.end,len(packet)-1)
        self.assertEqual(machine.finish(),[])

    def test_false_magic_prefix_before_real_packet(self):
        machine=PacketMachine()
        noise,record=machine.feed(b'\xe8'+wire(b'done'))
        self.assertEqual(noise.bounds.bytes,1)
        self.assertEqual(record.bounds.start,1)
        self.assertEqual(record.payload,b'done')

    def test_bad_length_releases_following_frame(self):
        machine=PacketMachine(ceiling=40)
        invalid,good=machine.feed(MAGIC+pack('>H',8300)+wire(b'ok'))
        self.assertEqual(invalid.fault,'invalid_length')
        self.assertEqual(good.bounds.start,5)
        self.assertEqual(good.payload,b'ok')

    def test_invalid_base64_is_a_request_error(self):
        with self.assertRaisesRegex(ValueError,'piece 1'):
            trace({'pieces':['','?@']})

    def test_transport_report_keeps_full_received_extent(self):
        first=wire(b'ok')
        second=bytearray(wire(b'bad report'))
        second[-1]^=2
        third=wire(b'next')
        raw=b'noise'+first+second+third
        result=transport_report({'wire':b64encode(raw).decode(),'start':80,'read_size':1})
        self.assertEqual(result['span_bytes'],len(raw))
        self.assertEqual(result['damaged_bytes'],5+len(second))
        self.assertEqual(result['good_bytes'],len(first)+len(third))
        self.assertEqual(result['good_first'],85)
        self.assertEqual(result['good_last'],80+len(raw))
        self.assertEqual(result['defects']['checksum_mismatch']['bytes'],len(second))



from press_tally.packet_framing.service import transport_report
