# vLLM #73717 — redundant patch shadows the monkeypatch fixture

The original internal register was merged in [PR #11](https://github.com/shai-ar/open-research/pull/11), but its diff was markdown only. This follow-up validates the specific fixture binding issue independently. [Upstream #73718](https://github.com/vllm-project/vllm/pull/73718) merged the removal of the redundant decorators, so no duplicate patch is proposed.

The experiment loads the two upstream test files from the immutable base 314684e7ec721d57e73d860185b84dd602703d87 and existing proposal 94287c506b7c27056b73f0aef0fff13057707a8d. It checks full-file Git blob IDs, extracts the actual decorator and exact timeout-setting expression from each of four affected test functions, and runs them under real standard-library `unittest.mock.patch` with a controlled import target. It uses a small fixture adapter for `setenv`, matching the call boundary where pytest omits patch-injected fixture arguments. No long wait is executed.

All four subtests confirm: the baseline's timeout environment variable stays unset, while the existing proposal sets it to the intended five seconds. The one grouped test passed locally on CPython 3.12.16 on 2026-12-18. [Raw test transcript](../experiments/results/vllm-mooncake-fixture-2026-12-18.txt). Reproduce with `python3 experiments/vllm_mooncake_fixture.py -v`; offline supply the six named source files through `--source-dir`.

This is decorator/fixture boundary evidence, not the full pytest collection, Mooncake transfer runtime, actual elapsed timeout, or 401-test suite claimed by the upstream author. The full runtime suite and contributor review remain separate. No upstream writes.

## Upstream merge reconciliation (2026-12-19)

Upstream #73718 merged on December 18 at 23:14:35 UTC. Its immutable upstream merge commit `60ff48ebfcb87e258daf392c6ca78916e521dcc6` contains both exact candidate test blobs (`e5823c7055657523011c2dca099cf0fd66e3a3c1`, `ee8678a9dcf5682b83eb597ce594637641621797`), independently checked through GitHub. The harness now loads **base, fork candidate, and actual merged upstream** source, verifying each blob before execution; the real pytest projection requires the five baseline cases to fail on the intended environment assertion and all five cases at both fixed revisions to pass without skips or setup errors. Run `python experiments/vllm_mooncake_pytest_runtime.py` with pytest 8.3.5 and pytest-asyncio 0.25.3. This is a reproducibility artifact for a merged external fix, not a new patch; full GPU transfer coverage is not claimed.
