---
title: Training history
description: The turning points of six weeks of training, and then every round with its data, scores and outcome.
---

What does a real training project look like from start to end? Mostly, like a list of things that didn't work. Ours had
more than 60 trained models, and three of them ship.

This page has the turning points first and the full record after them. The main score is public 300, the number of exact
matches out of 300 dictations. A gap under about 18 can be noise between seeds. [How we measured](/models/measurement/)
explains the tests.

## The score over time

<figure class="runs not-content">
<figcaption>Public 300, exact matches out of 300. The marked runs shipped.</figcaption>
<ol>
<li class="ship" style="--v:137"><span>v5.4, 28 Sep</span><i></i><b>137</b></li>
<li style="--v:232"><span>Round 3, 12 Oct</span><i></i><b>232</b></li>
<li style="--v:230"><span>Round 4 arm D, 13 Oct</span><i></i><b>230</b></li>
<li class="ship" style="--v:234"><span>2B trained longer, 19 Oct</span><i></i><b>234</b></li>
<li style="--v:230"><span>Round 9, 26 Oct</span><i></i><b>230</b></li>
<li style="--v:204"><span>Round 10, 27 Oct</span><i></i><b>204</b></li>
<li style="--v:187"><span>Round 10f, 27 Oct</span><i></i><b>187</b></li>
<li style="--v:198"><span>Round 10c, 27 Oct</span><i></i><b>198</b></li>
<li style="--v:225"><span>Round 10b, 27 Oct</span><i></i><b>225</b></li>
<li class="ship" style="--v:234"><span>Round 10d, 27 Oct</span><i></i><b>234</b></li>
<li style="--v:230"><span>rl-v9, 4 Nov</span><i></i><b>230</b></li>
</ol>
<p><i class="key"></i> Shipped. v5.4, round 3 and the 2B are scored at 4 bits, round 4 and rl-v9 at 6 bits, and rounds 9 and 10 at bf16. rl-v9 started from round 10d, which scored 232 at 6 bits.</p>
</figure>

<style>
.runs { margin: 1.5rem 0; padding: 1rem 1.25rem; border: 1px solid var(--sl-color-gray-5); border-radius: 0.5rem; font-size: var(--sl-text-sm); }
.runs figcaption { font-weight: 600; color: var(--sl-color-white); margin-bottom: 0.75rem; }
.runs ol { list-style: none; margin: 0; padding: 0; display: grid; gap: 0.4rem; }
.runs li { display: grid; grid-template-columns: 11.5rem 1fr; align-items: center; column-gap: 0.75rem; margin: 0; position: relative; }
.runs li span { color: var(--sl-color-gray-2); }
.runs li i { display: block; height: 0.9rem; width: calc((100% - 2.75rem) * var(--v) / 300); background: var(--sl-color-gray-4); border-radius: 0 4px 4px 0; }
.runs li b { position: absolute; left: calc(12.25rem + (100% - 12.25rem - 2.75rem) * var(--v) / 300 + 0.5rem); font-variant-numeric: tabular-nums; color: var(--sl-color-white); font-weight: 600; }
.runs .ship i, .runs .key { background: var(--sl-color-accent); }
.runs .key { display: inline-block; width: 0.75rem; height: 0.75rem; border-radius: 2px; vertical-align: -1px; }
.runs p { margin: 0.9rem 0 0; color: var(--sl-color-gray-2); }
@media (max-width: 40rem) {
.runs li { grid-template-columns: 1fr; }
.runs li span { grid-row: 1; grid-column: 1; }
.runs li b { position: static; grid-row: 1; grid-column: 1; justify-self: end; }
}
</style>

## The turning points

### 28 September. Each fix broke something else

The first job was narrow: remove fillers, fix punctuation, keep the speaker's words. We trained on seven versions of the
data in about a day, and each repair broke something else. v5 fixed one habit, and started to put "a" in front of the
items of a list. v5.2 beat Apple's model on grammar, but it had learned to delete whole clauses before "I think". v5.4
was one case behind Apple's model on grammar, 56 against 57. It matched Apple's on the sealed check at four times the
speed, and it shipped.

**What it teaches.** Expect every fix to have a side effect. Read the answers that changed, not only the score.

### 10 October. The wrong job, done well

v5.4 did what we asked, and the result still read like speech. So the fault was in what we had asked. From now on, the
model would write what the person meant. A first try with the new rule read far better, 4.38 out of 5 against 2.44, but
it kept every fact in only 1 of 8 long passages. The rounds that followed worked on that second number.

