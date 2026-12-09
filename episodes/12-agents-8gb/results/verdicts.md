| Model | Machine | Coding | RAG (answers with sources) | Agents / tool calling | Chat & summaries in Portuguese | Good for | Not good for | Unstable ⚠️ |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `lfm3-1.7b@think-2048` | pc-rtx2060 | — | 84% ✅ | 90% ✅ | 85% ⚠️ | RAG (answers with sources) (borderline); Agents / tool calling | — | Chat & summaries in Portuguese |
| `minicpm5-15b-a2.5b-iq2m@think-2048` | pc-rtx2060 | — | 95% ✅ | 67% ❌ | 82% ⚠️ | RAG (answers with sources) | Agents / tool calling | Chat & summaries in Portuguese (borderline) |
| `minicpm5-15b-a2.5b-q4km@think-2048` | pc-rtx2060 | — | 96% ✅ | 75% ⚠️ | 92% ✅ | RAG (answers with sources); Chat & summaries in Portuguese | — | Agents / tool calling |
| `nemotron3.5-bolt-e2b@think-2048` | pc-rtx2060 | — | 60% ❌ | 75% ⚠️ | 71% ❌ | — | RAG (answers with sources); Chat & summaries in Portuguese | Agents / tool calling |
| `ornith1.5-9b@think-2048` | pc-rtx2060 | — | 93% ✅ | 97% ✅ | 86% ✅ | RAG (answers with sources) (mixed tiers); Agents / tool calling (easy only); Chat & summaries in Portuguese | — | — |

Good for: Coding ≥ 80%, RAG (answers with sources) ≥ 80%, Agents / tool calling ≥ 80%, Chat & summaries in Portuguese ≥ 80%, over at least 3 runs. Unstable: the repeats fall on both sides of the threshold. See METHODOLOGY.md.

Batteries: RAG (answers with sources) v4 (`df0f60dedfec`); Agents / tool calling v4 (`28178aaf6f13`); Chat & summaries in Portuguese v4 (`bcaa947ab167`).
