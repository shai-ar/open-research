# Ray producer-error identity across metadata fetchers

## Purpose

This follow-up closes the test gap identified in [issue #31](https://github.com/shai-ar/open-research/issues/31) after [PR #65](https://github.com/shai-ar/open-research/pull/65) established the deterministic Ray 2.61.0 generator-completion routing contract. The new experiment uses an actual Ray streaming task failure and its real `RayTaskError`, then verifies the task ID carried by the completion ObjectRef against the originating `DataOpTask`.

It compares the exact installed Ray wheel at base commit `85a0b259cea3e7b14a1596f6c0781b0bc28154f1` with the narrowly scoped candidate source at `zzchun/ray@e2ef133729ff5a3c6979776b2c2646e9c882e89`. The two overlaid Python files are checked against immutable Git blob SHAs before use.

## Cases

- **Inline metadata fetch:** actual producer yields one valid block and its metadata, then a second block and fails before metadata. The generator completion ref becomes the second block's metadata ref.
- **Threaded metadata fetch:** same failure, with local object-size information so the metadata fetch runs on the background thread.
- **Synchronous size fallback:** same failure, but object-size lookup returns no local record, forcing the metadata fetcher to synchronously read the completion ref.
- **Identity controls:** a real RayTaskError from a different producer task must be rejected; RayTaskError wrappers around ObjectLostError and RayActorError must remain on the lineage-recoverable path for tracked tasks; an ordinary matching producer RayTaskError must be accepted as a terminal producer failure.

The successful candidate expectation is one completion callback carrying the producer RayTaskError, preserved prior row ID `[1]`, no duplicate callback, and cleared pending block/metadata refs. The base matrix records its existing failure mode rather than treating it as success.

## Run

The workflow installs the exact base wheel and runs:

```bash
python experiments/ray_metadata_error_identity.py --variant base
python experiments/ray_metadata_error_identity.py --variant candidate
```

## Boundaries

This experiment does not kill a worker or node, execute the full Ray Data lineage reconstruction plan, measure resource accounting/backpressure, or claim successful physical-loss replay. It validates error identity and routing through the three metadata-fetcher modes only. No Ray upstream repository is modified.
