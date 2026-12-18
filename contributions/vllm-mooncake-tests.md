# vLLM #73717 — redundant patch shadows the monkeypatch fixture

The original internal register was merged in [PR #11](https://github.com/shai-ar/open-research/pull/11), but its diff was markdown only. This follow-up validates the specific fixture binding issue independently. [Upstream #73718](https://github.com/vllm-project/vllm/pull/73718) already proposes the removal of the redundant decorators, so no duplicate patch is proposed.

The experiment loads the two upstream test files from the immutable base 314684e7ec721d57e73d860185b84dd602703d87 and existing proposal 94287c506b7c27056b73f0aef0fff13057707a8d. It checks full-file Git blob IDs, extracts the actual decorator and exact timeout-setting expression from each of four affected test functions, and runs them under real standard-library `unittest.mock.patch` with a controlled import target. It uses a small fixture adapter for `setenv`, matching the call boundary where pytest omits patch-injected fixture arguments. No long wait is executed.

All four subtests confirm: the baseline's timeout environment variable stays unset, while the existing proposal sets it to the intended five seconds. The one grouped test passed locally on CPython 3.12.16 on 2026-12-18. [Raw test transcript](../experiments/results/vllm-mooncake-fixture-2026-12-18.txt). Reproduce with `python3 experiments/vllm_mooncake_fixture.py -v`; offline supply the four named source files through `--source-dir`.

This is decorator/fixture boundary evidence, not the full pytest collection, Mooncake transfer runtime, actual elapsed timeout, or 401-test suite claimed by the upstream author. The full runtime suite and contributor review remain separate. No upstream writes.
