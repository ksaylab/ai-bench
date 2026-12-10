# Episode 12: agents on 8 GB

Episode 09 asked whether a 1 GB model made for agents can do the job: mini-agent-v2 scored below the floor, and
`lfm3-1.7b` scored 90% in `agent`. This episode asks the same of models made for agents that use most of an 8 GB
card:

- **MiniCPM5-15B-A2.5B** (OpenBMB, Apache-2.0): a mixture-of-experts model with 15B parameters and 2.5B active (160
  experts, 16 routed and 1 shared), hybrid reasoning on by default and native tool calling. Two files:
  - the community IQ2_M (`Gaym/MiniCPM5-15B-A2.5B-GGUF`, revision `55f74d8`, 5.81 GB, imatrix), all on the GPU;
  - the official Q4_K_M (`openbmb/MiniCPM5-15B-A2.5B-GGUF`, revision `9f0e57b`, 9.12 GB), with every expert in RAM
    and a MoE cache on the GPU, the way `qwen3.6-35b-a3b` and Qwen4 run here.
- **NVIDIA Nemotron 3.5 Bolt E2B** (OpenMDW-1.1): a post-train of Gemma 4 E2B with 5B parameters and 2B effective,
  reasoning on by default. The official Q4_K_M (`nvidia/NVIDIA-Nemotron-3.5-Bolt-E2B-2GB`, revision `2d9e14b`,
  4.09 GB, despite the name), all on the GPU.

They run against `lfm3-1.7b` and `ornith1.5-9b` on the v4 batteries of `agent`, `chat_pt` and `rag`, 3 runs each, with
a 2048-token reasoning budget (`thinking = 2048`).

The questions:
- Does a model made for agents that fills the card beat the 1.7B `lfm3-1.7b`?
- How much does MiniCPM5 lose at 2 bits on the GPU against the official 4-bit file with its experts in RAM, in score
  and in speed?

llama.cpp: v1.1.1 (build 12977) for every run. `ornith1.5-9b` is the episode 10 run (same build, preset, GGUF and
sampling), copied with `aibench copy-run`. `lfm3-1.7b` runs again: its episode 09 run was on build 12774.

SenseNova-Loop-9B was planned for this episode and left out: its 8 GB GGUF only loads in a patched fork of llama.cpp,
and every run here is on the official build.

## Speed measurement and the MoE cache (2026-12-09)

`results/ladder.csv` has every measurement, in three phases. The scripts are in `scripts/`: `speed.sh` runs the
`cache` and `final` phases with episode 11's `qwen4_ladder.py` (a standalone `llama-server` with the router stopped,
a warm-up, 3 × 512 generated tokens with fixed seeds, twice a ~4,000-token prompt, peak VRAM, RAM and swap), and
`router_tg.py` the `router` phase.

- `cache`: the official Q4_K_M with every expert in RAM and a MoE cache of 2688, 3072, 3584 and 4096 MiB on the GPU
  (share 0.95, ubatch 1024), interleaved, 3 rounds each. Generation: 66.2, 61.9, 68.0 and 76.7 tok/s; peak VRAM:
  6,122, 6,506, 7,016 and 7,530 MiB; no swap. The router preset takes 4096 MiB, the largest one tested under the
  7,950 MiB ceiling.
- `final`: the IQ2_M all on the GPU (the default ubatch, 512: with 1024 its compute buffers do not fit) gave 62.1
  tok/s and the Q4_K_M 76.7, but the IQ2_M fell from 72 to 57 tok/s over its three answers.
- `router`: the two files through their router presets, interleaved in 2 rounds: 73.3 and 73.0 tok/s for the IQ2_M,
  77.7 and 75.8 for the Q4_K_M. The speed of each 512-token answer depends on the text: seed 2 gives the IQ2_M about
  64 tok/s every time.

On one long prose answer the two files generate at about the same speed; the batteries below, with 183 real answers
each, are the speed this episode reports.

## Results (2026-12-09)

v4 batteries, 3 runs, `thinking = 2048`, llama.cpp v1.1.1 (build 12977), PC with an RTX 2060 Super 8 GB. The score
is the share of passed executions; the range is the worst and the best run. Speed is the mean generation speed and
the mean time per answer over the runs (`scores.csv`).

