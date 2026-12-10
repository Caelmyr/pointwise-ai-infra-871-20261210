# Press Tally contracts

### Wire format

Every frame starts with `e8 50 54`, followed by a big-endian unsigned 16-bit payload length, UTF-8 JSON conforming to the press report fields, and CRC32 of the payload as a big-endian 32-bit unsigned integer. Payloads are between 2 and 8192 bytes. Offsets are absolute and half-open. One `wire` base64 string or a list of separately encoded `pieces` can be used. Optional `start` sets an initial raw offset. Adjust `read_size` to vary the local read boundaries.

Each report has `job`, `edition`, `bag`, `stock`, `sheet`, `side` (`front` or `back`), `seq`, `verdict` (`passed`, `returned`, `unknown`), and `note`. Bag authorization and plant desk rules are held in `manifest` and `stations` alongside the wire in a full proof request. The JSON object in `sample_data/press-s19-damaged.json` illustrates a transport fault.

### Receiving

`proof` takes `run`, `job`, `edition`, `bag`, `expected`, `request_id`, and the full source document as `source`. It issues the faces that pass inspection for the specified material and station. The accepted and held faces are visible in the persisted proof. `accept` takes `run`, `slip`, `sheet`, `side`, `clerk`, and `request_id`. Each physical face may be received once. An exact request replay returns its original receipt. `read-slip` and `receipt` require `run` and a `token`. Omit the token from `read-slip` to view the latest issued slip.

