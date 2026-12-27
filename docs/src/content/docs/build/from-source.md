---
title: Build from source
description: Build Hushy on your Mac, with or without the hosted Hushy services.
---

## What you need

- A Mac with Apple silicon and macOS 15 or later.
- Xcode 26 (Swift 6).
- For Apple's on-device model: macOS 26 with Apple Intelligence turned on. Without it, cleanup
  uses the rules or a local model.

## Build and run

```bash
git clone https://github.com/hushyhq/hushy.git
cd hushy
swift build                                     # every target
swift test                                      # the tests; no network, no account
HUSHY_SERVICES=none scripts/build-app.sh --open # build/Hushy.app, then open it
```

- `scripts/build-app.sh --debug` makes a faster, unoptimised build.
- `scripts/build-app.sh --meetings-preview` makes `build/Hushy-Preview.app` with notes and
  meetings turned on. They are off in a normal build while they are in preview.

The first `swift build` downloads the Swift packages pinned in `Package.resolved`. After that,
building and testing work offline.

`build-app.sh` signs the app with a local development certificate. If you have none, it makes
one (`scripts/create-dev-cert.sh`). macOS asks for Microphone and Accessibility access on the
first launch, and again when the signing identity changes.

To run a local MLX language model (for example [one you trained](/train/convert-and-run/)),
install Apple's Metal Toolchain once and build MLX's kernels:

```bash
xcodebuild -downloadComponent MetalToolchain
scripts/build-mlx-metallib.sh
```

## The `HushyServices` setting

One build setting decides whether a build talks to the hosted Hushy services.
`scripts/build-app.sh` writes it into the app's `Info.plist` from the `HUSHY_SERVICES`
environment variable. Anything other than `official` means `none`.

| `HUSHY_SERVICES` | Who uses it | What the build does |
|---|---|---|
| `none` (default) | Anyone building from source | No account and no sign-in. No usage numbers, crash upload or feedback sent. No update feed. The writing model downloads from `models.tryhushy.com`, within a daily limit. |
| `official` | The maintainers' signed release | Signs in to the Hushy account service. Needs keys that are not in the source. |

With `none`, dictation still works with no account:

- The speech model downloads from Hugging Face.
- Cleanup uses Apple's on-device model where your Mac has it, a model you trained, or the
  rules.
- The calendar connectors stay hidden until you add your own OAuth client IDs.

Do not build an `official` copy against the maintainers' services. Their accounts, updates and
model downloads are for the app they sign and ship.

## Other build settings

All are empty by default.

| Variable | What it does when set |
|---|---|
| `HUSHY_APPCAST_URL`, `HUSHY_SPARKLE_PUBLIC_KEY` | Updates from your own Sparkle feed |
| `HUSHY_GOOGLE_OAUTH_CLIENT_ID`, `HUSHY_GOOGLE_OAUTH_CLIENT_SECRET`, `HUSHY_MICROSOFT_OAUTH_CLIENT_ID` | The Google or Outlook calendar connector, with your own OAuth clients |
| `HUSHY_USAGE_METRICS_ENDPOINT` | Where usage counts and timings go. Unset, they stay on the Mac |
| `MURMUR_SIGN_IDENTITY` | The code-signing identity to use instead of the development certificate |

## If you share your build

The source is GPL-3.0-or-later. The Hushy name, logo and icon are not. Give your build a
different name and icon, and change `CFBundleIdentifier` in `Resources/Info.plist`. See
`TRADEMARKS.md` in the repository.
