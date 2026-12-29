# Codex kickoff prompt — Phase 0: OpenAlex discovery

**Project:** Scitility / Argos — high-quality author and institutional affiliation resolution  
**Local directory:** `~/projects/argos/openalex-resolution`  
**GCP project:** `singular-ally-404614`  
**Read-only source:** `openalex_sept26`  
**Current authorization:** Phase 0 only, maximum cumulative USD 20.

## Task

Act as the engineering agent for this project. Read and obey the accompanying `AGENTS.md` before doing anything. This file is the kickoff instruction and contains a full starter suite of analytical SQL; AGENTS.md is the enduring operating contract.

We are designing a new, schema-compatible OpenAlex dataset for Argos, with significantly better author identities and affiliations. Use a hybrid strategy: treat OpenAlex’s existing profiles as provisional hypotheses and independently evaluate their underlying raw work/authorship evidence. Detect false merges (split), false splits (merge), individual misassignments (reassign), and coherent profiles (retain provisionally). Generate independent Scitility IDs only in a later approved phase. Be especially careful with retraction attribution. Multiple valid ORCID accounts can belong to one person; different ORCIDs are strong negative evidence, not an absolute prohibition. A checksum-valid ORCID does not prove correct ownership.

**You are not authorized to implement the resolution engine, construct production profiles, create persistent cloud tables/datasets/models, call Vertex AI, change source or existing Argos datasets, modify IAM, deploy, commit/push, or publish anything in this phase.** You are authorized to perform bounded read-only discovery, session-scoped temporary analysis, inspect outputs, write local queries/documentation/results and autonomously iterate within the USD 20 ceiling and safety rules.

## 1. Start safely

1. Confirm the working directory and existing Git/worktree status. Inspect AGENTS.md and existing files. Do not initialize a nested repo, overwrite unrelated files, commit or push.
2. Confirm `gcloud` and `bq` are available and the local Scitility shell is already authenticated. Use read-only status commands such as `gcloud auth list --filter=status:ACTIVE` and `gcloud config get-value project`; do not log personal account details beyond what is needed, change global config, generate/print tokens, or inspect credential files. If auth is missing, ask the user to authenticate locally. Confirm that job billing project and dataset-owning project are the intended project.
3. Inspect the dataset via `bq show --format=prettyjson singular-ally-404614:openalex_sept26` to confirm location, labels and configuration. Verify location (expected europe-west2), source table names, read-only expectations, and pricing mode. Never assume a different region or use another project as a fallback.
4. Create only local subdirectories, as appropriate for the existing repository:
   - `sql/00-discovery/` for numbered reviewed SQL queries
   - `reports/phase-0/` for query outputs, metadata, sample cases and the report
   - `docs/` for architecture, matching rules, metrics and decisions
   - `scripts/` for a simple safe runner if helpful
   - `tests/` for test inputs and assertions
5. Establish a cost ledger BEFORE scanning publication data. Use the protocol below and record all discovery jobs.

## 2. Cost protocol and execution gates

- Phase 0 total cap: USD 20 including analysis, temporary storage and any other attributable costs. This is part of the USD 100 cumulative 2026 pilot cap, itself part of the USD 2,000 total initial construction target.
- Initial planning rate USD 8/TiB is illustrative, not verified regional pricing. Check actual applicable pricing mode and rate; do not assume advertised US pricing or discounts apply. Reserve at least USD 4 for storage/other costs, and initially cap analysis at USD 16 or lower if warranted. At USD 8/TiB this is a provisional 2 TiB cumulative scan ceiling, not permission to spend all of it.
- First execute cheap metadata queries. Dry-run each subsequent standalone SELECT (including extraction SELECTs before CREATE TEMP TABLE). Start per-query maximum billed bytes at 100 GiB (107374182400 bytes). If a dry run exceeds that limit, optimize and/or split; ask before raising the per-job limit, even if inside the cumulative budget. For opaque multi-statement/session/temp-table estimates, isolate data-producing statements, document conservative estimates and stop if cost cannot be bounded.
- With CLI (substitute verified location and existing SQL path; this example is only for a standalone query):
  ```bash
  bq --project_id=singular-ally-404614 --location=europe-west2 query \
    --use_legacy_sql=false --dry_run=true < /path/to/reviewed-query.sql

  bq --project_id=singular-ally-404614 --location=europe-west2 query \
    --use_legacy_sql=false --maximum_bytes_billed=107374182400 \
    --format=json < /path/to/reviewed-query.sql
  ```
  Use supported BigQuery sessions for reusable TEMP tables across separate jobs, or a carefully budgeted multi-statement script with child-job inspection. Verify actual CLI/API support and session parameters via installed tool help/current official docs; a standalone query cannot access another unrelated session's temp tables. Do not create persistent staging tables as a workaround without approval.
