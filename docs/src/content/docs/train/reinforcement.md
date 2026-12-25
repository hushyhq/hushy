---
title: Reinforcement learning
description: What a reward can teach that examples cannot, how GRPO works in plain words, and the ten runs we did in November 2026 without shipping one.
---

In November 2026 we trained our 4B model with a reward instead of answers. We did ten runs. The best one won two blind
comparisons, by 72 to 31 and 69 to 26, and still we shipped none of them.

This page explains the method, and what each run taught us. Read it before you try reinforcement learning, because it
may save you the trouble. Most projects should fix their data first.

## Examples show, rewards score

**Fine-tuning** shows the model an input and the right answer. The model learns to produce that answer.

**Reinforcement learning** (RL) shows the model only the input. The model writes several answers, a program gives each
one a score, and training makes the better ones more likely. That score is the **reward**.

The difference matters when there are many right answers. "I can't make it Friday" has dozens of good professional
versions. One example teaches one of them. A reward can accept all of them and reject the ones that changed the day.

That freedom has a price. The model learns what you score, not what you meant, and anything the reward leaves out, it is
free to give up.

## When it helps

Four things should be true before you start:

1. **The model sometimes gets it right.** RL makes good attempts more likely. It cannot reward an answer that never
   appears.
2. **The model sometimes gets it wrong.** If all its attempts score the same, there is nothing to prefer.
3. **You can score an answer by program**, and you have checked that score against people's judgement.
4. **Fine-tuning has stopped helping.** Good examples are cheaper, and their mistakes are easier to find.

We learned the second point in October. We ran 100 RL steps on the same rows that the model had just been trained on.
There was little left in them to prefer. It scored 230 of 300 before, and 229 afterwards.

So in November we tested each input first. The model tried 3,139 inputs four times each. It got 758 of them right every
time. We dropped those, and trained on the 2,381 it sometimes got wrong.

## GRPO in plain words

The method we used is GRPO, short for group relative policy optimisation. One step goes like this:

1. Take 16 inputs.
2. Let the model write 8 answers to each, with some randomness so that they differ.
3. Score all 128 answers.
4. Compare each answer with the average of the scores. An answer above it becomes more likely, and one below it less
   likely.
5. Hold the model back so that it stays close to where it began.

Here is step 4 for one input with four answers:

| Answer | Reward | Compared with the average of 0.5 |
|---|---|---|
| Keeps the meaning, sounds professional | 0.9 | +0.4, more likely |
| Keeps the meaning, a bit stiff | 0.7 | +0.2, more likely |
| Loses "not" | 0.0 | -0.5, less likely |
| Repeats the speech word for word | 0.4 | -0.1, slightly less likely |

Notice that only the comparison counts. If all four had scored 0.9, no answer would become more likely, however good
they were.

Step 5 uses a measure called KL divergence, which says how far the new model's choices have moved from the old one's. We
set its weight to 0.03. Without something to hold it back, a model can wander off and find strange text that happens to
score well.

## What we rewarded

The reward changed from run to run, but its parts stayed the same:

- **Code checks.** Days, times, numbers, names, negations and questions must survive. An answer that loses one scores 0.
  These checks are free, and a failed answer never reaches the paid judge.
- **A meaning judge.** Claude Sonnet 5.5 reads the speech and the answer and gives the probability that the meaning
  survived.
- **A register judge.** The same model gives the probability that the answer has the tone that was asked for.
- **A match score.** This is the word overlap with an answer that a person wrote, where one exists.

We checked the judge before we trusted it. On 190 answers that a second model had labelled, it told kept meaning from
lost meaning with an AUC of 0.915, where 0.5 is guessing and 1.0 is perfect.

We also had to check the checks. The model we started from failed a code check in 26% of its attempts, which seemed a
lot. When we read 25 failures of one check, 10 of the answers were fine and the check was wrong. Training on it would
have punished good answers.

## The ten runs

| Run | What was rewarded | What the model did |
|---|---|---|
| 1, 2 | Meaning only | It copied. A copy keeps the meaning perfectly |
| 3 | Meaning times register, for two of the five tones | Better in Professional. The other tones became more literal |
| 4 | Meaning times register, for every tone | Won a blind comparison 121 to 39. Some Professional answers traded meaning for polish |
| 5 | Meaning and register scored apart | Won 122 to 30, then lost badly on the public tests |
| 6 | The same, and matching a person's answer | Better on corrections, worse in five other places |
| 7 | Matching a person's answer only | Best public scores. It had learned to delete criticism |
| 8 | Run 7 with extra rows for one mistake | Fixed one of four cases and lost points elsewhere |
| 9 | Meaning, register and matching, with only the good human answers | Won 72 to 31 and 69 to 26. Slightly worse on four sets |
| 10 | Run 9 with 236 repaired rows | Worse |

