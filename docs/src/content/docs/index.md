---
title: Hushy
description: A voice layer for the Mac that runs on your own machine. Use it, build it, and learn to train the kind of model it runs on.
---

Hushy is a voice layer for the Mac. You talk, and the text you meant appears where your cursor is. It also takes notes
and meeting notes. Speech recognition and cleanup run on your Mac.

The app, its models and the way we trained them are open. This site covers all three.

## Pick where to start

| You want to | Start here |
|---|---|
| Use the app | [Using Hushy](/using/) covers the keys, the tones, and notes and meetings |
| Learn what training is, from zero | [Learn to train a model](/learn/), a free course. You train a real model on your Mac in 15 minutes |
| Train a larger model on a GPU | [Train a larger model](/train/overview/), on your own card or [a rented one](/train/modal/) |
| See how we trained ours | [How we trained Hushy's models](/models/), with the data, the scores and the mistakes |
| Understand the app | [How it works](/how-it-works/pipeline/) follows your voice from the microphone to the pasted text |
| Change the code | [Build from source](/build/from-source/), then [Contributing](/contributing/) |

## Get the app running

You need a Mac with Apple silicon, macOS 15 or later, and Xcode 26. The signed app is at
[tryhushy.com](https://tryhushy.com) if you do not want to build it.

```bash
git clone https://github.com/hushyhq/hushy.git
cd hushy
HUSHY_SERVICES=none scripts/build-app.sh --open
```

The first launch asks for Microphone and Accessibility access and downloads the speech model (about 610 MB, once).
Then double-tap fn, talk, and press Return to paste.

## Source, models and licences

- The source is at [github.com/hushyhq/hushy](https://github.com/hushyhq/hushy) under GPL-3.0-or-later.
- The models are at [huggingface.co/HushyHq](https://huggingface.co/HushyHq) under CC BY-NC 4.0, which allows
  non-commercial use only.
- The Hushy name and logo are not covered by those licences.