- Maximum bytes billed is a per-job guard, not a phase budget. Track cumulative estimates and actual billed bytes. Reservations/slot pricing differ; measure slot-ms and marginal costs instead of falsely reporting per-TiB charges. A billing alert cannot guarantee a cap. Do not proceed when remaining spend is insufficient or unknown.
- Avoid SELECT * on raw data, repeated unnesting/scans, unbounded joins, all-to-all comparisons and global sorting without preaggregation. LIMIT alone does not reduce bytes scanned. Reuse narrow session tables to diagnose the available 2026 slice (September snapshot), not the full corpus.
- On failure, record error/cost, inspect cause, and do not blindly retry. No inference or external enrichments in Phase 0.

## 3. Desired findings and deliverables

### A. Schema, volume and population

- Inventory all source tables, row/size metadata, schemas (including nested fields and modes), DDL, views, partitioning and clustering. Identify tables that contain author IDs and downstream-compatible ID types.
- Inspect and document the actual `works` selection, if discoverable in view SQL, existing authorized local import code or metadata. Confirm date eligibility, original works vs retraction notices, and whether article/review selection establishes peer review. If the selection is materialized and its defining SQL is not available, state that it is not verified; use it as the provisional existing population only. Do not change membership silently.
- Establish exact work row counts by publication year 2014–2026 where affordable, distinct work-key volumes, document-type/retraction distributions, date/key anomalies, and 2026 available slice. Do not assume 2026 is a full year. A DISTINCT approximation is not proof of duplicates.
- Confirm actual raw schema and name/path mapping (id, author array, offset, raw name/ORCID/affiliations, resolved author IDs, institution IDs, dates, topics/source). Verify types and keys before SQL. If raw fields are JSON or renamed/flattened, adapt using native projection and JSON extraction only as appropriate; never scan all JSON just to guess schema.

### B. 2026 evidence and profile quality

- Extract the eligible population and raw authorship evidence once, preserving absent works or author lists for diagnostics. Test key integrity before interpreting counts.
- Measure raw name/ORCID/affiliation coverage, known author and institution assignment coverage, numbers of authorships/provisional profiles, profiles with one/multiple works, name variants, unusual large profiles, duplicates and unresolved mappings. Estimate unique normalized affiliation volumes.
- Normalize and checksum-validate distinct ORCID strings. Distinguish invalid from missing, structure validity from identity validity; analyze same ORCID across different OpenAlex profiles, multiple valid ORCIDs within one profile, same strict name across multiple profiles, same name+affiliation with different ORCIDs, and author ID repeated on the same work.
- Where affordable, inspect actual source author ID referential consistency, compare raw names with source author display names, and collect small samples of candidate contamination/fragmentation, different-name/one ORCID, multi-ORCID duplicate accounts, affiliation mismatch, and unusual common-name blocks. Use source IDs only for auditing/seed groupings. Do not claim these flags prove identity errors.
- If actual author topics/primary topic/source fields exist and projected bytes are affordable, extend the narrow evidence table for a limited sample analysis of topic / institution / collaborator patterns. Do not implement the resolution engine in Phase 0. No exhaustive collaborator cross joins or pairwise name matching yet.

### C. Local deliverables (write, don't just print)

1. `reports/phase-0/README.md`: concise executive summary with observations, caveats, quantitative baseline table, budget consumed/remaining, query inventory, recommendations and next gate.
2. `reports/phase-0/schema/`: verified schema/DDL and relevant table metadata; machine-readable actual field mapping, physical organization and ID/key observations.
3. `sql/00-discovery/`: reviewed, numbered, executable SQL adapted to the actual schema. Keep starter templates separate from executed versions; document session dependencies and inputs/parameters. Record if a query was skipped and why.
4. `reports/phase-0/results/`: query outputs in JSON or CSV, including small diagnostic examples; redact irrelevant identifiers/credential data and avoid copying full authorship extracts to local disk. Save error and skipped-query notes.
5. `reports/phase-0/cost-ledger.csv`: run ID, phase, SQL path/hash, purpose, timestamp, project/location, job ID, status, dry-run bytes, processed bytes, billed bytes, slot-ms where relevant, rate/model, estimated/known charge, cumulative cost, temp storage allowance, notes. Reconcile estimates with actual job metadata as available.
6. `docs/architecture.md`, `docs/resolution-rules.md`, `docs/quality-metrics.md`, `docs/decisions.md`: short initial drafts based on actual findings and AGENTS.md, keeping proposed vs measured facts separate. List hypotheses and recommend calibration and quality validation experiments for Phase 1. Preserve the hybrid approach and duplicate-ORCID exception.
7. Recommend a small full-name-block sample for the first 2026 pilot; propose how to select examples and estimate future bytes/cases. Report proposed confidence thresholds and unresolved policy, not fabricated precision/recall. Estimate remaining 2026 and 2014–2026 processing using measured population data and a transparent range, not a guarantee.

At completion, summarize what you actually executed and its cost, key metrics, source immutability, blockers, proposed next steps, and request approval before Phase 1. If Phase 0 budget is too small, stop and present partial results; prioritize metadata, eligible population, a narrow evidence extraction, ORCID and profile stats, then optional diagnostics.

