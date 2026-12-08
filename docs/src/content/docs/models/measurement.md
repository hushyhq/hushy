---
title: How we measured
description: The test sets, the scorers and model judges, the noise between runs, and the rule a model had to pass before it shipped.
---

A model can look better for reasons that have nothing to do with the model: a lucky seed, a test row that leaked into
training, a judge that likes long answers, or an app check that throws the answer away. Most of our measurement work
was about ruling those out. This page describes the tests, how we scored them and the rule a model had to pass.

## Public tests

Anyone can run these. Several are wired into `murmur-eval`, and [Measure accuracy](/measure/accuracy/) shows how.

| Test | Size | What it measures | Score |
|---|---:|---|---|
| Public 300 (`handy-eval300`) | 300 dictations | The whole job: corrections, fillers, numbers, layout | Exact match to the reference after normalising |
| Disfl-QA test split | 500 questions | Spoken self-corrections | Exact match, ignoring case and punctuation |
| GYAFC test | 800 rows, 4 human rewrites each | Informal to formal | BLEU |
| ParaDetox | 400 rows | Rude to neutral | BLEU |
| CoEdIT grammar | 400 rows | Grammar repair | BLEU |
| AMI test and AMI dev | 14 meetings each | Decisions and actions found in a meeting | Recall against the annotators' records |

Public 300 is the 300 held-back cases of an open dictation-editing set (CC BY 4.0). It was our main measure from
October. `scripts/retrain_public_eval.py` scores it. We changed the scorer on 11 October 2026, and compare only scores
made with the same scorer version. Every public test was screened against the training text, and Disfl-QA shares no
8-word run with any training row.

The meeting scorer is `scripts/meeting-extract/eval_ami_extract.py` followed by `scripts/meeting-eval/score_public.py`.
It keeps a record only if its quote is in one turn, its owner is a speaker and its due date was said. Its matching is
by words, so it is fair for comparing two systems and rough as an absolute score. We report Wilson 95% intervals. The
14 meetings are not independent, so the true intervals are wider.

## Private tests

These are not published. Most are invented cases that target one behaviour, and some come from real dictations. We
give their names and sizes so the numbers in [Training history](/models/history/) can be read.

| Test | Size | What it targets |
|---|---:|---|
| Misheard words | 68 cases | Repairing a word the recogniser got wrong |
| Numbers | 48 cases | Spoken numbers, times, money and dates |
| Prompts | 50 cases | The Prompt register |
| Refined must-keep and must-not | 254 and 110 cases | What Refined has to keep and must not add |
| Professional must-keep | 203 cases | What Professional has to keep |
| Long real speech | 64 passages, 591 facts | Every fact kept in long dictations |
| Jargon | 898 rows | Field terms, and everyday words that look like them |
| RL held-out | 353 inputs | The reinforcement-learning runs, by register |
| Golden | 68 cases | The whole app path |
| Never answer | 362 rows | The model must rewrite a question, not answer it |

Five sealed sets are kept apart from all development:

- `heldout-v2`, a blind cleanup set.
- The Voice Lab recordings.
- A test of 240 invented cases, written by a different author from the training rows.
- `actions-heldout`, 303 voice-action cases.
- `meeting-heldout`, 6 meetings.

Nobody reads their rows. A frozen candidate runs on them once, and only the
totals are reported. `Evals/sealed-sets.json` holds their hashes, and the guards in [Training data](/models/data/)
refuse to train on them.

## How big a difference has to be

The same recipe with a different random seed moved the public 300 score by up to 15 points. Round 3 scored 232, and
the same run with seed 11 scored 221. Converting a 2B to 4-bit moved it by up to 9 points in either direction. We
treated a gap smaller than that as noise, repeated close results with more seeds, and used a paired sign test when two
models answered the same rows.

## Score through the app, not only the model

The app does more than call the model. It builds the prompt, checks the answer and falls back to the recogniser's text
when a check fails. A model that scores well on its own can lose in the app. `murmur-eval intent-app` runs a model
through the app's prompt, checks and fallback, and those are the numbers that decided.

