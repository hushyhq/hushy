---
title: Convert and run
description: Turn a trained adapter into a model file for your Mac, try it on your own sentences, and choose between 4, 6 and 8 bits.
---

Training left you with an adapter, a small file that is useless without the model it was trained on. This page turns the
two into one model that runs on your Mac. You will merge on the GPU machine, convert on the Mac, and then talk to it.

The examples use the cleanup config. For the meeting recipe, change `cleanup-public` to `meeting-extract-public` in every path.

:::note[What we have run]
We use `convert_mlx.sh` and both ways to try a model on our own models. We have not taken an adapter from the public configs through this
page, because we have not trained them from start to end.
:::

## 1. Merge the adapter

On the GPU machine, run this with the config you trained with:

```bash
python scripts/finetune/cuda/merge.py --config training/configs/cleanup-public.yaml
```

It loads the original model at full precision, adds the adapter to its weights, and saves an ordinary model. You should see
`merged model → .build/runs/cleanup-public-qwen3.5-4b/merged` at the end.

The folder is about 9 GB for a 4B. Check that you have the space before you start. A full disk stopped our training PC five times, and
four of those were during a merge. Copy the folder to the same path on the Mac.

## 2. Convert to MLX

On the Mac, choose a size. MLX is Apple's library for running models on Apple silicon.

```bash
scripts/finetune/convert_mlx.sh .build/runs/cleanup-public-qwen3.5-4b/merged .build/models/cleanup-4b-6bit 6
```

The last number is the bits for each weight. It can be 4, 5, 6 or 8, and 4 is the default. Fewer bits make a smaller and
faster file, but they also round away more of what you trained.

| Our models | 4 bits | 6 bits | What we lost at 4 bits |
|---|---|---|---|
| Qwen3.5-2B | 1.06 GB | | Nothing that we could measure |
| Qwen3.5-4B | | 3.42 GB | 29 of 500 on a test of spoken corrections |

Start with 6 bits for a 4B and 4 bits for a 2B. Then convert at a second size and score both. The script prints the folder size when it
finishes, and writes `SHA256SUMS` next to the weights. It leaves out the vision part of the model, so the result reads text only.

## 3. Try it from Python

This is the quickest look. It uses the environment that `venv.sh` made in [Set up](/train/setup/).

First write out the prompt the model was trained with, and a few sentences of your own.

```bash
python3 training/chat_rows.py --write-prompt-file .build/cleanup-prompt.txt
cat > cases.jsonl <<'EOF_CASES'
{"id": "1", "spoken": "um so the the launch is on tuesday no wait wednesday and we need uh about forty chairs"}
{"id": "2", "spoken": "is the printer on the third floor still broken"}
EOF_CASES
```

Save this as `try_model.py`:

```python
import json
import sys

from mlx_lm import generate, load

model, tokenizer = load(sys.argv[1])
system = open(".build/cleanup-prompt.txt").read().split("--- system turn ---\n")[1].strip()
for line in open("cases.jsonl"):
    case = json.loads(line)
    prompt = tokenizer.apply_chat_template(
        [{"role": "system", "content": system},
         {"role": "user", "content": f"Transcript: {case['spoken']}\nOutput:"}],
        tokenize=False, add_generation_prompt=True, enable_thinking=False)
    print(case["id"], generate(model, tokenizer, prompt=prompt, max_tokens=600))
```

Then run it.

```bash
"$(scripts/finetune/venv.sh)" try_model.py .build/models/cleanup-4b-6bit
```

Our shipped 4B gives this:

```text
1 {"text":"The launch is on Wednesday, and we need about 40 chairs."}<|im_end|>
2 {"text":"Is the printer on the third floor still broken?"}<|im_end|>
```

Look at the second line. The model wrote the question down and didn't answer it. If yours answers, it has not learned
the job. Then try sentences with a number, a name, a "not" and a correction, because a mistake there changes what the
person said.

The prompt must be the one you trained with, word for word. If a model suddenly seems bad, check that first.

## 4. Try it with the app's own engine

`murmur-eval` runs the model with the same Swift code as the app. That is the result to trust, and it gives you a file to score. Build
MLX's GPU code once. It needs Xcode and Apple's Metal Toolchain.

```bash
xcodebuild -downloadComponent MetalToolchain
swift build --product murmur-eval
scripts/build-mlx-metallib.sh
```

Then run your cases.

```bash
swift run murmur-eval intent-run --model .build/models/cleanup-4b-6bit --cases cases.jsonl \
  --system .build/cleanup-prompt.txt --out out.jsonl
```

It prints the median time for each passage, the tokens per second and the peak memory. `out.jsonl` has one line for each case, with the
answer in `text`. Use invented or public sentences only.

For a meeting model, use the scorer in [Meeting extract](/train/meeting-extract/#6-convert-and-score) instead.

## 5. Score it, then decide

A few good sentences feel convincing and prove little. [Measure accuracy](/measure/accuracy/) shows how to score the
file on a few hundred cases. Score the base model too, converted in the same way. Without that number you cannot say
what your training did.

## 6. Use it in the app

The app reads its models from a list in
[`ModelRegistry.swift`](https://github.com/hushyhq/hushy/blob/main/Sources/MurmurCore/LanguageModel/ModelRegistry.swift). Each entry has the
place to download from, the size and hash of every file, the licence and the prompt to use. To add your model, add an entry and build the
app. We have not tried this with a model from the public configs, so expect to read some Swift.

## When something goes wrong

| What you see | Cause | What to do |
|---|---|---|
| `merge.py` stops or the machine freezes | No space on the disk, or not enough memory | Free 10 GB. Without a GPU, the merge needs that much system memory too |
| `No such file or directory` for `adapter/` | The config doesn't match the run | Use the config you trained with, from the same folder |
| `Failed to load the default metallib` | The GPU code is missing | Run `scripts/build-mlx-metallib.sh` |
| `has no '--- system turn ---' section` | The prompt file has another layout | Write it with `chat_rows.py --write-prompt-file` |
| Good answers from the merged model, bad ones after conversion | Too few bits for this model | Convert at 6 or 8 bits and compare |
| `Received 2 parameters not in model` | You loaded the copy that the app downloads. It stores one large tensor in two parts | Use the copy on [Hugging Face](https://huggingface.co/HushyHq), or join the parts with `scripts/meeting-extract/unsplit_hosted.py <hosted> <out>` |
