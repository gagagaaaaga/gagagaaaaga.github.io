"""The page you use in your browser. It is served by your own PC, to your own PC only."""
from __future__ import annotations

import json
import threading
import traceback
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable

from . import report
from .llm import Claude, LLMError

PAGE = (Path(__file__).parent / "page.html").read_text(encoding="utf-8").replace("/*REPORT_CSS*/", report.CSS)
MAX_QUESTION = 1000


class Job:
    """The question being worked on. One at a time, because each uses a good share of your Claude plan."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.state = {"running": False, "question": "", "log": [], "html": "", "error": ""}

    def start(self, question: str, connect: Callable[[], Claude]) -> bool:
        with self.lock:
            if self.state["running"]:
                return False
            self.state = {"running": True, "question": question, "log": [], "html": "", "error": ""}
        threading.Thread(target=self.work, args=(question, connect, self.state), daemon=True).start()
        return True

    @staticmethod
    def work(question: str, connect: Callable[[], Claude], state: dict) -> None:
        from .__main__ import research
        try:
            _, state["html"] = research(question, connect(), state["log"].append)
        except LLMError as error:
            state["error"] = str(error)
        except Exception as error:
            traceback.print_exc()
            state["error"] = f"Something went wrong ({type(error).__name__}). The details are in the black window."
        finally:
            state["running"] = False


def make_server(connect: Callable[[], Claude], port: int) -> ThreadingHTTPServer:
    job = Job()

    class Handler(BaseHTTPRequestHandler):
        def reply(self, status: int, body: str, kind: str = "application/json") -> None:
            data = body.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", f"{kind}; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Frame-Options", "DENY")
            self.end_headers()
            self.wfile.write(data)

        def is_local(self) -> bool:
            """Only answer pages opened from this PC's own address, so other websites can't use the buddy."""
            port_in_use = self.server.server_address[1]
            hosts = {f"127.0.0.1:{port_in_use}", f"localhost:{port_in_use}"}
            origin = self.headers.get("Origin")
            return self.headers.get("Host") in hosts and (origin is None or origin.removeprefix("http://") in hosts)

        def do_GET(self) -> None:
            if not self.is_local():
                self.reply(403, "{}")
            elif self.path == "/":
                self.reply(200, PAGE, "text/html")
            elif self.path == "/status":
                self.reply(200, json.dumps(job.state))
            else:
                self.reply(404, "{}")

        def do_POST(self) -> None:
            if not self.is_local() or self.headers.get("Content-Type") != "application/json":
                return self.reply(403, "{}")
            try:
                size = min(int(self.headers.get("Content-Length", 0)), 20_000)
                question = str(json.loads(self.rfile.read(size))["question"]).strip()
            except (ValueError, KeyError, TypeError):
                return self.reply(400, json.dumps({"error": "That question couldn't be read."}))
            if self.path != "/ask":
                return self.reply(404, "{}")
            if not 5 <= len(question) <= MAX_QUESTION:
                return self.reply(400, json.dumps({"error": f"Write a question of 5 to {MAX_QUESTION} characters."}))
            if not job.start(question, connect):
                return self.reply(409, json.dumps({"error": "Still working on the last question."}))
            self.reply(202, "{}")

        def log_message(self, *_) -> None:
            pass

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def run(connect: Callable[[], Claude], port: int, open_browser: bool) -> None:
    try:
        server = make_server(connect, port)
    except OSError:
        raise LLMError(f"Port {port} is already in use. The buddy may already be open at http://127.0.0.1:{port}") from None
    address = f"http://127.0.0.1:{port}"
    print(f"Research buddy is open at {address}\nKeep this window open while you use it. Close it to stop.")
    if open_browser:
        webbrowser.open(address)
    server.serve_forever()