| Model | Agents | Portuguese | RAG | Generation (tok/s) | s per agent answer | Peak VRAM (MiB) |
| --- | --- | --- | --- | --- | --- | --- |
| `ornith1.5-9b` (episode 10) | 96.7 (95.0–100.0) ✅ | 86.4 (86.4–86.4) ✅ | 93.0 (89.5–94.7) ✅ | 72.4–76.7 | 6.35 | 7,700 |
| `lfm3-1.7b` | 90.0 (90.0–90.0) ✅ | 84.8 (77.3–90.9) ⚠️ | 84.2 (84.2–84.2) ✅ | 134.0–136.0 | 3.00 | 3,624 |
| `minicpm5-15b-a2.5b-q4km` | 75.0 (70.0–80.0) ⚠️ | 92.4 (86.4–95.5) ✅ | 96.5 (94.7–100.0) ✅ | 68.1–74.7 | 5.10 | 7,516 |
| `nemotron3.5-bolt-e2b` | 75.0 (70.0–80.0) ⚠️ | 71.2 (68.2–72.7) ❌ | 59.6 (57.9–63.2) ❌ | 90.5–93.9 | 5.03 | 2,594 |
| `minicpm5-15b-a2.5b-iq2m` | 66.7 (65.0–70.0) ❌ | 81.8 (77.3–86.4) ⚠️ | 94.7 (94.7–94.7) ✅ | 79.4–82.4 | 5.42 | 7,626 |

(generation: the lowest and highest battery mean of the three batteries.)

**No model made for agents that fills the card beats `lfm3-1.7b` in `agent`.** The best of them, MiniCPM5 in Q4_K_M
and Nemotron Bolt E2B, score 75.0%, 15 points below the 1.7B model, whose worst run (90.0%) is above their best
(80.0%). `ornith1.5-9b`, a general model, scores 96.7%.

**Where they fail in `agent`** (failed executions out of 60):
- MiniCPM5 IQ2_M, 20: 9 acted when it should have asked (`ask_for_customer_id`, `two_matching_orders`,
  `meeting_missing_time`: a missing customer id, two matching orders, a meeting without a time), 5 a wrong argument,
  3 a wrong tool, 3 a wrong number of calls.
- MiniCPM5 Q4_K_M, 15: 8 acted when it should have asked, 3 a wrong tool, 2 a wrong number of calls, 2 a wrong
  argument. Acting instead of asking is also what MiniCPM5-2B did in episode 09.
- Nemotron Bolt E2B, 15: 13 a wrong number of calls, 2 a wrong argument. Of the 13, 9 are one call where the case
  needs two: its reasoning plans every call and then makes only the first, while the battery asks for all of them in
  the same answer (`refund_late_orders`, `close_old_resolved`, `refund_half_late_over_50`, `refund_budget_skip`,
  `close_after_business_days`). 3 are no call at all: in `look_up_before_refund` it asks the customer for an amount it
  could look up. 1 is three calls where the case needs two.
- `lfm3-1.7b`, 6, and `ornith1.5-9b`, 2.

**MiniCPM5 at 2 bits on the GPU against the official 4 bits with its experts in RAM.** The Q4_K_M scores higher in
all three batteries (+8.3 in `agent`, +10.6 in `chat_pt`, +1.8 in `rag`), but in each one the ranges of the two files
touch (70.0, 86.4 and 94.7), so with 3 runs the difference is not proven to be the quantization. The IQ2_M also
kept thinking in its answer after the reasoning budget cut it, in 3 `chat_pt` answers (`grammar_fix` twice and
`exact_word_count`, 3,748 to 8,566 tokens, all failed); the Q4_K_M never did. As in episode 10, that counts as the
model's behaviour. The Q4_K_M answers faster (5.10 against 5.42 s per `agent` answer, 10.52 against 14.68 in
`chat_pt`) while it generates slower in the batteries (68.1–74.7 against 79.4–82.4 tok/s): it writes less, 328
against 412 tokens per `agent` answer and 769 against 1,151 in `chat_pt`, on average (`executions.csv`).

**Nemotron Bolt E2B** is the lightest (2,594 MiB peak VRAM, 90.5–93.9 tok/s) and the weakest in `rag` (59.6%) and
`chat_pt` (71.2%).

**`lfm3-1.7b`, again, on build 12977:** 90.0 / 84.8 / 84.2 against 90.0 / 83.3 / 87.7 in episode 09 (build 12774),
the same verdicts, within the ranges of the two runs.

The authors' own numbers (MiniCPM5: BFCL v4 65.1, τ³-Bench Retail 81.6; Nemotron Bolt E2B Q4_K_M: BFCL-v3 62.26,
Tau2-Bench 32.83) are theirs, on their benchmarks, not measured here.
