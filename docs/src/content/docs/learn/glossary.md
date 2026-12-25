---
title: Glossary
description: The training words used on this site, each in one or two sentences.
---

| Word | Meaning |
|---|---|
| Activations | The results that a model keeps during training so that it can work out the slopes. |
| Adam, AdamW | The usual optimiser. It keeps a separate step size for each weight. |
| Adapter | The small file that LoRA training produces. You load it on top of the base model or merge it in. |
| Alpha | A LoRA setting. The correction is multiplied by alpha divided by the rank. |
| Attention | The part of a model that lets each token take in information from earlier tokens. |
| Backpropagation | The method that finds the slope for every weight in one sweep backwards through the model. |
| Base model | The model you start from. Ours are Qwen3.5-2B and Qwen3.5-4B. |
| Batch | The rows that the model reads together before a step. |
| bf16 | A 16-bit number format. It is the usual precision for training on recent GPUs. |
| Bit, byte | A bit is one 0 or 1. Eight bits make a byte. |
| Cache (KV cache) | The stored result of reading a prompt, so that the model doesn't read it again for each new token. |
| Chat template | The exact text, with special tokens, that joins the instruction, the input and the answer for one model family. |
| Checkpoint | A copy of the training state saved during a run, so that you can stop, resume or go back. |
| Context | The text that a model can see at once, up to a maximum number of tokens. |
| Distillation | Training a small model on a larger model's outputs. See Teacher model. |
| DPO | A preference tuning method. It learns from pairs of a better and a worse answer. |
| Early stopping | Ending a run when the validation loss has not improved for a set number of checks. |
| Embedding | The list of numbers that stands for a token inside a model. |
| Epoch | One pass over all the training rows. |
| Eval | A test you can run again: fixed inputs, a fixed way to score, one number. |
| GPU | A chip with thousands of small workers that do the same arithmetic on different numbers. Also called a graphics card. |
| Gradient | The slope of the loss for a weight. It says which way makes the loss larger, and how fast. |
| Gradient accumulation | Adding up several small batches before one weight update, so that a small GPU can act as if the batch were larger. |
| Gradient checkpointing | Recomputing values instead of storing them. It saves memory and costs time. |
| GRPO | A reinforcement learning method. The model writes several answers to one input, a reward scores them, and training favours the better ones. |
| Head | One of the parallel parts of an attention layer. Each can look for something else. |
| Held-out set | Rows that never enter training. |
| JSONL | A text file with one JSON object on each line. Training rows use it. |
| Kernel | A small program that runs on a GPU. |
| Layer | One stage of a model. It has attention and a small network. |
| Leakage | A test row, or a near copy of one, that is also in the training data. It makes the score too good. |
| Learning rate | How far each step moves the weights. |
| LoRA | Training small added matrices while the original weights stay frozen. |
| Loss | How surprised the model was by the correct answer. Lower is better. |
| Mask | To leave part of a row out of the loss, so that the model reads it and doesn't learn to write it. Prompts are usually masked. |
| Median, p95 | The middle of a sorted list of times, and the time that 95 of 100 stay under. |
| Memory bandwidth | How many bytes a chip can read from its memory in a second. |
| Merge | To add an adapter into the base weights, which gives one ordinary model. |
| MLX | Apple's machine learning library for Apple silicon. |
| Optimiser | The part of a trainer that decides how far each weight moves. |
| Overfitting | Memorising the training rows instead of learning the rule behind them. |
| Packing | Putting several short rows into one long sequence, so that no computing goes to padding. |
| Parameter | Another word for weight. |
| Pre-training | The first training of a model, on a very large amount of general text. |
| Prefill | The phase in which a model reads the prompt, before it writes. |
| Prompt | The text that you send to a model: the instruction and the input. |
| QLoRA | LoRA on a base model that is stored at 4 bits. |
| Quantisation | Storing weights with fewer bits to save memory and time. |
| Quantised group | The 64 or so weights that share one scale when a model is stored in few bits. |
| Rank | The width of the LoRA matrices. |
| Reward | The score that reinforcement learning tries to raise. |
| Schedule | The plan for the learning rate during a run, such as warm-up and then a slow fall. |
| Seed | The number that fixes the random choices in a run, such as row order. Another seed gives another score. |
| SFT | Supervised fine-tuning: training on pairs of input and wanted answer. |
| Softmax | The step that turns scores into likelihoods that add up to 100%. |
| Speculative decoding | A small model guesses several tokens ahead and the large one checks them in one go. |
| Step | One batch and one weight update. |
| Teacher model | A larger model that writes or checks training rows for a smaller one. |
| Token | A word or a piece of a word. Models read and write tokens. |
| Tokeniser | The program that cuts text into tokens. Each model family has its own. |
| Transformer | The design of nearly all language models: layers of attention and small networks. |
| Volume | Storage that stays after a rented GPU shuts down. |
| Warm-up | A short climb of the learning rate from zero at the start of a run. |
| Weight | One of the numbers inside a model that training changes. |
