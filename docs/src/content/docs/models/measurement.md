---
title: How we measured
description: How to tell a better model from a lucky one, with the tests we used, the noise between runs, how we checked our judges, and the rule a model had to pass to ship.
---

You trained a new model and its score went up. Is it better?

Often it is not. Perhaps the random seed was kind, or a test row leaked into training. Perhaps the judge likes long
answers, or the app throws the new answers away. This page shows how we ruled those out, one by one. [Build a test
before you train](/learn/evaluate/) is where to start for your own job.

## Find out how loud the noise is

Train the same recipe twice with two random seeds, and score both. Nothing got better between the two, so the gap is
your noise. A gain smaller than that is not a gain.

Ours was large. Round 3 scored 232 of 300, and the same run with another seed scored 221. Over all our runs, seeds alone
moved the score by up to 18. Rounding a 2B to 4 bits moved it by up to 9, in either direction.

That one number changed how we worked.

- We ignored any gap under about 18 points on this test until a second seed agreed.
- For two models on the same rows, we counted wins and losses row by row and used a sign test. It asks how often a
  tossed coin would give a split like that. If the answer is "often", you have learned nothing.
- We stopped choosing the best of several seeds. That picks luck, because the choice is made on the test itself.

## Use more than one test, and let one be public

Each test sees one thing and is blind to the rest. Round 10c is the clearest case. It gained 30 points on spoken
corrections, and still kept the "okay so" at the start of a sentence. Either test alone would have given the wrong
answer.

These are the public ones. Anyone can run them.

| Test | Size | What it measures | Score |
|---|---:|---|---|
| Public 300 (`handy-eval300`) | 300 dictations | The whole job: corrections, fillers, numbers, layout | Exact match to the reference after normalising |
| Disfl-QA test split | 500 questions | Spoken self-corrections | Exact match, ignoring case and punctuation |
| GYAFC test | 800 rows, 4 human rewrites each | Informal to formal | BLEU |
| ParaDetox | 400 rows | Rude to neutral | BLEU |
| CoEdIT grammar | 400 rows | Grammar repair | BLEU |
| AMI test and AMI dev | 14 meetings each | Decisions and actions found in a meeting | Recall against the annotators' records |

BLEU counts the short runs of words that an answer shares with a human one. Higher is closer.

