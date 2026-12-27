# Hushy

**Say it messy. Get what you meant.** Free, open-source dictation for the Mac.

Double-tap fn, talk, press Return. Hushy leaves out the ums and restarts, keeps only what you ended on, and pastes the text in any
app. Speech recognition and cleanup both run on your Mac, so nothing that you say leaves it.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset=".github/assets/before-after-dark.svg">
  <img src=".github/assets/before-after-light.svg" alt="You say: um so the the launch is on tuesday no wait wednesday and we need uh about forty chairs. Hushy writes: The launch is on Wednesday, and we need about 40 chairs." width="880">
</picture>

These are real answers from the model that ships. It does not always get it right: on a public test of 300 dictations, 232 came out
exactly as expected.

## Get it

**The app.** Download it from [tryhushy.com](https://tryhushy.com). You need a Mac with Apple silicon and macOS 15 or later.

**Hushy inside your own dictation app.** Already use Handy, Superwhisper, VoiceInk, MacWhisper or Spokenly? Keep it, and
[let Hushy clean up the text](tools/hushy-clean/), on your Mac.

## Why another dictation app

| | Hushy | Google Eloquent | Handy | Wispr Flow |
|---|---|---|---|---|
| Free without a word limit | Yes | Yes | Yes | No |
| Open source | Yes | No | Yes | No |
| Works offline | Yes | Yes | Yes | No |
| Cleans up restarts and corrections | Yes, on by default | Yes | With a model that you set up | Yes |
| Shows how its model was trained | Yes | No | It uses other people's models | No |
| Windows | No | No | Yes, and Linux | Yes |

Checked on 25 December 2026. If something here is wrong or out of date, open an issue and we will fix it.

If you need Windows or Linux, or want many speech models, use [Handy](https://github.com/cjpais/Handy). It is very good.

## How we trained our model, and what you can learn from it

We trained more than 60 models to get to the ones Hushy runs, and most of them failed. The docs tell what happened, with
the data, the scores and [the logs of 74 runs](training/runs/), and explain each idea from the beginning.

- [How we trained Hushy's models](https://docs.tryhushy.com/models/) is the story, mistakes included.
- [What our runs can teach you](https://docs.tryhushy.com/learn/) starts from zero: what a model is, how it learns,
  fine-tuning, LoRA, reading results, and making models small and fast.
- [Train your first model](https://docs.tryhushy.com/learn/first-model/) runs on your own Mac, with public data and no API
  key. A 0.6B model goes from 40 to 318 right answers out of 500 after about three minutes of training.
- [Train a larger one](https://docs.tryhushy.com/train/overview/) has two full recipes with public data, on your own GPU
  or on [a rented one](https://docs.tryhushy.com/train/modal/) with the kit in [training/modal/](training/modal/).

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
(about 610 MB, once). A build from source has no account and sends no usage data to the maintainers.
[BUILDING.md](BUILDING.md) has the details, including what each build setting does.

## Model weights

Hushy's own language models are on Hugging Face. The 2B is under CC BY-SA 4.0, which allows commercial use. The 4B and
the meeting adapter are under CC BY-NC 4.0, which allows non-commercial use only.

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
Face are not covered by the GPL. The 2B is under CC BY-SA 4.0, and the others are under CC BY-NC 4.0, as
their model cards state.

The Hushy name and logo are not covered by that licence. If you distribute a build, give it another
name and icon. [TRADEMARKS.md](TRADEMARKS.md) has the rules.