## 4. Quality objectives (future acceptance tests)

| Objective | Initial target |
|---|---|
| Precision of automatically accepted completed identity merges | ≥99.5% |
| Precision of automatically accepted institution resolutions | ≥99.5% |
| Eligible work and authorship preservation | 100% |
| Orphan/missing resolved author references after publication | 0 |
| Unexplained ORCID conflicts | 0; documented exceptions or quarantined unresolved cases |
| Raw evidence preserved unchanged | 100% |
| Source schema compatibility | 100% |
| Recall and fragmentation | Report separately; calibrate first |
| High-risk attribution safeguards | Independently corroborate merges that would associate an author with a retracted work |

Design manual stratified validation and an ORCID-held-out benchmark with leakage checks. Analyze by name ambiguity, languages/name conventions, missing metadata, institution changes, disciplines, group authors, fragmented/contaminated profiles and multiple-ORCID accounts. Measure false merge and false split rates separately, plus uncertainty and actual sample sizes. Do not estimate actual error rates simply from proxy flags. Do not use retraction status as identity evidence.

## 5. Phase 0 SQL starter suite

The first five queries use metadata only and are ready for inspection in the intended project. Query 2 includes views; retrieve view definitions with INFORMATION_SCHEMA.VIEWS where useful. Queries 6–22 below are **conditional examples (not confirmed against the real schema)**. Inspect metadata first, adapt the field paths/types, scope and filters; save adapted queries before executing. All source references must remain read-only.

The examples assume `works.id` and `works_raw.id` have equivalent representations, publication_year is an INT64, raw authorships are ARRAY<STRUCT>, and institutions are nested structs containing id. If not, create a verified key mapping/projection. Do not silently cast incompatible identifiers or lose unmatched records. If a necessary field does not exist, document it and adjust. Prefer native typed projections, preserve raw values, and avoid TO_JSON_STRING of every source row.

### Q01 — dataset inventory (metadata counts/sizes may be stale)

```sql
SELECT
    table_id,
    row_count,
    ROUND(size_bytes / POW(1024, 3), 2) AS size_gib,
    TIMESTAMP_MILLIS(last_modified_time) AS last_modified
FROM `singular-ally-404614.openalex_sept26.__TABLES__`
ORDER BY size_bytes DESC;
```

### Q02 — table definitions

```sql
SELECT table_name, table_type, ddl
FROM `singular-ally-404614.openalex_sept26.INFORMATION_SCHEMA.TABLES`
ORDER BY table_name;
```

If applicable:
```sql
SELECT table_name, view_definition
FROM `singular-ally-404614.openalex_sept26.INFORMATION_SCHEMA.VIEWS`
ORDER BY table_name;
```

### Q03 — top-level column metadata

```sql
SELECT
    table_name, ordinal_position, column_name, data_type, is_nullable,
    is_partitioning_column, clustering_ordinal_position
FROM `singular-ally-404614.openalex_sept26.INFORMATION_SCHEMA.COLUMNS`
WHERE table_name IN (
    'works_raw', 'work_raw', 'works', 'authors_raw', 'authors',
    'institutions_raw', 'institutions'
)
ORDER BY table_name, ordinal_position;
```

### Q04 — nested field paths

```sql
SELECT table_name, column_name, field_path, data_type
FROM `singular-ally-404614.openalex_sept26.INFORMATION_SCHEMA.COLUMN_FIELD_PATHS`
WHERE table_name IN (
    'works_raw', 'work_raw', 'works', 'authors_raw', 'authors',
    'institutions_raw', 'institutions'
)
ORDER BY table_name, field_path;
```

Also obtain native JSON schema via `bq show --schema --format=prettyjson <project>:<dataset>.<table>` after verifying actual names, to capture nested modes/order. Inspect other author-bearing tables as discovered; avoid exposing unrelated data.

### Q05 — table options and partition organization

```sql
SELECT table_name, option_name, option_value
FROM `singular-ally-404614.openalex_sept26.INFORMATION_SCHEMA.TABLE_OPTIONS`
ORDER BY table_name, option_name;
```

Optionally query partition metadata, restricted to discovered relevant table names:
```sql
SELECT table_name, partition_id, total_rows, total_logical_bytes, last_modified_time
FROM `singular-ally-404614.openalex_sept26.INFORMATION_SCHEMA.PARTITIONS`
WHERE table_name IN ('works_raw', 'work_raw', 'works', 'authors_raw', 'institutions_raw')
ORDER BY table_name, partition_id;
```

If ingestion-time or non-publication partitioning is used, do not assume filtering by publication_year prunes partitions. Preserve verified source partition semantics.

### Q06 — eligible publication volume by year

