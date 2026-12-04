# Episode 10: Does a 26B model at 1 bit fit in 8 GB?

Inkling 2 Mini (Thinking Machines) is a 26.4B mixture-of-experts model with 3.4B active parameters (128 experts, 8
active) and a looped core: the middle 12 of its 24 layers run three times. It takes text and image input, sets its
thinking with `reasoning_effort`, and is Apache-2.0. AtomicChat publishes "AD" GGUFs that give each tensor its own
type; the experts hold 94% of the weights and carry the compression.

Two files of the same revision (`c598e1f`) run on the PC with the RTX 2060 Super:

- `inkling2-mini-iq1s`: AD-IQ1_S, 6.88 GB, 1-bit experts, all on the GPU. Its card reports the same next token as
  the BF16 79.5% of the time.
- `inkling2-mini-q4k`: AD-Q4_K, 16.5 GB, the experts in RAM with the MoE cache, the way `qwen3.6-35b-a3b` runs
  here. Its card reports 96.3%.

They run next to two models of episode 08: `ornith1.5-9b` (9B dense, Q4_K_M) and `qwen3.6-35b-a3b` (35B MoE, Q3, MoE
cache), with the same GGUF, sampling, seed and thinking budget (2048 tokens) as there.

The questions:
- Does the 1-bit file fit on an 8 GB card, and how does it score?
- How much does it lose against the 4-bit file of the same model?
- Does either beat `ornith1.5-9b` and `qwen3.6-35b-a3b`, in score and in speed?

Batteries: v4 of `agent`, `chat_pt` and `rag` (`cases/versions.csv`), 3 runs per model. The battery version is in
`battery_version` in `results/scores.csv` and under `results/verdicts.md`.

llama.cpp: v1.1.1 (build 12977) for every run. Episode 08 ran on v1.0.0, so the two comparison models are run again
here; their episode 08 scores are not mixed into these results.

## Results

Pending.
