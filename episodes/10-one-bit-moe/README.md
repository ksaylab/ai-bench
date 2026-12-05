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

## Results (2026-12-04)

| Model | GGUF | `agent` | `chat_pt` | `rag` | Gen tok/s | s per answer | VRAM |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `inkling2-mini-iq1s@think-2048` | 6.88 GB | 66.7% | 84.8% | 100.0% | 42 | 14.35 | 7594 MiB |
| `inkling2-mini-q4k@think-2048` | 16.5 GB | 83.3% | 95.5% | 100.0% | 16 | 33.87 | 7490 MiB |
| `ornith1.5-9b@think-2048` | | 96.7% | 86.4% | 93.0% | 77 | 6.35 | 7700 MiB |
| `qwen3.6-35b-a3b@think-2048` | | 76.7% | 92.4% | 94.7% | 36 | 21.27 | 7328 MiB |

Gen tok/s is `avg_gen_tok_s` and s per answer is `avg_time_s`, both in the `agent` row of `results/scores.csv`; VRAM
is `peak_vram_mib`. Verdicts are in `results/verdicts.md`. No run has errors.

- **The 1-bit file fits.** `inkling2-mini-iq1s` runs entirely on the GPU and peaked at 7594 MiB, with a 32768-token
  context: at the 128k default the KV cache needed 2176 MiB and the server ran out of memory. It is Good
  for `rag` (100.0% in all 3 runs) and for `chat_pt` (84.8%, easy cases only: 100% easy, 71.4% medium, 88.9% hard),
  and Not good for `agent` (66.7%, 65.0% to 70.0% across runs).
- **Against 4 bits it loses 16.6 points in `agent` and 10.7 in `chat_pt`, and nothing in `rag`.** The ranges do not
  overlap: 65.0–70.0% against 80.0–85.0% in `agent`, 81.8–86.4% against 90.9–100.0% in `chat_pt`. In exchange it
  generates 2.7 times faster (42 against 16 tok/s) and answers an `agent` case in 14.35 s against 33.87 s.
- **Most `agent` failures of both files are the same habit, so they are the model's and not the 1 bit's.** The orders
  or tickets are already in the conversation, from an earlier tool call, and the task is to act on them; instead the
  model looks them up again. All 10 failed executions of `inkling2-mini-q4k` call `get_order` (in
  `refund_late_orders`, it calls `get_order` for O-1002 and O-1003, the two right orders, instead of refunding them),
  and so do 17 of the 20 of `inkling2-mini-iq1s` (13 `get_order`, 3 `list_tickets`, 1 `search_orders`). The 1-bit file
  fails more cases this way (`two_matching_orders`, `ticket_for_oldest_order`, `refund_some_items`) and adds 2 wrong
  priorities and 1 answer with no call. In `chat_pt`, 4 of its 10 failures are a false premise
  (`false_premise_holiday`, `false_premise_states`), a kind of failure the 4-bit file does not have.
- **Against the comparison models.** In score, `inkling2-mini-q4k` is above `qwen3.6-35b-a3b` in all three batteries
  and above `ornith1.5-9b` in `chat_pt` (95.5% against 86.4%) and `rag` (100.0% against 93.0%), but 13.4 points
  below it in `agent`. `inkling2-mini-iq1s` is above both only in `rag`. In speed, `ornith1.5-9b` is the fastest in
  every battery (6.35 s per `agent` answer); then `inkling2-mini-iq1s` (14.35 s), `qwen3.6-35b-a3b` (21.27 s) and
  `inkling2-mini-q4k` (33.87 s). The three runs took 18 min for `ornith1.5-9b`, 1 h 01 for `inkling2-mini-iq1s`,
  1 h 34 for `qwen3.6-35b-a3b` and 2 h 17 for `inkling2-mini-q4k`.
- **The 4-bit file reads the prompt on the CPU.** With the experts in RAM and the server's default op offload, the
  looped layers made llama.cpp reserve a 7.5 GB compute buffer on the GPU at every micro-batch size tried, with or without the
  MoE cache. The preset turns op offload off (`--no-op-offload`) and keeps a 5000 MiB MoE cache; prompt processing then
  runs on the CPU at about 31 tok/s, so the first token of a `rag` answer takes 49.84 s on average, against 2.01 s
  for the 1-bit file. In `rag` it takes 71.57 s per answer.
- **The thinking budget did not always stop the 1-bit file.** The budget message was inserted in 20 of its 183
  answers; in 5 of them (3 in `close_after_business_days`, `deadline_tiradentes` and `false_premise_holiday`) it went
  on thinking afterwards, up to 15294 more characters of reasoning, and its longest answer took 7590 tokens. Four of
  the 5 passed. No other model kept thinking after the message (2 cut answers for `inkling2-mini-q4k`, 5 for
  `ornith1.5-9b`, 15 for `qwen3.6-35b-a3b`). The scores count these answers as they came.
- The two comparison models moved by at most 3.3 points against episode 08 (v1.0.0), with the same presets, and the
  average tok/s changed by at most 4.9%. One verdict changed: `ornith1.5-9b` in `chat_pt` from Unstable to Good for,
  with the same average (86.4%) and a narrower range. In all six pairs the ranges overlap: these differences are
  consistent with run-to-run variation over 3 runs.

  | Model | Battery | Episode 08 (v1.0.0) | Episode 10 (v1.1.1) |
  | --- | --- | --- | --- |
  | `ornith1.5-9b` | `agent` | 95.0% (90.0–100.0) | 96.7% (95.0–100.0) |
  | `ornith1.5-9b` | `chat_pt` | 86.4% (77.3–95.5) | 86.4% (86.4–86.4) |
  | `ornith1.5-9b` | `rag` | 93.0% (89.5–94.7) | 93.0% (89.5–94.7) |
  | `qwen3.6-35b-a3b` | `agent` | 80.0% (75.0–85.0) | 76.7% (70.0–80.0) |
  | `qwen3.6-35b-a3b` | `chat_pt` | 93.9% (86.4–100.0) | 92.4% (90.9–95.5) |
  | `qwen3.6-35b-a3b` | `rag` | 93.0% (89.5–94.7) | 94.7% (89.5–100.0) |

  The range is the worst and best of the 3 runs.

How `agent` failures were classified: by the tools each failed answer called (a lookup tool, `get_order`,
`list_tickets` or `search_orders`, when the data was already in the history; no call; or the checker's reason for the
rest). The counts come from `results/runs/*/responses.jsonl`.

## Files

- `models.toml`: the four model entries, with pinned sampling and where it comes from.
- `results/verdicts.md`, `scores.csv`, `executions.csv`: all runs, 3 repeats each.
- `results/runs/`: one folder per run, with every answer in `responses.jsonl`.

Commands: [HOW-TO-RUN.md](../../HOW-TO-RUN.md).
