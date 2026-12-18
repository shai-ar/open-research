# Recovery delivery

## Root cause and routing

Hosted Research discovery run [50151191925](https://github.com/shai-ar/open-research/actions/runs/50151191925) passed its test job but failed publishing a checkpoint. Job [154649375546](https://github.com/shai-ar/open-research/actions/runs/50151191925/job/154649375546) reported GH013 for a direct push to protected main. Ruleset 29387676 requires pull requests on the default branch. Do not remove or bypass that protection.

The production runner checks out reviewed code from main and uses a separate Git worktree for `research-state`. Only state files are staged; production verifies the local and remote branch identity before pushing. Discovery cannot advance to its next repository until the stage is remotely confirmed. A fresh runner fetches the data branch and resumes. Immutable report, CI-reference, receipt and dispatch intent records are stored in `state/recovery/` on the same data branch, never written to main. The runner-local SQLite database is a transactional aid; publication and replay across hosts rely on the remote branch.

## Evidence and watchdog

A receipt must explicitly say committed. The independent watchdog validates the checkpoint revision's data-branch ancestry, full configured repository coverage, matching report, and the producing GitHub Actions run attempt's successful fresh-checkout code test step. The checkpoint commit is a data revision, not a CI code revision. A CI reference is not independently verified evidence until the Actions API confirms the step.

The watchdog runs separately from discovery at minute 37 each hour and accepts manual invocation. A reviewed change to the watchdog workflow or implementation on main also triggers immediate reconciliation, so deployment does not wait for the next cron slot. It checks a rolling seven-day window with a two-hour grace period, defers dispatch when a production discovery workflow is active, and requests at most one overdue slot per invocation. Manual recovery with an explicit canonical Amsterdam slot is available for older dates. GitHub dispatch is at-least-once; the serial worker deduplicates persisted effects, not arbitrary external actions. GitHub can cancel pending runs, and scheduler delays can make automatic slot attribution ambiguous; the watchdog uses explicit recovery inputs.

## Reproduction

From main or the PR head with Python 3.11 or later:

```sh
python3 -m unittest discover -s tests -v
python3 -m unittest -v test_execution_hooks
```

Tests include a real local bare Git remote rejecting writes to main, a fresh clone recovering the stage on the data branch, actual subprocess hard exits before effects and after report/receipt writes, invalid receipts, conflicting immutable writes, and mocked independent Actions API evidence. They do not require live credentials.

## Hosted acceptance

1. Confirm this exact PR head passes both CI workflows and existing review protections.
2. On main, run Research discovery with an overdue canonical `recovery_slot` and `fault_phase=after_stage`. Confirm the run fails intentionally, a partial checkpoint is present in research-state, and no completion receipt exists.
3. Re-run Research discovery for that slot with `fault_phase=after_report`. Confirm complete checkpoint and one report survive, and no receipt is published.
4. Trigger Independent recovery watchdog or run Research discovery for the same slot with fault phase none. Confirm one matching report, CI reference and receipt survive; the watchdog verifies them and does not redispatch that slot.
5. Record run IDs, checkpoint SHA and immutable records. Verify that main rules remain enforced.

Never inject faults on a scheduled event or without an explicit recovery slot. A failure at a fault phase is an expected test outcome, not deployment completion. A failed API call or conflicting pre-existing immutable record requires investigation; no overwrites or force pushes are permitted. The bounded lookback does not establish historical completion beyond its window.

## Remaining acceptance

A real hosted recovery run and API evidence after merge are necessary to verify the hosted scheduler, token permissions, data branch and dispatch. Candidate discovery is not a verified upstream contribution proposal.