Public 300 is the 300 held-back cases of an open dictation-editing set (CC BY 4.0). It was our main measure from October.
[`scripts/retrain_public_eval.py`](https://github.com/hushyhq/hushy/blob/main/scripts/retrain_public_eval.py) scores it.
We changed that scorer on 11 October 2026, so compare only scores from the same version. The file writes its version on
every row for that reason.

A public test has one large advantage over your own. You didn't write it, so it doesn't share your blind spots. In
October our invented tests missed a fault that cost 23 points on the public one.

## Write small tests for the things you care about

A test of 300 mixed cases barely moves when you fix one habit. So we wrote small tests for single behaviours.

| Test | Size | What it targets |
|---|---:|---|
| Misheard words | 68 cases | Repairing a word the recogniser got wrong |
| Numbers | 48 cases | Spoken numbers, times, money and dates |
| Prompts | 50 cases | The Prompt tone |
| Refined must-keep and must-not | 254 and 110 cases | What Refined has to keep and must not add |
| Professional must-keep | 203 cases | What Professional has to keep |
| Long real speech | 64 passages, 591 facts | Every fact kept in long dictations |
| Jargon | 898 rows | Field terms, and everyday words that look like them |
| RL held-out | 353 inputs | The reinforcement learning runs, by tone |
| Golden | 68 cases | The whole app path |
| Never answer | 362 rows | The model must rewrite a question, not answer it |

These are not published. Most are invented, and some come from real dictations. The names and sizes are here so that you
can read the numbers in [Training history](/models/history/).

Include cases where the right answer is to change nothing. Without them, no test will complain about a model that always
changes something.

## Seal one set, and never look

We read the tests above to find faults. And after a while we also tune to them, even when we try not to, because every
fix comes from something we saw there. So five more sets stay sealed.

- `heldout-v2`, a blind cleanup set
- The Voice Lab recordings
- 240 invented cases, written by a different author from the training rows
- `actions-heldout`, 303 voice-action cases
- `meeting-heldout`, 6 meetings

Nobody reads their rows. A finished model runs on them once, and we see only the totals. In September that stopped a
release. v5.3 passed every open test, and it left every correct sentence there alone. On the sealed set it changed 2 of
30 correct dictations at one level and 4 of 30 at the other.

`Evals/sealed-sets.json` holds the hashes of two of them. [Training data](/models/data/) describes the guards that keep
all of them out of training.

## Check facts with code, and ask a judge about the rest

Code goes first, because it is free and gives the same result every time. A lost number, name, "not" or question mark
fails the answer, and no opinion can save it.

But some questions need a reader. Did the meaning survive? Is this polite enough? For those we used a **judge**, which
is a language model with a written rubric. A judge does best when you ask it one narrow question. This is part of the
rubric for meaning:

```text wrap
Judge one thing: does the rewrite keep what the speaker finally meant?
[...]
These count as changes:
- a dropped or added negation, or a reversed claim;
- a changed day, time, number, amount, name or place (a misspelled name counts);
- a statement turned into a question or a request, or the reverse [...]
- lost uncertainty: the speaker's own hedge ("I guess", "maybe", "probably", "I think") removed,
  or a possibility stated as a fact ("might" → "will");
[...]
If you find any change from the first list, however small it seems, the meaning was not kept
and p_kept must be below 0.5. Do not excuse a dropped or changed detail as minor.
```

### Test the judge before you use it

A judge is a model too, and it can be wrong like any other. So it needs a test of its own. We labelled rows by another
route, hid the labels, and compared.

| Judge | Measured on | Result |
|---|---|---|
| Jev v2, a small judge model, for the September cleanup | 156 labelled items | 92% accuracy, AUC 0.98 |
| Code checks alone | The same 156 | 92% accuracy, no false alarms |
| Code checks, or Jev at 0.7 or above | The same 156 | 99% accuracy, 2% false alarms |
| Claude Sonnet 5.5 with `meaning-v2` | 190 rows, labelled blind | AUC 0.915. The first version of the rubric had 0.876 |
| Claude Sonnet 5.5 with `register-v1` | 150 GYAFC pairs | AUC 0.862 |
| Claude Sonnet 5.5 with `register-v2` | 586 rewrites | AUC 0.89, and 0.88 on Default |

AUC is the chance that the judge scores a good answer above a bad one. 0.5 is a coin, and 1.0 is perfect.

The third row is the one to copy. The code and the judge made different mistakes, so together they were better than
either. We wrote the meaning rubric on 310 rows and tested it once on 190 others, because a rubric can overfit just as a
model can.

A small, cheap judge reached only 0.75 on the rewrite job. We didn't use it.

### Two faults to expect

**The judge reacts to things that don't matter.** Changing the order of the keys in our JSON request moved one fault score
from 0.10 to 0.95. We now sort the keys.

**The judge's scale moves.** The same text scored up to 0.5 apart between two runs. So never compare model A's average
from Monday with model B's from Tuesday. Show the judge both answers to the same input together, in random order.

## Compare two models blind

For the November candidates, two judges from different companies each read 353 pairs. One was a GPT model
(gpt-6.1-sol), and one was Grok 4.7 High. Each saw the answers of the shipped model and of the candidate in random order. It said
which was better, whether each kept the meaning, and whether each had the right tone. Ties were allowed.

On one audit they gave the same verdict on 281 of 353 rows and opposite verdicts on 13. That is good enough to trust when
they agree.

If you trained against a judge, keep that judge out of this step. A model learns to please the judge that rewards it.
The training judge liked our fifth reinforcement learning run, while the public tests found that it had lost ground in
four places.

## Test the product, not only the model

Can a better model make a worse app? Yes, because the app does more than call the model. It builds the prompt, checks
the answer, and uses the recogniser's own text when a check fails, and each of those can undo what the model gained.

**A check cost 23 points.** On 23 October we changed how the app compares numbers. The new check refused every answer
that left out a spoken value. That included right answers, such as the one to "five hundred dollars, make it a hundred
euros". 28 dictations fell back to raw text, and the public score went from 234 to 211. The fix brought it to 230. Since
then, every change to cleanup runs on public 300 through the app before it merges.

**A win on paper didn't arrive.** The best reinforcement learning candidate beat the shipped model on several tests. In
the app it passed 51 of 68 cases, and the shipped model passed 55. The paper test had run without the app's checks.

`murmur-eval intent-app` runs a model through the app's prompt, checks and fallback. Those are the numbers that decided.

## Write the rule to ship before you have a candidate

A rule written after the results will fit the results. So write it first. In November a model had to pass all three of
these.

1. **Never worse** than the shipped model on any part of the public scorecard, at the size that would ship.
2. **Win the blind comparison.**
3. **Pass real use** of the app by a maintainer.

The scorecard was GYAFC, ParaDetox, CoEdIT, public 300 and Disfl-QA, with our tests for misheard words, numbers, prompts
and tone. The rule is strict, and it rejected a model that two judges preferred. We kept it anyway, because people
notice what got worse before they notice what got better.

The September rule was different, because we had no public test yet. A model had to match Apple's on each of our sets,
leave at least 95% of correct dictations unchanged, answer within 1.2 s at the 95th percentile, and pass one sealed check.

## Measure speed on the machine that will run it

We timed the models through the app on an M4 Pro with 24 GB, at the median and the 90th percentile. A speed change had to
give the same text, byte for byte. One change saved 7 to 8 ms with 602 of 602 texts identical, and we kept it. Two others
saved time and changed a few texts, and we dropped them.

You can also work out the best time that is possible. The Mac reads all the weights for each token, so memory speed sets
the limit. The 4B is 3.42 GB, and an M4 Pro moves 273 GB each second. That gives 12.5 ms for each token at best, and we
measured 17 to 18. A base M4 moves 120 GB each second, which gives 28.5 ms at best. That is why the app offers the 4B
only on Pro, Max and Ultra chips. The base M4 figure is a calculation, not a measurement.

## How the meeting test works

[`eval_ami_extract.py`](https://github.com/hushyhq/hushy/blob/main/scripts/meeting-extract/eval_ami_extract.py) runs the
model on each meeting. It keeps a record only if its quote is in one turn, its owner is a speaker and its due date was
said. [`score_public.py`](https://github.com/hushyhq/hushy/blob/main/scripts/meeting-eval/score_public.py) then compares
the records with what the annotators wrote.

The match is by words. Two people describe one decision in different words, so the score is rough on its own, but it is
fair between two systems. We report a 95% range with each result. With 27 actions in the whole test, one more action
found is almost 4 points. The 14 meetings share teams and a topic, so the true range is wider still.

## Do this in your own project

1. Before you train, collect 100 to 300 test cases you didn't write yourself, if they exist for your job.
2. Train your first recipe twice with two seeds, and write down the gap.
3. Check facts with code. Use a judge for what is left, and test it on 100 rows that a person labelled.
4. Compare two models on the same inputs, blind, in random order.
5. Read every row where the two models differ.
6. Seal one set today. Run it once for each release.
7. Write the rule to ship before the results come in.
8. Score the file that ships, inside the product that ships it.
