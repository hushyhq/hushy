#!/usr/bin/env python3
"""Every sum in the lesson https://docs.tryhushy.com/learn/by-hand/ , in the same order. No packages needed.

    python3 training/from-scratch/by_hand.py
"""

from math import exp, log, sqrt


def softmax(scores):
    powers = [exp(s) for s in scores]
    return [p / sum(powers) for p in powers]


def show(name, values):
    print(f"  {name:34s}", "  ".join(f"{v:7.3f}" for v in values))


print("1. From scores to a loss. Words: coffee, tea, Tuesday. The right word is tea.")
scores, right = [2.0, 1.0, 0.0], [0, 1, 0]
odds = softmax(scores)
show("scores", scores)
show("e to the power of each", [exp(s) for s in scores])
show("odds", odds)
print(f"  loss = -log(odds of tea)            {-log(odds[1]):7.3f}")
slopes = [o - r for o, r in zip(odds, right)]
show("slope of each score = odds - right", slopes)
moved = [s - g for s, g in zip(scores, slopes)]
show("scores after one step, rate 1", moved)
show("odds after the step", softmax(moved))
print(f"  loss after the step                 {-log(softmax(moved)[1]):7.3f}")

print("\n2. Backpropagation through two weights. x = 2, target = 1.")
x, first, second, target, rate = 2.0, 0.5, 3.0, 1.0, 0.01


def forward(a, b):
    middle = max(0.0, a * x)            # the bend: negative numbers become 0
    return middle, b * middle


middle, out = forward(first, second)
loss = (out - target) ** 2
d_out = 2 * (out - target)
d_second = d_out * middle
d_middle = d_out * second
d_first = d_middle * (1 if middle > 0 else 0) * x
print(f"  forward: middle {middle}, out {out}, loss {loss}")
print(f"  backward: out {d_out}, second {d_second}, middle {d_middle}, first {d_first}")
nudged = (forward(first + 0.001, second)[1] - target) ** 2
print(f"  check by nudging the first weight by 0.001: {(nudged - loss) / 0.001:.2f}")
first, second = first - rate * d_first, second - rate * d_second
middle, out = forward(first, second)
print(f"  after one step, rate {rate}: first {first:.2f}, second {second:.2f}, out {out:.3f}, loss {(out - target) ** 2:.3f}")

print("\n3. Attention for one word. Two numbers for each word.")
words, query = ["Spain", "sorry", "Portugal"], [2, 2]
keys, values = [[1, 0], [0, 0], [1, 1]], [[1, 0], [0, 0], [0, 1]]
raw = [sum(q * k for q, k in zip(query, key)) for key in keys]
scaled = [r / sqrt(len(query)) for r in raw]
shares = softmax(scaled)
show("query times key", raw)
show("divided by the root of 2", scaled)
show("shares: " + ", ".join(words), shares)
show("mixed values", [sum(s * v[i] for s, v in zip(shares, values)) for i in range(2)])

print("\n4. The first step of LoRA. W is frozen, A is random, B is zero.")
W, vector, A, B, goal, rate = [[1, 0], [0, 1]], [1, 2], [0.1, 0.3], [0.0, 0.0], [2, 2], 0.5


def lora(B):
    squeezed = sum(a * v for a, v in zip(A, vector))
    return squeezed, [sum(w * v for w, v in zip(row, vector)) + b * squeezed for row, b in zip(W, B)]


squeezed, y = lora(B)
d_y = [2 * (a - g) for a, g in zip(y, goal)]
d_B = [d * squeezed for d in d_y]
d_A = [sum(b * d for b, d in zip(B, d_y)) * v for v in vector]
print(f"  A times x = {squeezed:.1f}, output {y}, loss {sum((a - g) ** 2 for a, g in zip(y, goal)):.2f}")
print(f"  slopes for B {[round(d, 2) for d in d_B]}, slopes for A {[abs(round(d, 2)) for d in d_A]}")
B = [b - rate * d for b, d in zip(B, d_B)]
squeezed, y = lora(B)
print(f"  after one step, rate {rate}: B {[round(b, 2) for b in B]}, output {[round(v, 2) for v in y]}, "
      f"loss {sum((a - g) ** 2 for a, g in zip(y, goal)):.2f}")

print("\n5. The first step of Adam, for three very different slopes. Learning rate 0.01.")
for slope in (24.0, 4.0, 0.001):
    average, spread = 0.1 * slope, 0.001 * slope ** 2                    # beta 0.9 and 0.999, both start at zero
    average, spread = average / (1 - 0.9), spread / (1 - 0.999)          # the correction for starting at zero
    print(f"  slope {slope:7.3f}: plain step {0.01 * slope:.5f}, Adam step {0.01 * average / (sqrt(spread) + 1e-8):.5f}")

print("\n6. Whiteboard sums")
width, layers, middle, vocab, heads, kv_heads, head = 1024, 28, 3072, 151_936, 16, 8, 128
attention = width * heads * head * 2 + width * kv_heads * head * 2
network = 3 * width * middle
print(f"  Qwen3-0.6B: table {vocab * width:,}, layer {attention + network:,}, all {vocab * width + layers * (attention + network):,}")
print(f"  notes kept for each token read (KV cache, 16 bits): {layers * 2 * kv_heads * head * 2:,} bytes")
print(f"  LoRA rank 16: {28 * 16 * (2 * (1024 + 2048) + 2 * (1024 + 1024) + 3 * (1024 + 3072)):,} numbers")
print(f"  4.21 billion weights: 16 bits {4.21 * 2:.1f} GB, 6 bits with groups of 64 {4.21 * 6.5 / 8:.2f} GB, full training {4.21 * 16:.0f} GB")
print(f"  fastest writing: 3.42 GB file, 273 GB a second: {3.42 / 273 * 1000:.1f} ms a token, {273 / 3.42:.0f} tokens a second")
print(f"  a loss of 1.35 is like choosing between {exp(1.35):.1f} equal options")