```sql
SELECT
    publication_year,
    COUNT(*) AS work_rows,
    APPROX_COUNT_DISTINCT(id) AS approx_distinct_works
FROM `singular-ally-404614.openalex_sept26.works`
WHERE publication_year BETWEEN 2014 AND 2026
GROUP BY publication_year
ORDER BY publication_year DESC;
```

Eligibility is date >= DATE '2014-01-01', inclusive, and existing validated work types. Check publication date/year consistency and missing values when fields exist; preserve the verified selection, not the assumed example predicate. Confirm duplicate work IDs exactly within the selected slice before treating approximate counts as duplicates.

### Q07 — document-type and retraction distribution (only confirmed fields)

```sql
SELECT publication_year, type, is_retracted, COUNT(*) AS works
FROM `singular-ally-404614.openalex_sept26.works`
WHERE publication_year BETWEEN 2014 AND 2026
GROUP BY publication_year, type, is_retracted
ORDER BY publication_year DESC, works DESC;
```

If type/retraction data are not in works, use confirmed joins to raw tables or document absence. Retracted original work and retraction notice should remain distinct. Do not infer peer review solely from type=article.

### Q08 — 2026 reusable evidence extract

**Run in one persistent BigQuery session or controlled multi-statement context.** Use the actual verified key and type. Dry-run the SELECT body first; the CREATE TEMP TABLE statements must never create permanent objects. Confirm that source join is efficient; a raw publication-year partition filter is acceptable only after checking logical compatibility and coverage. If duplicate raw works create a fan-out, stop and investigate before interpreting authorship metrics.

```sql
CREATE TEMP TABLE eligible_2026 AS
SELECT DISTINCT CAST(id AS STRING) AS work_id
FROM `singular-ally-404614.openalex_sept26.works`
WHERE publication_year = 2026 AND id IS NOT NULL;
```

```sql
CREATE TEMP TABLE authorships_2026 AS
SELECT
    e.work_id,
    w.id IS NOT NULL AS raw_work_found,
    author_index,
    NULLIF(TRIM(CAST(a.author.id AS STRING)), '') AS openalex_author_id,
    a.raw_author_name,
    a.raw_orcid,
    NULLIF(
        TRIM(REGEXP_REPLACE(
            NORMALIZE_AND_CASEFOLD(a.raw_author_name, NFKC),
            r'\s+', ' '
        )),
        ''
    ) AS normalized_name,
    ARRAY(
        SELECT DISTINCT affiliation
        FROM UNNEST(a.raw_affiliation_strings) AS affiliation
        WHERE NULLIF(TRIM(affiliation), '') IS NOT NULL
    ) AS raw_affiliations,
    ARRAY(
        SELECT DISTINCT CAST(institution.id AS STRING)
        FROM UNNEST(a.institutions) AS institution
        WHERE institution.id IS NOT NULL
    ) AS institution_ids
FROM eligible_2026 AS e
LEFT JOIN `singular-ally-404614.openalex_sept26.works_raw` AS w
    ON CAST(w.id AS STRING) = e.work_id
LEFT JOIN UNNEST(w.authorships) AS a WITH OFFSET AS author_index ON TRUE;
```

Here, author_index NULL is only a placeholder from LEFT JOIN for missing works/empty arrays, not a real authorship. Downstream authorship analyses must filter author_index IS NOT NULL. The raw name and ORCID scalar fields are unmodified; affiliation/institution arrays here are distinct non-empty diagnostic signatures, not the future canonical raw-preserving evidence store. If the verified source provides alternate names/IDs/dates/topic fields, project only needed columns and record them. Do not propagate deduplicated diagnostic arrays into the published raw fields. Do not hide null/missing values.

### Q09 — basic population and metadata coverage

```sql
SELECT
    COUNT(DISTINCT work_id) AS eligible_works,
    COUNT(DISTINCT IF(raw_work_found, work_id, NULL)) AS works_found_in_raw,
    COUNT(DISTINCT IF(NOT raw_work_found, work_id, NULL)) AS works_missing_from_raw,
    COUNT(DISTINCT IF(raw_work_found AND author_index IS NULL, work_id, NULL))
        AS works_without_authorships,
    COUNTIF(author_index IS NOT NULL) AS authorship_rows,
    COUNT(DISTINCT IF(author_index IS NOT NULL, openalex_author_id, NULL))
        AS distinct_openalex_authors,
    COUNT(DISTINCT IF(author_index IS NOT NULL, normalized_name, NULL))
        AS distinct_normalized_names,
    COUNTIF(author_index IS NOT NULL AND normalized_name IS NULL) AS missing_raw_names,
    COUNTIF(author_index IS NOT NULL AND openalex_author_id IS NULL)
        AS missing_resolved_author_ids,
    COUNTIF(author_index IS NOT NULL AND NULLIF(TRIM(raw_orcid), '') IS NOT NULL)
        AS authorships_with_raw_orcid,
    COUNTIF(author_index IS NOT NULL AND ARRAY_LENGTH(raw_affiliations) > 0)
        AS authorships_with_raw_affiliations,
    COUNTIF(author_index IS NOT NULL AND ARRAY_LENGTH(institution_ids) > 0)
        AS authorships_with_resolved_institutions
FROM authorships_2026;
```

