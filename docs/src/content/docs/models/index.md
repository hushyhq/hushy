---
title: How we trained Hushy's models
description: The story of Hushy's own models, from a first fine-tune that learned to copy to the 4B that ships, with what each step can teach you about your own.
---

Hushy turns speech into text in two steps. A speech recogniser, NVIDIA's Parakeet, writes down what it heard. A small
language model on the Mac then rewrites that into the text the person meant to type. This section is about the second
model.

We trained it between late September and early November 2026. The last run finished on 7 November 2026, and we have
stopped retraining. Most of the runs failed. We kept those runs in these pages, with their scores, because each failure
changed a decision you will have to make too.

## What the model does

These are real answers from the 4B model that ships. We invented the sentences.

| Someone says | The model writes |
|---|---|
| um so the the launch is on tuesday no wait wednesday and we need uh about forty chairs | The launch is on Wednesday, and we need about 40 chairs. |
| can you send the revised budget to priya by tuesday no no thursday the venue needs a deposit of five hundred dollars before uh they will hold the room for us | Can you send the revised budget to Priya by Thursday? The venue needs a deposit of $500 before they will hold the room for us. |
| okay so for the trip i need three things a phone charger my passport and uh the blue folder | For the trip I need three things:<br>- A phone charger<br>- My passport<br>- The blue folder |
| is the printer on the third floor still broken | Is the printer on the third floor still broken? |

Small as they look, these rows show most of the job. The model drops fillers, keeps only the corrected day, writes
numbers as digits, and makes a list when the speaker sets one up. It rewrites a question instead of answering it. And
through all of that, every fact has to survive.

The app can also ask for a tone. The five are Default, Refined, Casual, Professional and Prompt, which is a request
written for an AI assistant. Tones are the part we never finished. Asked for Professional, the same model gave back
this:

| Someone says | The model writes |
|---|---|
| i can't take this on right now you keep changing the plan and it's a mess | I can't take this on right now. You keep changing the plan, and it's a mess. |

The text is clean, but you would not send it to a client. We spent ten reinforcement learning runs on this problem and
shipped none of them.

*We ran the released 6-bit weights on 25 December 2026 with greedy decoding, outside the app and without its checks.*

## The whole job in one picture

<figure class="journey not-content" aria-label="Six steps in a loop. Decide the job, build rows, check rows, train, convert, measure. Test sets are kept apart and touch only the last step. A worse result sends you back to the rows.">
<ol>
<li><b>Decide the job</b><span>Write the rule and ten examples by hand.</span></li>
<li><b>Build rows</b><span>Pair what was said with what should be written.</span></li>
<li><b>Check rows</b><span>Code drops lost facts. A judge reads a sample.</span></li>
<li><b>Train</b><span>Add a small adapter to an open model.</span></li>
<li><b>Convert</b><span>Shrink it to 4 or 6 bits for the Mac.</span></li>
<li class="measure"><b>Measure</b><span>Score the exact file that would ship.</span></li>
</ol>
<div class="notes">
<p class="tests"><b>Test sets</b> stay apart from the start. They touch step 6 only.</p>
<p class="back"><b>Worse on any test?</b> Go back to step 2. The rows are the usual cause.</p>
</div>
</figure>

<style>
.journey { margin: 1.5rem 0; padding: 1.25rem; border: 1px solid var(--sl-color-gray-5); border-radius: 0.5rem; font-size: var(--sl-text-sm); }
.journey ol { list-style: none; counter-reset: step; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(3, 1fr); gap: 1.25rem 2rem; }
.journey li { counter-increment: step; position: relative; padding: 0.75rem 0 0; border-top: 2px solid var(--sl-color-accent); }
.journey li b { display: block; color: var(--sl-color-white); font-size: var(--sl-text-base); }
.journey li b::before { content: counter(step) ". "; font-variant-numeric: tabular-nums; }
.journey li span { color: var(--sl-color-gray-2); }
.journey li:not(:last-child)::after { content: "\2192"; position: absolute; right: -1.6rem; top: -0.85rem; color: var(--sl-color-gray-3); font-size: 1.1rem; }
.journey .notes { display: grid; grid-template-columns: repeat(2, 1fr); gap: 0.75rem 2rem; margin-top: 1.25rem; }
.journey .notes p { margin: 0; padding: 0.6rem 0.75rem; border-radius: 0.25rem; color: var(--sl-color-gray-2); background: var(--sl-color-gray-6); }
.journey .notes b { color: var(--sl-color-white); }
.journey .measure { border-top-style: dashed; }
.journey .tests { border: 1px dashed var(--sl-color-accent); }
.journey .back { border: 1px solid var(--sl-color-gray-5); }
@media (min-width: 40.01rem) {
.journey li:nth-child(3)::after { display: none; }
}
@media (max-width: 40rem) {
.journey ol, .journey .notes { grid-template-columns: 1fr; }
.journey li:not(:last-child)::after { content: "\2193"; right: 0; top: 0.5rem; }
}
</style>

We trained more than 60 models this way. You might expect the training itself to take the time, but it was the short
step. Round 10 trained for 61 minutes, and building and checking its rows took about a day.

