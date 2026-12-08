---
title: What did not work
description: The approaches we dropped, the data and reward mistakes we made, and the app checks and process faults that hid a model's real quality.
---

Most of what we learned came from runs that failed. This page groups the failures by cause. Each entry gives the date,
the number that showed the problem and what we changed. [Training history](/models/history/) has the same runs in date
order.

## Teaching restraint instead of repair (September and early October)

The September models trained on invented rows in which 40% of the targets were the input unchanged. They learned to
leave text alone. A fixed set of 20 hard dictations was our yardstick at the time, and no system passed more than 12
of them. Before the task changed on 10 October, we tried these ways to make the model repair more:

- **A narrow grammar prompt (3 October).** We limited repairs to articles and verb agreement. On 16 authored repairs,
  v5.4 made 0, Apple's model made 4 and the untuned 2B made 3. The same v5.4 repaired 7 of 16 when asked for the
  Polished level, so the ability was there and the Clean task suppressed it.
- **The same model as its own verifier (3 October).** A second call to the loaded model approved or rejected each
  repair. On 100 labelled proposals, v5.4 accepted 27 of 40 harmful ones, and the untuned 2B accepted 0 of 50 good ones.
  Apple's model abstained on all 100 within the 900 ms budget. Before the verifier, the first call had already matched
  24 of 60 reference repairs, and the verifier discarded most of them.
- **Edits instead of whole text (3 October).** The model listed replacements anchored to the source, and code applied
  them. It reached the exact repair on 23 of 50 cases, against 43 of 50 when the model wrote the whole text.
- **A small adapter trained on the Mac (3 October).** We trained a rank-8 adapter on the last 4 layers of the 4-bit 2B,
  with 282 rows, in 1,164 seconds and 5.36 GB of memory. On 60 fresh controls it left all 60 intact, against 48 before.
  Useful repairs stayed at 44 of 60. Two of its repairs changed a plural and a tense, and the app's checks let both
  through.
- **More reviewed rows.** A review of 120 proposed rows approved 105, from only 68 independent families. Many labels
  depended on context the app never sees, such as a pronoun's gender. The existing 300 rows held only 220 distinct
  inputs, and only 5.3% of target words differed from the input.

The lesson was that the objective and the data, not the prompt, decided what the model did. Targets that are mostly
copies teach copying. From 10 October the targets were real written text, and the task became writing what the person
meant.

## Data mistakes

- **Verbatim speech as the target (round 10, 27 October).** Switchboard, GigaSpeech and Earnings-21 targets are
  transcripts of speech, so they keep the fillers we want removed. 28% of Switchboard targets opened with "okay", "so"
  or "well", and 20% kept "I guess" or "you know". The four public Casual parts, 5,768 rows, used raw informal text as
  the target, and a quarter of those rows were near-copies of their input. Round 10 fell from round 9's 230 to 204 on
  the public test. Now we measure every part of the data before training: how often a target opens with a spoken word,
  how many fillers it keeps, and how similar it is to its input.
- **No corrections that change a value (round 10).** Only 150 of 40,686 rows had a self-correction, and in none of them
  did the correction change a value. The model kept "Oops, sorry, not five". Round 10c wrote 5,371 such corrections into
  the spoken side.
- **Teacher labels taken on trust (round 9, 26 October).** A judge read a stratified sample of 400 rows from the
  Qwen3.8-27B teacher and found 18% unusable. Real-meeting digests were 32% to 45% bad, with proposals listed as
  decisions and guessed owners. Prompt rows were 50% bad, because the teacher added headings the speaker never asked
  for. Now every teacher is judged on a sample before its rows train anything. A GPT model's labels were 96% usable.
  Claude Sonnet wrote tones too literally. Gemini wrote good meeting notes at high reasoning effort and failed 4 of 20
  at low effort.
- **Prompt rows that failed twice (round 10).** A judge rated 40 unfiltered Prompt rows 6 good, 30 with minor faults
  and 4 bad. After clean-up the counts were 13, 22 and 5. Only after the targets were rewritten into the Prompt register
  did they reach 33, 7 and 0.
- **A benchmark inside a training source (October).** About 8% of one training source matched Disfl-QA, a test set. We
  removed the matches, and the builder now drops any row that matches benchmark text.
- **A broken long-speech extractor (11 to 12 October).** It lost about one word in ten from ICSI meetings and split
  decimals in Earnings-21 calls. Both the training rows and the long test were rebuilt.