### Q10 — duplicate occurrences / source fan-out

```sql
WITH duplicates AS (
    SELECT work_id, author_index, COUNT(*) AS occurrences
    FROM authorships_2026
    WHERE author_index IS NOT NULL
    GROUP BY work_id, author_index
    HAVING COUNT(*) > 1
)
SELECT COUNT(*) AS duplicate_occurrence_keys,
       COALESCE(SUM(occurrences - 1), 0) AS extra_rows,
       MAX(occurrences) AS max_occurrences
FROM duplicates;
```

```sql
SELECT work_id, author_index, COUNT(*) AS occurrences
FROM authorships_2026
WHERE author_index IS NOT NULL
GROUP BY work_id, author_index
HAVING COUNT(*) > 1
ORDER BY occurrences DESC
LIMIT 100;
```

Expected zero. A missing work, empty array, duplicate source work or duplicated individual authorship requires investigation. Also reconcile counts against eligible_2026 and actual source keys. Do not silently deduplicate conflicting raw rows. If duplicates block validity of downstream stats, stop or clearly scope stats to a clean subset with explicit reporting.

### Q11 — distinct raw ORCID normalization/checksum dictionary

Tests: `https://orcid.org/0000-0002-1825-0097` should normalize to `0000000218250097`; `0000-0002-1825-0098` must be invalid. Test lower-case x, trailing/leading whitespace, bare identifiers, missing and malformed inputs, and a valid X checksum generated/verified independently. Format validity is not proof of a registered, trusted identifier.

```sql
CREATE TEMP TABLE orcid_validation_2026 AS
WITH distinct_orcids AS (
    SELECT DISTINCT raw_orcid
    FROM authorships_2026
    WHERE author_index IS NOT NULL AND NULLIF(TRIM(raw_orcid), '') IS NOT NULL
),
normalized AS (
    SELECT raw_orcid,
        REGEXP_REPLACE(
            REGEXP_REPLACE(
                UPPER(TRIM(raw_orcid)),
                r'^HTTPS?://(WWW\.)?ORCID\.ORG/', ''
            ),
            r'[-\s]', ''
        ) AS compact_orcid
    FROM distinct_orcids
),
checksummed AS (
    SELECT raw_orcid, compact_orcid,
        CASE WHEN REGEXP_CONTAINS(compact_orcid, r'^[0-9]{15}[0-9X]$')
            THEN (
                SELECT MOD(
                    12 - MOD(SUM(
                        SAFE_CAST(SUBSTR(compact_orcid, i + 1, 1) AS INT64)
                        * CAST(POW(2, 15 - i) AS INT64)
                    ), 11),
                    11
                )
                FROM UNNEST(GENERATE_ARRAY(0, 14)) AS i
            )
        END AS expected_check_digit
    FROM normalized
)
SELECT
    raw_orcid, compact_orcid,
    IF(
        REGEXP_CONTAINS(compact_orcid, r'^[0-9]{15}[0-9X]$')
        AND SUBSTR(compact_orcid, 16, 1) = IF(
            expected_check_digit = 10, 'X', CAST(expected_check_digit AS STRING)
        ),
        compact_orcid, NULL
    ) AS validated_orcid
FROM checksummed;
```

### Q12 — ORCID coverage and validity

```sql
SELECT
    COUNT(*) AS total_authorships,
    COUNTIF(NULLIF(TRIM(a.raw_orcid), '') IS NOT NULL) AS authorships_with_raw_orcid,
    COUNTIF(o.validated_orcid IS NOT NULL) AS authorships_with_valid_orcid,
    COUNTIF(NULLIF(TRIM(a.raw_orcid), '') IS NOT NULL AND o.validated_orcid IS NULL)
        AS authorships_with_invalid_orcid,
    COUNT(DISTINCT o.validated_orcid) AS distinct_valid_orcids,
    ROUND(100 * SAFE_DIVIDE(COUNTIF(o.validated_orcid IS NOT NULL), COUNT(*)), 2)
        AS valid_orcid_coverage_pct
FROM authorships_2026 AS a
LEFT JOIN orcid_validation_2026 AS o ON a.raw_orcid = o.raw_orcid
WHERE a.author_index IS NOT NULL;
```

### Q13 — per-profile quality indicators from raw 2026 evidence

