---
title: Training data
description: How to choose which side of a row is real, turn written text into believable speech, check rows with code, fix a teacher that writes bad rows, and keep tests out of training.
---

You know what the model should do, and you need a few thousand examples of it. Where do they come from, and how do you
know that they are good?

This page answers both questions with our own rows. It has the methods that held up, the ones that failed, and the
numbers that showed us which was which. [Make good training data](/learn/data/) is the short general version.

## What one row is

A row is one example of the job. It has an input and the answer that you want.

```json
{"spoken": "um send the invoice to marta by tuesday no wait thursday",
 "typed": "Send the invoice to Marta by Thursday.",
 "source": "own-invented", "licence": "your own rows"}
```

Training needs many such pairs, and you almost never find both sides ready made. Few public sets pair a speech
recogniser's text with the text that you want, and we used one only in round 10. So one side usually has to be made, and the
first question is which side should be real.

## Make the answer real and the input artificial

We tried three ways.

| When | Input (what was said) | Answer (what to write) | Result |
|---|---|---|---|
| September | Invented sentence, roughened by templates | The same invented sentence | The model learned to copy. 137 of 300 on the public test |
| Rounds 3 to 8, October | Real speech from meetings and calls, and a public dictation set | Written by a large hosted model, or taken from the set | Up to 234 of 300 with the 2B |
| Round 10, late October | Written by a model, then roughened by code | Text a person had really written | 234 of 300 with the 4B, with tones, prompts and tool calls in one model |

Why does it matter so much? The answer is what the model imitates, word by word. Text from many people varies the way
real writing does. Text from one teacher model has that teacher's habits, and thousands of rows of it teach those
habits. A flaw in the input costs much less, because the model only has to read past it.

There is one trap. Real text is a good answer only when it already reads the way you want the output to read. We once
used transcripts of phone calls as answers, and the model learned to write "okay so". [Lesson 1](/models/lessons/) has
the damage.

## Turn written text into believable speech

Round 10 started with written text, such as emails, chat messages and prompts. For each one, we had to work backwards to
what a person might have said to get it. We did that in three steps.

### Step 1. Ask a model to say it

We gave a teacher model the written text and a mode, and it wrote the speech. These are the rules that mattered most,
quoted from our prompt:

```text wrap
1. Every fact in the target must be spoken: names, numbers, dates, times, amounts, codes,
   file names, requests, conditions, negations and hedges. Never drop one. Never add a fact,
   name, number, place or detail that is not in the target, not even a plausible one.
2. Speak it, don't read it. [...] Vary how much of this you use: some speakers are tidy,
   some ramble.
5. Structure in the target (greetings, lists, numbered steps, sections, sign-offs) must come
   from something said: "hi John", "a couple of things, first…", "the requirements are" [...]

If the target cannot honestly be spoken (mostly code, a table, a pasted log, another language,
or a fragment with no meaning), reply {"spoken": "", "phenomena": [], "skip": "<short reason>"}.
```

Notice the last rule. It gives the teacher a way out. Without one, a teacher that meets a page of code has to make
something up.

What came back kept every fact and still sounded wrong. A blind judge gave its realism between 2.6 and 3.0 out of 5. In
a pilot of 120 rows, 17 to 28 of the 30 in each mode had no "um" or "uh" at all. Ask a model to sound messy, and it
stays tidy.

### Step 2. Add the mess with code, at measured rates

So we stopped asking the model for mess, and added it with a small program. How much mess? We measured it: 2,278
speakers in Switchboard, a corpus of phone calls. From those rates we made three types of speaker, and gave each row one
of them.

| Speaker type | Share of rows | Fillers per 100 words | Repeats | Restarts |
|---|---:|---:|---:|---:|
| Tidy | 35% | 3.6 | 0.7 | 0.8 |
| Average | 45% | 4.8 | 1.3 | 1.3 |
| Rambling | 20% | 6.5 | 2.2 | 1.9 |

Here is what the program does to one invented sentence.

| Version | Text |
|---|---|
| Teacher's speech | the printer on the third floor is out of toner i ordered two cartridges and they should arrive on tuesday |
| Tidy speaker | the printer on the um third floor is out of toner i ordered two cartridges and they should arrive on tuesday |
| Rambling speaker | the printer on the uh third floor is out of toner i i ordered two cartridges and they should arrive on um tuesday |

The program never adds a number, a name or a new value, and it never splits one. Its random choices come from the row's
id, so the same row always gets the same noise.

Then the judge read a sample again. Prompts rose from 2.57 to 3.30 and Professional from 2.83 to 3.40, but dictation
fell from 3.03 to 2.60, probably because people who dictate are tidier than people on the phone. So we halved the rates
for dictation and left a quarter of those rows alone. We didn't record a judge score for that second version.

