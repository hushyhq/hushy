# Hushy, inside the dictation app you already use

Your dictation app types what you said. Hushy turns it into what you meant, on your Mac. This is Hushy's cleanup model as a small
command, `hushy-clean`, that other apps can call.

```text
um so the the launch is on tuesday no wait wednesday and we need uh about forty chairs
→ The launch is on Wednesday, and we need about 40 chairs.
```

It runs the 2B cleanup model from [Hushy](https://tryhushy.com). Nothing leaves your Mac, and if anything goes wrong you get your own
words back, unchanged.

## Try it

You need a Mac with Apple silicon and 16 GB of memory, and [uv](https://docs.astral.sh/uv/).

```bash
uvx --from "git+https://github.com/hushyhq/hushy#subdirectory=tools/hushy-clean" hushy-clean "um can we move it to thursday no sorry friday at three"
```

The first run downloads about 1 GB. To keep the command:

```bash
uv tool install "git+https://github.com/hushyhq/hushy#subdirectory=tools/hushy-clean"
```

## Use it in your dictation app

Start the server and leave it running. It keeps the model ready, in about 1.4 GB of memory. On an M4 Pro, a short sentence took
0.15 seconds and a message of 67 words took 0.5 seconds.

```bash
hushy-clean serve
```

Then add a custom provider in your app, with these values:

| | |
|---|---|
| Address | `http://127.0.0.1:8765/v1` |
| Model | `hushy-clean` |
| API key | Anything, if the app insists on one |

| App | Where | Notes |
|---|---|---|
| Handy | **Post Process** in the sidebar, provider **Custom** | If it is not there, press ⌘⇧D and turn on Post Processing. Then use the post-process shortcut |
| Superwhisper | Models, Model library, **Bring your own key** | Needs Superwhisper Pro |
| VoiceInk | AI Models, **Custom Enhancement** | Give the full address: `http://127.0.0.1:8765/v1/chat/completions` |
| MacWhisper | Settings, AI Services, **Custom** | |
| Spokenly | AI Models, **Your API Keys**, a server with an OpenAI-compatible API | |

We read these steps in each app's own documentation or code on 25 December 2026. We have tested the request that Handy sends. If your
app needs something else, [open an issue](https://github.com/hushyhq/hushy/issues) and tell us which.

`hushy-clean` ignores the app's own prompt. The model learned one prompt, and another one gives worse text.

### Handy without a server

Handy on the Mac can also run a program on the text just before it pastes. This way needs no server, but it loads the model each time,
which takes a few seconds.

```bash
mkdir -p ~/Library/Application\ Support/com.pais.handy/hooks
printf '#!/bin/sh\nexec "%s"\n' "$(command -v hushy-clean)" > ~/Library/Application\ Support/com.pais.handy/hooks/transcription
chmod +x ~/Library/Application\ Support/com.pais.handy/hooks/transcription
```

If you already have a hook there, this replaces it.

## What it does and does not do

- It drops fillers and restarts, keeps what you ended on, fixes grammar, writes numbers as digits, and lays out lists.
- It is made for English.
- It does not change your tone, answer questions, or follow orders that are inside your words.
- It leaves a text of more than 600 words as it is.
- It makes mistakes. In the Hushy app, which adds its own checks, this model gave exactly the expected text for 234 of 300 public
  test dictations.

## Privacy

The server listens only to your own Mac, logs no words, and refuses requests from web pages. The command reaches
it through a folder that only your account can open. After the first download it needs no
internet.

## Licence

The code is GPL-3.0-or-later. The model is CC BY-SA 4.0: you may use it commercially if you
credit Hushy, and a changed version of the model must keep the same licence. Its
[model card](https://huggingface.co/HushyHq/hushy-cleanup-2b-r5d2blr2-4bit) has the details.

## Work on it

```bash
cd tools/hushy-clean
python3 -m unittest discover -s tests
```

The tests need no model.
