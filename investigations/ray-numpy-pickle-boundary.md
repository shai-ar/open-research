# Ray Data NumPy deserialization boundary

**Status:** pinned hosted CPU contract passed on 2026-12-23 (initial code head `b9dea92ff455ee59c8fedeca9039119c47954cab`; workflow run `51365136653`).

## Engineering question

Does a pinned, supported Ray Data release reject object-dtype NumPy files by default, preserve numeric-array ingestion, and require a deliberate opt-in for trusted object arrays?

This is a security boundary for distributed ingestion: `read_numpy()` executes in Ray Data read tasks, so a permissive deserialization default can execute code in worker processes with their filesystem and environment access.

## Source and prior art

- GitHub Security Advisory [GHSA-3pfc-79r8-p8r7 / CVE-2026-126195](https://github.com/advisories/GHSA-3pfc-79r8-p8r7), published 2026-12-03 and updated 2026-12-20. GitHub reviewed it as high severity; affected Ray versions are below 2.57.0 and the patched version is 2.57.0.
- Upstream [Ray PR #64684](https://github.com/ray-project/ray/pull/64684), merged 2026-07-15 at merge commit `82b9e44af1bb2e104da499ec8866d53540a0d637`. It changes `NumpyDatasource` to default `allow_pickle=False`, adds an explicit `read_numpy(..., allow_pickle=...)` parameter, removes the duplicate-keyword conflict, and adds default-rejection/opt-in regression tests.
- The upstream regression tests are prior art. This repository artifact is a release-level CPU compatibility check against Ray 2.61.0, not a proposed upstream fix or a claim of novelty in the underlying security behavior.

## Baseline and acceptance criteria

The advisory describes the vulnerable baseline as Ray versions before 2.57.0: the internal `np.load` call forced `allow_pickle=True`, and a caller-supplied `allow_pickle=False` collided with that keyword. This experiment deliberately does **not** install or execute a vulnerable release.

Pinned candidate: CPython 3.11.18, `ray[data]==2.61.0`, and the dependency versions resolved by that pinned release install.

Acceptance criteria:

1. A numeric `.npy` fixture loads by default and preserves all values.
2. An object-dtype `.npy` fixture containing harmless strings is rejected by both the implicit default and explicit `allow_pickle=False`, with a clear `ValueError`.
3. The same locally generated trusted string fixture loads only when `allow_pickle=True` is explicitly supplied.
4. The script confirms the Ray version and records NumPy and resolved environment versions.
5. No executable pickle payload is created or run.

## Reproduction

From the repository root:

```bash
python3 -m venv .venv-ray-numpy
. .venv-ray-numpy/bin/activate
python -m pip install --retries 1 --timeout 30 "ray[data]==2.61.0"
python -m pip check
python experiments/ray_numpy_pickle_boundary.py
```

The same command runs in the dedicated GitHub Actions workflow `.github/workflows/ray-numpy-pickle-boundary.yml`.

## Results

**Observed hosted result:** Ray `2.61.0`, NumPy `2.4.6`; numeric default ingestion passed, implicit and explicit safe defaults both rejected the object array, and explicit opt-in loaded the trusted string fixture. The workflow printed all four expected result states and exited successfully. Research and Workspace checks also passed on the initial code head. The evidence ledger records this one coherent scope; ledger maintenance is not counted separately.

## Limitations and enterprise applicability

- This validates the patched-release API behavior only. It does not execute a vulnerable release, demonstrate code execution, or independently reproduce the CVE.
- It uses a local single-node CPU cluster and harmless object strings. It does not test remote object stores, multi-tenant isolation, malicious data, worker credential exposure, or production controls.
- The test follows the security contract established upstream; it is not an upstream contribution or independent security audit.
- For financial-services, manufacturing, and public-sector ETL, the practical control is to pin Ray at or above the patched version, treat externally writable dataset locations as untrusted, and keep pickle opt-in restricted to provenance-verified inputs. Version pinning does not replace storage ACLs, artifact provenance, or worker least privilege.

## Provenance

The vulnerability description and remediation are summarized from the GitHub-reviewed advisory and the merged upstream PR linked above. No upstream files were modified.
