# The logs of 74 training runs

These are the records of 74 fine-tuning runs behind Hushy's models, from 27 September to 25 October 2026. The runs that
stopped early or were beaten are here too. The files hold settings, losses, times and scores. They hold no
training rows.

The lesson [Lab: read 74 real runs](https://docs.tryhushy.com/learn/run-logs/) asks nine questions of these files.

## Files

| File | What it holds |
|---|---|
| `runs.csv` | 74 rows, one for each run |
| `history.csv` | 6,051 rows, one for each step that the trainer logged |
| `explore.py` | Lists runs, compares them and draws their curves. It needs Python 3.9 and no packages |
| `test_explore.py` | Tests the tool, and tests every number in the lesson against the files |
| `how-built/` | The script that made the two CSV files, its hand-kept list of names and scores, and the check for private text |

## Look around

```bash
cd training/runs
python3 explore.py list
python3 explore.py show 2b-lr2e-4-s7
python3 explore.py compare 2b-lr2e-4-s7 2b-4ep-s7
python3 explore.py compare 2b-lr2e-4-s7 2b-4ep-s7 --svg curves.svg
python3 explore.py seeds --score public300_bf16
python3 explore.py loss-vs-score --where base_model=Qwen3.5-2B
python3 -m unittest test_explore.py
```

## Columns of runs.csv

An empty cell means that we have no record. It does not mean zero.

| Column | Meaning |
|---|---|
| `run` | Short name. `s7` at the end means seed 7 |
| `name` | The same in words |
| `group` | The experiment that the run belongs to |
| `date` | The day the run finished |
| `base_model` | The model that training started from. `Qwen3.5-2B (cleanup v4)` is our own earlier model |
| `precision` | How the frozen base was held. `bf16` is 16 bits a weight. `4-bit base` is QLoRA |
| `lora_rank`, `lora_alpha` | Size and scale of the adapter |
| `learning_rate` | The peak rate, after warm-up |
| `epochs_asked` | The most passes over the rows that the config allowed |
| `seed` | Fixes the random order of the rows and the first adapter weights |
| `rows_per_update` | Batch size times accumulation steps |
| `max_row_tokens` | The longest row allowed, in tokens. Longer rows were skipped |
| `train_set`, `train_rows` | Version of the training rows, and how many trained. Runs with one `train_set` had the same rows |
| `valid_set`, `valid_rows` | The same for the validation rows. **Compare losses only between runs with the same `valid_set`** |
| `steps_planned`, `steps_run` | Weight updates that the config asked for, and updates done. Fewer done means that early stopping ended the run |
| `epochs_run` | Passes over the rows by the last step |
| `minutes` | Training time, with the validation checks. Loading and merging are not in it |
| `peak_memory_gb` | The most GPU memory that PyTorch held |
| `gpu` | The card |
| `best_valid_loss`, `best_step`, `best_epoch` | The lowest validation loss, and where it was. The trainer kept this checkpoint, and this is the one that was scored |
| `last_valid_loss` | Validation loss at the last check |
| `public300_4bit`, `_5bit`, `_6bit`, `_8bit`, `_bf16` | Exact answers on a public test of 300 dictations, with the weights stored at that size |
| `config` | Name of the config file. Many are in [`scripts/finetune/cuda/configs/`](../../scripts/finetune/cuda/configs/) |
| `note` | Anything that would mislead you |

`explore.py` works out three more: `steps_per_minute`, `steps_left` (planned minus run) and `minutes_saved` (the time that
the steps left would have taken).

## Columns of history.csv

| Column | Meaning |
|---|---|
| `run`, `step`, `epoch` | Which run, and how far it was |
| `train_loss` | Average loss since the last logged step, on rows that it trained on. Logged every 10 steps |
| `valid_loss` | Loss on the validation rows, checked about four times an epoch |
| `learning_rate` | The rate at that step |
| `grad_norm` | Length of the gradient, which is the size of all the slopes together, before the update |

## Read these before you trust a number

- **Two clocks are wrong.** `sep-v4-2b` and `act-v1` were interrupted and resumed, and `minutes` covers only the last part.
- **26 runs have no score on the public 300.** Eighteen are from September, and they did other jobs or were scored on other tests.
- **The validation rows do not test the main job.** The 255 rows called `oct` hold no row with the rewrite instruction,
  which is the job that the public 300 tests. We kept them so that the losses stay comparable from round to round.
- **`4b-r4d-s11` has no 6-bit score.** A later note of ours gives 219 at 6 bits. The measurement was 219 at 4 bits.
- **Scores were counted with one scorer**, the second version. `sep-v54-2b` ran with its own prompt, because it was
  trained for a different job.
- **The trainer's last line is left out.** After training, it reloads the best checkpoint and measures it again, under the
  number of the last step. In a chart that looks like a sudden improvement.
- **The learning rates check out.** Warm-up over the first 5% of the planned steps and then a cosine to zero gives the
  logged value at every step of every run.

## How the files were made

`how-built/build_runs.py` reads the summary file that `train_cuda.py` writes at the end of each run, and the config that
started it. It copies the columns above and nothing else. Names, notes and scores come from `how-built/catalog.csv`. The
summaries are not in this repository, so you can read the script but not run it on them. It works on your own runs, if
you train with `train_cuda.py`.

`how-built/check_private.py` fails if any cell is something other than a number, a setting or a plain label.