```sql
CREATE TEMP TABLE profile_stats_2026 AS
SELECT
    a.openalex_author_id,
    COUNT(*) AS authorships,
    COUNT(DISTINCT a.work_id) AS works,
    COUNT(DISTINCT a.normalized_name) AS distinct_names,
    COUNT(DISTINCT o.validated_orcid) AS distinct_orcids,
    COUNTIF(o.validated_orcid IS NOT NULL) AS authorships_with_valid_orcid,
    COUNTIF(a.normalized_name IS NOT NULL) AS authorships_with_raw_name,
    COUNTIF(ARRAY_LENGTH(a.raw_affiliations) > 0) AS authorships_with_raw_affiliation,
    ARRAY_AGG(DISTINCT a.normalized_name IGNORE NULLS
              ORDER BY a.normalized_name LIMIT 20) AS name_examples,
    ARRAY_AGG(DISTINCT o.validated_orcid IGNORE NULLS
              ORDER BY o.validated_orcid LIMIT 20) AS orcid_examples
FROM authorships_2026 AS a
LEFT JOIN orcid_validation_2026 AS o ON a.raw_orcid = o.raw_orcid
WHERE a.author_index IS NOT NULL AND a.openalex_author_id IS NOT NULL
GROUP BY a.openalex_author_id;
```

### Q14 — profile statistics

```sql
SELECT
    COUNT(*) AS total_profiles,
    SUM(authorships) AS total_authorships,
    COUNTIF(works = 1) AS single_work_profiles,
    COUNTIF(works >= 2) AS multi_work_profiles,
    COUNTIF(works >= 10) AS profiles_with_10_or_more_works,
    COUNTIF(distinct_names = 0) AS profiles_without_raw_names,
    COUNTIF(distinct_names = 1) AS single_name_profiles,
    COUNTIF(distinct_names > 1) AS multiple_name_profiles,
    COUNTIF(distinct_names >= 5) AS profiles_with_5_or_more_names,
    COUNTIF(distinct_orcids = 0) AS profiles_without_valid_orcid,
    COUNTIF(distinct_orcids = 1) AS profiles_with_one_valid_orcid,
    COUNTIF(distinct_orcids > 1) AS profiles_with_multiple_valid_orcids,
    SUM(IF(distinct_orcids > 1, authorships, 0)) AS authorships_in_multi_orcid_profiles,
    AVG(works) AS mean_works_per_profile,
    APPROX_QUANTILES(works, 100)[SAFE_OFFSET(50)] AS median_works_per_profile,
    APPROX_QUANTILES(works, 100)[SAFE_OFFSET(95)] AS p95_works_per_profile,
    APPROX_QUANTILES(works, 100)[SAFE_OFFSET(99)] AS p99_works_per_profile,
    MAX(works) AS max_works_per_profile
FROM profile_stats_2026;
```

Report rates with explicit denominators, including profiles with at least two works and those with raw ORCID evidence. Profile-level statistics are slice-specific, not OpenAlex lifetime aggregates.

### Q15 — possible intra-profile contamination or duplicate-ORCID accounts

```sql
SELECT openalex_author_id, works, authorships, distinct_names, distinct_orcids,
       authorships_with_valid_orcid, name_examples, orcid_examples
FROM profile_stats_2026
WHERE distinct_orcids > 1
ORDER BY distinct_orcids DESC, distinct_names DESC, works DESC, openalex_author_id
LIMIT 200;
```

### Q16 — unusually large existing profiles

```sql
SELECT openalex_author_id, works, distinct_names, distinct_orcids,
       authorships_with_raw_name, authorships_with_raw_affiliation,
       name_examples, orcid_examples
FROM profile_stats_2026
ORDER BY works DESC, openalex_author_id
LIMIT 100;
```

### Q17 — same resolved profile in multiple author positions on one work

```sql
CREATE TEMP TABLE repeated_author_positions_2026 AS
SELECT work_id, openalex_author_id, COUNT(*) AS author_occurrences,
       ARRAY_AGG(
           STRUCT(author_index, raw_author_name, raw_orcid)
           ORDER BY author_index LIMIT 20
       ) AS authorship_examples
FROM authorships_2026
WHERE author_index IS NOT NULL AND openalex_author_id IS NOT NULL
GROUP BY work_id, openalex_author_id
HAVING COUNT(*) > 1;
```

```sql
SELECT COUNT(*) AS repeated_author_work_pairs,
       COUNT(DISTINCT work_id) AS affected_works,
       COUNT(DISTINCT openalex_author_id) AS affected_profiles
FROM repeated_author_positions_2026;
```

```sql
SELECT work_id, openalex_author_id, author_occurrences, authorship_examples
FROM repeated_author_positions_2026
ORDER BY author_occurrences DESC, work_id, openalex_author_id
LIMIT 200;
```

Do not interpret this as an error rate; duplicates in deposited metadata can produce the same pattern.

### Q18 — one valid ORCID spanning several original author profiles

