import json
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import joblib
import pandas as pd
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest

from mlops_demo.pipeline import FEATURES

REQUESTS = Counter("mlops_http_requests", "HTTP requests", ["method", "route", "status"])
LATENCY = Histogram("mlops_http_request_duration_seconds", "HTTP request duration", ["route"])
MODEL_AUC = Gauge("mlops_model_roc_auc", "Model holdout ROC AUC")


class Handler(BaseHTTPRequestHandler):
    def handle_one_request(self):
        self.started_at = time.monotonic()
        super().handle_one_request()

    def respond(self, status, payload):
        route = self.path if self.path in {"/health", "/predict"} else "other"
        REQUESTS.labels(self.command, route, str(status)).inc()
        LATENCY.labels(route).observe(time.monotonic() - self.started_at)
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/metrics":
            body = generate_latest()
            self.send_response(200)
            self.send_header("Content-Type", CONTENT_TYPE_LATEST)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path == "/health":
            self.respond(200, {"status": "ok", "model": self.server.model_version})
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
    model_dir = Path(os.environ.get("ML_MODEL_DIR", "artifacts"))
    manifest = json.loads(next(model_dir.glob("metrics-*.json")).read_text())
    server.model = joblib.load(model_dir / manifest["model"])
    server.model_version = manifest["model"]
    MODEL_AUC.set(manifest["metrics"]["roc_auc"])
    server.serve_forever()
