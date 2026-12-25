---
title: Make good training data
description: What a good row looks like, where to get rows, how to write the missing side, and the checks to run before you train.
---

The data decides more than any setting. Most of our failed runs failed because of the rows. This page is the order we
would work in if we started again.

## 1. Write ten rows by hand

Write ten inputs and ten answers. You will find out what you had not decided. Does a list stay a list? Do you fix
grammar? Does a rude sentence stay rude? Write the answers to those questions down. That page becomes your labelling
guide and the first draft of your prompt.

## 2. Match the real input

The input side must look like what the model will get. Our model reads the output of a speech recogniser, so clean
typed text was the wrong input. It has no fillers, no missing punctuation and no misheard names.

If you have real inputs that you are allowed to use, use those. If you do not, take good text and damage it the way
the real world does. See step 4.

## 3. Prefer answers that people wrote

Text from people varies. Text from one model repeats itself, and your model will copy its habits. In round 9, a teacher
model wrote thousands of our answers, and a check of 400 found 18% unusable. In round 10 we turned the job around. The
answer was text that a person had really written, and a model wrote how someone might have said it. A flaw on the input
side does much less harm than a flaw in the answer.

## 4. Fill in the missing side

You will often have one side of the pair. These are the ways to get the other:

| You have | Do this | Watch for |
|---|---|---|
| Good answers | Damage them with code: add fillers, restarts, missing punctuation | Patterns so regular that the model learns your code |
| Good answers | Ask a model to write the messy input | Inputs that are too tidy, or that lost a fact |
| Real inputs | Ask a stronger model to write the answer, then check it | Invented facts and one flat style |
| Real inputs | Write the answers yourself | Your own patience. 200 careful rows beat 2,000 careless ones |

Read the terms of any model you use to write rows. An open model such as Qwen, which is Apache-2.0, can run on a GPU
that you rent. [Rent a GPU](/train/modal/) shows how we did that.

## 5. Decide what the mix teaches

The model learns the proportions as well as the pairs. In September 40% of our rows had an answer identical to the
input. We wanted to teach restraint. We taught copying, and the model stopped repairing things. Count these before
each run:

- the share of rows where the answer equals the input
- how often the answer keeps something you want removed
- how many rows show each skill, including the rare one that you care about

We once had 40,686 rows and only 150 with a spoken correction. In none of them did the correction change a value. The
model kept "Oops, sorry, not five" in its answers until we added 5,371 such rows.

## 6. Check every row with code

Write checks for what must never happen, and drop the rows that fail:

- A number, name, date or "not" in the input is missing from the answer.
- The answer has a fact that is not in the input.
- The answer has a typo, a heading or a phrase such as "Here is the rewritten text".
- The row is longer than the limit you train with. A limit of 4,096 tokens dropped 2,051 of our 3,566 meeting rows
  before we noticed.

Then read 50 random rows yourself, every time. No check finds what you did not think of.

## 7. Keep the test out of the training rows

Public data sets copy each other. About 8% of one of our sources was also in a benchmark that we test on. Compare every
training row with every test row, and drop any that share a run of eight words. Split related rows together. All the
passages from one meeting belong on one side, or the model is tested on a voice and topic it has already seen.

`prepare.py` in the first lesson does a small version. It drops the training rows whose answer is also in the test file.

## 8. Record where each row came from

Put `source` and `licence` on every row from the first day. You will want to remove a source later, and you can only
do that if each row says where it came from. Check that the licence allows training and allows what you plan to do with
the model. `scripts/finetune/licence_filter.py` keeps only the sources that you list.

## How many rows

Start with a few hundred and train. If the model learns the job but misses one kind of case, write more rows of that
kind. More rows of what it can already do change nothing, as
[our own runs show](/learn/read-results/#more-rows-help-until-they-do-not).

For scale: the first lesson uses 2,000 rows for one skill. Our 2B model used about 7,000. Our 4B used 52,659, because it
does five kinds of rewriting, meeting notes and tool calls.

[Training data](/models/data/) has the full record of ours. Next, [choose your settings](/learn/settings/).
