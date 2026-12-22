| Config | Accuracy (correct / total) | Median latency | Total cost | Cost per correct answer | Escalated |
|---|---|---|---|---|---|
| qwen2.5:1.5b | 21% (5/24) | 44.7 s | $0 | $0 | – |
| qwen2.5:3b | 67% (16/24) | 95.6 s | $0 | $0 | – |
| router | 67% (16/24) | 136.6 s | $0 | $0 | 23/24 |

Retrieval page-hit rate (answerable questions): 95%
Router: qwen2.5:1.5b first, escalates to qwen2.5:3b on refusal or no citation.
Local models are counted at $0 compute; cloud cost = tokens x price in backend/app/pricing.json.
