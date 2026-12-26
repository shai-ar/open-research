# Deterministic ledger kernel: executable reference contract

**Status:** local reference model and portable tests; not a Rattle implementation or formal proof.

## Engineering question

Can a small ledger transition kernel make conservation, idempotent replay, conflicting transaction identifiers, bounded integer arithmetic and atomic rejection explicit enough to serve as an independent oracle for a future high-assurance implementation?

This matters to payment, settlement and accounting systems because a local arithmetic defect can corrupt a ledger even when the surrounding database and message transport behave correctly.

## Contract

The reference implementation in `experiments/ledger_kernel_reference.py` uses signed integer minor units and immutable state:

- Every transaction has a non-empty identifier and at least two unique-account postings.
- Posting deltas are non-zero signed integers and sum exactly to zero.
- Replaying the same identifier and canonical postings is idempotent.
- Reusing an identifier with different postings fails closed.
- Resulting balances remain within the signed 64-bit magnitude bound.
- A rejected transaction leaves the original immutable ledger unchanged.
- No overdraft, persistence, concurrency, currency conversion, authorization or external delivery semantics are implied.

## Reproduction

Requires CPython 3.11+ and only the standard library:

```sh
python -m unittest -v tests.test_ledger_kernel_reference
```

The test suite covers balanced transfers, idempotent replay, conflicting replay, malformed and unbalanced inputs, boolean-as-integer rejection, overflow atomicity, permutation invariance for independent transfers, and 100 generated balanced transfers.

## Evidence and acceptance

The repository CI workflow runs the same test module on pull requests touching this artifact. A passing run establishes that the Python reference contract tests passed at that exact commit; it does not establish a Rattle compiler proof, a production ledger, database atomicity, distributed exactly-once behavior, or performance.

## Baseline and next evaluation

The baseline is the pure Python implementation, with arbitrary-precision intermediate arithmetic and explicit signed 64-bit boundary checks. A future Rattle evaluation must implement the same contract in a supported, isolated Rattle build and compare outputs against this oracle over identical generated inputs. Acceptance should require:

1. Exact output agreement for all deterministic vectors.
2. Proof obligations for conservation, identifier replay and bounds discharged under the documented toolchain assumptions.
3. Negative tests for duplicate accounts, malformed IDs, non-integer values and overflow.
4. A separate persistence/concurrency model; do not infer database or message-bus guarantees from this kernel.

Rattle remains an unaudited research preview with upstream no-production guidance. This artifact is a portable specification aid only.
