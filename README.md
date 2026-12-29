# OpenAlex work and author pilot

## Review ambiguous authorships locally

From the project directory, run `python3 -m pilot.authorship_review` and open
`http://127.0.0.1:8767/`. The default queue uses the archived 2026 pilot
and reads the existing profile and institution catalogs locally. It shows
the paper link, exact raw byline evidence and candidate profiles. Pick a
candidate or create a new profile, then enter your reviewer name and rationale.

The local archives cover only some paper titles and publication dates. The UI
uses the saved DOI or OpenAlex link when a title is missing and marks any
candidate history with partial recency. A future batch can supply exact dates
and titles for every candidate work. No BigQuery or external lookup is needed
to run this UI.

Decisions are saved in `reports/authorship-review/decisions.sqlite3`. Export
the active decisions with:

```bash
python3 -m pilot.authorship_review --export
```

Use `--batch PATH` for a new evidence batch and `--store PATH` for a separate
decision store. [Batch schema and replay contract](docs/incremental-pipeline.md#local-review-batch-and-decision-contract)

The original 2026 pilot selects a work version, checks the evidence attached to each author position and proposes groups for review. Its outputs use provisional group references.

**Start with [the end-to-end walkthrough](docs/pilot.md).** The actual run is private in `reports/pilot-01/README.md`. A fresh checkout contains only code, documentation and synthetic tests. All commands below run from the project root.

## Offline

Python 3.10+ standard library. The recorded run used Python 3.14. No cloud account is needed for tests.

```bash
python3 -m unittest discover -s tests -p 'test_pilot.py' -v
```

With a local completed extract, these steps replay linkage, produce a review index and reconcile costs. The last argument is spend **before** this run, in USD.

```bash
python3 -m pilot.resolve reports/pilot-01 --rule-version 2026-pilot-v1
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

## Author match rule versions

New evaluations default to `2026-pilot-v2`. Two positions on different works with the same checksum-valid raw ORCID and the same strict normalized full name satisfy the positive match rule without additional affiliation or collaborator overlap. The existing safeguards and every-pair group check still apply. The strict name block is the current boundary for compatible names. Cross-name variants require separate review.

Use `--rule-version 2026-pilot-v1` for the archived base pilot. The separately approved public ORCID replay uses its original v1 baseline and bound approvals. Write a v2 evaluation to a separate directory and use `--previous reports/pilot-01` to compare memberships.

## Apply reviewed public ORCID joins

This optional stage runs locally on an existing pilot extract. Archive public ORCID employment and work summaries under `records/<hyphenated-orcid>.employments.json` and `records/<hyphenated-orcid>.works.json`. Archive public Crossref DOI responses under `crossref/<index>.json` with a `crossref-status.tsv` mapping index, exact DOI and HTTP status. See [the evidence plan](docs/orcid-evidence.md).

A review decision file has `schema_version: 1`, a `joins` list with `id`, two baseline `groups` and the approved `account`, and a `holds` list with `id`, `left` and `right` occurrence keys. Keep the decision file and archive private. Bind an approved file to the exact inputs before running against a new pilot. The command refuses to overwrite a binding.

```bash
umask 077
python3 -m pilot.orcid_policy reports/pilot-01 reports/validation-01/orcid \
  /path/to/approved-decisions.json /path/to/bound-approvals.json
```

Replay the already bound 2026 pilot with these commands.

```bash
python3 -m pilot.resolve reports/pilot-01 --output reports/pilot-01-orcid \
  --orcid-archive reports/validation-01/orcid \
  --orcid-approvals reports/pilot-01-orcid/approvals.json
python3 -m pilot.review reports/pilot-01-orcid --evidence reports/pilot-01
python3 -m pilot.orcid_audit reports/pilot-01 reports/pilot-01-orcid \
  --archive reports/validation-01/orcid --approvals reports/pilot-01-orcid/approvals.json
```

Every member of an approved join must share the same valid raw ORCID and have an exact self DOI in its archived public works. Each previously blocked comparison needs matching Crossref author names and ORCIDs at the expected positions. Dated public employment adds context and stays separate from the byline. Existing review holds, repeated work positions, different accounts, duplicate DOIs and other conflicts retain their original safeguards. A new snapshot, changed rules or different archive invalidates the existing bindings. The ORCID-masked comparison continues to use the original rules.

## Full 2026 ORCID and full-name pass

The full-size runner uses `works_raw` and applies the same-ORCID and strict full-name rule to the entire eligible 2026 slice. Its SQL groups on checksum-validated raw ORCID and normalized name without expanding large blocks into pairs. It carries version and conflict safeguards forward. Positions outside the rule remain explicitly unresolved or held. The full pass does not apply the sample runner's collaborator fallback to positions without a usable ORCID. It does not publish an author registry.

Use an approved new run directory and an up-to-date cumulative cost. A prior-hold worksheet can be generated from the private 2026 approvals. The example uses the cost immediately before the recorded full run. Run in an already authenticated Scitility Cloud CLI environment.

```bash
umask 077
RUN=pilot-full-2026
PRIOR=29.15
mkdir -p "reports/$RUN"
python3 -m pilot.full_holds reports/pilot-01-orcid/approvals.json "reports/$RUN"
python3 -m pilot.full_2026 "$RUN" --prior "$PRIOR"
python3 -m pilot.full_2026 "$RUN" --prior "$PRIOR" --sizes
python3 -m pilot.full_export "reports/$RUN"
python3 -m pilot.full_audit "reports/$RUN"
```

All SQL stages dry-run, obey the per-job byte cap and charge against the run envelope. Stages after 10 use one BigQuery session. Collect metadata and export before the temporary tables expire. Keep the handle private. If a query needs a correction, reconcile the last job in the ledger before resuming with `--start N`. The offline audit expects the prior-holds file and preserves the original SQL hash for each executed job. If a dry run fails and you correct its SQL, archive the failed text as `<stage>.failed.sql` before editing, to preserve its hash.

The local SQLite archive stores one row per selected work, including empty bylines. The `works` table has the work ID, version timestamp, one disposition character per original author offset, and binary proposal references for the `P` offsets in order. A reference occupies 32 bytes. Positions without a `P` code stand alone using the versioned work ID and offset. Read the status legend from `metadata` where `property='status_codes'`. Each archive page is inserted in a transaction. The archive is finalized only after its totals reconcile with BigQuery. All evidence, review examples and run artifacts stay under ignored `reports/`.

## Match 2025 against the published 2026 pilot

Run `python3 -m pilot.match_year RUN --prior USD` with a fresh `pilot-match-` run ID and current cumulative spend. The runner pins the London source and validated 2026 release, then uses byte-capped SQL in `pilot/year_sql/`. It matches the earlier slice by the same validated raw ORCID and strict full name, with account and DOI checks across both years. It preserves conflicting and unresolved positions and does not change the published 2026 data.

Before the session expires, collect temporary table sizes with the same command plus `--sizes`. Run `python3 -m pilot.full_export reports/RUN --cross-year` to produce the private SQLite archive, then `python3 -m pilot.year_audit reports/RUN` to reconcile it with BigQuery. The archive uses the packed byline format above, with `X` for a match to a published 2026 group and `Y` for a held cross-year DOI. Both `P` and `X` consume one binary group reference, in order of original position. A published 2026 singleton cannot act as a group anchor. The matcher has no publishing step.

## Publish the reviewed 2025 results

After approval, use the reviewed 2025 archive to create the separate London dataset `openalex_resolution_sept26_2025_v1`. The destination must be absent. The publisher uses the existing authenticated Scitility Cloud CLI profile.

```bash
umask 077
python3 -m pilot.publish_2025_payload reports/pilot-match-2025 reports/publish-2025-v1
python3 -m pilot.publish_2025 reports/publish-2025-v1
python3 -m pilot.publish_2025_audit reports/publish-2025-v1 --live
```

The `work_versions` table contains the exact source work and timestamp, one disposition per byline position, and the packed group references. Earlier evidence remains available in `works_raw` by work ID. The `authorship_assignments` view exposes each original offset and its group or standalone reference. In `proposed_author_groups`, `matched_2026_orcid_name` rows use the exact reference from the published 2026 group and report counts for the added 2025 authorships. `proposed_orcid_name` rows carry the reviewed 2025-only references. The `anchor_review` table records flagged published groups excluded from cross-year matching. Each flag retains the reference, comparison counts and hold reasons.

The publisher checks source versions and offsets, independently fingerprints both payloads, and validates every cross-year reference against the published release. The `release_manifest` identifies the approved archives and serves as the readiness marker after all checks pass. The local reports record queries, budgets, receipts and the live check. If a run stops after dataset creation, reconcile the ledger and existing objects before resuming the missing steps.

## Match 2014–2024 against the 2025 and 2026 releases

The historical runner evaluates all eleven years in one session, so it checks conflicting names, repeated author positions and duplicate DOIs across the full population. It takes the latest source version when it is eligible and reads earlier evidence for the version safeguards. Only published groups provide anchors. A group created in 2026 retains its 2026 reference even if it already includes 2025 authorships. Accounts implicated in published holds stay protected. A historical DOI duplicated in a published year holds the affected account across the review.

```bash
umask 077
python3 -m pilot.match_history
python3 -m pilot.match_history --sizes
python3 -m pilot.history_holds
python3 -m pilot.full_export reports/pilot-match-2014-2024 --history
python3 -m pilot.history_audit
```

All cloud intermediate tables are session-scoped. The runner pins both release manifests to their approved local receipts and validates the exact packed references against the raw source positions. Each SELECT is dry-run and executed with a byte cap. Rerunning the matcher in an existing session reuses completed stage receipts. Reconcile any outstanding job before resuming and collect the temporary size metadata and local archives before expiration.

The private SQLite archive records every work and byline offset. Codes `P`, `W` and `X` consume one binary group reference each, in original byline order, for a new proposal, an existing 2025-only group and an existing 2026 group respectively. Other positions are standalone and retain their decision and source key. The archive, flagged anchor list, annual totals and costs live under `reports/pilot-match-2014-2024`. The historical runner has no publishing step.

## Publish the reviewed 2014–2024 results

After approval, the historical publisher creates the separate London dataset `openalex_resolution_sept26_2014_2024_v1` from the verified historical archive. The first run requires an absent destination. Use the existing authenticated local Scitility Cloud profile.

```bash
umask 077
python3 -m pilot.publish_history_payload reports/pilot-match-2014-2024 reports/publish-2014-2024-v1
python3 -m pilot.publish_history reports/publish-2014-2024-v1
python3 -m pilot.publish_history_audit reports/publish-2014-2024-v1 --live
```

The `work_versions` table preserves each selected source key and every packed byline decision. The `authorship_assignments` view exposes source version, offset, disposition, and a group or standalone reference for each position. The `proposed_author_groups` view counts historical members of reused and proposed groups. Groups introduced in 2026 keep that reference when they also contain 2025 authorships. The `anchor_review` table preserves holds with their published references, membership counts, and reasons.

The publisher checks archive fingerprints, source versions, byline positions, group lineage against both earlier releases, and zero accepted positions for flagged groups. The `release_manifest` is written after successful verification and confirms the approved input and both anchor archive digests. The private run report includes SQL receipts, billed bytes, storage estimates and before-and-after metadata for both published releases.

## Consolidate the published 2014–2026 profiles for review

Use the approved three releases and their audited local archives. The consolidation keeps each exact published group reference and carries forward every byline position and hold. Profile display names, raw-name aliases, checksum-valid ORCIDs and annual counts are derived from the exact published source positions.

```bash
umask 077
python3 -m pilot.consolidate_profiles
python3 -m pilot.consolidate_profiles --sizes
python3 -m pilot.profile_bundle --build-assignments
python3 -m pilot.profile_export
python3 -m pilot.profile_finalize
```

The runner uses dry-run-capped BigQuery session tables and writes the combined review catalog locally under `reports/profile-consolidation-2014-2026`. The catalog has indexed `group_profiles`, `group_memberships`, `work_versions`, and the two types of published hold evidence. `standalone_authorships` expands positions on demand so the SQLite file can retain every unresolved or held authorship without duplicating hundreds of millions of rows. The Python connection helper registers the exact occurrence-reference function for the combined `author_profiles` and `authorship_assignments` views.

Use `python3 -m pilot.profile_bundle --profile GROUP_REFERENCE` to see a group's profile, first membership page and holds. Use `python3 -m pilot.profile_bundle --work WORK_ID` to see the released byline decisions and their consolidated profile states. Use the audit for full-population totals. Database tables and plain SQL views remain available in SQLite. For the two views that compute exact occurrence references, use `pilot.profile_bundle.connect_review`.

## Publish the consolidated 2014–2026 profile catalog

After approval, use the audited private review catalog to create the separate London dataset `openalex_resolution_sept26_profiles_2014_2026_v1`.

```bash
umask 077
python3 -m pilot.publish_profiles_payload
python3 -m pilot.publish_profiles
python3 -m pilot.publish_profiles_audit --live
```

The `group_profiles` table contains the approved shared profiles. The `author_profiles` view includes those profiles and the standalone positions. The `authorship_assignments` and `standalone_authorships` views retain the published source version keys, offsets, references and dispositions. The hold views retain original review events and case linkages. These views use the exact three versioned release datasets named in `release_manifest` and the existing access permissions for their underlying tables. [BigQuery logical views](https://cloud.google.com/bigquery/docs/views-intro)

The manifest is written after the publisher reconciles fingerprints, memberships, standalone dispositions, holds, and all three existing releases. Cost and job receipts are kept under `reports/publish-profiles-2014-2026-v1`.

## Run the institution resolution pilot

The pilot uses positions from the published consolidated profile catalog. It reads the importer predicate directly from `../openalex-importer/src/main/resources/structure_raw_data_in_bq/structure_works.sql`, resolves its retraction table placeholder for the September snapshot, and applies the complete predicate to each exact `works_raw` version before extracting affiliations.

```bash
umask 077
python3 -m pilot.institution_extract
python3 -m pilot.institution_resolve
```

The extraction keeps the original raw- and linked-affiliation string offsets and the institution IDs that OpenAlex attached to each linked string. The resolver compares names and identifiers with the institution catalog and reuses checksum-verified public ORCID employment claims archived during the 2026 review. Paper-level proposals require raw byline evidence. The profile report keeps ORCID organizations, dates and roles as separate claims. Both commands keep their receipts and results under `reports/institution-pilot-01`.

## Scale the reviewed institution rules

The full-slice runner starts from the published consolidated release. It applies the importer predicate to each exact selected `works_raw` version, extracts the required affiliation leaf columns in capped session queries, and builds an indexed catalog match by normalized full labels and adjacent tokens. The approved public ORCID employment archive supplies the same bounded context used in the pilot.

```bash
umask 077
python3 -m pilot.institution_scale
python3 -m pilot.institution_scale --sizes
python3 -m pilot.institution_scale_archive
python3 -m pilot.institution_scale_profiles
python3 -m pilot.institution_scale_audit
```

All decisions are staged in session-scoped BigQuery tables and exported to the private review directory under `reports/institution-scale-2014-2026`. The work archive keeps the original version timestamp and author, raw string, and linked affiliation offsets. A position with no entries in either raw array has an implicit missing-affiliation decision. Source version keys preserve access to the original strings and linked IDs. The separate profile archive summarizes paper-supported institution proposals by existing profile reference, including observed first and last publication dates.

Use `python3 -m pilot.institution_scale_archive --work WORK_ID` for the position-level review of one work and `python3 -m pilot.institution_scale_profiles --profile PROFILE_REFERENCE` for the proposed profile-level institutions. The final audit reconciles both archives, the original importer scope, hold protection, all fixed pilot decisions, and the budget.

## Publish the reviewed institution resolutions

After approval, use the audited work-decision and profile-institution archives to create the separate London dataset `openalex_resolution_sept26_institutions_2014_2026_v1`.

```bash
umask 077
python3 -m pilot.publish_institutions_payload
python3 -m pilot.publish_institutions
python3 -m pilot.publish_institutions_audit --live
```

The `work_decisions` view combines the six packed work shards. `affiliation_decisions` exposes the explicit claims and the original source version, author, and raw and linked affiliation offsets. `authorship_review` includes the positions without an explicit affiliation claim alongside the published author dispositions and profile references. `profile_institutions` stores the reviewed profile and institution pairs with their observed work counts and dates.

Checks reconcile the archive fingerprints, rerun the exact pinned importer predicate, and compare the hold and unresolved counts with the review. The validated `release_manifest` records the scope and archive fingerprints, consolidated release, and $300 cumulative budget ceiling. Job receipts and storage estimates are kept under `reports/publish-institutions-2014-2026-v1`.
