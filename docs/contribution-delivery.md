# Verified contribution delivery ledger

The rolling target is 63 meaningful, independently verified delivery scopes over 24 elapsed hours. A scope is one coherent engineering outcome, not a count of individual commits, tests, comments or retries. The snapshot uses GitHub publication/merge timestamps and actual successful CI job evidence; draft artifacts are useful but not merged/native deployment. No upstream writes are implied.

## Reproduce the current count

`python3 tools/contribution_ledger.py` (current UTC) or `python3 tools/contribution_ledger.py --as-of 2026-12-19T22:39:00Z` (historical snapshot). The latter reports **10 verified scopes (7 merged, 3 draft), shortfall 53**. Add a new JSON line only after confirming the exact immutable SHA, actual job steps, outcomes, and PR delivery. Use the same stable scope across subsequent revisions; do not renew delivered_at for routine retries or double-count an underlying review PR. Retain prior entries for historical windows. An outcome may be successful comparative evidence of a still-unresolved defect, but mark it draft and state the remaining gate. The ledger tool verifies structure and deduplication, not remote authenticity; cross-check references against GitHub independently.

| Scope | PR | Evidence | Status |
| --- | --- | --- | --- |
| 19 cases, including real Torch/safetensors preflight; native loader remains draft. | [#12](https://github.com/shai-ar/open-research/pull/12) | [CI 50548237449](https://github.com/shai-ar/open-research/actions/runs/50548237449) | draft |
| 18 exact pinned lineage units, actual Core worker loss and reconstruction plus real producer accounting; full distributed Data metadata reconstruction remains draft. | [#13](https://github.com/shai-ar/open-research/pull/13) | [CI 50548784163](https://github.com/shai-ar/open-research/actions/runs/50548784163) | draft |
| Comparative six-case evidence of previously merged upstream Ray provenance fix. | [#14](https://github.com/shai-ar/open-research/pull/14) | [CI 50333024580](https://github.com/shai-ar/open-research/actions/runs/50333024580) | merged |
| Actual local PPO/APPO Torch learner checkpoint value restoration. | [#15](https://github.com/shai-ar/open-research/pull/15) | [CI 50523829134](https://github.com/shai-ar/open-research/actions/runs/50523829134) | merged |
| Real spawned CPU processes and bounded pipe IPC rejection/recovery. | [#16](https://github.com/shai-ar/open-research/pull/16) | [CI 50523828199](https://github.com/shai-ar/open-research/actions/runs/50523828199) | merged |
| 6 actual DTO/tokenizer runtime passes and 8 portable tests; native parser expected failure remains. | [#17](https://github.com/shai-ar/open-research/pull/17) | [CI 50548584138](https://github.com/shai-ar/open-research/actions/runs/50548584138) | draft |
| Actual V1/V2 CSV and JSON reader routing, six cases; #33 bundled. | [#18](https://github.com/shai-ar/open-research/pull/18) | [CI 50523502881](https://github.com/shai-ar/open-research/actions/runs/50523502881) | merged |
| Actual Ray pull/push coordinator actors across evolving Arrow schema epochs. | [#19](https://github.com/shai-ar/open-research/pull/19) | [CI 50523829858](https://github.com/shai-ar/open-research/actions/runs/50523829858) | merged |
| Five expected baseline failures, five candidate and five actual merged upstream passes. | [#30](https://github.com/shai-ar/open-research/pull/30) | [CI 50548134518](https://github.com/shai-ar/open-research/actions/runs/50548134518) | merged |
| Live fault-injected readback visibility recovery, one conditional write and zero duplicate writes. | [#34](https://github.com/shai-ar/open-research/pull/34) | [CI 50522317686](https://github.com/shai-ar/open-research/actions/runs/50522317686) | merged |

PR #33 is part of #18 and is not counted twice. PR #35 consolidates existing evidence and is not counted as another engineering deliverable here. Earlier merged work outside the rolling window, production schedule executions, individual test cases, and this ledger's own still-unverified implementation are also excluded. This is repository-visible output, not a GitHub profile contribution graph count.
