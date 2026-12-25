---
title: Glossary
description: The training words used on this site, each in one or two sentences.
---

| Word | Meaning |
|---|---|
| Adapter | The small file that LoRA training produces. You load it on top of the base model or merge it in. |
| Base model | The model you start from. Ours are Qwen3.5-2B and Qwen3.5-4B. |
| Batch | The rows the model reads in one step. |
| bf16 | A 16-bit number format. It is the usual precision for training on recent GPUs. |
| Checkpoint | A copy of the training state saved during a run, so that you can stop, resume or go back. |
| Distillation | Training a small model on a larger model's outputs. See Teacher model. |
| Early stopping | Ending a run when the validation loss has not improved for a set number of checks. |
| Epoch | One pass over all the training rows. |
| Eval | A test you can run again: fixed inputs, a fixed way to score, one number. |
| Gradient accumulation | Adding up several small batches before one weight update, so that a small GPU can act as if the batch were larger. |
| Gradient checkpointing | Recomputing values instead of storing them. It saves memory and costs time. |
| GRPO | A reinforcement learning method. The model writes several answers to one input, a reward scores them, and training favours the better ones. |
| Held-out set | Rows that never enter training. |
| JSONL | A text file with one JSON object on each line. Training rows use it. |
| Leakage | A test row, or a near copy of one, that is also in the training data. It makes the score too good. |
| Learning rate | How far each step moves the weights. |
| LoRA | Training small added matrices while the original weights stay frozen. |
| Loss | How surprised the model was by the correct answer. Lower is better. |
| Mask | To leave part of a row out of the loss. Prompts are usually masked. |
| Merge | To add an adapter into the base weights, which gives one ordinary model. |
| MLX | Apple's machine learning library for Apple silicon. |
| Overfitting | Memorising the training rows instead of learning the rule behind them. |
| Packing | Putting several short rows into one long sequence, so that no computing goes to padding. |
| Quantisation | Storing weights with fewer bits to save memory and time. |
| QLoRA | LoRA on a base model that is stored at 4 bits. |
| Rank | The width of the LoRA matrices. |
| Seed | The number that fixes the random choices in a run, such as row order. |
| SFT | Supervised fine-tuning: training on pairs of input and wanted answer. |
| Step | One batch and one weight update. |
| Teacher model | A larger model that writes or checks training rows for a smaller one. |
| Token | A word or a piece of a word. Models read and write tokens. |
| Volume | Storage that stays after a rented GPU shuts down. |
