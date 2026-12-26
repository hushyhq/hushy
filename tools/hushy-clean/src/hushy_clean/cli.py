"""hushy-clean "um so the the plan"    clean some words
pbpaste | hushy-clean                   clean what comes in
hushy-clean serve                       keep the model ready for a dictation app"""

import argparse
import hmac
import json
import platform
import secrets
import sys
import urllib.request

from .server import make_server, new_secret, proof, secret_file

PORT = 8765


def ask_server(transcript: str, port: int) -> str | None:
    """A running `hushy-clean serve` has the model in memory, so it answers at once. None when there is none, or when the
    program on that port cannot prove that it is ours: it gets no words then."""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    base, challenge = f"http://127.0.0.1:{port}", secrets.token_hex(16)
    try:
        secret = secret_file().read_bytes()
        with opener.open(f"{base}/proof/{challenge}", timeout=2) as response:
            if not hmac.compare_digest(json.load(response)["proof"], proof(secret, challenge)):
                return None
        body = json.dumps({"model": "hushy-clean", "messages": [{"role": "user", "content": f"<transcript>{transcript}</transcript>"}]})
        request = urllib.request.Request(f"{base}/v1/chat/completions", body.encode(), {"Content-Type": "application/json"})
        with opener.open(request, timeout=25) as response:
            return json.load(response)["choices"][0]["message"]["content"]
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        return None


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
        server = make_server(engine.clean, options.port, new_secret())
        print(f"hushy-clean: ready at http://127.0.0.1:{options.port}/v1 (model: hushy-clean). Press Control-C to stop.", file=sys.stderr)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            server.server_close()
        return

    if not options.words and sys.stdin.isatty():
        parser.print_help()
        return
    transcript = " ".join(options.words) if options.words else sys.stdin.read()
    if not transcript.strip():
        return
    text = ask_server(transcript, options.port)
    print(text if text is not None else load_engine().clean(transcript.strip()))


if __name__ == "__main__":
    main()
