from struct import unpack_from
from zlib import crc32

from ..encoding import integer
from .contracts import (MAGIC,HEADER_LENGTH,CHECKSUM_LENGTH,MIN_PAYLOAD,MAX_PAYLOAD,Packet,Range,Progress)


class PacketMachine:
    def __init__(self,*,start=0,ceiling=MAX_PAYLOAD,peek=False):
        self.start = integer(start,'start',0)
        self.position = self.start
        self.ceiling = integer(ceiling,'payload limit',MIN_PAYLOAD,MAX_PAYLOAD)
        self.peek = peek
        self.buffer = bytearray()
        self.noise_start = None
        self.discarded = 0
        self.closed = False

    def progress(self):
        return Progress(self.position-self.start,len(self.buffer),self.discarded,self.closed)

    def feed(self,data):
        if self.closed:
            raise ValueError('press packet source is closed')
        if not isinstance(data,bytes):
            raise ValueError('press packet input must be bytes')
        frames = []
        for value in data:
            self.buffer.append(value)
            self.position += 1
            self.consume(frames)
        return frames

    def discard_noise(self,start,quantity):
        if self.noise_start is None:
            self.noise_start = start
        self.discarded += quantity

    def issue_noise(self,frames,end):
        if self.noise_start is not None:
            frames.append(Packet(Range(self.noise_start,end),None,'unexpected_bytes'))
            self.noise_start = None

    def consume(self,frames):
        begin = self.position - len(self.buffer)
        while self.buffer and not self.buffer.startswith(MAGIC):
            if MAGIC.startswith(self.buffer):
                return
            self.discard_noise(begin,1)
            begin += 1
            del self.buffer[0]
        if len(self.buffer) < HEADER_LENGTH:
            return
        self.issue_noise(frames,begin)
        length = unpack_from('>H',self.buffer,len(MAGIC))[0]
        if not MIN_PAYLOAD <= length <= self.ceiling:
            last = begin + HEADER_LENGTH
            frames.append(Packet(Range(begin,last),None,'invalid_length'))
            del self.buffer[:HEADER_LENGTH]
            return
        total = HEADER_LENGTH + length + CHECKSUM_LENGTH
        if len(self.buffer) < total:
            return
        payload = bytes(self.buffer[HEADER_LENGTH:HEADER_LENGTH+length])
        expected = unpack_from('>I',self.buffer,HEADER_LENGTH+length)[0]
        bounds = Range(begin,begin+total)
        if crc32(payload)==expected:
            frame = Packet(bounds,payload)
        else:
            frame = Packet(bounds,payload if self.peek else None,'checksum_mismatch')
        del self.buffer[:total]
        frames.append(frame)

    def finish(self):
        if self.closed:
            return []
        self.closed = True
        history = []
        start = self.position - len(self.buffer)
        self.issue_noise(history,start)
        if self.buffer:
            history.append(Packet(Range(start,self.position),None,'truncated_packet'))
            self.buffer.clear()
        return history
