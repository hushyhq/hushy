---
title: Training data
description: Where the training rows came from, their licences, which models wrote the labels, and the guards that kept test data out.
---

The training data changed three times. In September every row was invented. From October the target side of each row
was real written text from public sources, and a teacher model wrote the spoken side. The meeting-extract experiment in
November used human annotations where they existed and model-written labels elsewhere. None of the data is released.
[How we trained Hushy's models](/models/) gives the reasons.

## Invented sentences in September

The first fine-tuned model, v5.4, learned from invented text only. `scripts/finetune/llm_prompts.py` asked a hosted
model for invented sentences, lists, grammar pairs, corrections and text that needs no change.
`scripts/finetune/templates.py` then roughened each sentence with seeded templates. The templates add fillers,
stutters, restarts, corrections and grammar slips. `swift run murmur-eval finetune prepare` ran the app's own rule
cleaner on both sides, so the model's input was the same draft the app would give it.

The v5.4 set had 7,601 rows: 6,975 for training and 626 for validation. 40% of the rows (3,041) were dictations the
model had to leave unchanged. No row came from a public dataset.

We started with invented text because no public set pairs the app's own draft with the text we want. That choice
turned out to be the main limit of the September models. They learned to copy. [What did not work](/models/lessons/)
has the numbers.

## Public text as the target from October

From October a row's target is text a person really wrote, and a model writes how someone would have said it. Real
written text keeps the variety of real writing. A teacher that writes targets tends to write them all the same way.

Rounds 3 to 8 trained on the open dictation-editing set (CC BY 4.0) for self-corrections, and on the AMI and ICSI
meeting corpora (CC BY 4.0) and Earnings-22 calls (CC BY-SA 4.0) for long speech. Round 3 added 1,202 long rows: 565
from AMI, 507 from Earnings-22 and 130 from ICSI. About 8% of one training source turned out to overlap the Disfl-QA
benchmark, so we removed 118 rows that matched Disfl-QA or DisfluencySpeech. The 2B model the app runs today, round
5 arm D, trained on 7,009 rows.

Round 9 put every task into one 4B model, with 19,978 rows. That set had 8,737 cleanup and tone rows from round 8,
6,418 tone rows written by Qwen3.8-27B, 2,679 meeting rows and 2,144 tool-call rows. A judge read a sample of 400
teacher rows and found 18% unusable. We stopped using Qwen3.8-27B as a teacher after that round.

## The round 10 data behind the shipped 4B

Round 10 rebuilt the set around public text. Every row carries `source`, `licence` (the exact licence string),
`licence_group` and `source_doc`. The licence groups are:

- **A.** Permissive.
- **B.** Share-alike.
- **C.** Non-commercial or research only.
- **D.** GPL.
- **E.** No licence declared, or a licence we could not confirm.

The plan picked these rows, after the source filters and before the teacher answers were checked:

| Task | Source | Rows | Spoken input | Group |
|---|---|---:|---|---|
| Cleanup | An open dictation-to-text set (Parakeet transcripts) | 8,070 | From the source | B |
| Cleanup | Switchboard (SWDA), restarts and fillers | 1,500 | From the source, repairs removed by rule | C |
| Cleanup | Google text normalisation (numbers, dates, money) | 1,800 | Written by Gemini | D |
| Cleanup | Earnings-21 call speech | 700 | From the source | B |
| Cleanup | HyPoradise GigaSpeech, recogniser corrections | 930 | From the source | A |
| Cleanup | LibriSpeech-PC and TED, punctuation and casing | 1,000 | Lowercased, punctuation removed | A and E |
| Professional | GYAFC, informal to formal | 3,000 | From the source | C |
| Professional | ParaDetox, rude to neutral | 1,000 | From the source | A |
| Professional | Enron email sentences | 4,000 | Written by Gemini | E |
| Casual | Discord dialogues | 2,024 | Written by Gemini | A |
| Casual | SMS messages | 976 | Written by Gemini | E |
| Casual | GYAFC, informal side | 1,500 | Written by Gemini | C |
| Casual | Enron email sentences | 1,500 | Written by Gemini | E |
| Prompt | Chat first turns (WildChat, ShareGPT, OASST1, Arena) | 5,230 | Written by Gemini | A and E |
| Prompt | Coding-agent prompts, GitHub issues, image and video prompts | 2,619 | Written by Gemini | A and E |

The new rows came to 35,849, and groups C, D and E made up 47% of them. Round 10 also kept 8,887 base rows, 2,034
Refined rows and 2,077 tool-call rows from round 9. It dropped the 4,722 tone rows that Qwen3.8-27B had written.

The set that trained had 49,469 rows, about 47 million tokens, with 1,548 more held out for evaluation. Besides the
table above it had these parts:

- A jargon part of 4,199 rows across finance, medicine, software, engineering, law, product, science and brand names,
  with 581 terms. Each field has 110 rows where an everyday word such as "safe" or "swift" must stay lowercase.
- 3,386 meeting notes that Gemini wrote from public transcripts. They replaced the round 9 meeting rows.
- 549 Professional rewrites by Gemini and 1,913 Casual rewrites by a GPT model.

The shipped 4B is round 10d. It trained on 52,659 rows, with 1,247 more held for evaluation during training. Round 10d
is round 10 after four repairs: fewer verbatim speech targets, corrections written into the spoken side, filler
patterns, and clause restarts. [Training history](/models/history/) describes each repair.

Two filters ran on the targets. Tone targets could not contain email addresses, URLs or phone numbers. A spelling check
removed targets with typos, because a clean spoken input with a misspelt target teaches the model to misspell. That
check cut the coding-agent prompts from 2,356 to 609.

## Meeting-extract data in November

The meeting-extract adapter reads a chunk of a meeting transcript and lists decisions, actions, open questions and
changes. Its data came from public meeting corpora: 2,752 chunks of about 2,000 words, 5.1 million words in total.

| Corpus | Licence | Chunks |
|---|---|---:|
| AMI | CC BY 4.0 | 158 |
| ICSI | CC BY 4.0 | 302 |
| NOTSOFAR | CC BY 4.0 | 72 |
| ELITR | CC BY-NC-SA 4.0 | 448 |
| QMSum, committee part | Non-commercial or unclear | 272 |
| MeetingBank | CC BY-NC-SA 4.0 | 1,500 |

AMI and ICSI have human links from summary sentences to the words that support them. They gave 358 and 229 gold
records. Of those, 139 and 98 were weak, because the linked words only partly support the record. The other corpora have no
gold, so models wrote the labels. A code validator then dropped any record whose quote was not word for word in one
turn, whose owner was not a speaker, or whose due date was not said. A Claude Sonnet judge read 401 records and found
4.0% invented. The judge and most labellers were the same model family, so the true error rate is probably higher.

The clean set had 1,124 training rows and 131 validation rows. Only 398 training rows come from the commercial-safe
corpora (AMI, ICSI and NOTSOFAR). Run A trained on those. Run B trained on all of them, so its weights cannot ship.

## Which models wrote the data

| Model | What it wrote |
|---|---|
| Qwen3.8-27B (Apache-2.0), on one rented H100 | Round 9 tone rows and labels. Retired after round 9 |
| Gemini models (Google) | Round 10 spoken inputs for tone and Prompt rows, and meeting notes |
| A GPT model (OpenAI) | Tone rows and the first meeting-extract labels |
| Claude Sonnet (Anthropic) | Meeting-extract labels, and samples judged for every teacher |

Claude Sonnet wrote tone rows too literally, so it judged rows more than it wrote them. Models also judged the
training rows and the candidate models. [How we measured](/models/measurement/) covers those judges.

## Guards that kept test data out

A model that trains on its test set scores well and learns nothing. These guards ran on every build:

- **An 8-word overlap screen.** Round 10 compared every row with 117 test files. It dropped about 120 new rows, 179
  round 9 tool-call rows and 71 meeting windows.
- **A path guard.** `scripts/finetune/pathguard.py` and the Swift `FinetunePathGuard` refuse to read held-out,
  benchmark and meeting-test paths, both as given and after resolving symlinks. Each build writes `manifest.json`
  with `heldoutProof.forbiddenPathsTouched`. `scripts/finetune/cuda/train.sh` refuses to train unless that count
  is 0.
- **A sealed-set guard.** `scripts/sealed_guard.py` and the Swift `SealedEvalGuard` check files against the hashes in
  `Evals/sealed-sets.json`.
- **The app's own checks.** `TrainingPairCheck` and `OutputGuard` reject a target that the app would refuse at run
  time. In round 7 they dropped 53 of 1,031 new rows.
- **A meeting leakage check.** `scripts/meeting-extract/leakage_check.py` found 0 hits over 1,255 rows from 577
  meetings. Train and validation were split by whole meeting team. All 28 AMI meetings in our test sets, and 43 more
  from the same teams, stayed out of training.

Only public or invented text went to the rented GPUs and to the hosted teacher models. Test sets and anything from a
real dictation stayed on the Mac.

## Sources we looked at and did not use

We surveyed many more sets than we trained on. Some we left out for their licence. ECTSum is GPL-3.0, LMSYS-Chat-1M
and xLAM are gated, and DialogSum and SAMSum are non-commercial. Others did not fit the task. LocalView and DistrictView
council transcripts (CC0) have no labels. Disfl-QA (CC BY 4.0) was a test set only and never a training source.