**What it teaches.** The definition of the job matters more than any setting. When the results are right and still not
what you want, rewrite the definition.

### 19 October. The fix was a setting, for once

Adding 335 new rows had left the 2B at 220. Doubling its learning rate gave 234, and 229 and 220 with two more seeds. It
shipped on 22 October, and the app still uses it on every Mac that the 4B doesn't fit.

**What it teaches.** Check that the model has trained enough before you write more rows.

### 26 October. A teacher we had not checked

Round 9 trained the 4B on every job at once, with thousands of rows from a teacher model. It scored 230, but its tones
hardly changed the text. Then a judge read 400 of the teacher's rows and found 18% unusable. The tone rows were near
copies, so the model had learned just what it was shown.

**What it teaches.** Judge a teacher on a sample before its rows train anything.

### Round 10 in one day

Round 10 used text people had written as the answers, and scored 204, well below round 9. On 27 October we measured
each part of the data, and then trained four more times before the day was over.

| Round | What the last one had shown | What we changed | Public 300 | Disfl-QA, of 500 |
|---|---|---|---:|---:|
| 10 | | 49,469 rows, public text as answers | 204 | 243 |
| 10f | Answers kept "okay so" and Casual copied | Dropped 8,783 rows of raw speech and chat | 187 | 239 |
| 10c | Corrections were not resolved | Added 5,371 corrections that change a value | 198 | 269 |
| 10b | Spoken openers stayed | Added 8,163 rows with more kinds of filler, and removed openers from 597 answers | 225 | 250 |
| 10d | Restarted clauses stayed, prompts were weak | Added 1,383 clause restarts and 3,239 checked Prompt rows | **234** | **272** |

Look at the second row: the score fell before it rose. Dropping bad rows also dropped the only rows that showed some
skills. All the training and scoring of that day cost about $26 on a rented GPU.

**What it teaches.** Measure what each part of the data teaches, change one thing, and train again the same day. Four
short attempts taught us more than one large plan.

### 29 October to 5 November. The judges and the tests disagreed

At the end of October we trained more versions on new tone rows. In every one, Professional drifted from what the
speaker meant. Examples were not enough for tone, so we tried reinforcement learning. The first two runs learned that a
copy keeps the meaning. The fifth won a blind comparison 122 to 30, and lost 9 points on public 300. The ninth won 72 to
31 and 69 to 26, and lost a little on four parts of the scorecard. That was the best we had, and inside the app it
passed fewer cases than the model it was meant to replace.

**What it teaches.** The model learns the reward, not what you meant by it. Keep tests that the reward cannot see.

### 7 November. A small win, and the end

The last job was to list decisions and actions from meetings. An adapter trained on 398 rows found as many decisions as
Apple's model, with 2 unsupported items in 120 against 14 in 170. Almost three times as many rows didn't improve it. We
shipped it and stopped training.

**What it teaches.** More rows of the same kind stop helping sooner than you expect.

## Do this in your own project

1. Keep a log. One line for each run, with the date, the data, the one change, the scores and the decision.
2. Record the runs that failed. One day you will ask why you rejected something, and your memory will give you the wrong
   answer.
3. Name the test, its version and the bit width next to every score.
4. Decide the outcome in words such as "not shipped, corrections missing", and let that pick the next change.

## The full record

### The September cleanup model

The rows were invented, and the model to beat was Apple's on-device model, on our own sets.

| Run | Base | Result | Outcome |
|---|---|---|---|
| v3.1 | Qwen3.5-0.8B, Qwen3-1.7B, Qwen3.5-2B | Trained in 15 to 25 minutes each, to compare bases | The 2B was the base for what followed |
| v4 | Qwen3.5-2B, 5,514 rows | Grammar 55 of 64, against Apple's 57 | Not shipped |
| v5 | Qwen3.5-2B, 5,999 rows, one epoch | Grammar 53. Added "a" to the items of a list | Not shipped |
| v5.1 | Qwen3.5-2B, 5,999 rows | Left every correct dictation alone, grammar 54 | Not shipped |
| v5.2 | Qwen3.5-2B, 6,251 rows | Grammar 60, but deleted whole clauses before a hedge | Rejected |
| v5.3 | Qwen3.5-2B, 6,252 rows | Passed the open sets, then changed 2 and 4 of 30 correct dictations in a sealed check | Rejected |
| v5.4 | Qwen3.5-2B, 6,975 rows | Grammar 56. Sealed check of 88 cases: Clean 63, Polished 67, unchanged 30 of 30 and 29 of 30, about four times faster than Apple's model | Shipped on 28 September 2026 |
| v5.5 | Qwen3.5-2B, 6,980 rows | More careful, but weaker grammar | Not shipped |

