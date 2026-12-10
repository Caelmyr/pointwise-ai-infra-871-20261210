# Press Tally

Requires Python 3.11 and its standard library. From the project root:

```sh
PYTHONPATH=src python3 -m unittest discover -s tests -v
PYTHONPATH=src python3 -m press_tally --db /tmp/press_tally-demo.sqlite3 demo
PYTHONPATH=src python3 -m press_tally bench --size 120
PYTHONPATH=src python3 -m press_tally fuzz --seed 7 --rounds 30
```

Generate a press handoff slip from a binary inspection report and record which physical faces the press received.

## Press handoff

Run `scan sample_data/press-s19.json` to review original physical face reports and transport faults. Use `proof` to file a release, `accept` to record a single received face, then `read-slip`, `receipt` and `status` to audit the handoff. `trace`, `report-face`, `stock`, `faces`, and `stations` inspect the individual checks.

When a transport is interrupted and its reports are replayed in segments, `correct` signs off a correction handoff across the located gaps; `sample_data/press-s19-correction.json` shows the S19 correction scenario.


The command argument is a JSON request file. HTTP accepts the corresponding body at
`POST /api/<command>`. `/healthz` and `/routes` are discovery endpoints. Launch
with `PYTHONPATH=src python3 -m press_tally serve`. Choose a different `--db` to run an
independent desk. See [input and output contracts](docs/SPEC.md) and
[system design](docs/DESIGN.md).

## Optional container

Run `docker compose up --build` and connect to port 18575.
