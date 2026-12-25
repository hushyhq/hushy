---
title: What did not work
description: The mistakes that cost us the most, grouped by cause, each with the number that showed it and the check that now catches it.
---

Which of our mistakes can you skip?

Most of them, we hope. Nearly everything we learned came from runs that failed. This page groups them by cause, with the
most expensive first. Each one has the number that gave it away, and what we do now. [Training
history](/models/history/) has the same runs in date order.

## Mistakes in the data

These cost the most. They were also the easiest to catch before training, if we had looked.

### 1. Answers that were not what we wanted

Round 10 used real text as answers, which sounds as if it could not go wrong. But some of it was transcripts of speech,
so it kept the very fillers we want removed. 28% of the Switchboard answers opened with "okay", "so" or "well", and
20% kept "I guess" or "you know". Four sources of casual chat had the opposite fault. A quarter of their answers were
almost the same as the input, so they taught copying. The score fell from 230 to 204.

**Now.** We profile each source before training for openers, fillers and similarity. A source has to read the way the
output should read.

### 2. A skill that no row showed

After round 10f the model wrote "Oops, sorry, not five" into the message. Only 150 of its 40,686 rows had a spoken
correction, and in none of them did the value change, so nothing had ever shown it what a correction is for.

**Now.** We list what the tests check and count the rows that show each skill.

### 3. A teacher we believed

In round 9 a teacher wrote thousands of rows, and 18% of a sample was unusable. The faults were not spread evenly. Tool
calls were fine, while half of the prompt rows had sections the speaker never asked for.