### Step 3. Add the skill you want to test

Round 10 failed on corrections. The model kept "Oops, sorry, not five". So we counted, and found 150 rows with a spoken
correction in 40,686. In every one of them the speaker repeated the same value. The model had never seen a correction
that corrects anything.

A few lines of code fixed it. Take a row that is already good. Say a wrong value first, then a cue, then the right one.
The answer stays as it was.

```python
import random

DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday"]
CUES = ["no wait", "sorry", "i mean", "or rather"]

def add_correction(spoken, seed):
    """Say a wrong day first, then the right one. The answer does not change."""
    rng = random.Random(seed)
    words = spoken.split()
    spots = [i for i, word in enumerate(words) if word in DAYS]
    if not spots:
        return spoken
    i = rng.choice(spots)
    wrong = rng.choice([day for day in DAYS if day not in words])
    return " ".join(words[:i] + [wrong] + rng.choice(CUES).split() + words[i:])
```

Our version also covered numbers, months and common nouns, and it checked that the wrong value was not in the answer.
The next round had 5,371 such rows, and its score on Disfl-QA, a public test of spoken corrections, rose from 239 to 269
of 500. That round also added Prompt rows, so some of the gain may be from those. Two more patterns followed. One put in
misplaced words and openers ("yeah", "obviously"). The other restarted a whole clause, as in "can you send the plan i
mean can you send the revised budget".

## Check every row with code

Sooner or later, a teacher will drop a number, and in thousands of rows you will not notice. So every spoken input went
through a check before it became a row. These are real results on invented examples.

| Written text | Speech from the teacher | Check |
|---|---|---|
| The invoice is $420 and it is due on Monday. | um the invoice is four hundred and twenty dollars and it's due monday | Pass |
| The invoice is $420 and it is due on Monday. | the invoice is four hundred and it is due on monday | Missing number 420 |
| The invoice is $420 and it is due on Monday. | the invoice from acme is four hundred twenty dollars and it is due on monday at nine | Extra number nine |
| Marta will not join the call. | karen will not join the call | New name not in target |

The check understands spoken numbers, spelled letters, and web addresses read aloud. It also rejects a length that makes
no sense, more than three corrections, and typed formatting such as bullets. On answers we knew to be faithful, it
was wrong 59 times in 19,711.

Other checks looked at the answer side.

- **A spelling check.** The speech is clean, so a typo in the answer teaches the model to make typos. This cut the
  coding-agent prompts from 2,356 to 609.
- **No email address, link or phone number** in a tone answer.
- **The app's own guard.** The app refuses some answers at run time. If it would refuse a training answer, that row only
  teaches the model to be refused. In round 7 the guard dropped 53 of 1,031 new rows. It would also have refused 97 of
  500 of the older ones.
- **Two sources must agree.** For the public dictation set, a row counted as a correction only when a teacher's rewrite
  and the set's own answer had the same words.

