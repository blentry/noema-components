"""Minimal local HTTP adapter that resolves the active installed package per request."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import importlib
import importlib.metadata
import json
from pathlib import Path
import sys


class Handler(BaseHTTPRequestHandler):
    def _active(self):
        target = (Path(self.server.service_root) / "current").resolve(strict=True)
        sys.path.insert(0, str(target))
        sys.modules.pop("field_roman", None)
        importlib.invalidate_caches()
        module = importlib.import_module("field_roman")
        version = next(
            distribution.version
            for distribution in importlib.metadata.distributions(path=[str(target)])
            if distribution.metadata.get("Name", "").lower().replace("_", "-") == "field-roman"
        )
        return target, module, version

    def _send(self, code, payload):
        body = json.dumps(payload, separators=(",", ":")).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path != "/health":
            return self._send(404, {"error": "not found"})
        _, _, version = self._active()
        self._send(200, {"status": "ok", "version": version})

    def do_POST(self):
        if self.path not in ("/encode", "/decode"):
            return self._send(404, {"error": "not found"})
        try:
            target, module, version = self._active()
            request = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
            if self.path == "/encode":
                value = module.encode(request["number"])
                self._send(200, {"version": version, "number": request["number"], "roman": value})
                return
            if not hasattr(module, "decode"):
                return self._send(404, {"error": "decode requires package version 2.0.0", "version": version})
            number = module.decode(request["roman"])
            self._send(200, {"version": version, "roman": request["roman"], "number": number})
        except (ValueError, KeyError, TypeError, json.JSONDecodeError):
            self._send(400, {"error": "invalid request"})

    def log_message(self, format_string, *args):
        pass


def main():
    port = int(sys.argv[1])
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.service_root = Path(sys.argv[2]).resolve()
    server.serve_forever()


if __name__ == "__main__":
    main()
