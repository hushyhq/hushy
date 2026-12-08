---
title: Training history
description: Every training round from September to November 2026, with its data, its scores and whether it shipped.
---

This is the record of the runs, oldest first, in four parts. Scores on the public 300 are exact matches out of 300,
with the October scorer unless a row says otherwise. A gap under about 15 points is within the noise between seeds.
[How we measured](/models/measurement/) explains the tests.

## The September cleanup model

The first task was narrow. The model was to remove fillers and false starts and fix punctuation, while keeping the
speaker's own words. Rows were invented. The bar was Apple's on-device model on our development suites.

| Run | Base | Result | Outcome |
|---|---|---|---|
| v3.1 | Qwen3.5-0.8B, Qwen3-1.7B, Qwen3.5-2B | Trained in 15 to 25 minutes each, to compare bases | The 2B was the base for what followed |
| v4, v5 | Qwen3.5-2B | Grammar 55 and 53 on the development suite, against Apple's 57 | Not shipped |
| v5.1 | Qwen3.5-2B | Left every correct dictation alone, grammar 54 | Not shipped |
| v5.2 | Qwen3.5-2B | Grammar 60, but deleted whole clauses before a hedge | Rejected |
| v5.3 | Qwen3.5-2B | Passed the development suites, then changed 2 and 4 of 30 correct dictations in a blind check | Rejected |
| v5.4 | Qwen3.5-2B, 6,975 rows | Blind check of 88 cases: Clean 63, Polished 67, unchanged 30 of 30 and 29 of 30, about four times faster than Apple's model | Shipped on 28 September 2026 |
| v5.5 | Qwen3.5-2B | More careful, but weaker grammar | Not shipped |

v5.4 later scored 137 of 300 on the public test, against 234 for the October 2B. It had learned to copy. Early October
went into prompts, guards and a small Mac-trained adapter on top of v5.4. None of it shipped.
[What did not work](/models/lessons/) covers that work.

## Rewrite to intent from October

On 10 October 2026 the task changed. The model now writes what the person meant, in text that reads as typed, keeping
every fact. A pilot showed both sides of that change. Judges rated its output 4.38 out of 5 for reading as typed,
against 2.44 for v5.4. It kept every fact in only 1 of 8 long passages. The rounds that followed worked on that second
number while keeping the first.

| Date | Round | Base and data | Public 300 and other results | Outcome |
|---|---|---|---|---|
| 10 to 11 Oct | Gemma 4 E2B trials, Qwen pilot | Gemma 4 E2B, Qwen3.5-4B | Gemma 211 at 8-bit, 126 at 4-bit | Chose Qwen3.5-4B on 11 October |
| 11 to 12 Oct | Round 3 | 4B QLoRA, 6,184 rows with 1,202 long rows | 232 (previous 203). Long test 27 of 64 passages intact. Seed 11 scored 221 | Not shipped. On facts, 8 passages better, 17 worse |
| 12 to 13 Oct | Round 4, arms A to D | 4B, 6,081 to 7,009 rows, four data mixes | Arm D 218 at 4-bit, 230 at 6-bit | Arm D became the base mix |
| 15 Oct | Round 5 arm D on the 2B | 2B, 7,009 rows | 217 at 4-bit | Behind a hidden setting |
| 15 Oct | GRPO on arm D | 4B, 100 steps on arm D's own rows | 229 at 6-bit, against 230 | No gain |
| 17 Oct | Round 5 | 7,344 rows, 335 new checked rows | 2B 220 at 4-bit, 4B 223 at 6-bit | No gain |
| 19 Oct | 2B trained longer | 2B, 2 epochs at learning rate 2e-4 | 234 at 4-bit, 228 at bf16 | This is today's 2B |
| 18 to 19 Oct | 4B trained longer | 4B, 3 epochs or learning rate 5e-5 | 218 to 225 at 6-bit | 4B stayed on arm D |
| 20 to 21 Oct | Round 6, seeds and soups | 2B, 7 seeds, averaged weights | Seed mean 226, soups 229 and 231 | No gain |
| 22 Oct | Default | 2B round 5 arm D | 234 through the app. Median wait 0.26 s | Became the default model |
| 24 Oct | Round 7 | 2B, 7,963 rows, 3 seeds and a soup | 227 to 235, numbers 47 to 48 of 48 | Nothing adopted |
| 26 Oct | Round 9 | 4B, one model for all tasks, 19,978 rows | 230, Disfl-QA 225 | Not shipped. 18% of teacher labels unusable |
| 27 Oct | Round 10 | 4B, 49,469 rows of public text | 204, Disfl-QA 243 | Not shipped. Data faults |
| 27 Oct | Round 10f | Round 10 without Switchboard, GigaSpeech, Earnings-21 and the four public Casual parts, 8,783 rows | 187, Disfl-QA 239 | Corrections missing |
| 27 Oct | Round 10c | Round 10f plus 5,371 corrections that change a value, and 1,577 Prompt rows | 198, Disfl-QA 269 | Kept spoken openers |
| 27 Oct | Round 10b | Round 10c plus 8,163 rows with fillers put in, 597 spoken openers removed, and 1,657 Prompt rows | 225, Disfl-QA 250 | Not shipped. Showed 4-bit was too lossy for the 4B |
| 27 Oct | Round 10d | Round 10b plus 1,383 clause restarts and 3,239 judged Prompt rows, 52,659 rows | 234 at bf16, 232 through the app at 6-bit | Shipped as the 4B |

