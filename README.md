# Hushy

Hushy is a voice layer for the Mac. You talk and clean text appears where your cursor is. It also
takes notes and meeting notes. Speech recognition and text cleanup run on your Mac.

Documentation is at [docs.tryhushy.com](https://docs.tryhushy.com). It covers using the app, how
it works, how to train your own models, and how to measure accuracy.

## What it does

- **Dictation.** Double-tap fn, talk, press Return. Hushy pastes the text you meant, with fillers,
  restarts and corrections resolved.
- **Tones.** Refined (the default), Professional, Casual, or As spoken to keep every word.
- **Notes and meetings.** Record a note or a call and get a summary with action items. In a build
  from source they are on in debug builds and in `scripts/build-app.sh --meetings-preview` builds.

## Install

Download the signed app from [tryhushy.com](https://tryhushy.com). Hushy is free.

## Build from source

You need an Apple Silicon Mac with macOS 15 or later, and Xcode 26.

```bash
git clone https://github.com/hushyhq/hushy.git
cd hushy
swift build
swift test
HUSHY_SERVICES=none scripts/build-app.sh --open
```

The first launch asks for Microphone and Accessibility access and downloads the speech model
(about 610 MB, once). A build from source has no account and sends nothing to the maintainers.
[BUILDING.md](BUILDING.md) has the details, including what each build setting does.

## How we trained our model, and what you can learn from it

We trained more than 60 models to get to the ones Hushy runs, and most of them failed. The docs tell what happened, with
the data, the scores and the logs, and explain each idea from the beginning.

- [How we trained Hushy's models](https://docs.tryhushy.com/models/) is the story, mistakes included.
- [What our runs can teach you](https://docs.tryhushy.com/learn/) starts from zero: what a model is, how it learns,
  fine-tuning, LoRA, reading results, and making models small and fast.
- [Train your first model](https://docs.tryhushy.com/learn/first-model/) runs on your own Mac, with public data and no API
  key. A 0.6B model goes from 40 to 318 right answers out of 500 after about three minutes of training.
- [Train a larger one](https://docs.tryhushy.com/train/overview/) has two full recipes with public data, on your own GPU
  or on [a rented one](https://docs.tryhushy.com/train/modal/) with the kit in [training/modal/](training/modal/).

## Model weights

Hushy's own language models are on Hugging Face under CC BY-NC 4.0, which allows non-commercial use only.

- [HushyHq/hushy-cleanup-4b-r10d-6bit](https://huggingface.co/HushyHq/hushy-cleanup-4b-r10d-6bit) is the 4B cleanup model. Hushy
  uses it on Macs with 24 GB of memory or more and a Pro, Max, or Ultra chip.
- [HushyHq/hushy-cleanup-2b-r5d2blr2-4bit](https://huggingface.co/HushyHq/hushy-cleanup-2b-r5d2blr2-4bit) is the 2B cleanup
  model. Hushy uses it on other Macs with 16 GB or more.
- [HushyHq/hushy-meeting-extract-v1c](https://huggingface.co/HushyHq/hushy-meeting-extract-v1c) is a LoRA adapter for the 4B
  model. It lists the decisions and actions in a meeting.

Part of their training data is research-only, GPL-licensed, or has no stated licence. Read the
licence section of each model card before you use the weights.

[How we trained our models](https://docs.tryhushy.com/models/) explains the data, the recipe, and
the results. [training/README.md](training/README.md) covers the public recipe.

## Contribute

Read [CONTRIBUTING.md](CONTRIBUTING.md). In short, open an issue for anything large, keep a pull
request to one change, and say what you ran. Your first pull request asks you to sign the
contributor licence agreement ([CLA.md](CLA.md)) through CLA Assistant. Everyone is expected to
follow the [code of conduct](CODE_OF_CONDUCT.md). Report security problems privately, as
[SECURITY.md](SECURITY.md) describes.

## Licence

Hushy is free software under the GNU General Public License, version 3 or any later version
([LICENSE](LICENSE)). Third-party notices are in [NOTICE](NOTICE). The model weights on Hugging
Face are not covered by the GPL. They are under CC BY-NC 4.0, as their model cards state.

The Hushy name and logo are not covered by that licence. If you distribute a build, give it another
name and icon. [TRADEMARKS.md](TRADEMARKS.md) has the rules.
