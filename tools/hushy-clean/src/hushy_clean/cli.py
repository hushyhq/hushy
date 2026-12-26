"""hushy-clean "um so the the plan"    clean some words
pbpaste | hushy-clean                   clean what comes in
hushy-clean serve                       keep the model ready for a dictation app"""

import argparse
import json
import platform
import sys
import urllib.request

PORT = 8765


def ask_server(transcript: str, port: int) -> str | None:
    """A running `hushy-clean serve` has the model in memory, so it answers at once. None when there is none."""
    body = json.dumps({"model": "hushy-clean", "messages": [{"role": "user", "content": f"<transcript>{transcript}</transcript>"}]})
    request = urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions", body.encode(), {"Content-Type": "application/json"})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(request, timeout=25) as response:
            answer = json.load(response)
        return answer["choices"][0]["message"]["content"] if answer.get("model") == "hushy-clean" else None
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
        from .server import make_server

        engine = load_engine()
        server = make_server(engine.clean, options.port)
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