The public repository has a set of these checks in
[`scripts/retrain_checks.py`](https://github.com/hushyhq/hushy/blob/main/scripts/retrain_checks.py), and the
[dictation cleanup recipe](/train/cleanup/) runs them.

## When the teacher writes bad rows

In round 9 a teacher model, Qwen3.8-27B, wrote our tone rows, meeting notes and tool calls on a rented GPU. The totals
looked fine. Then a judge read a random sample of 400, taken from each kind of row, and marked 18% unusable. And that
average was hiding something, because the kinds were very different.

| Kind of row | Unusable | What went wrong |
|---|---:|---|
| Tool calls, Refined tone, invented meetings | 0 to 7% | Little |
| Notes on real meetings | 32 to 45% | Suggestions written as decisions, and guessed owners |
| Prompts | 50% | Added "Goal" and "How to check" sections nobody asked for |

Part of the fault was our prompt. It described what the output should look like, and left the hard judgements to the
teacher. When is a suggestion a decision? It didn't say. We rewrote the prompt from the judge's notes, so that each new
rule answers a fault the judge had seen. This is part of the text for meetings:

```text wrap
- Record a decision only when the group agreed or a person with authority decided. A proposal,
  brainstorm idea, preference, presentation finding, possibility or hedge is not a decision [...]
- Give an action item an owner only when that person or speaker label took the task on in the
  transcript. [...] Otherwise leave owner empty.
- No action items from jokes, sarcastic asides, hypotheticals, suggestions nobody accepted, or
  steps done during the meeting.
- Keep every real post-meeting commitment, including small ones [...] do not use caution as a
  reason to omit them.
```

The first three rules all push the teacher to leave things out. The fourth is there to push back.

Three habits made this work.

- **The teacher gets extra instructions, and the student never sees them.** The teacher's prompt is the app's prompt
  plus an addendum. The training row keeps only the app's prompt.
- **Each rule that code can test became a test.** For example, a rewrite may not be longer than 1.6 times its input.
- **We tried the new prompt on a pilot first.** The pilot had the 69 rows that failed and 40 that were good, so we could
  see what it repaired and also what it broke.

We also replaced the teacher. With a Gemini model and the new instructions, a judge rated 35 of 40 meeting notes good, 4
with minor faults and 1 bad. We changed both things at once, so we cannot say how much came from the prompt.

The prompt rows took three tries.

| Prompt rows, 40 judged each time | Good | Minor faults | Bad |
|---|---:|---:|---:|
| Real prompts, used as they were | 6 | 30 | 4 |
| After an automatic clean-up | 13 | 22 | 5 |
| Answers rewritten to our own prompt style | 33 | 7 | 0 |

Real prompts have typos, buried requests and headings that nobody would say. "Use real text" had served us well, and for
this kind of row it was the wrong rule.

## Measure each part before you train

If you mix ten sources and one is bad, the averages will not show you which, or that there is one. Round 10 taught us to
profile every part by itself. This does it for rows with `spoken` and `typed` fields.

```python
from difflib import SequenceMatcher

OPENERS = {"okay", "so", "well", "yeah", "um", "right"}

def profile(rows):
    """What a part of the data will teach: copying, spoken openers, and how much rewording."""
    n = len(rows)
    same = sum(r["spoken"].lower().split() == r["typed"].lower().split() for r in rows)
    opens = sum(r["typed"].lower().split()[0].strip(",.") in OPENERS for r in rows)
    alike = sum(SequenceMatcher(None, r["spoken"].lower().split(), r["typed"].lower().split()).ratio() for r in rows)
    return {"rows": n, "copies": same / n, "answers with a spoken opener": opens / n, "similarity": alike / n}
```

If we had run it first, it would have warned us. 28% of the Switchboard answers opened with "okay", "so" or "well", and
20% kept "I guess" or "you know". A quarter of the public Casual rows were almost the same as their input. The good
Professional rows had a similarity of 0.48 to 0.59 to their input, on our own word measure.

Count skills the same way. List what your tests check, and count the rows that show each one.

## Keep the test out of the training rows

A model that has seen the test scores well and tells you nothing. With public sets, it is easy to let that happen by
accident. About 8% of one source we trained on was also in Disfl-QA, a benchmark we test with. We found it and
removed 118 rows.

The main guard compares runs of eight words.

```python
import re

def runs(text, n=8):
    words = re.findall(r"[a-z0-9']+", text.lower())
    return {" ".join(words[i:i + n]) for i in range(len(words) - n + 1)}

def screen(rows, test_texts):
    """Drop every row that shares eight words in a row with any test text."""
    test_runs = set().union(*(runs(text) for text in test_texts))
    return [r for r in rows if not (runs(r["spoken"]) | runs(r["typed"])) & test_runs]
```

Round 10 compared every row with 117 test files. The screen dropped about 120 new rows, 179 old tool-call rows and 71
meeting windows. We refined it twice, so that it would not drop good rows. It ignored runs such as "mm hmm mm hmm" and
shared prompt wording. And for a long meeting it asked for three shared runs, because a single one can be a common
phrase.

These other guards ran on every build.

- **Split by group, not by row.** All passages from one meeting, and all meetings of one team, go to the same side.
- **A path guard.** [`pathguard.py`](https://github.com/hushyhq/hushy/blob/main/scripts/finetune/pathguard.py) refuses to
  read a file whose path names a held-out set, and follows links to check the real path. Each build writes a list of the
  files it read. `scripts/finetune/cuda/train.sh` refuses to train unless the count of forbidden files is 0.
- **Hashes of the sealed sets.** A guard compares files with the hashes in `Evals/sealed-sets.json`, so a renamed copy is
  refused too.
- **A check on the check.** For the meeting data, we fed a test excerpt in as a training row to see that the leakage
  check caught it. It did. It then found 0 hits in 1,255 real rows.

Only public or invented text went to rented GPUs and hosted teachers. The test sets and anything from a real dictation
stayed on the Mac.

## The rows behind each model

This is the full record. Every row carries its source, its exact licence text and a licence group.

- **A.** Permissive.
- **B.** Share-alike.
- **C.** Non-commercial or research only.
- **D.** GPL.
- **E.** No licence declared, or a licence we could not confirm.

### September to round 9

| Model or round | Training rows | What they were |
|---|---:|---|
| v5.4, the September 2B | 6,975 | Invented sentences, lists, grammar pairs and corrections. 40% needed no change |
| Round 3 | 6,184 | Earlier rows plus 1,202 long ones: 565 from AMI meetings, 507 from Earnings-22 calls, 130 from ICSI meetings |
| Round 5 arm D, the 2B that ships | 7,009 | Round 4's rows, with checked fact rows, 206 list rows and 385 rows on using a note about the person |
| Round 9 | 19,978 | 8,737 cleanup and tone rows, 6,418 tone rows from Qwen3.8-27B, 2,679 meeting rows, 2,144 tool-call rows |

Rounds 3 to 8 used an open dictation-editing set (CC BY 4.0) for corrections. Long speech came from AMI and ICSI (CC BY
4.0) and Earnings-22 (CC BY-SA 4.0).

### Round 10

The plan picked these rows, after the source filters and before the teacher's answers were checked.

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

The set that trained had 49,469 rows, about 47 million tokens, with 1,548 more held out for evaluation. The first try
left out the new Prompt rows, because they had failed the judge. Besides the table above it had these parts:

- A jargon part of 4,199 rows across finance, medicine, software, engineering, law, product, science and brand names,
  with 581 terms. Each field has 110 rows where an everyday word such as "safe" or "swift" must stay lowercase. Without
  those rows a model learns to capitalise the word every time.
- 3,386 meeting notes that Gemini wrote from public transcripts. They replaced the round 9 meeting rows.
- 549 Professional rewrites by Gemini and 1,913 Casual rewrites by a GPT model.

The shipped 4B is round 10d. It trained on 52,659 rows, with 1,247 more held for evaluation during training. Four repairs
led from round 10 to 10d, and [Training history](/models/history/#round-10-in-one-day) lists them with their scores.

### Meeting extract

The meeting-extract adapter reads a chunk of a transcript and lists decisions, actions, open questions and changes. Its
data came from public meeting corpora, cut into 2,752 chunks of about 2,000 words.

| Corpus | Licence | Chunks |
|---|---|---:|
| AMI | CC BY 4.0 | 158 |
| ICSI | CC BY 4.0 | 302 |
| NOTSOFAR | CC BY 4.0 | 72 |
| ELITR | CC BY-NC-SA 4.0 | 448 |
| QMSum, committee part | Non-commercial or unclear | 272 |
| MeetingBank | CC BY-NC-SA 4.0 | 1,500 |

In AMI and ICSI, people had already linked each summary sentence to the words that support it. That gave 358 and 229
records without a teacher. Of those, 139 and 98 were weak, because the linked words only partly support the record. A model
wrote labels for the rest. Code then dropped any record whose quote was not word for word in one turn, whose owner was
not a speaker, or whose due date was not said. A judge read 401 records and found 4.0% invented. The judge and most
labellers were the same model family, so the true rate is probably higher.

We trained on 1,124 rows and on a subset of 398 from the three CC BY 4.0 corpora. The smaller set did as well, and the
adapter that ships came from it. We held out all 28 AMI meetings in our test sets and 43 more from the same teams.

### Which models wrote rows

| Model | What it wrote |
|---|---|
| Claude models (Anthropic) | The September sentences, the typed side of long speech in rounds 3 to 8, most meeting-extract labels, and the judge's verdicts on teacher samples |
| Qwen3.8-27B (Apache-2.0), on one rented H100 | Round 9 tone rows and labels. Retired after round 9 |
| Gemini models (Google) | Round 10 spoken inputs and meeting notes |
| GPT models (OpenAI) | Some checked rows in rounds 4 to 6, Casual rewrites and most Prompt answers in round 10 |

We chose between two teachers by showing a judge both outputs side by side. Separate scores didn't work, because the
same text scored up to 0.5 apart between two runs of one judge. Side by side, one Gemini model beat the other 43 to 5 with
72 ties.

### Sources we looked at and did not use

Some we left out for their licence. ECTSum is GPL-3.0, LMSYS-Chat-1M and xLAM are gated, and DialogSum and SAMSum are
non-commercial. Others didn't fit the task. LocalView and DistrictView council transcripts (CC0) have no labels.
Disfl-QA (CC BY 4.0) was a test set only and never a training source.

## Do this in your own project

1. Write ten rows by hand before you generate any. They become your labelling rule.
2. Make the answer side real where you can, and check that it already reads the way you want.
3. Damage the input with code, at rates you measured on real examples.
4. Write a fact check first, and run every generated row through it.
5. Judge 50 rows of each kind from a new teacher. Look at each kind, not at the average.
6. Profile each source by itself for copies, unwanted words and similarity. Count the rows that show each skill you test.
7. Screen every row against every test text, and split by group.
8. Put `source` and `licence` on each row from the first day.