- **A validation set that could not see the task.** None of the 255 validation rows in one round used the rewrite
  instruction, so its loss said nothing about rewrites. In round 8 early stopping followed the loss of other tasks for
  the same reason.
- **A token limit that dropped real meetings.** A 4,096-token limit dropped 2,051 of 3,566 meeting rows, because real
  meeting rows run to about 4,900 tokens. The limit became 6,144.

## Reward mistakes (November)

- **A meaning-only reward taught copying.** A copy keeps the meaning by construction. In rl-v1 and rl-v2, Professional
  near-copies rose from 34% to 43%, and from 68% to 81% at a stricter line. Every register now needs a style term in
  the reward.
- **A judge reward drifted from people.** rl-v5 won the blind audit 122 to 30 and lost the public scorecard: ParaDetox
  fell from 55.5 to 38.4 and the public 300 from 232 to 223. The judge rewarded heavy rewording. The model's output kept
  0.68 similarity to its input, against 0.82 in the human references. It also wrote out contractions and, in some rows,
  changed the meaning.
- **Human references were noisy.** The meaning judge said the human rewrite lost meaning on 209 of 385 GYAFC rows and
  129 of 279 ParaDetox rows. ParaDetox references often delete the point together with the insult. rl-v7, trained to
  match them, deleted criticism along with swearing in 20 rows that both blind judges flagged. rl-v9 trained only on
  the references the judge passed.
- **Repairs in another model's voice.** rl-v10 added 236 Professional rows that a model had repaired. Their wording
  pulled the model away from the human style of the public references. It scored worse than rl-v9 on the public
  300, ParaDetox and the Prompt test.

## App checks that hid the model

- **A number check refused correct corrections (23 October).** It refused any answer that left out a spoken value,
  including "five hundred dollars, make it a hundred euros". 28 dictations fell back to uncleaned text, and the public
  score dropped from 234 to 211. The check now compares values, and the score came back to 230.
- **List and digit checks (22 October).** `ListStructureGuard` rejected lists that the prompt asked for. The digit
  check rejected correct forms such as "Q3 2026" and "half past 10", and accepted a phone number with a missing digit.
- **A short answer instead of a rewrite (13 October).** The model answered a dictated question instead of rewriting it.
  A new check rejects answers that keep too little of the speech. The next day it refused a correct rewrite that had
  reordered the words, so we relaxed its weight for moved words.
- **A word-count rule kept Professional literal (5 November).** A rule in `RewriteAccount` refused faithful word swaps,
  so Professional output through the app stayed closer to the speech than the model wrote it.
- **The app ran the old model (23 October).** Every dictation in one test build ran v5.4, because the new weights were
  never uploaded and the download failed six times. Now we check which model answered before we read a score.

## Training settings that did not matter

- Random seed noise was up to 15 points of 300, so several early "wins" were seeds.
- LoRA rank 64 did no better than rank 32.
- More rows of patterns the model already handled, in rounds 5 and 6, moved nothing.
- GRPO on rows the model already answered well gave 229 against 230.
- Averaging the weights of several seeds was steadier than the best seed, but never beat the shipped model.

## Compression

- Gemma 4 E2B lost most of its fine-tune at 4-bit: 122 matching outputs of 300 at 8-bit, 85 at 4-bit after merging.
- The 4B lost 29 on Disfl-QA and 6 on the Prompt test at 4-bit, so it ships at 6-bit.
- The 2B lost nothing systematic at 4-bit, so it ships at 4-bit.

## Machines and process

- **A full disk (11 to 12 October).** The training PC's Linux side stopped five times. The host drive had 0.04 GB free
  of 592 GB, because 37 runs had each left 4 to 10 GB of merged copies, 176 GB in total. Four of the five stops came as a
  merge started writing 9 GB. We had blamed a closed window and then memory, and both were wrong. Now merged copies are
  deleted after scoring, and every heavy step checks free space first.
- **Starved kernel launches.** The rented GPU containers defaulted to an eighth of a CPU core, and steps took 20 to 40
  seconds instead of 1.5.
- **A profiler that slowed what it measured.** Running the profiler inside the timed window made speeds 30% to 40% too
  low. A speed we had read as a quarter of the H100's peak was really 8.8%.
- **A stop that stopped the wrong job.** Stopping one job also stopped round 10d at step 600. It resumed from its
  checkpoint.