[Training history](/models/history/) has the scores of each run.

### A meaning-only reward teaches copying

In the first two runs, the share of Professional answers that nearly repeated the speech rose from 34% to 43%. By a
stricter measure it rose from 68% to 81%. We added a small penalty for copying, and then tripled it, and neither was
enough. The model had found the safest way to keep the meaning, which was to do nothing.

**What to take from it:** ask what the laziest answer to your reward is. Then score something that the lazy answer lacks.

### Multiplying scores lets one buy another

Run 4 multiplied meaning by register, which sounds fair until you do the sum. An answer with 0.8 for meaning and 0.9 for
tone scores 0.72. An answer with 0.95 and 0.7 scores 0.67, although it is the more faithful one. So the model gained by
giving up a little meaning for a lot of tone.

From run 5 on we used [GDPO](https://arxiv.org/abs/2601.05242). It compares each score with its own group average first,
then adds the results with weights. We gave meaning twice the weight of register. We also set a floor: tone counted only
when meaning scored at least 0.5.

### A judge is not your readers

Run 5 looked like the winner. A second model, which didn't know which answer was which, preferred it 122 to 30.

Then we ran the public tests, where people wrote the reference answers. On one of them, ParaDetox, the score fell from
55.5 to 38.4. The new model rewrote far more than people do. The judge liked strong rewording, so that is what the model
had learned.

**What to take from it:** keep a test that the reward never saw and that people wrote.

### Human answers can be wrong too

Run 7 learned from human rewrites alone, and had the best public scores. Then two blind judges marked the same 20
Professional answers. The model had removed the criticism along with the swearing.

It had learned that from its references. Our meaning judge read all 664 and said that 338 of them had lost the point. One
turned a doubt about a person into advice for him. Run 9 used only the references that
passed.

**What to take from it:** read your reference answers before you reward a model for matching them.

## Why none shipped

Our rule was that a new model must not be worse than the current one on any public test. Run 9 was the closest.

| Test | Current model | Run 9 |
|---|---|---|
| Spoken corrections (Disfl-QA), of 500 | 270 | **310** |
| Formal rewrites (GYAFC), BLEU | 73.4 | **75.5** |
| Everyday dictation, of 300 | **232** | 230 |
| Rewrites without insults (ParaDetox), BLEU | **55.5** | 54.0 |

Two points of 300 is less than the noise between training runs, so perhaps the rule was too strict. But a test inside
the app pointed the same way. With the app's own checks in place, run 9 passed 51 of 68 cases, and the current model
passed 55. Most of the gain in Professional didn't reach the user either.

**What to take from it:** test inside the real product early. We did it only after the ninth run.

## What it cost

All runs used one H100 at October and November prices.

| Run | Steps | GPU | Judge |
|---|---|---|---|
| 3 | 150 | $8.42 | $20.49 |
| 4 | 250 | $11.39 | $40.93 |
| 7 | 120 | $3.29 | none |

The judge cost more than the GPU. Run 7 shows the way around it: where a reference answer exists, compare words and call
no judge.

Do ten steps before a long run. Our ten-step pilot cost under a dollar of GPU time. It measured 30 seconds a step where we had
assumed 53, and it gave us the judge's price for each step.

## Try it

The repository has the trainer from the October trial. It uses GRPO from Hugging Face's TRL library with a reward made of
code only, so it needs no judge and no key.

| File in `scripts/finetune/cuda/` | What to look at |
|---|---|
| `grpo_rewards.py` | A complete reward in 179 lines: format, word overlap, lost facts, kept retractions, length |
| `grpo_cuda.py` | The training loop, and `--select`, which finds the rows that the model gets wrong |
| `GRPO-README.md` | The commands, written for our PC. Change the paths in its config first |

That trial ran on a 12 GB card and gained nothing, for the reason above. Start by writing your own reward function, and
run it on answers you have already read. If it doesn't rank them the way you would, fix it before you train.

The November trainer is not in the repository. It depends on our own tone prompts, judge instructions and test sets, and
it would not run without them. This page and [the training recipe](/models/recipe/) give its settings.
