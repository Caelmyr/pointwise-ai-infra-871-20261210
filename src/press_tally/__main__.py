import argparse
import json
import os
import sys
from pathlib import Path

from .encoding import load
from .shift_board.service import Application, replay, benchmark
from .http import serve

SAMPLE = Path(__file__).resolve().parents[2] / "sample_data" / 'press-s19.json'


def parser_for(app_type):
    parser = argparse.ArgumentParser(description=app_type.name)
    parser.add_argument("--db", default=os.environ.get("APP_DB", "var/desk.sqlite3"))
    actions = parser.add_subparsers(dest="command", required=True)
    for action in app_type.actions:
        command = actions.add_parser(action, help=app_type.actions[action])
        command.add_argument("request", type=Path, help="JSON request file")
    for name in ("demo", "bench", "fuzz"):
        command = actions.add_parser(name)
        command.add_argument("--sample", type=Path, default=SAMPLE)
        if name == "bench":
            command.add_argument("--size", type=int, default=120)
        if name == "fuzz":
            command.add_argument("--rounds", type=int, default=30)
            command.add_argument("--seed", type=int, default=38)
    server = actions.add_parser("serve")
    server.add_argument("--host", default="127.0.0.1")
    server.add_argument("--port", type=int, default=8080)
    return parser


def main(argv=None):
    args = parser_for(Application).parse_args(argv)
    try:
        if args.command == "bench":
            output = benchmark(load(args.sample), args.size)
        elif args.command == "fuzz":
            output = replay(load(args.sample), args.seed, args.rounds)
        else:
            application = Application(args.db)
            if args.command == "serve":
                serve(application, args.host, args.port)
                return 0
            if args.command == "demo":
                output = application.demo(load(args.sample))
            else:
                output = application.call(args.command, load(args.request))
        print(json.dumps(output, indent=2, ensure_ascii=False, allow_nan=False))
        return 0
    except (OSError, ValueError, TypeError, LookupError, RuntimeError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
