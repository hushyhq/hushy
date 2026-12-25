---
title: How fine-tuning works
description: Tokens, loss, LoRA, epochs and quantisation in plain words, with one real training row followed all the way through.
---

You can train your [first model](/learn/first-model/) without this page. Read it when you want to know what the
commands did.

## A model predicts the next piece of text

A language model reads text and predicts what comes next, one **token** at a time. A token is a word or a piece of a
word. The model picks a token, adds it to the text, and predicts again. A whole answer is that loop, repeated.

The numbers inside the model that turn text into a prediction are its **weights**. Qwen3-0.6B, the model in the first
lesson, has about 600 million of them. Someone else already set those weights by training on a very large amount of
text. That stage is **pre-training**. It costs far more than a person can spend, and you do not repeat it.

**Fine-tuning** starts from those weights and changes them a little, with examples of one job.

## An example is an input and the answer you want

Here is one real row from the first lesson:

| Part | Text |
|---|---|
| Instruction | Rewrite the spoken question as the speaker meant it. Remove false starts, fillers and anything the speaker corrected. |
| Input | How is income inequality generally viewed by organizations no sorry how is it viewed by workers? |
| Answer | How is income inequality generally viewed by workers? |

You never write the rule "drop the words before *no sorry*". You show 2,000 pairs like this one, and the model works
the rule out. That is why fine-tuning suits jobs that are easy to show and hard to describe.

## Training turns mistakes into small changes

One training **step** does four things:

1. The model reads a few rows. That group is a **batch**.
2. For every token in each answer, it says how likely it thought the correct token was.
3. Those likelihoods become one number, the **loss**. A confident right answer gives a loss near 0. A confident wrong
   answer gives a large one.
4. Every trainable weight moves a tiny amount in the direction that makes the loss smaller.

The **learning rate** sets how far the weights move in step 4. One pass over all your rows is an **epoch**. With 2,000
rows and a batch of 4, an epoch is 500 steps.

The first lesson counts the loss on the answer only. The instruction and the input are given to the model, so there is
nothing to learn from predicting them. The setting is called `mask_prompt`.

## LoRA trains a small add-on

You could let every weight move. For a 4-billion-weight model that takes a lot of memory, and it can damage skills you
wanted to keep.

**LoRA** (low-rank adaptation) freezes the original weights and adds two small matrices beside each large one. Only the
small ones train. In the first lesson they come to 10 million numbers, 1.7% of the model. The result is a separate file
called an **adapter**, about 40 MB.

The **rank** is the width of those small matrices. A higher rank can hold a more complicated change and takes more
memory. We used 16 in the lesson and 32 for our own models. Rank 64 gave us no measurable gain.

**QLoRA** is the same idea on top of a base model stored at 4 bits, which is how a 4B model fits on a 12 GB graphics
card.

## Held-out rows tell you whether it learned or memorised

A model can lower its loss by learning the rule, or by memorising your rows. The training loss looks the same in both
cases. So you keep some rows away from training:

- **Validation rows** are checked during the run. When their loss stops falling while the training loss keeps falling,
  the model has started to memorise. That is **overfitting**.
- **Test rows** are used once you have finished, to count right answers. If you use them to make choices, they turn
  into validation rows, and you need new test rows.

[Read your results](/learn/read-results/) shows what each case looks like in a real run.

## Quantisation makes the model small enough to ship

Trained weights use 16 bits each. **Quantisation** stores them with fewer, often 4 or 6. A 4B model drops from about
8 GB to between 2 and 3.5 GB, and it runs faster on a Mac.

The cost is precision. A fine-tune is a small change, and rounding can wipe out part of it. One of our Gemma runs
matched the reference on 122 of 300 cases at 8 bits and on 85 after conversion to 4 bits. Always test the exact file
you plan to use.

## When not to fine-tune

Try these first, because they take minutes:

1. **A better instruction.** Write down what a good answer is, then test it on 50 cases.
2. **Examples in the prompt.** Three to five pairs often fix the format.
3. **A larger model**, if speed, cost and privacy allow it.

Fine-tune when a prompt has stopped helping, when you need a small and fast model to do one job well, or when the text
must stay on the device. Fine-tuning is a poor way to add facts. If the model needs to know your documents, put the
right passage in the prompt.

Next, [train your first model](/learn/first-model/).