**Now.** Every teacher is judged on a sample of each kind of row before anything trains.
[Training data](/models/data/#when-the-teacher-writes-bad-rows) shows how we fixed the prompt.

### 4. Teaching the model to do nothing

40% of the September answers were the input, unchanged. We were so afraid of a model that rewrites good text that we got
one that would not rewrite bad text. Our yardstick was a set of 20 hard dictations, and no version passed more than 12.

It took us a while to see that the data was the cause. First we tried to work around it, and in early October all of
these failed.

| What we tried | Result |
|---|---|
| A prompt for grammar repairs only | v5.4 made 0 of 16 repairs. The same model made 7 of 16 when it was asked for more polish |
| The same model as its own checker | It accepted 27 of 40 harmful repairs. The model before fine-tuning accepted 0 of 50 good ones |
| A list of edits instead of the whole text | 23 of 50 exact repairs, against 43 of 50 when the model wrote the whole text |
| A small adapter trained on a Mac with 282 rows | It left all 60 clean texts alone, against 48 before. Useful repairs stayed at 44 of 60 |
| More reviewed rows of the same kind | 105 of 120 approved, from only 68 different patterns |

**Now.** Some rows still show "change nothing". But we choose their share on purpose, and we test for both faults:
changing good text, and leaving bad text alone.

### 5. A template that taught a side effect

A template removed "a" and "an" from good sentences, so that the model would learn to put them back. What it learned was
that every single noun needs one, and shopping lists came back with an article in front of each item. Another template
moved "I think" to the front of a sentence. The model learned to start there, and to delete whatever came before it.
That version beat Apple's model on grammar, 60 against 57, while it was losing whole clauses.

**Now.** Each new pattern gets rows where it must not apply, and we read the answers that lose words.

### 6. A test inside the training data

About 8% of one source was also in Disfl-QA, which we test with. We removed 118 rows.

**Now.** The builder drops any row that shares eight words in a row with a test text.

### 7. Rows dropped in silence

A limit of 4,096 tokens dropped 2,051 of 3,566 meeting rows, because we had estimated their length from characters. Real rows
ran to about 4,900 tokens. In another round, a broken extractor lost one word in ten from one meeting source.

**Now.** We count tokens with the model's own tokenizer, read the "skipped" line the trainer prints, and read 20 rows
of the final file.

### 8. A validation file without the job in it

In one October round none of the 255 validation rows was a rewrite, which was the job. In another, early stopping
followed the loss of other tasks. The loss looked healthy both times.

**Now.** Each kind of row is in the validation file.

## Mistakes in the reward

In reinforcement learning, you get what you pay for, and not what you meant. [Reinforcement
learning](/train/reinforcement/) explains the method. These are the ways we paid for the wrong thing.

- **We paid for meaning only.** A copy keeps the meaning perfectly. Near-copies in Professional rose from 34% to 43%,
  and from 68% to 81% at a stricter line. Every tone now has a reward for style too.
- **The judge liked heavy rewording.** The fifth run won a blind comparison 122 to 30. But measured against what people
  wrote, on ParaDetox, its score fell from 55.5 to 38.4. It kept 0.68 similarity to its input, where people keep 0.82.
- **We matched human answers that were wrong.** Our meaning judge said that the human rewrite lost meaning in 209 of 385
  GYAFC rows and 129 of 279 ParaDetox rows. Many delete the criticism with the insult. The seventh run learned to do the
  same. The ninth trained only on the references the judge passed, and it was the best.
- **We repaired rows in another model's voice.** The tenth run added 236 rows a model had rewritten. They passed
  the judge, but they pulled the style away from the human text and made three tests worse.

## The app hid the model

- **A number check refused right answers.** It cost 23 points in one day. [How we
  measured](/models/measurement/#test-the-product-not-only-the-model) has the story.
- **A list check refused the lists the prompt asked for,** and a digit check refused "Q3 2026" and let a phone number
  with a missing digit through.
- **A word-count rule kept Professional literal.** It refused faithful word swaps, so the app's output stayed closer to the
  speech than the model wrote it.
- **The app ran the old model.** In one test build, every dictation went through v5.4. The new weights had never been
  uploaded, and the download had failed six times. Now we check which model answered before we read a score.

## Settings that did not matter

- **LoRA rank 64** did no better than rank 32.
- **More rows of patterns the model already handled** moved nothing, in two rounds.
- **Reinforcement learning on rows the model already got right** gave 229 against 230.
- **Averaging the weights of several seeds** was steadier than picking one, and never beat the model that shipped.
- **Early "wins" of 5 or 10 points** were seeds.

## Compression changed the winner

- Gemma 4 E2B matched 122 answers of 300 at 8 bits and 85 at 4 bits.
- The 4B lost 29 of 500 on spoken corrections and 6 of 50 on prompts at 4 bits, so it ships at 6.
- The 2B lost nothing that repeats at 4 bits, so it ships at 4.

## Machines and habits

- **A full disk looked like a crash.** The training PC stopped five times in two days. We blamed a closed window, and
  then memory. In fact the drive had 0.04 GB free, because 37 runs had each left 4 to 10 GB of merged copies. Delete
  merged copies after you score them, and check free space before each heavy step.
- **A rented GPU waited.** Our first run on an H100 averaged 41.6 seconds a step, ten times slower than our own PC. It
  had too few CPU cores, and it compiled its code again for each new row length. [Rent a GPU](/train/modal/) has the
  settings.
- **We misread our own speed.** A profiler ran inside the timed part and made it 30% to 40% slower. A GPU we
  thought was a quarter busy was at 8.8% of its peak. [Make training faster](/train/speed/) has the method we trust
  now.
- **We stopped the wrong job.** It was round 10d, at step 600, and it went on from its last checkpoint. Save checkpoints
  often.

## Do this in your own project

1. Read 50 rows of the final training file before each run. Do it after every filter has run.
2. For each source, write down copies, unwanted words and similarity. Reject a source that doesn't read like your output.
3. For each skill you test, count the rows that show it.
4. For each pattern you teach, add rows where it must not apply.
5. Before you add a reward, ask what a lazy model would do to earn it.
6. Before you blame the model, check which file ran and what the product did to its answer.
7. When two fixes in a row fail, look at the data. Ours was the cause more often than anything else.