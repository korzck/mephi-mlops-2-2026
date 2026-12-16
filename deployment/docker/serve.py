import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import joblib
import pandas as pd

from mlops_demo.pipeline import FEATURES


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, payload):
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health":
            self.respond(200, {"status": "ok"})
        else:
            self.respond(404, {"error": "not found"})

    def do_POST(self):
        if self.path != "/predict":
            self.respond(404, {"error": "not found"})
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            if not 0 < length <= 16384:
                raise ValueError("invalid body length")
            row = json.loads(self.rfile.read(length))
            if not isinstance(row, dict) or set(row) != set(FEATURES):
                raise ValueError("invalid features")
            score = self.server.model.predict_proba(pd.DataFrame([row], columns=FEATURES))[0, 1]
        except (ValueError, TypeError):
            self.respond(400, {"error": "invalid input"})
            return
        self.respond(200, {"probability": float(score)})


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", 8000), Handler)
    manifest = json.loads(next(Path("artifacts").glob("metrics-*.json")).read_text())
    server.model = joblib.load(Path("artifacts") / manifest["model"])
    server.serve_forever()