```sql
CREATE TEMP TABLE orcid_profile_stats_2026 AS
SELECT
    o.validated_orcid,
    COUNT(*) AS authorships,
    COUNT(DISTINCT a.work_id) AS works,
    COUNT(DISTINCT a.openalex_author_id) AS openalex_profile_count,
    COUNT(DISTINCT a.normalized_name) AS distinct_names,
    ARRAY_AGG(DISTINCT a.openalex_author_id IGNORE NULLS
              ORDER BY a.openalex_author_id LIMIT 20) AS openalex_author_ids,
    ARRAY_AGG(DISTINCT a.normalized_name IGNORE NULLS
              ORDER BY a.normalized_name LIMIT 20) AS name_examples
FROM authorships_2026 AS a
JOIN orcid_validation_2026 AS o ON a.raw_orcid = o.raw_orcid
WHERE o.validated_orcid IS NOT NULL
  AND a.openalex_author_id IS NOT NULL
  AND a.author_index IS NOT NULL
GROUP BY o.validated_orcid;
```

```sql
SELECT COUNT(*) AS total_valid_orcids_with_resolved_profiles,
       COUNTIF(openalex_profile_count = 1) AS orcids_with_one_profile,
       COUNTIF(openalex_profile_count > 1) AS orcids_with_multiple_profiles,
       COUNTIF(openalex_profile_count > 2) AS orcids_with_more_than_two_profiles,
       MAX(openalex_profile_count) AS max_profiles_per_orcid,
       ROUND(100 * SAFE_DIVIDE(COUNTIF(openalex_profile_count > 1), COUNT(*)), 2)
           AS orcid_fragmentation_indicator_pct
FROM orcid_profile_stats_2026;
```

```sql
SELECT validated_orcid, authorships, works, openalex_profile_count,
       distinct_names, openalex_author_ids, name_examples
FROM orcid_profile_stats_2026
WHERE openalex_profile_count > 1
ORDER BY openalex_profile_count DESC, works DESC, validated_orcid
LIMIT 200;
```

Also sample ORCIDs spanning very different raw names, even within a single OpenAlex profile. This may indicate upstream misattribution instead of fragmentation. Never blindly merge.

### Q19 — identical strict normalized names across profiles; name-block distribution

```sql
CREATE TEMP TABLE name_block_stats_2026 AS
SELECT a.normalized_name,
       COUNT(*) AS authorships,
       COUNT(DISTINCT a.work_id) AS works,
       COUNT(DISTINCT a.openalex_author_id) AS openalex_profiles,
       COUNT(DISTINCT o.validated_orcid) AS distinct_valid_orcids
FROM authorships_2026 AS a
LEFT JOIN orcid_validation_2026 AS o ON a.raw_orcid = o.raw_orcid
WHERE a.normalized_name IS NOT NULL
  AND a.openalex_author_id IS NOT NULL
  AND a.author_index IS NOT NULL
GROUP BY a.normalized_name;
```

```sql
SELECT COUNT(*) AS name_blocks,
       COUNTIF(openalex_profiles > 1) AS names_with_multiple_profiles,
       COUNTIF(authorships > 100) AS blocks_over_100_authorships,
       COUNTIF(authorships > 1000) AS blocks_over_1000_authorships,
       COUNTIF(authorships > 10000) AS blocks_over_10000_authorships,
       APPROX_QUANTILES(authorships, 100)[SAFE_OFFSET(95)] AS p95_authorships,
       APPROX_QUANTILES(authorships, 100)[SAFE_OFFSET(99)] AS p99_authorships,
       MAX(authorships) AS max_authorships
FROM name_block_stats_2026;
```

```sql
SELECT normalized_name, authorships, works, openalex_profiles, distinct_valid_orcids
FROM name_block_stats_2026
WHERE openalex_profiles > 1
ORDER BY openalex_profiles DESC, normalized_name
LIMIT 200;
```

Use these block distributions to estimate candidate explosion and design future sampling. This is not a conclusion that different profiles with the same name are one person.

### Q20 — potential duplicate accounts with same name and raw affiliation

```sql
WITH affiliation_evidence AS (
    SELECT
        a.normalized_name,
        TRIM(REGEXP_REPLACE(
            NORMALIZE_AND_CASEFOLD(raw_affiliation, NFKC),
            r'\s+', ' '
        )) AS normalized_affiliation,
        a.openalex_author_id, a.work_id, o.validated_orcid
    FROM authorships_2026 AS a
    JOIN orcid_validation_2026 AS o ON a.raw_orcid = o.raw_orcid
    CROSS JOIN UNNEST(a.raw_affiliations) AS raw_affiliation
    WHERE a.normalized_name IS NOT NULL
      AND o.validated_orcid IS NOT NULL
      AND a.author_index IS NOT NULL
)
SELECT normalized_name, normalized_affiliation,
       COUNT(DISTINCT work_id) AS works,
       COUNT(DISTINCT openalex_author_id) AS openalex_profiles,
       COUNT(DISTINCT validated_orcid) AS distinct_valid_orcids,
       ARRAY_AGG(DISTINCT validated_orcid ORDER BY validated_orcid LIMIT 20) AS orcids,
       ARRAY_AGG(DISTINCT openalex_author_id IGNORE NULLS
                 ORDER BY openalex_author_id LIMIT 20) AS author_ids
FROM affiliation_evidence
GROUP BY normalized_name, normalized_affiliation
HAVING COUNT(DISTINCT validated_orcid) > 1
ORDER BY distinct_valid_orcids DESC, works DESC, normalized_name
LIMIT 200;
```

