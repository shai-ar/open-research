# Recovery delivery

## Architecture

The research engine checkpoints each discovery stage and verifies remote Git publication. RecoveryStore provides transactional local receipt and outbox records. recovery_publication reconciles conditional writes against remote readback. GitHubRecoveryBackend implements repository-backed immutable records. research_completion publishes a report before its execution receipt. recovery_watchdog evaluates overdue slots against independent commit and CI evidence.

## Reproduction

From the repository root with Python 3.11 or later:

```sh
python3 -m unittest discover -s tests -v
python3 -m unittest -v test_execution_hooks
```

No external dependencies or live credentials are needed for these unit tests. Simulated transport failures are not evidence of live deployment.

## Acceptance gates

- Verify both CI workflows against the final PR head.
- Wire completion publication to the production engine with an explicit stable slot and checkpoint revision.
- Provide independent commit and CI verifiers and an idempotent recovery dispatcher.
- Demonstrate remote checkpoint and report recovery on a fresh runner, including interrupted acknowledgement and concurrent writers.
- Verify least privilege and preserve branch protections.
- Record live run IDs and immutable revisions before accepting deployment.

## Limitations

SQLite is local to the runner. GitHub-backed publication requires authorized repository writes. Dispatch acknowledgement is not proof of completed research. The dispatcher must deduplicate across crashes; the current interface alone does not guarantee this. Candidate discovery is not a verified contribution proposal.
