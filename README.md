# OpenAlex work and author pilot

This repository contains the small 2026 pilot. It selects a work version, checks the evidence attached to each author position and proposes groups for review. It does not publish authors or issue persistent person IDs.

**Start with [the end-to-end walkthrough](docs/pilot.md).** The actual run is private in `reports/pilot-01/README.md`. A fresh checkout contains only code, documentation and synthetic tests. All commands below run from the project root.

## Offline

Python 3.10+ standard library. The recorded run used Python 3.14. No cloud account is needed for tests.

```bash
python3 -m unittest discover -s tests -p 'test_pilot.py' -v
```

With a local completed extract, these steps replay linkage, produce a review index and reconcile costs. The last argument is spend **before** this run, in USD.

```bash
python3 -m pilot.resolve reports/pilot-01
python3 -m pilot.review reports/pilot-01
python3 -m pilot.audit reports/pilot-01 --prior 23.38
```

## Processing newly ingested works

The unit of refresh is a complete set of name blocks. Recompute the panel against the full approved raw snapshot. This lets a new work update name frequencies, collaborator counts, account conflicts and existing proposals. Avoid appending isolated positions to an old cluster. The pipeline uses a new private directory per run and leaves earlier outputs intact.

The example below is for **a future authorized refresh**. It is not a scheduled job. The source is intentionally pinned to `singular-ally-404614.openalex_sept26`, London, and 2026 dates. Replaying that immutable snapshot should reproduce the same proposals. For a different source snapshot or year, review the schema, source allowlist, SQL references, dates and cost protocol in a versioned change first. No additional year, cloud dataset, persistent writes, model calls or larger sample are authorized here.

1. Verify the active Scitility gcloud account, configured project, region and pricing mode. Use the existing authenticated BigQuery CLI. Supply cumulative spend before the new run. Use a fresh run ID. Keep the operating contract in AGENTS.md with the project.
2. Run `panel` to hold the 124 names fixed. Omitting that command draws a new deterministic stratified pilot and changes the evaluation population. The fixed panel covers new work for existing names. Newly seen names require separate sampling. Size bands on a fixed panel denote original selection strata.
3. Run extraction serially. The CLI writes dry runs, submitted jobs and reconciled costs. SQL numbered 10 onward shares one temporary session. Run the panel check and size collection before the session expires. Afterward remove the private session handle. All other steps are local.
4. Review the differences in `proposals/changes.json`. New or retired occurrences and changed group membership are distinct. A revised timestamp retires previous offsets. Scores and evidence may change even if membership stays fixed. Review the version history as well.

```bash
umask 077
RUN=pilot-refresh-01
PRIOR=29.15  # replace with current cumulative spend before execution
python3 -m pilot.panel reports/pilot-01 "reports/$RUN"
python3 -m pilot.extract "$RUN" --prior "$PRIOR"
python3 -m pilot.verify_panel "$RUN" --prior "$PRIOR"
python3 -m pilot.sizes "$RUN"
python3 -m pilot.resolve "reports/$RUN" --previous reports/pilot-01
python3 -m pilot.review "reports/$RUN"
python3 -m pilot.audit "reports/$RUN" --prior "$PRIOR"
```

Stop on any error. Verify the last job in the ledger before resuming with `--start N --end M` in the same live session. Inspect unexplained charges, mismatched source metadata, missing blocks, timestamp ties or truncation before proceeding. Never run two writers against the same directory. Current pilot limits are 124 blocks, 160 positions per block and 4,000 positions total. Use the paired tests in `tests/test_pilot.py` to see how a new work extends a group and a later revision triggers a review.

## Privacy and authorization

Raw and derived evidence, ledgers, temporary handles and generated panel SQL belong under ignored `reports/`. Keep them local. There are no credentials or private examples in the pipeline. Current proposals require human review. Further cloud runs, production use and scaling require approval.
