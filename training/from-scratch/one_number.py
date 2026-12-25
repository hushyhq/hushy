#!/usr/bin/env python3
"""Train the smallest possible model: one number. No packages needed.

    python3 training/from-scratch/one_number.py
    python3 training/from-scratch/one_number.py --rate 0.01     # too fast: it bounces for ever
    python3 training/from-scratch/one_number.py --rate 0.012    # far too fast: it runs away

The job is to turn kilometres into miles. The model is `miles = weight * km`. It starts with a bad weight and is
never told the rule. It only sees examples.
"""

import argparse

EXAMPLES = [(10, 6.2)]          # (kilometres, miles). Add more rows and see what changes.

parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
parser.add_argument("--rate", type=float, default=0.002, help="learning rate: how far each step moves the weight")
parser.add_argument("--steps", type=int, default=12)
args = parser.parse_args()

weight = 0.2
print("step  weight  answer   loss")
for step in range(args.steps + 1):
    loss = slope = 0.0
    for km, miles in EXAMPLES:
        answer = weight * km                    # 1. the model answers
        error = answer - miles                  # 2. how far off is it?
        loss += error ** 2 / len(EXAMPLES)      # 3. one number for "how wrong"
        slope += 2 * error * km / len(EXAMPLES)  # 4. the slope: which way the loss grows, and how fast
    print(f"{step:4d}  {weight:6.3f}  {weight * EXAMPLES[0][0]:6.2f}  {loss:6.3f}")
    weight -= args.rate * slope                 # 5. move the weight a little the other way
