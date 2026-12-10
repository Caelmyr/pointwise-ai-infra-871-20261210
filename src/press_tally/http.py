import json
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from .encoding import canonical, object_value

MAX_INPUT = 8 * 1024 * 1024


def dispatch(app, method, route, payload=None):
    if method == "GET" and route == "/healthz":
        return HTTPStatus.OK, {"status": "ok", "service": app.name}
    if method == "GET" and route == "/routes":
        return HTTPStatus.OK, {"post": sorted(app.actions)}
    action = route.removeprefix("/api/")
    if route == action or action not in app.actions:
        return HTTPStatus.NOT_FOUND, {"error": "unknown route"}
    if method != "POST":
        return HTTPStatus.METHOD_NOT_ALLOWED, {"error": "use POST"}
    try:
        return HTTPStatus.OK, app.call(action, object_value(payload, "request"))
    except (ValueError, TypeError, KeyError) as exc:
        return HTTPStatus.BAD_REQUEST, {"error": str(exc)}
    except LookupError as exc:
        return HTTPStatus.NOT_FOUND, {"error": str(exc)}
    except RuntimeError as exc:
        return HTTPStatus.CONFLICT, {"error": str(exc)}


def serve(app, host, port):
    class Handler(BaseHTTPRequestHandler):
        def respond(self, status, payload):
            raw = canonical(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):
            status, value = dispatch(app, "GET", urlsplit(self.path).path)
            self.respond(status, value)

        def do_POST(self):
            try:
                size = int(self.headers.get("Content-Length", "-1"))
                if size < 0 or size > MAX_INPUT:
                    self.respond(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"error": "invalid body length"})
                    return
                data = json.loads(self.rfile.read(size))
            except (ValueError, UnicodeError):
                self.respond(HTTPStatus.BAD_REQUEST, {"error": "invalid JSON"})
                return
            status, value = dispatch(app, "POST", urlsplit(self.path).path, data)
            self.respond(status, value)

    with ThreadingHTTPServer((host, port), Handler) as server:
        server.serve_forever()