These are candidate cases only; common-name coworkers, erroneous deposits or true duplicate accounts are possible. No conclusions about motive.

### Q21 — affiliation evidence coverage

```sql
SELECT
    COUNT(*) AS total_authorships,
    COUNTIF(ARRAY_LENGTH(raw_affiliations) > 0) AS with_raw_affiliation,
    COUNTIF(ARRAY_LENGTH(institution_ids) > 0) AS with_resolved_institution,
    COUNTIF(ARRAY_LENGTH(raw_affiliations) > 0 AND ARRAY_LENGTH(institution_ids) > 0)
        AS raw_and_resolved,
    COUNTIF(ARRAY_LENGTH(raw_affiliations) > 0 AND ARRAY_LENGTH(institution_ids) = 0)
        AS raw_but_not_resolved,
    COUNTIF(ARRAY_LENGTH(raw_affiliations) = 0 AND ARRAY_LENGTH(institution_ids) > 0)
        AS resolved_without_raw,
    COUNTIF(ARRAY_LENGTH(raw_affiliations) = 0 AND ARRAY_LENGTH(institution_ids) = 0)
        AS no_affiliation_information
FROM authorships_2026
WHERE author_index IS NOT NULL;
```

Resolved without raw is a flag to investigate, not proof of an incorrect mapping.

### Q22 — unique raw affiliation volume

```sql
SELECT COUNT(*) AS authorship_affiliation_signature_occurrences,
       APPROX_COUNT_DISTINCT(raw_affiliation) AS approx_unique_raw_affiliations,
       APPROX_COUNT_DISTINCT(
           TRIM(REGEXP_REPLACE(
               NORMALIZE_AND_CASEFOLD(raw_affiliation, NFKC), r'\s+', ' '
           ))
       ) AS approx_unique_normalized_affiliations
FROM authorships_2026 AS a
CROSS JOIN UNNEST(a.raw_affiliations) AS raw_affiliation
WHERE a.author_index IS NOT NULL;
```

The occurrence count is deduplicated within each authorship by the diagnostic extract. Preserve original affiliation array entries/ordering in future canonical evidence. A context-free raw affiliation signature is not sufficient to resolve ambiguous institutions.

### Q23 optional — source author referential integrity (adapt after schema)

If budget permits, confirm every observed original ID corresponds to exactly one author in the original author catalog, with matching key representation. Project only the ID. Do not read profile aggregates as ground truth. If the catalog is large, dry-run first; skip with reason if it exceeds the gate.

```sql
WITH referenced AS (
    SELECT DISTINCT openalex_author_id
    FROM authorships_2026
    WHERE author_index IS NOT NULL AND openalex_author_id IS NOT NULL
),
catalog AS (
    SELECT CAST(id AS STRING) AS openalex_author_id, COUNT(*) AS catalog_rows
    FROM `singular-ally-404614.openalex_sept26.authors_raw`
    WHERE id IS NOT NULL
    GROUP BY openalex_author_id
)
SELECT COUNT(*) AS observed_original_profiles,
       COUNTIF(c.catalog_rows IS NULL) AS ids_missing_from_catalog,
       COUNTIF(c.catalog_rows > 1) AS ids_with_duplicate_catalog_entries
FROM referenced AS r
LEFT JOIN catalog AS c USING (openalex_author_id);
```

Additional optional analyses (only budget-permitting): exact duplicate work keys in eligible rows; topic/coauthor diversity on a small complete selected name block; raw affiliation versus institution catalog display name for a small verified sample; per-year authorship volumes from narrow fields if partitioned. These are diagnostics, not author resolution.

## 6. Progress and acceptance

Report after these milestones:
- Metadata complete: verified table names, location, nested schemas/types, partitioning, eligible population logic status, initial scan estimates.
- 2026 extraction complete: eligible keys, found/missing works, occurrence uniqueness, source raw coverage, billed bytes.
- ORCID/profile diagnostics complete: results and denominators, sample cases, multiple-account caveats, remaining budget.
- Final Phase 0 report: local file list, source not modified, what was executed/not executed, quantitative baselines, actual phase cost or explicitly qualified estimate, limitations, and recommendations for the 2026 pilot.

Phase 0 success means actionable, reproducible discovery evidence with reasonable cost controls, not publishing high-quality profiles. Stop once complete or if a budget or safety gate blocks further work. Ask for explicit approval to transition to Phase 1.

Begin by reading AGENTS.md, verifying the local environment, creating the local cost ledger, and executing the metadata-only queries Q01–Q05. Then adapt and execute prioritized 2026 discovery queries subject to all budget gates. Do not wait for human instructions on every cheap, in-scope diagnostic, but pause on costly or ambiguous actions, new permissions, data writes, external calls or changes to agreed scope.
