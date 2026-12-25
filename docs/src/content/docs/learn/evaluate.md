---
title: Build a test before you train
description: How to make a small test that tells you the truth, what to compare against, and how large a difference has to be before you believe it.
---

Make the test before the training data. Without one, you cannot tell a better model from a lucky one, and you cannot
tell whether you needed to train at all.

## 1. Collect real inputs

Take 100 to 300 inputs of the kind the model will really see. Write the answer you want for each one yourself, or
check it by hand. Include the cases that must stay unchanged, because a model that rewrites everything looks busy and
does damage.

Put these rows in their own file. Never train on them.

## 2. Choose a score a script can compute

Start with the plainest score that fits the job:

| Job | Score |
|---|---|
| One right answer | Exact match, ignoring case and punctuation |
| Several good answers | Checks for what must survive: numbers, names, dates, negations |
| Free rewriting | Checks first, then a person or a model judge on blind pairs |
| Structured output | Does it parse, and is each field right |

The first lesson uses exact match. Exact match is harsh: a good answer in other words counts as wrong. It is also
cheap, and it gives the same result every time, so it is good for comparing two models.

## 3. Score three things before you train

1. **Doing nothing.** Return the input as the answer. On the first lesson's data that scores 1 of 3,630,
   because almost every question has something to fix. Where most inputs are already right, it can score very high.
2. **The base model with your best prompt.** If it is already good enough, stop here.
3. **A larger model with the same prompt.** It shows what is possible, and it may become your teacher.

## 4. Decide how large a difference counts

Two runs of one recipe give two different scores. The random seed alone moved our 300-case test by up to 15 points.
Before you believe a gain:

- Train the winning recipe again with another seed.
- Compare the two models on the same rows. Count the rows where only A is right and the rows where only B is right. If
  those counts are close, you have learned nothing yet.
- Treat a gap smaller than your seed spread as no gap.

[Read your results](/learn/read-results/#measure-your-luck-before-you-trust-a-gain) shows a recipe that won by 16 points with one seed and lost with the next.

## 5. Keep one set for the end

Every time you pick a setting because of a score, a little of that test leaks into your choices. Keep a second set that
you score once, when you think you have finished. We call ours sealed. Nobody reads its rows, and a script refuses to
train on any file that matches its hash.

## Use a model judge with care

A language model can compare rewrites at a scale people cannot. It also has habits. Three rules from our own runs:

- **Test the judge first.** Label 100 or more answers yourself, and check how often the judge agrees.
- **Show pairs in random order, without names.** Ask which is better, whether each keeps the meaning, and why.
- **Do not let one judge both train and grade a model.** One of our runs won a blind audit 122 to 30 against the
  shipped model, and then lost the public tests. It had learned what the judge liked.

## Test what people will use

Score the converted, quantised file, run through the real app with its prompt and checks. On 23 October 2026 one of our
app checks refused correct answers, and the score fell from 234 to 211 of 300. The model had not changed.

[How we measured](/models/measurement/) lists every test we used and what each one caught.

Next, [collect the training data](/learn/data/).
