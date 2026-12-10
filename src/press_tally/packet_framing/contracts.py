from dataclasses import dataclass

MAGIC = b'\xe8PT'
HEADER_LENGTH = len(MAGIC) + 2
CHECKSUM_LENGTH = 4
MIN_PAYLOAD = 2
MAX_PAYLOAD = 8192


@dataclass(frozen=True)
class Range:
    start: int
    end: int

    @property
    def bytes(self):
        return self.end - self.start

    def fields(self):
        return {'start':self.start,'end':self.end}


@dataclass(frozen=True)
class Packet:
    bounds: Range
    payload: bytes | None
    fault: str | None = None

    def fields(self):
        return {'range':self.bounds.fields(),'size':self.bounds.bytes,'fault':self.fault,
                'payload_size':len(self.payload) if self.payload is not None else None}


@dataclass(frozen=True)
class Progress:
    received: int
    buffer_bytes: int
    discarded: int
    closed: bool

    def fields(self):
        return {'received':self.received,'buffer_bytes':self.buffer_bytes,
                'discarded':self.discarded,'closed':self.closed}
