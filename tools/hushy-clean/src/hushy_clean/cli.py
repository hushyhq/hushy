"""hushy-clean "um so the the plan"    clean some words
pbpaste | hushy-clean                   clean what comes in
hushy-clean serve                       keep the model ready for a dictation app"""

import argparse
import http.client
import json
import os
import platform
import socket
import sys
import threading

from .server import make_private_server, make_server, private_socket

PORT = 8765


class PrivateConnection(http.client.HTTPConnection):
    def connect(self) -> None:
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout)
        self.sock.connect(str(private_socket()))


def ask_server(transcript: str) -> str | None:
    """A running `hushy-clean serve` has the model in memory, so it answers at once. None when there is none."""
    connection = PrivateConnection("localhost", timeout=25)
    body = json.dumps({"messages": [{"role": "user", "content": f"<transcript>{transcript}</transcript>"}]})
    try:
        connection.request("POST", "/v1/chat/completions", body.encode(), {"Content-Type": "application/json"})
        return json.load(connection.getresponse())["choices"][0]["message"]["content"]
    except (OSError, http.client.HTTPException, ValueError, KeyError, IndexError, TypeError):
        return None
    finally:
        connection.close()


def load_engine():
    if (platform.system(), platform.machine()) != ("Darwin", "arm64") and platform.system() != "Linux":
        sys.exit("hushy-clean needs a Mac with Apple silicon.")
    print("hushy-clean: loading the model (the first time downloads about 1 GB)", file=sys.stderr)
    from .engine import Engine

    return Engine()


def main(arguments: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="hushy-clean", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("words", nargs="*", help="the transcript, or `serve`")
    parser.add_argument("--port", type=int, default=PORT)
    options = parser.parse_args(arguments)

    if options.words == ["serve"]:
        engine = load_engine()
        server = make_server(engine.clean, options.port)
        private = make_private_server(engine.clean)
        threading.Thread(target=private.serve_forever, daemon=True).start()
        print(f"hushy-clean: ready at http://127.0.0.1:{options.port}/v1 (model: hushy-clean). Press Control-C to stop.", file=sys.stderr)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            server.server_close()
            private_socket().unlink(missing_ok=True)
        return

    if not options.words and sys.stdin.isatty():
        parser.print_help()
        return
    transcript = " ".join(options.words) if options.words else sys.stdin.read()
    if not transcript.strip():
        return
    text = ask_server(transcript)
    if text is not None:
        print(text)
        return
    print(load_engine().clean(transcript.strip()), flush=True)
    leave()


def leave() -> None:
    """Ends at once. MLX can crash while Python takes it apart, and an app that called us would then throw a good answer away."""
    sys.stderr.flush()
    os._exit(0)


if __name__ == "__main__":
    main()
