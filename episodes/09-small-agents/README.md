# Episode 9: Can a 1 GB model run an agent?

Two small models built for agents and tool calling, on the PC with the RTX 2060 Super:

- `mini-agent-v2` (F-A-I-L): a QLoRA fine-tune of Qwen2.5-Coder-1.5B-Instruct for native tool calls, Bash and
  small Python functions; Q4_K_M, 986 MB; English only; no reasoning mode. Its card reports BFCL non-live 86.2%
  against 52.7% for its base (bf16, greedy decoding).
- `minicpm5-2b` (OpenBMB): a 2.5B dense model with a thinking mode, made for local assistants, coding agents and tool
  use; Q8_0, 2.68 GB; English and Chinese on its card.

They run next to three small models of episode 08: `lfm3-1.7b`, `gemma4-e4b` and `neohorse-4b`, with the same GGUF,
sampling, seed and thinking budget (2048 tokens) as there.

The questions:
- Does a 1 GB model made for tool calls pass the `agent` battery as well as the small models already tested?
- What does it lose in `chat_pt` and `rag`, which it was not trained for?
- Does MiniCPM5-2B, twice its size and with thinking, do better?

Four extra runs answer follow-up questions:
- `mini-agent-v2-q8`: the same model in Q8_0 (1.65 GB), to see whether the quantization explains its score.
- `minicpm5-2b@think-off`: MiniCPM5-2B without thinking.
- `coding` on the two new models, since both cards name coding.

Batteries: v4 of `agent`, `chat_pt` and `rag`, and v2 of `coding` (`cases/versions.csv`), 3 runs per model. The
battery version is in `battery_version` in `results/scores.csv` and under `results/verdicts.md`.

llama.cpp: v1.1.0 (build 12774) for every run. Episode 08 ran on v1.0.0, so the three comparison models were run
again here; their episode 08 scores are not mixed into these results.

## Results (2026-11-28)

| Model | GGUF | `agent` | `chat_pt` | `rag` | `coding` | Gen tok/s | s per answer | VRAM |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `mini-agent-v2` | 0.99 GB | 15.0% | 9.1% | 10.5% | 10.0% | 175 | 0.57 | 1658 MiB |
| `mini-agent-v2-q8` | 1.65 GB | 16.7% | 10.6% | 10.5% | — | 138 | 0.66 | 2286 MiB |
| `lfm3-1.7b@think-2048` | | 90.0% | 83.3% | 87.7% | — | 134 | 3.00 | 3626 MiB |
| `minicpm5-2b@think-2048` | 2.68 GB | 71.7% | 62.1% | 89.5% | 48.3% | 104 | 4.28 | 5554 MiB |
| `minicpm5-2b@think-off` | 2.68 GB | 36.7% | 36.4% | 50.9% | — | 121 | 0.64 | 5564 MiB |
| `gemma4-e4b@think-2048` | | 93.3% | 71.2% | 84.2% | — | 116 | 4.27 | 5426 MiB |
| `neohorse-4b@think-2048` | | 83.3% | 71.2% | 78.9% | — | 75 | 6.61 | 7218 MiB |

Gen tok/s is `avg_gen_tok_s` and s per answer is `avg_time_s`, both in the `agent` row of `results/scores.csv`; VRAM
is `peak_vram_mib`. Verdicts are in
`results/verdicts.md`. No run has errors.

- `mini-agent-v2` scored below the floor anchor (`mistralai/ministral-3b-2512`: 18.3% in `agent`, 19.7% in
  `chat_pt`, 31.6% in `rag`, 11.7% in `coding`) in all four batteries. Its tool calls are well formed (the server
  returns them as structured `tool_calls`), but in 28 of its 51 failed `agent` executions it made no call at all and
  wrote what it would do instead (`refund_late_orders`: "I will refund ..."). It also acted when it should have
  asked (9) and got relative dates wrong (9). In `rag` it fails short cases too (`single_passage`: a wrong count or a
  wrong citation in all 3 runs), so the 2k context it was trained on does not explain it.
- In Q8_0 it scored within 2 points of Q4_K_M in every battery, with the same kinds of failure: the quantization does
  not explain the score. Q8_0 generates 21% slower (138 against 175 tok/s).
- `minicpm5-2b` passes `rag` (89.5%) but not `agent` (71.7%) or `chat_pt` (62.1%). In `agent`, 8 of its 17 failed
  executions are a wrong meeting date and 4 are acting instead of asking; in `chat_pt`, 12 of 25 are dates and times
  and 6 accept a false premise.