## The story

**We decided to fine-tune, not to build.** Training a model from nothing was out of reach. On 27 September an open
2B model, used as it comes, passed 60 of our 68 test cases, and Apple's on-device model passed 64. The gap was small
enough to train away. [Training recipe](/models/recipe/) has the rule we set before we measured.

**The first model learned to copy.** We trained on 6,975 invented rows, and 40% of them had an answer identical to the
input, because we wanted to teach restraint. The model shipped on 28 September. A public test later gave it 137 of 300.

**We changed the job on 10 October.** Instead of tidying what the person said, the model should write what they meant.
We rebuilt the rows around that rule. On 22 October a 2B model with 234 of 300 replaced the first one.

**We rented a bigger GPU and made a bigger mistake.** A teacher model, which is a larger model that writes training
rows, wrote thousands of answers for a 4B. A judge then read 400 of them and found 18% unusable. The 4B didn't ship.

**Round 10 went wrong first and then right.** We used text people had really written as the answers. The score fell
from 230 to 204, because some of that text was speech with its fillers still in it. We measured each part of the data,
removed the bad parts and added what was missing. Four repairs in one day took the score to 234, and that model ships.
[Training history](/models/history/) shows each step.

**Reinforcement learning made better writing and worse scores.** Ten runs in early November rewarded the model for
keeping the meaning and matching the tone. Two blind judges preferred the best of them to the model we ship. But it lost
small amounts on public tests, so it stayed out of the app. [Reinforcement learning](/train/reinforcement/) explains the
method.

**The last run was a small one that worked.** An adapter trained on 398 rows lists the decisions and actions in a
meeting. On the same test, 3 of its 99 items had no support in the meeting, against 14 of 170 for Apple's model. It ships too.

## Where to go next

If you have not trained a model yet, do that first, and the rest of this section will mean more.

- [Train your first model](/learn/first-model/) runs on your Mac.
- [Meeting extract](/train/meeting-extract/) is a full recipe with public data and no API key.

If you came with a question, start with the page that answers it.

| Your question | Page |
|---|---|
| What makes a good row, and how do I make thousands? | [Training data](/models/data/) |
| Which model and which settings should I start with? | [Training recipe](/models/recipe/) |
| How do I know that the new model is better? | [How we measured](/models/measurement/) |
| What happened in each run? | [Training history](/models/history/) |
| Which mistakes can I skip? | [What did not work](/models/lessons/) |

## The models the app runs

Both models are LoRA fine-tunes of Qwen3.5 base models, which Alibaba publishes under Apache-2.0. The app picks one
from the Mac's memory and chip.
[`ModelRegistry.swift`](https://github.com/hushyhq/hushy/blob/main/Sources/MurmurCore/LanguageModel/ModelRegistry.swift)
pins each model's files.

| Model id | Base | Stored as | The app uses it |
|---|---|---|---|
| `hushy-cleanup-4b-r10d-6bit` | Qwen3.5-4B, round 10d | 6-bit MLX, 3.42 GB | By default on Macs with 24 GB or more and a Pro, Max or Ultra chip |
| `hushy-cleanup-2b-r5d2blr2-4bit` | Qwen3.5-2B, round 5, arm D | 4-bit MLX, 1.06 GB | On every other Mac with 16 GB or more, and while the 4B downloads |

Through the app on an M4 Pro, the 4B answered in 0.40 s at the median and 0.87 s at the 90th percentile. The 2B
answered in 0.16 s and 0.34 s. On the 300-case public dictation test that was our main measure, both scored 232
exact matches through the app on 27 October 2026.

If the model is missing or fails, the app falls back to Apple's on-device model and then to rules only. The model's
answer also passes the app's own checks before anyone sees it. [Cleanup and guards](/how-it-works/cleanup-and-guards/)
explains those checks.

For meeting notes, the app also applies a LoRA adapter, `meeting-extract-v1c`, to the 4B.

## What we release

The weights of both models and of the meeting adapter are on Hugging Face. The 2B is under CC BY-SA 4.0, which allows
commercial use. The 4B and the adapter are under CC BY-NC 4.0, which allows non-commercial use only.

- [HushyHq/hushy-cleanup-4b-r10d-6bit](https://huggingface.co/HushyHq/hushy-cleanup-4b-r10d-6bit)
- [HushyHq/hushy-cleanup-2b-r5d2blr2-4bit](https://huggingface.co/HushyHq/hushy-cleanup-2b-r5d2blr2-4bit)
- [HushyHq/hushy-meeting-extract-v1c](https://huggingface.co/HushyHq/hushy-meeting-extract-v1c)

The 2B's public sources all allow commercial use, and CC BY-SA 4.0 follows the strictest of them. The 4B learned from more
sources. Its licence follows the most restrictive of those, the research-only rows. It doesn't resolve every input, because
some rows come from a GPL-3.0 set and some have no stated licence. Each model card has a licence section with the details.
Read it before you use the weights.

The repository holds the trainer, the September and early October configs, the meeting-extract builders, the scorers
and the `murmur-eval` tool. For commercial use, take the 2B, or train your own model with the
[public recipes](/train/overview/).