Two results made this a rule:

- **An app check cost 23 points.** On 23 October 2026 a change to the app's number check refused every answer that left
  out a spoken value, including correct corrections such as "five hundred dollars, make it a hundred euros". The 2B
  dropped from 234 to 211 on the public 300, because 28 dictations fell back to uncleaned text. After the fix it scored
  230. Since then every change to cleanup is scored on the public 300 through the app before it merges.
- **An offline win did not carry over.** The best reinforcement-learning candidate, rl-v9, beat round 10d on several
  offline tests. Through the app it scored 51 of 68 on the golden test against round 10d's 55, because the offline
  scorecard had run without the app's checks.

## Model judges

Code checks come first wherever a fact can be checked by code: a lost number, name, negation or question fails the
answer. Model judges score what code cannot, such as whether the meaning survived or the tone is right. We measured
every judge against labels it had not seen before we used it.

| Judge | Measured on | Result |
|---|---|---|
| Jev v2, a small judge model, for the September cleanup | 156 labelled development items | 92% accuracy, AUC 0.98 |
| Code checks alone, same items | 156 items | 92% accuracy, no false alarms |
| Code checks or Jev at 0.7 or above | 156 items | 99% accuracy, 2% false alarms |
| Claude Sonnet 5.5 with `meaning-v2` | 190 blind-labelled rows | AUC 0.915 (`meaning-v1` 0.876) |
| `register-v1` | 150 GYAFC pairs | AUC 0.862 |
| `register-v2` | 586 rewrites | AUC 0.89, 0.88 on Default |

Two judge faults are worth knowing. The order of the keys in the request JSON once moved a fault probability from 0.10
to 0.95, so we sort the keys. And the same text scored up to 0.5 apart between two runs of one judge, so we compare
two models on the same rows, blind, instead of comparing their separate averages. A small judge we tried for the
rewrite task reached only AUC 0.75, so we did not use it.

## Blind side-by-side audits

For the November candidates, two judges from different model families compared the shipped model and the candidate on
353 held-out inputs: an OpenAI GPT model (gpt-6.1-sol) and Grok 4.7 High. Each saw the two rewrites in random order
and said which it preferred, whether each kept the meaning and whether each had the right tone. We report wins, losses
and ties, with a sign test. On the rl-v5 audit the two judges agreed on 281 of 353 rows and gave opposite verdicts on
13. The judge inside the training reward never decided a release, because a model learns to please the judge it trains
against.

## The rule to ship

In November a candidate had to pass all three of these:

1. Never be worse than the shipped model on any part of the public scorecard at the bit width it would ship at. The
   scorecard was GYAFC, ParaDetox, CoEdIT, public 300, Disfl-QA and the misheard, numbers, Prompt and round 8 tests.
2. Win the blind side-by-side audit.
3. Pass a maintainer's own use of the app.

The September bar was different, because there was no public test yet. A model had to match Apple's on-device model on
each development suite, leave at least 95% of correct dictations unchanged, answer within 1.2 s at the 95th
percentile, and pass one blind check.

## Speed

We measured speed on an M4 Pro (24 GB) through the app, at the median and the 90th percentile. A speed change had to
give byte-identical output. Taking the greedy token from the forward pass saved 7 to 8 ms per dictation with all 602
test rows identical, so we kept it. Starting the model while the person is still speaking saved 9 to 13 ms but changed
15 of 602 texts, and prompt-lookup speculation changed 4 of 300, so we dropped both.

Decoding is limited by memory bandwidth. The 4B reads 3.42 GB of weights per token. At the M4 Pro's 273 GB/s that is a
floor of 12.5 ms per token, and we measured 17 to 18 ms. On a base M4 at 120 GB/s the floor is 28.5 ms per token, so
we expect the 4B to be too slow there. That is a calculation, not a measurement, and it is why the app offers the 4B
only on Pro, Max and Ultra chips.
