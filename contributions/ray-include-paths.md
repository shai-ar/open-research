# Ray #68908 — reader include_paths validation

Upstream: https://github.com/ray-project/ray/issues/68908

## Reproduction on pinned source

The actual `read_csv` and `read_json` function bodies were extracted with Python AST from source revision `fcbcb108eb88200cc4a272755006dcfa17de09d4` (blob `319c4968353b0f2e6fecb1e58156a390b0de987f`). The harness executes the real reader functions with controlled datasource constructors, rather than a standalone invented validator. Baseline forwards the unsupported string values to both V1 and V2 constructors, including JSON lines mode. Candidate adds a boolean guard after each reader docstring, before datasource selection:

```python
if not isinstance(include_paths, bool):
    raise TypeError("include_paths must be a bool")
```

Local test command: `RAY_READ_API_SOURCE=/path/to/sha-verified/read_api.py python3 experiments/ray_include_paths.py -v`; otherwise the script downloads the immutable pinned source directly. Three test groups passed on Python 3.12.16: baseline string forwarding, candidate rejection before datasource construction, and preservation of valid booleans and reader routing. This is a source-bound unit regression, **not** a full Ray Data runtime integration. The current default-branch source inspected December 18 still had no explicit boolean guard in either reader.

## Actual local Ray CPU integration (2026-12-19)

[Exact-head run 50522510422](https://github.com/shai-ar/open-research/actions/runs/50522510422) used a clean sparse upstream checkout, exact Ray 3.0.0.dev0 wheel commit `fcbcb108eb88200cc4a272755006dcfa17de09d4`, verified checkout and installed read_api.py blob, CPython 3.11.18, Arrow 23.0.0, pandas 2.2.3 and NumPy 2.2.6. A two-CPU Ray instance materialized real CSV and JSONL files across all six V1/V2 and lines configurations. It asserted `Read` versus `ReadFiles` logical plans, exact rows and path-column presence, all seven unsupported values rejected by the independent guard, and unchanged boolean results. Baseline accepted both string values. No runtime source was monkeypatched except the independent guard functions constructed from the verified source; real datasource and execution classes were used.

Reproduction: install `experiments/ray_include_paths_runtime.requirements.txt` in a fresh Python 3.11.18 Linux x86_64 environment, set `UPSTREAM_RAY_PATH` to a clean checkout of the exact revision and `RAY_USAGE_STATS_ENABLED=0`, then run `python experiments/ray_include_paths_runtime.py -v`. The requirement file pins the observed dependency versions and the Ray wheel SHA-256. The public API documentation should explicitly state TypeError for non-booleans if the upstream maintainer adopts this guard. This is local CPU integration, not a distributed deployment or upstream approval.

## Coordination and acceptance

An open-PR search returned no direct issue-fix PR, but [issue discussion](https://github.com/ray-project/ray/issues/68908#issuecomment-7480129921) shows a contributor volunteering and [the reporter explicitly welcoming that work](https://github.com/ray-project/ray/issues/68908#issuecomment-7480279534). Treat the issue as already in flight; no competing upstream submission. Ray's [AI contribution policy](https://github.com/ray-project/ray/blob/master/AGENTS.md) requires human review, local relevant tests, nonduplication, AI disclosure and DCO sign-off. Before any upstream proposal can be accepted, coordinate with the active contributor, review the now-completed local CPU V1/V2 CSV and JSON tests, and update public API docstrings and relevant user documentation, including the exception contract. This internal evidence was prepared with AI assistance; no upstream writes.
