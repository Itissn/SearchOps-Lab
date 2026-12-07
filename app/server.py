"""Small local-only teaching UI; access a cloud instance through SSM port forwarding."""
import json
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from app.catalogue import ALIAS, Engine, query_body

ENGINE = Engine(os.environ.get("OPENSEARCH_URL", "http://127.0.0.1:9200"))


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        start = time.perf_counter()
        url = urlsplit(self.path)
        if url.path == "/":
            body = (Path(__file__).parent / "index.html").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(body)
            return
        try:
            if url.path == "/api/health":
                result = ENGINE.call("GET", "/_cluster/health")
            elif url.path == "/api/search":
                params = parse_qs(url.query)
                body = query_body(params.get("q", [""])[0], params.get("category", [None])[0])
                response = ENGINE.call("POST", "/" + ALIAS + "/_search", body)
                result = {"total": response["hits"]["total"]["value"], "engine_ms": response["took"],
                          "results": [hit["_source"] for hit in response["hits"]["hits"]]}
            else:
                return self.reply(404, {"error": "Not found"})
            result["request_ms"] = round((time.perf_counter() - start) * 1000, 2)
            self.reply(200, result)
        except ValueError as error:
            self.reply(400, {"error": str(error)})
        except Exception:
            self.reply(503, {"error": "Search is not ready. Check the engine and publish a catalogue."})

    def reply(self, code, data):
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", int(os.environ.get("PORT", "8095"))), Handler).serve_forever()
