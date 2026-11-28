| Model | Machine | Coding | RAG (answers with sources) | Agents / tool calling | Chat & summaries in Portuguese | Good for | Not good for | Unstable ⚠️ |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `gemma4-e4b@think-2048` | pc-rtx2060 | — | 84% ⚠️ | 93% ✅ | 71% ⚠️ | Agents / tool calling | — | RAG (answers with sources) (borderline); Chat & summaries in Portuguese |
| `lfm3-1.7b@think-2048` | pc-rtx2060 | — | 88% ✅ | 90% ✅ | 83% ⚠️ | RAG (answers with sources); Agents / tool calling | — | Chat & summaries in Portuguese (borderline) |
| `mini-agent-v2` | pc-rtx2060 | 10% ❌ | 10% ❌ | 15% ❌ | 9% ❌ | — | Coding; RAG (answers with sources); Agents / tool calling; Chat & summaries in Portuguese | — |
| `mini-agent-v2-q8` | pc-rtx2060 | — | 10% ❌ | 17% ❌ | 11% ❌ | — | RAG (answers with sources); Agents / tool calling; Chat & summaries in Portuguese | — |
| `minicpm5-2b@think-2048` | pc-rtx2060 | 48% ❌ | 90% ✅ | 72% ❌ | 62% ❌ | RAG (answers with sources) | Coding; Agents / tool calling; Chat & summaries in Portuguese | — |
| `minicpm5-2b@think-off` | pc-rtx2060 | — | 51% ❌ | 37% ❌ | 36% ❌ | — | RAG (answers with sources); Agents / tool calling; Chat & summaries in Portuguese | — |
| `neohorse-4b@think-2048` | pc-rtx2060 | — | 79% ⚠️ | 83% ⚠️ | 71% ⚠️ | — | — | RAG (answers with sources) (borderline); Agents / tool calling (borderline); Chat & summaries in Portuguese |

Good for: Coding ≥ 80%, RAG (answers with sources) ≥ 80%, Agents / tool calling ≥ 80%, Chat & summaries in Portuguese ≥ 80%, over at least 3 runs. Unstable: the repeats fall on both sides of the threshold. See METHODOLOGY.md.

Batteries: Coding v2 (`9ba2c5db525d`); RAG (answers with sources) v4 (`df0f60dedfec`); Agents / tool calling v4 (`28178aaf6f13`); Chat & summaries in Portuguese v4 (`bcaa947ab167`).
