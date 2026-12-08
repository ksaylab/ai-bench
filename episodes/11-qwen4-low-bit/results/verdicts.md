| Model | Machine | Coding | RAG (answers with sources) | Agents / tool calling | Chat & summaries in Portuguese | Good for | Not good for | Unstable ⚠️ |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `ornith1.5-9b@think-2048` | pc-rtx2060 | — | 93% ✅ | 97% ✅ | 86% ✅ | RAG (answers with sources) (mixed tiers); Agents / tool calling (easy only); Chat & summaries in Portuguese | — | — |
| `qwen3.6-35b-a3b@think-2048` | pc-rtx2060 | — | 95% ✅ | 77% ⚠️ | 92% ✅ | RAG (answers with sources); Chat & summaries in Portuguese (mixed tiers) | — | Agents / tool calling (borderline) |
| `qwen4-35b-a3b-iq1s@think-2048` | pc-rtx2060 | — | 91% ✅ | 95% ✅ | 83% ⚠️ | RAG (answers with sources); Agents / tool calling | — | Chat & summaries in Portuguese (borderline) |
| `qwen4-35b-a3b-iq1s@think-4096` | pc-rtx2060 | — | — | — | 83% ⚠️ | — | — | Chat & summaries in Portuguese (borderline) |
| `qwen4-35b-a3b-q2kxl@think-2048` | pc-rtx2060 | — | 93% ✅ | 90% ✅ | 92% ✅ | RAG (answers with sources); Agents / tool calling; Chat & summaries in Portuguese (mixed tiers) | — | — |

Good for: Coding ≥ 80%, RAG (answers with sources) ≥ 80%, Agents / tool calling ≥ 80%, Chat & summaries in Portuguese ≥ 80%, over at least 3 runs. Unstable: the repeats fall on both sides of the threshold. See METHODOLOGY.md.

Batteries: RAG (answers with sources) v4 (`df0f60dedfec`); Agents / tool calling v4 (`28178aaf6f13`); Chat & summaries in Portuguese v4 (`bcaa947ab167`).