- Without thinking, `minicpm5-2b` lost 35 points in `agent`, 26 in `chat_pt` and 39 in `rag`, while each answer took
  about a seventh of the time in `agent` (0.64 s against 4.28 s), a ninth in `rag` and a twenty-seventh in
  `chat_pt`. In `agent`, 17 of its 38 failures are a wrong number of tool calls. None of its 183 answers had
  reasoning text.
- In `coding`, `minicpm5-2b` scored 48.3% (35% to 60% across runs) at 38 s per case; 18 of its 31 failures are a
  failed assertion. One answer (`parse_brl`, run 2) thought until the 32768-token limit and took 582 s; without it
  the average is 29 s. `mini-agent-v2`, a fine-tune of a coder model, scored 10.0%. For context only: the comparison
  models scored 45.0% (`lfm3-1.7b`), 53.3% (`gemma4-e4b`) and 55.0% (`neohorse-4b`) with thinking 2048 in episode
  04, on an older llama.cpp (build 12070) and older presets: the battery is the same, but the numbers are not
  directly comparable.
- Dates and times are the largest failure category in `chat_pt` for all five models.
- One `minicpm5-2b@think-2048` answer in `chat_pt` (`list_without_words`) starts with a closing `</think>` that has
  no opening tag and nothing before it; the stray tag counts as an extra line, as a user would see it, and the case
  fails (4 lines, 3 expected). Without that tag the case would pass: 63.6% instead of 62.1%, with the same verdict.
- The three comparison models moved by up to 10.5 points against episode 08 (v1.0.0), with the same presets, and
  four averages crossed the 80% line: `gemma4-e4b` in `chat_pt` (80.3% to 71.2%) and in `rag` (73.7% to 84.2%),
  `lfm3-1.7b` in `chat_pt` (78.8% to 83.3%) and `neohorse-4b` in `rag` (87.7% to 78.9%). Three verdicts changed:
  `gemma4-e4b` in `rag` and `neohorse-4b` in `chat_pt` from Not good for to Unstable, `neohorse-4b` in `rag` from Good
  for to Unstable. In all nine pairs the range between the worst and best run of one episode overlaps or touches the
  other's (for `neohorse-4b` in `rag` they meet at 84.2%), six moved down and three up, and generation speed changed
  by at most 2%. These differences are consistent with run-to-run variation over 3 runs; they are not evidence of a
  change caused by v1.1.0.

  | Model | Battery | Episode 08 (v1.0.0) | Episode 09 (v1.1.0) |
  | --- | --- | --- | --- |
  | `lfm3-1.7b` | `agent` | 88.3% (85.0–95.0) | 90.0% (90.0–90.0) |
  | `lfm3-1.7b` | `chat_pt` | 78.8% (77.3–81.8) | 83.3% (72.7–90.9) |
  | `lfm3-1.7b` | `rag` | 91.2% (84.2–100.0) | 87.7% (84.2–89.5) |
  | `gemma4-e4b` | `agent` | 95.0% (90.0–100.0) | 93.3% (90.0–95.0) |
  | `gemma4-e4b` | `chat_pt` | 80.3% (77.3–81.8) | 71.2% (59.1–81.8) |
  | `gemma4-e4b` | `rag` | 73.7% (68.4–78.9) | 84.2% (73.7–94.7) |
  | `neohorse-4b` | `agent` | 85.0% (70.0–95.0) | 83.3% (75.0–95.0) |
  | `neohorse-4b` | `chat_pt` | 72.7% (68.2–77.3) | 71.2% (63.6–81.8) |
  | `neohorse-4b` | `rag` | 87.7% (84.2–89.5) | 78.9% (73.7–84.2) |

  The range is the worst and best of the 3 runs.

How failures were classified: in `agent`, by the checker's reason (no tool call; a tool called when none was needed;
a wrong first tool; a wrong number of calls; a wrong date; another wrong argument). In `chat_pt`, by case: dates and
times (`business_days_deadline`, `date_plus_45_days`, `dates_in_order`, `deadline_tiradentes`, `weekday_of_date`,
`weekday_new_year_2027`, `lisbon_time_summer`, `flight_duration`, `relative_deadlines_order`), arithmetic
(`compound_interest`, `raise_then_discount`), false premise (`false_premise_*`), requested format
(`exact_word_count`, `list_without_words`, `words_ending_cao`, `yes_no_only`, `incident_summary`,
`formal_rewrite`) and grammar (`grammar_fix`). The counts come from `results/runs/*/responses.jsonl`.

## Files

- `models.toml`: the six model entries (the five models and `mini-agent-v2-q8`), with pinned sampling and where it
  comes from.
- `results/verdicts.md`, `scores.csv`, `executions.csv`: all runs, 3 repeats each.
- `results/runs/`: one folder per run, with every answer in `responses.jsonl`.

Commands: [HOW-TO-RUN.md](../../HOW-TO-RUN.md).
