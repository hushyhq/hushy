"""A small server on this Mac that speaks the OpenAI chat format, so that a dictation app can use the model as its cleanup step.

It listens on 127.0.0.1 only, and logs no words. A web page cannot use it: a request needs a JSON content type, which a
browser may not send to another site without asking first, and the answer to that question is no."""

import hashlib
import hmac
import json
import os
import pathlib
import secrets
import socketserver
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Callable

from .text import transcript_in

MAX_BYTES = 1_000_000
NAME = "hushy-clean"
HOSTS = {"127.0.0.1", "localhost"}


def secret_file() -> pathlib.Path:
    return pathlib.Path(os.environ.get("XDG_STATE_HOME") or pathlib.Path.home() / ".local/state") / "hushy-clean/secret"


def new_secret() -> bytes:
    """A secret that only this account can read. With it, the command knows that it is talking to this account's own server
    before it sends any words."""
    path = secret_file()
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    path.unlink(missing_ok=True)
    value = secrets.token_bytes(32)
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as file:
        file.write(value)
    return value


def proof(secret: bytes, challenge: str) -> str:
    return hmac.new(secret, challenge.encode(), hashlib.sha256).hexdigest()


def _shaped(text: str, body: dict) -> str:
    """An app may ask for JSON with one text field. Give it that field."""
    schema = ((body.get("response_format") or {}).get("json_schema") or {}).get("schema") or {}
    fields = [name for name, kind in (schema.get("properties") or {}).items() if (kind or {}).get("type") == "string"]
    return json.dumps({fields[0]: text}, ensure_ascii=False) if len(fields) == 1 else text


class LocalServer(ThreadingHTTPServer):
    daemon_threads = True

    def server_bind(self) -> None:
        """The standard server looks up this Mac's network name here, which can take seconds and is never used."""
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = "localhost", self.server_address[1]


def make_server(clean: Callable[[str], str], port: int, secret: bytes = b"") -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *_: object) -> None:
            """Nothing is logged: a path or an error could carry someone's words."""

        def _send(self, status: int, payload: bytes, kind: str = "application/json") -> None:
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def _json(self, status: int, value: dict) -> None:
            self._send(status, json.dumps(value, ensure_ascii=False).encode())

        def _refuse(self, status: int, message: str) -> None:
            self.close_connection = True
            self._json(status, {"error": {"message": message}})

        def _is_local(self) -> bool:
            return (self.headers.get("Host") or "").rsplit(":", 1)[0] in HOSTS

        def do_GET(self) -> None:
            if not self._is_local():
                return self._refuse(403, "This server answers only this Mac.")
            if self.path.rstrip("/") == "/v1/models":
                return self._json(200, {"object": "list", "data": [{"id": NAME, "object": "model", "owned_by": "hushy"}]})
            if secret and self.path.startswith("/proof/") and len(self.path) <= 80:
                return self._json(200, {"proof": proof(secret, self.path[7:])})
            self._refuse(404, "Not found")

        def do_POST(self) -> None:
            if not self._is_local():
                return self._refuse(403, "This server answers only this Mac.")
            if self.path.rstrip("/") != "/v1/chat/completions":
                return self._refuse(404, "Not found")
            if not (self.headers.get("Content-Type") or "").startswith("application/json"):
                return self._refuse(415, "Send JSON.")
            length = int(self.headers.get("Content-Length") or 0)
            if not 0 < length <= MAX_BYTES:
                return self._refuse(413, "Too long, or empty.")
            try:
                body = json.loads(self.rfile.read(length))
                transcript = transcript_in(body["messages"])
            except (ValueError, KeyError, TypeError, AttributeError):
                return self._refuse(400, "This is not a chat request.")
            text = _shaped(clean(transcript), body)
            head = {"id": f"clean-{time.time_ns()}", "created": int(time.time()), "model": NAME}
            if body.get("stream"):
                chunk = {**head, "object": "chat.completion.chunk",
                         "choices": [{"index": 0, "delta": {"role": "assistant", "content": text}, "finish_reason": "stop"}]}
                return self._send(200, f"data: {json.dumps(chunk, ensure_ascii=False)}\n\ndata: [DONE]\n\n".encode(), "text/event-stream")
            self._json(200, {**head, "object": "chat.completion", "choices": [
                {"index": 0, "message": {"role": "assistant", "content": text}, "finish_reason": "stop"}]})

    return LocalServer(("127.0.0.1", port), Handler)