v5.4 later scored 137 of 300 on the public test. Early October went into prompts, guards and a small adapter trained on the
Mac, all on top of v5.4. None of it shipped. [What did not work](/models/lessons/) covers that work.

### Rewrite to intent from October

| Date | Round | Base and data | Public 300 and other results | Outcome |
|---|---|---|---|---|
| 10 to 11 Oct | Gemma 4 E2B trials, Qwen pilot | Gemma 4 E2B, Qwen3.5-4B | Gemma 211 at 8-bit, 126 at 4-bit | Chose Qwen3.5-4B on 11 October |
| 11 to 12 Oct | Round 3 | 4B QLoRA, 6,184 rows with 1,202 long rows | 232 (previous 203). Long test 27 of 64 passages intact. Seed 11 scored 221 | Not shipped. On facts, 8 passages better, 17 worse |
| 12 to 13 Oct | Round 4, arms A to D | 4B, 6,081, 6,418, 6,624 and 7,009 rows, each arm adding one kind | 213, 216, 210 and 218 at 4-bit. Arm D 230 at 6-bit | Arm D became the base mix |
| 15 Oct | Round 5 arm D on the 2B | 2B, 7,009 rows | 217 at 4-bit | Behind a hidden setting |
| 15 Oct | GRPO on arm D | 4B, 100 steps on arm D's own rows | 229 at 6-bit, against 230 | No gain |
| 17 Oct | Round 5 | 7,344 rows, 335 new checked rows | 2B 220 at 4-bit, 4B 223 at 6-bit | No gain |
| 19 Oct | 2B trained longer | 2B, 2 epochs at learning rate 2e-4 | 234 at 4-bit, 228 at bf16 | This is today's 2B |
| 18 to 19 Oct | 4B trained longer | 4B, 3 epochs or learning rate 5e-5 | 218 to 224 at 6-bit | 4B stayed on arm D |
| 20 to 21 Oct | Round 6, seeds and averaged weights | 2B, 7 seeds | Seed mean 226, averages 229 and 231 | No gain |
| 22 Oct | Default | 2B round 5 arm D | 234 through the app. Median wait 0.26 s | Became the default model |
| 24 Oct | Round 7 | 2B, 7,963 rows, 3 seeds and their average | 227 to 235, numbers 47 to 48 of 48 | Nothing adopted |
| 25 Oct | Round 8 | 8,737 cleanup and tone rows | No score. We stopped it while it was queued | Its rows went into round 9 |
| 26 Oct | Round 9 | 4B, one model for all tasks, 19,978 rows | 230, Disfl-QA 225 | Not shipped. 18% of teacher labels unusable |
| 27 Oct | Round 10 | 4B, 49,469 rows of public text | 204, Disfl-QA 243 | Not shipped. Data faults |
| 27 Oct | Round 10f | Round 10 without Switchboard, GigaSpeech, Earnings-21 and the four public Casual parts, 40,686 rows | 187, Disfl-QA 239 | Corrections missing |
| 27 Oct | Round 10c | Round 10f plus 5,371 corrections that change a value, and 1,577 Prompt rows, 51,000 rows | 198, Disfl-QA 269 | Kept spoken openers |
| 27 Oct | Round 10b | Round 10c plus 8,163 rows with fillers put in, 597 spoken openers removed, and 1,657 Prompt rows, 51,077 rows | 225, Disfl-QA 250 | Not shipped. Showed 4-bit was too lossy for the 4B |
| 27 Oct | Round 10d | Round 10b plus 1,383 clause restarts and 3,239 judged Prompt rows, 52,659 rows | 234 and Disfl-QA 272 at bf16, 232 through the app at 6-bit | Shipped as the 4B |
| 29 Oct | Round 11 | 4B with new tone rows. Three data mixes, two averages, one trained on its own answers, one fresh from the base | Professional drifted from the speaker's meaning in every one | None shipped |
| 2 Nov | Weight edit | Round 10d, changed directly along a "meaning" direction, with no training | Meaning kept 236 against 232, Professional drift 60 to 65 | No effect |

