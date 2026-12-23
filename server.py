"""Local-only UI for the disposable lab. Run python server.py and open the printed URL."""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from lab import HERE, Lab


class Site(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, code, body, kind="application/json"):
        raw = (
            body
            if isinstance(body, bytes)
            else json.dumps(body, ensure_ascii=False).encode()
        )
        self.send_response(code)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'",
        )
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def state(self):
        lab = self.server.lab
        self.reply(
            200,
            {
                "stage": lab.stage,
                "live": lab.snapshot(),
                "past": lab.snapshot(True) if hasattr(lab, "past") else None,
            },
        )

    def do_GET(self):
        if self.headers.get("Host") != self.server.addr:
            return self.reply(403, {})
        if self.path == "/":
            return self.reply(200, (HERE / "index.html").read_bytes(), "text/html")
        if self.path == "/state":
            with self.server.lock:
                return self.state()
        self.reply(404, {})

    def do_POST(self):
        lab = self.server.lab
        if (
            self.headers.get("Host") != self.server.addr
            or self.headers.get("Origin") != "http://" + self.server.addr
            or self.headers.get_content_type() != "application/json"
        ):
            return self.reply(403, {})
        try:
            length = int(self.headers.get("Content-Length", 0))
        except ValueError:
            return self.reply(400, {"error": "Invalid request length"})
        if not 0 <= length <= 2048:
            return self.reply(413, {})
        try:
            payload = json.loads(self.rfile.read(length) or b"{}")
        except ValueError:
            return self.reply(400, {"error": "Invalid JSON"})
        with self.server.lock:
            try:
                if not isinstance(payload, dict):
                    return self.reply(400, {"error": "Expected a JSON object"})
                if self.path == "/finish":
                    lab.finish_task(payload.get("note", ""))
                elif self.path == "/incident":
                    lab.incident()
                elif self.path == "/recover":
                    lab.recover()
                elif self.path == "/merge":
                    if getattr(self.server, "checking", False):
                        return self.reply(409, {"error": "control_running"})
                    lab.merge()
                else:
                    return self.reply(404, {})
                self.state()
            except ValueError as exc:
                self.reply(409, {"error": str(exc)})
            except Exception:
                self.reply(500, {"error": "Lab interrupted. See local log."})
                raise


def open_site(lab):
    h = ThreadingHTTPServer(("127.0.0.1", 0), Site)
    h.lab = lab
    h.lock = threading.Lock()
    h.addr = "127.0.0.1:" + str(h.server_port)
    return h


if __name__ == "__main__":
    with Lab() as lab, open_site(lab) as s:
        print("http://" + s.addr, flush=True)
        try:
            s.serve_forever()
        except KeyboardInterrupt:
            pass
