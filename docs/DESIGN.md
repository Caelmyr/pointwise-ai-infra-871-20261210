# Press Tally design

Generate a press handoff slip from a binary inspection report and record which physical faces the press received.

| Component | Responsibility | Product action | Core file |
|---|---|---|---|
| `packet_framing` | Locate packets and defects in the transport byte stream | `scan` | `machine.py` |
| `press_reports` | Read report scope, face identity and condition | `scan` | `interpret.py` |
| `stock_dockets` | Paper bag authorization | `stock` | `authorization.py` |
| `face_tally` | Physical face reconciliation | `faces` | `tally.py` |
| `plant_desks` | Print plant desk rules | `stations` | `receiving.py` |
| `handoff_book` | Store issued handoffs and physical-face receipts | `read-slip` | `receiving_book.py` |
| `shift_board` | Inspect a transport and accept a set of authorized faces | `proof` | `board.py` |
| `shift_board` | Issue a handoff across located transport gaps with repair evidence | `correct` | `board.py` |

Input validation and analysis run before durable state transitions. CLI and HTTP
use the same application methods. SQLite protects updates from concurrent desk
processes. `demo` exercises persisted results in normal order and `bench`
measures the analysis separately from process startup and disk writes.

`correct` shares the `proof` pipeline but tolerates located transport gaps: the
framing machine still bounds every defect, and an opt-in peek lets the desk match
a damaged frame's decodable payload against a valid report's stable identity
(`job`, `edition`, `bag`, `stock`, `sheet`, `side`, `seq`). The match is recorded
on the slip as `repairs`; unmatched gaps stay open under `gaps`. Payloads are
consulted one frame at a time and never accumulated, so parsing memory stays
bounded. The correction slip joins the same revision chain as any proof: the
request id makes replays idempotent, superseded slips stop receiving, and the
physical-face key keeps any face from being received twice.

