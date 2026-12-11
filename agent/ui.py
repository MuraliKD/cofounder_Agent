"""Read-only live dashboard for the demo: python -m agent.ui  ->  http://localhost:8765
Reads only data/run_log.jsonl (append-only step log), so it can never disturb the agent."""
import http.server
import json

from .config import RUN_LOG, ROOT

PAGE = (ROOT / "agent" / "ui.html").read_bytes()


class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith("/api"):
            rows = []
            if RUN_LOG.exists():
                for line in RUN_LOG.read_text().splitlines():
                    try:
                        rows.append(json.loads(line))
                    except ValueError:
                        pass
            body, ctype = json.dumps(rows).encode(), "application/json"
        else:
            body, ctype = PAGE, "text/html; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    print("dashboard: http://localhost:8765", flush=True)
    http.server.ThreadingHTTPServer(("127.0.0.1", 8765), H).serve_forever()
