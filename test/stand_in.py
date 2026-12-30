"""Answers in place of automatio.ai."""

import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class StandIn(ThreadingHTTPServer):
    """`answers` are given in turn as (status, body). Without them a task runs `run_seconds` and is then done."""

    def __init__(self, *answers, port=0, run_seconds=0.0, result="OBS Studio 33"):
        self.answers = list(answers)
        self.calls = []
        self.started = time.monotonic()
        self.run_seconds = run_seconds
        self.result = result
        super().__init__(("127.0.0.1", port), Handler)

    @property
    def url(self):
        return f"http://127.0.0.1:{self.server_address[1]}"


class Handler(BaseHTTPRequestHandler):
    def handle_call(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or "null")
        self.server.calls.append((self.command, self.path, self.headers["Authorization"], body))
        if self.server.answers:
            status, answer = self.server.answers.pop(0)
        else:
            if body:
                self.server.started = time.monotonic()
            is_done = not body and time.monotonic() - self.server.started > self.server.run_seconds
            status = 200
            answer = {"jobId": "job-1", "status": "completed" if is_done else "running", "result": self.server.result if is_done else None}
        data = json.dumps(answer).encode()
        self.send_response(status)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    do_GET = do_POST = handle_call  # noqa: N815

    def log_message(self, *_):
        pass


if __name__ == "__main__":
    StandIn(port=8765, run_seconds=6, result="OBS Studio 33.1, released 29 December (test answer)").serve_forever()