Round 10d's other scores, at 6-bit: GYAFC 70.1 BLEU (the 2B 68.3), ParaDetox 54.5 (45.3) and CoEdIT 55.4 (54.1).
Through the app against the 2B, it scored 47 against 44 on numbers, 47 against 42 on Prompt and 53 against 47 on
misheard words. Trained on the same data, the 2B scored 213, below the shipped 2B's 226, so the 2B stayed on round 5.

## Reinforcement learning on the 4B in November

Every run started from round 10d and used GRPO. [Training recipe](/models/recipe/) describes the reward. None shipped.
The November scorecard scored round 10d again at 6-bit, with GYAFC 73.4, ParaDetox 55.5 and public 300 232. Its
GYAFC and ParaDetox numbers differ from the October ones above, so compare scores only within one table.

| Date | Run | What changed | Result | Outcome |
|---|---|---|---|---|
| 3 Nov | rl-v1, rl-v2 | Reward for meaning only | Professional near-copies rose from 34% to 43%, and 68% to 81% at a stricter line | Stopped at 56 and 75 steps. A copy keeps the meaning |
| 3 Nov | rl-v3 | Meaning times register, for Professional and Refined, 150 steps | Held-out pass 57% to 69%. Blind audit preferred rl-v3 98 to 51 | Default and Refined became more literal |
| 3 Nov | rl-v4 | Register judge for every register, 250 steps | Held-out pass 53.5% to 69.4%, Professional 37.6% to 65.3%. Blind audit 121 to 39 | Replaced by rl-v5 |
| 3 Nov | rl-v5 | GDPO, meaning 2, register 1, copy 1 | Blind audit 122 to 30. Public 300 232 to 223, ParaDetox 55.5 to 38.4 | Failed the public scorecard |
| 3 Nov | rl-v6 | Added a match-to-reference reward | Public 300 219, ParaDetox 49.5 | Worse than round 10d in five places |
| 4 Nov | rl-v7 | Match reward only, 120 steps | Public 300 235, GYAFC 75.4, ParaDetox 59.0, Disfl-QA 309 | Best scorecard. Both blind judges saw Professional lose meaning |
| 4 Nov | rl-v8 | rl-v7 plus 40 steps on misheard repeats | Fixed 1 of 4 slips, public 300 230 | Not shipped |
| 4 Nov | rl-v9 | Meaning 2, register 1, match 1, trained only on references the meaning judge passed | Blind audits 72 to 31 and 69 to 26. Disfl-QA 270 to 310, GYAFC 73.4 to 75.5, public 300 232 to 230, ParaDetox 55.5 to 54.0 | Best candidate. Failed "never worse" by small margins |
| 4 Nov | rl-v10 | rl-v9 plus 45 steps on 236 repaired Professional rows | Public 300 227, Prompt 44 | Worse |
| 5 Nov | rl-v9 through the app | Same model in the app | Golden 51 of 68 against round 10d's 55 | Not shipped |

The rl-v9 losses on the public 300 were small and specific. Row by row it lost 10 and gained 8. Half of the losses were
style, such as "9:00 AM" or a colon. The others were two corrections resolved to the wrong value, two kept fillers and
one dropped word.

## Meeting extraction in November

The last experiment was a LoRA adapter on round 10d that lists the decisions, actions, open questions and changes in a
chunk of a meeting. Prompts alone could not lift round 10d past Apple's on-device model on meeting notes. Both runs used
rank 32, alpha 64, learning rate 1e-4, 10,240-token packs and loss on the answer only.

Results on the AMI test, 14 meetings:

| System | Decisions found | Actions found | Unsupported items |
|---|---|---|---|
| Run A, 398 commercial-safe rows | 18 of 61 (30%) | 9 of 27 (33%) | 2 of 120 (2%) |
| Run B, 1,124 rows | 16 of 61 (26%) | 10 of 27 (37%) | 1 of 115 (1%) |
| Round 10d with an extraction prompt | 16 of 61 (26%) | 7 of 27 (26%) | 12 of 100 (12%) |
| Apple's on-device model | 18 of 61 (30%) | 11 of 27 (41%) | 14 of 170 (8%) |

Neither run invented an owner. Run A matched Apple's model on decisions with a quarter of its unsupported rate, and
found two fewer actions. No gap is larger than its interval. Almost three times the data in Run B did not raise
recall. Run B trained on non-commercial data, so its weights cannot ship.

The app now runs Run A as `meeting-extract-v1c`. A later fix made every meeting call decode with the adapter. After
that fix, the adapter found 23 of 61 decisions and 7 of 27 actions on the same AMI test, with 3 of 99 records
unsupported and no invented owners. The adapter is on Hugging Face as
[HushyHq/hushy-meeting-extract-v1c](https://huggingface.co/HushyHq/hushy-meeting-extract-v1c).