[Training recipe](/models/recipe/#what-moved-the-score-and-what-did-not) lists every 2B setting we tried between 15 and
19 October.

Round 10d's other scores, at 6-bit: GYAFC 70.1 BLEU (the 2B 68.3), ParaDetox 54.5 (45.3) and CoEdIT 55.4 (54.1). Through the
app against the 2B, it scored 47 against 44 on numbers, 47 against 42 on Prompt and 53 against 47 on misheard words. Trained
on the same data, the 2B scored 213, below the shipped 2B's 226, so the 2B stayed on round 5.

### Reinforcement learning on the 4B in November

Every run started from round 10d and used GRPO. [Reinforcement learning](/train/reinforcement/) describes the reward. The
November scorecard scored round 10d again at 6-bit, with GYAFC 73.4, ParaDetox 55.5 and public 300 232. Its GYAFC and
ParaDetox numbers differ from the October ones above, because Professional ran with the app's newer prompt line. Compare
scores only within one table.

| Date | Run | What changed | Result | Outcome |
|---|---|---|---|---|
| 3 Nov | rl-v1, rl-v2 | Reward for meaning only | Professional near-copies rose from 34% to 43%, and 68% to 81% at a stricter line | Stopped at 56 and 75 steps. A copy keeps the meaning |
| 3 Nov | rl-v3 | Meaning times tone, for Professional and Refined, 150 steps | Held-out pass 57% to 69%. Blind audit preferred rl-v3 98 to 51 | Default and Refined became more literal |
| 3 Nov | rl-v4 | Tone judge for every tone, 250 steps | Held-out pass 53.5% to 69.4%, Professional 37.6% to 65.3%. Blind audit 121 to 39 | Replaced by rl-v5 |
| 3 Nov | rl-v5 | Each reward normalised first (GDPO), meaning 2, tone 1, copy 1 | Blind audit 122 to 30. Public 300 232 to 223, ParaDetox 55.5 to 38.4 | Failed the public scorecard |
| 3 Nov | rl-v6 | Added a match-to-reference reward | Public 300 219, ParaDetox 49.5 | Worse than round 10d in five places |
| 4 Nov | rl-v7 | Match reward only, 120 steps | Public 300 235, GYAFC 75.4, ParaDetox 59.0, Disfl-QA 309 | Best scorecard. Both blind judges saw Professional lose meaning |
| 4 Nov | rl-v8 | rl-v7 plus 40 steps on misheard repeats | Fixed 1 of 4 slips, public 300 230 | Not shipped |
| 4 Nov | rl-v9 | Meaning 2, tone 1, match 1, trained only on references the meaning judge passed | Blind audits 72 to 31 and 69 to 26. Disfl-QA 270 to 310, GYAFC 73.4 to 75.5, public 300 232 to 230, ParaDetox 55.5 to 54.0 | Best candidate. Failed "never worse" by small margins |
| 4 Nov | rl-v10 | rl-v9 plus 45 steps on 236 repaired Professional rows | Public 300 227, Prompt 44 | Worse |
| 5 Nov | rl-v9 through the app | Same model in the app | Golden 51 of 68 against round 10d's 55 | Not shipped |

The rl-v9 losses on the public 300 were small and specific. Row by row it lost 10 and gained 8. Half of the losses were style,
such as "9:00 AM" or a colon. The others were two corrections resolved to the wrong value, two kept fillers and one dropped
word.

### Meeting extraction in November

The last experiment was a LoRA adapter on round 10d that lists the decisions, actions, open questions and changes in a chunk
of a meeting. Prompts alone could not lift round 10d past Apple's on-device model on meeting notes. Both runs used rank 32,
alpha 64, learning rate 1e-4, 10,240-token packs and loss on the answer only. Run A stopped early and kept the checkpoint
from the end of its first epoch.

Results on the AMI test, 14 meetings:

| System | Decisions found | Actions found | Unsupported items |
|---|---|---|---|
| Run A, 398 commercial-safe rows | 18 of 61 (30%) | 9 of 27 (33%) | 2 of 120 (2%) |
| Run B, 1,124 rows | 16 of 61 (26%) | 10 of 27 (37%) | 1 of 115 (1%) |
| Round 10d with the app's notes prompt | 16 of 61 (26%) | 7 of 27 (26%) | 12 of 100 (12%) |
| Apple's on-device model | 18 of 61 (30%) | 11 of 27 (41%) | 14 of 170 (8%) |

Neither run invented an owner. No gap in recall is larger than its range, so the clear gain is fewer unsupported items. Run B
trained on non-commercial data, so its weights cannot ship.

The app now runs Run A as `meeting-extract-v1c`. A later fix made every meeting call decode with the adapter. After that fix,
the adapter found 23 of 61 decisions and 7 of 27 actions on the same test, with 3 of 99 records unsupported and no invented
owners. The adapter is on Hugging Face as
[HushyHq/hushy-meeting-extract-v1c](https://huggingface.co/HushyHq/hushy-meeting-extract-v1c).
