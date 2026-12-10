# Case pruning report

Discrimination check of METHODOLOGY.md 8.3, from the anchor runs only (never the local contestants). Target: 15 to 20 cases per use case, roughly one third per tier.

| Use case | Cases | easy / medium / hard | Anchor-checked | Too easy | Suspect | Ceilings disagree | Kept | Advice |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `agent` | 20 | 2 / 3 / 15 | 20 | 3 | 0 | 0 | 17 | within the target |
| `chat_pt` | 22 | 3 / 7 / 12 | 22 | 2 | 0 | 0 | 20 | within the target |
| `coding` | 20 | 2 / 12 / 6 | 20 | 2 | 0 | 0 | 18 | within the target |
| `coding_public` | 10 | 5 / 4 / 1 | 10 | 7 | 0 | 0 | 3 | reference battery (public sets): fixed, not pruned |
| `docs` | 21 | 7 / 7 / 7 | 21 | 14 | 0 | 1 | 7 | add 8 to 13 cases, mainly medium and hard |
| `rag` | 19 | 2 / 7 / 10 | 19 | 3 | 0 | 0 | 16 | within the target |

## Cases to act on

| Use case | Case | Tier | Ceilings (passed/executions) | Floor | Action |
| --- | --- | --- | --- | --- | --- |
| `agent` | `contact_schema` | easy | deepseek/deepseek-v4-pro 3/3; z-ai/glm-5.3-flash 3/3 | mistralai/ministral-3b-2512 3/3 | too_easy: every anchor, the floor included, passed every repeat |
| `agent` | `refund_some_items` | hard | deepseek/deepseek-v4-pro 3/3; z-ai/glm-5.3-flash 3/3 | mistralai/ministral-3b-2512 3/3 | too_easy: every anchor, the floor included, passed every repeat |
| `agent` | `weather_call` | easy | deepseek/deepseek-v4-pro 3/3; z-ai/glm-5.3-flash 3/3 | mistralai/ministral-3b-2512 3/3 | too_easy: every anchor, the floor included, passed every repeat |
| `chat_pt` | `explain_vpn` | easy | deepseek/deepseek-v4-pro 3/3; z-ai/glm-5.3-flash 3/3 | mistralai/ministral-3b-2512 3/3 | too_easy: every anchor, the floor included, passed every repeat |
| `chat_pt` | `weekday_new_year_2027` | medium | deepseek/deepseek-v4-pro 3/3; z-ai/glm-5.3-flash 3/3 | mistralai/ministral-3b-2512 3/3 | too_easy: every anchor, the floor included, passed every repeat |
| `coding` | `is_palindrome` | easy | deepseek/deepseek-v4-pro 3/3; z-ai/glm-5.3-flash 3/3 | mistralai/ministral-3b-2512 3/3 | too_easy: every anchor, the floor included, passed every repeat |
| `coding` | `word_count` | easy | deepseek/deepseek-v4-pro 3/3; z-ai/glm-5.3-flash 3/3 | mistralai/ministral-3b-2512 3/3 | too_easy: every anchor, the floor included, passed every repeat |
| `docs` | `bc2_latest_values` | medium | qwen/qwen3-vl-235b-a22b-instruct 0/3; z-ai/glm-5.3-flash 3/3 | mistralai/ministral-3b-2512 0/3 | ceilings_disagree: one ceiling passed every repeat and another failed every repeat |
| `docs` | `bc3_segments` | easy | qwen/qwen3-vl-235b-a22b-instruct 3/3; z-ai/glm-5.3-flash 3/3 | mistralai/ministral-3b-2512 3/3 | too_easy: every anchor, the floor included, passed every repeat |
| `docs` | `bc5_form` | hard | qwen/qwen3-vl-235b-a22b-instruct 3/3; z-ai/glm-5.3-flash 3/3 | mistralai/ministral-3b-2512 3/3 | too_easy: every anchor, the floor included, passed every repeat |
| `docs` | `cbc_indices` | easy | qwen/qwen3-vl-235b-a22b-instruct 3/3; z-ai/glm-5.3-flash 3/3 | mistralai/ministral-3b-2512 3/3 | too_easy: every anchor, the floor included, passed every repeat |
| `docs` | `lab4_lowres` | hard | qwen/qwen3-vl-235b-a22b-instruct 3/3; z-ai/glm-5.3-flash 3/3 | mistralai/ministral-3b-2512 3/3 | too_easy: every anchor, the floor included, passed every repeat |
| `docs` | `meal1_portions` | easy | qwen/qwen3-vl-235b-a22b-instruct 3/3; z-ai/glm-5.3-flash 3/3 | mistralai/ministral-3b-2512 3/3 | too_easy: every anchor, the floor included, passed every repeat |
| `docs` | `meal2_cells` | medium | qwen/qwen3-vl-235b-a22b-instruct 3/3; z-ai/glm-5.3-flash 3/3 | mistralai/ministral-3b-2512 3/3 | too_easy: every anchor, the floor included, passed every repeat |
| `docs` | `receipt3_thermal` | hard | qwen/qwen3-vl-235b-a22b-instruct 3/3; z-ai/glm-5.3-flash 3/3 | mistralai/ministral-3b-2512 3/3 | too_easy: every anchor, the floor included, passed every repeat |
| `docs` | `receipt4_item11` | easy | qwen/qwen3-vl-235b-a22b-instruct 3/3; z-ai/glm-5.3-flash 3/3 | mistralai/ministral-3b-2512 3/3 | too_easy: every anchor, the floor included, passed every repeat |
| `docs` | `receipt5_folded` | hard | qwen/qwen3-vl-235b-a22b-instruct 3/3; z-ai/glm-5.3-flash 3/3 | mistralai/ministral-3b-2512 3/3 | too_easy: every anchor, the floor included, passed every repeat |
| `docs` | `receipt_photo_cable` | medium | qwen/qwen3-vl-235b-a22b-instruct 3/3; z-ai/glm-5.3-flash 3/3 | mistralai/ministral-3b-2512 3/3 | too_easy: every anchor, the floor included, passed every repeat |
| `docs` | `rx3_handwritten` | hard | qwen/qwen3-vl-235b-a22b-instruct 3/3; z-ai/glm-5.3-flash 3/3 | mistralai/ministral-3b-2512 3/3 | too_easy: every anchor, the floor included, passed every repeat |
| `docs` | `rx4_fourth_drug` | easy | qwen/qwen3-vl-235b-a22b-instruct 3/3; z-ai/glm-5.3-flash 3/3 | mistralai/ministral-3b-2512 3/3 | too_easy: every anchor, the floor included, passed every repeat |
| `docs` | `rx5_under_stamp` | medium | qwen/qwen3-vl-235b-a22b-instruct 3/3; z-ai/glm-5.3-flash 3/3 | mistralai/ministral-3b-2512 3/3 | too_easy: every anchor, the floor included, passed every repeat |
| `docs` | `rx6_cursive` | hard | qwen/qwen3-vl-235b-a22b-instruct 3/3; z-ai/glm-5.3-flash 3/3 | mistralai/ministral-3b-2512 3/3 | too_easy: every anchor, the floor included, passed every repeat |
| `rag` | `answer_absent` | easy | deepseek/deepseek-v4-pro 3/3; z-ai/glm-5.3-flash 3/3 | mistralai/ministral-3b-2512 3/3 | too_easy: every anchor, the floor included, passed every repeat |
| `rag` | `long_two_hops` | hard | deepseek/deepseek-v4-pro 3/3; z-ai/glm-5.3-flash 3/3 | mistralai/ministral-3b-2512 3/3 | too_easy: every anchor, the floor included, passed every repeat |
| `rag` | `single_passage` | easy | deepseek/deepseek-v4-pro 3/3; z-ai/glm-5.3-flash 3/3 | mistralai/ministral-3b-2512 3/3 | too_easy: every anchor, the floor included, passed every repeat |

Removed or rewritten cases go into [`cases/CHANGELOG.md`](../cases/CHANGELOG.md) with the reason.
