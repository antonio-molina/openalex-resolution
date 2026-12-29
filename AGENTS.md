# AGENTS.md — Scitility OpenAlex identity resolution

## 1. Mission and scope

Develop a reproducible, cost-controlled system that improves author identity and author–institution resolution in the OpenAlex September 2026 snapshot for Argos. The published output must preserve the source dataset's table schemas and compatible identifier types while replacing author identities with independently resolved Scitility identities. Prioritize correct attribution over maximal coverage: a false merge can incorrectly associate a researcher with retractions.

- Local working directory: `~/projects/argos/openalex-resolution`.
- Google Cloud project: `singular-ally-404614`.
- Immutable source dataset: `openalex_sept26`.
- Expected BigQuery location: `europe-west2`; verify via metadata, never assume.
- Proposed future working dataset: `openalex_resolution_sept26`.
- Proposed future output dataset: `openalex_clean_sept26`.
- Source population: works published from 2014-01-01 inclusive, eligible under the existing validated selection for peer-reviewed articles, reviews and retractions. Start with the available 2026 slice (September snapshot), then add 2025, 2024, ... down to 2014.
- The existing `works` table is the presumptive eligible-work population, subject to verifying its actual definition, key, date, and filtering logic. `works_raw` (or its verified actual name) is the authoritative source of raw authorship evidence and work metadata. Do not equate every OpenAlex article with a peer-reviewed publication.
- Retraction notices and subsequently retracted original works are different; do not infer original-paper authorship from notice authorship. Confirm whether any retracted original of an otherwise excluded type should be included before changing the population.
- Authors with no eligible authorships are out of scope. Do not expand to pre-2014 or excluded work types to inflate profile statistics.

## 2. Hard operating constraints

1. **Never change `openalex_sept26`.** No DDL, DML, writes, tags, IAM changes, schema changes, dataset changes, expiration changes, deletes, replacements, or temporary objects in that dataset. Only read it. Prefer dataset-level Data Viewer and project-level Job User privileges, and separately scoped writable access if needed later. Do not modify IAM yourself.
2. **Phase 0 only unless explicitly authorized otherwise.** Phase 0 allows metadata reads, bounded data reads, session-scoped temporary tables and local files. No persistent cloud tables/datasets/models, deployments, external API calls, Vertex AI inference, model training, public publication or production integrations.
3. **Budget gates are cumulative.** Phase 0 maximum USD 20; discovery plus the complete 2026 pilot maximum USD 100; entire initial construction maximum USD 2,000. The user increased the cumulative ceiling for the authorized data-quality work from USD 100 to USD 300 at the institution publication approval. The Phase 0 limit, individual scan limits and run envelopes retain their existing caps. No spending at a later phase before its explicit approval. Treat prices as estimates until verified; include billed compute, temporary/persistent storage, orchestration, inference, retries and taxes if applicable. Subsequent ongoing storage needs a separate estimate.
4. **Do not run a nontrivial scan without a dry run, a documented estimate and a maximum-bytes-billed limit** compatible with the remaining budget. If dry runs cannot adequately estimate a script or temp-table dependency, split it into verifiable steps, dry-run the data-producing SELECT, use conservative estimates, or stop and ask. Do not rely on LIMIT to reduce bytes scanned. On-demand compute and any existing reservation/slot-based costs must be distinguished. See cost protocol below.
5. Never read or print secrets, access tokens, private keys, credential files, or unrelated data. Use the user's already-authenticated local Scitility GCP profile. If authentication is unavailable, ask the user to authenticate locally; do not solicit credentials or change global GCP configuration. Never use another project/account as a fallback.
6. Do not perform destructive actions, publish to customers, change existing Argos datasets/services, install software globally, push to Git, or commit changes unless explicitly authorized. Check the existing repository/worktree before creating files; avoid overwriting unrelated work. Do not initialize a nested Git repository without instruction.
7. Be explicit about uncertain assumptions, schema differences, missing data and suspected errors. Do not invent query results or treat an unexecuted query as tested. Stop on contradictory instructions, cost ambiguity, inappropriate privileges, or source/destination confusion.
8. Keep run records and raw diagnostic examples local and private. Do not send identifiable evidence to external AI or enrichment services without approval. Use public scholarly metadata only within the agreed GCP scope.

## 3. Identity resolution principles

### Hybrid, independent of OpenAlex identifiers

- Represent the fundamental unit as an authorship: a work ID plus stable original array offset or other verified occurrence key. Preserve source evidence verbatim.
- OpenAlex's existing assignments are **provisional seed groupings / candidate-generation signals**, not ground truth or final IDs. Same original author ID is weak supporting evidence at most; different original IDs are not evidence of different people. Avoid double-counting shared signals already used by OpenAlex.
- Intra-profile analysis: retain coherent assignments, detect contamination, split mixed profiles, quarantine outliers.
- Inter-profile analysis: discover fragmented identities; merge coherent profiles and reassign individual authorships only when evidence warrants it.
- Reconcile ORCID evidence globally, irrespective of seed profile. Rebuild the final authors_raw from our accepted authorship assignments, not from copied OpenAlex author aggregates.
- Prefer precision over recall. Keep uncertain authorships in separate provisional identities or an unresolved queue; never lose them. A missing signal is not proof of incompatibility.
- Preserve explainability, provenance, immutable source evidence, decision versions, and reversibility for every merge, split, reassign and affiliation mapping. Never let an unvalidated early merge propagate through collaborators.

### ORCID is an account identifier, not infallible person identity

- Normalize URLs/case/hyphens and validate the ISO 7064 MOD 11-2 checksum. Structural validity is not proof of existence, ownership or correct attribution.
- Same valid raw ORCID, with compatible evidence: very strong positive signal, default to the same person unless conflicts require quarantine/adjudication. Raw ORCID is stronger than profile-level resolved ORCID.
- Same ORCID, distinctly incompatible names or other strong contradictions: potential upstream misattribution; investigate, not automatic merge.
- Different valid ORCIDs: strong negative evidence, **not an absolute cannot-link**. One researcher can legitimately or otherwise have multiple accounts; multiple accounts can arise from forgotten credentials or a deliberate new identity, including in research integrity contexts. Never assume motive/misconduct from account multiplicity or retraction history.
- Exception merges across different ORCIDs need independently corroborating identity evidence, explicit evidence and a stricter verification/review policy. Do not use retraction status to score identity similarity; require extra care before any attribution of retracted work.
- Internally retain all observed ORCIDs, provenance, validity and trust status per profile. Fit published fields to verified source schema; define a primary ORCID selection policy without discarding alternatives internally.

### Name, affiliation, collaborator and topic evidence

- Keep strict Unicode case-folded names plus separate permissive variants for blocking (accent-insensitive, tokenized, compound surnames, initials, hyphens, order, transliteration); do not conflate variant discovery with acceptance. Consider cultural naming conventions and group/consortium authors.
- Exact uncommon full names are stronger than common/initial-only names; estimate ambiguity, not just string closeness. Native BigQuery SQL functions such as NORMALIZE_AND_CASEFOLD and EDIT_DISTANCE can help after blocking.
- Resolve institutional affiliations before relying on them for author matching. Use original affiliation strings, explicit institutional identifiers, names, aliases, ROR and geography where supported; existing OpenAlex mappings are hypotheses to corroborate or challenge. Do not conflate independent university/hospital/parent-child organizations. Cache unique contextual signatures; ambiguous acronyms and same strings in different contexts may need separate resolution.
- Affiliation evidence is attached to the specific authorship and time; do not propagate an author's affiliation to every work. Missing raw affiliation does not automatically make an existing mapping wrong; unresolved is preferable to fabrication.
- Use collaborator evidence, initially validated ORCIDs/normalized names and later high-confidence Scitility identities. Downweight common/ambiguous collaborators and large consortium papers. Multiple distinctive shared collaborators are strong corroboration.
- Use existing topic hierarchy, field, journal/source and temporal patterns as contextual evidence. Changes of affiliation, country, topic or career are not automatic splits.
- A single pairwise link is not enough for transitive merges. Use constrained/profile-level clustering, retain contradictory relationships and test whole-cluster consistency; two distinct author positions on one work are a strong warning, subject to duplicate source/group anomalies.

### Efficient iterative execution

- Begin with 2026, run complete sampled name blocks first, then full 2026. Each new year must match against accumulated profiles, revalidate impacted groups, permit corrections/splits, update histories and preserve stable IDs as far as possible. Never make year-isolated final identities.
- Use narrow, materialized evidence and deduplicated affiliation/name features; partition by publication date/year and cluster on real access patterns after inspecting schema. Avoid all-to-all/self/cross joins of large populations; block by compatible names, ORCIDs, institutions and distinctive collaborator context. Large common-name blocks need preaggregation, bounded candidate sets and cluster summaries. Do not silently drop large blocks.
- Prefer native BigQuery SQL, staged transformations, batch joins and summaries. Consider other compute only with a measured need and explicit approval. No full-corpus embedding generation by default.
- Rule thresholds/weights must be calibrated empirically using 2026 data and reviewed; do not assume arbitrary similarity numbers are proven.
- Vertex AI (later only): Gemini Flash-Lite as primary candidate adjudicator, stronger Flash for measured benefit; confirm regional availability and actual current pricing. Send compact disambiguation cases, not the whole corpus. Deduplicate/cache by evidence hash, prompt/model version, bound input/output/reasoning tokens, use structured decisions MERGE / KEEP_SEPARATE / PARTITION / INSUFFICIENT_EVIDENCE, validate deterministic constraints, retry only failures, explicit batch authorization. Model cannot invent facts; abstain if evidence is inadequate.

## 4. Future output contract and ID lifecycle

- Source works_raw/works IDs and unrelated publication metadata preserved for the eligible population; retain verbatim raw names, ORCIDs, affiliation strings and raw provenance. Rewrite resolved author/institution mappings and associated nested fields consistently.
- Regenerate works from cleaned works_raw using verified existing eligibility/projection logic; no mixture of old and new author identifiers.
- Rebuild authors_raw completely from assignments: canonical name, aliases, verified ORCID(s) as schema permits, publication counts, annual counts, citations, topics, affiliation histories, last observed institution and other required attributes. Document which fields are non-derivable or scoped to 2014+ eligible works (e.g. lifetime metrics, h-index); never fabricate them.
- Use immutable Scitility-issued IDs from a registry, independent of name, institution, ORCID or publication set. Determine compatible ID types/format and collision prevention after schema/downstream inspection. Do not imply generated IDs are genuine OpenAlex IDs.
- Keep ID on enrichment or ORCID addition. Merge: retain designated survivor and record aliases; split: retain appropriate ID and issue new ID(s), record lineage and affected assignments. Maintain many-to-many OpenAlex→Scitility crosswalk, versioned decision history and migration support.
- Copy unaffected reference tables and rebuild all author-ID-bearing references in the published dataset. Preserve exact table schema (including nested fields, type, field order, mode/nullability, identifiers and required metadata); preserve/validate expected partitioning/clustering and consumer compatibility. Publish only after full schema and referential-integrity checks.
- Future proposed intermediate tables (not authorized for creation in Phase 0): eligible_works, authorship_evidence, affiliation_resolution, author_profiles, author_profile_features, authorship_assignments, author_candidates, identity_conflicts, resolution_decisions, ai_adjudication_queue, ai_adjudication_results, identity_aliases, run_metrics.

## 5. Quality objectives (proposed, not measured)

| Metric | Initial target / policy |
|---|---|
| Precision of automatically accepted completed identity merges | ≥99.5% |
| Precision of automatically resolved institutional affiliations | ≥99.5% |
| Eligible works and eligible authorship occurrences preserved | 100% (including unresolved/exception state) |
| Missing author references after publication | 0 |
| Unexplained ORCID conflicts | 0 (explained exceptions or quarantined unresolved cases are allowed) |
| Output source-schema compatibility | 100% |
| Raw evidence altered | 0 |
| Recall / fragmentation | Measure and report separately; no arbitrary target until baseline |
| Operational repeatability | Re-runs idempotent and attributable to code/data/rule version |

- Build a stratified truth/validation sample: common/rare exact names, variants, multiple scripts/languages, institution movers, multi-disciplinary activity, missing affiliations, group authors, retracted works, multiple-ORCID researchers, difficult merge/split/reassignment cases.
- Held-out ORCID test: mask ORCID information from test authorships and all features/anchors for those held-out instances to avoid leakage; use only trustworthy independently reviewed ORCID references. Avoid labeling all different ORCIDs as distinct people. Assess precision and recall at pair and profile levels; report confidence intervals and strata, false merges and false splits separately. Zero errors in about 600 independent representative outcomes supports a one-sided 95% lower precision bound of ~99.5%, but clustered observations may not be independent.
- Compare to original OpenAlex and manually inspect representative changes. Flags for multiple ORCIDs, multiple names, same profile twice on a work, and ORCID across profiles are indicators of potential issues, not confirmed error rates.
- Guard Argos research-integrity use cases with heightened evidence/review for attribution changes touching retracted works. Retraction status is never a matching feature.
- Phase 0 establishes baselines and hypotheses only, not claims that target precision is already achieved.

## 6. Cost and operational protocol

Use the lesser of actual available spend and the following ceilings. Before cloud activity verify account/project/location, pricing mode, applicable regional rates and current phase. If the regional on-demand rate cannot be verified from billing context or reliable current documentation, use a conservative explicitly documented rate or ask for approval. USD 8/TiB is an initial planning scenario only, not verified europe-west2 pricing.

- Phase 0 cap USD 20; keep BigQuery analysis provisionally under USD 16 and reserve at least USD 4 for temp storage/other costs, subject to actual rates. At USD 8/TiB this implies at most 2 TiB cumulative planned/billed scan before reserve; adjust downward if rate is higher or assumptions uncertain.
- Default initial per-query ceiling: 100 GiB = 107374182400 bytes; if a dry run exceeds it, split/optimize or obtain approval for a higher per-job ceiling within remaining Phase 0 budget. A full table may be scanned by a filtered query when not partitioned; do not repeatedly scan it. Do not use LIMIT as budget control.
- On-demand estimate: estimated bytes / 2^40 × verified regional USD/TiB (include minimum billing/rounding and margins). Record dry-run bytes, actual billed bytes and relevant job stats; inspect jobs with actual location and current user permissions. Sum across phases; count storage, AI and orchestration costs separately. If using reservation pricing, record slot consumption and estimate incremental cost under that model; do not claim a per-byte charge.
- Maximum bytes billed is a per-job guard, not a cumulative budget; a billing budget notification is not a hard cap. Maintain a ledger and stop before remaining budget may be exceeded. Prefer one narrow projection extraction and reusable session temp tables. Dry-run underlying SELECT individually where script/session-specific estimates are limited; never blindly execute an entire expensive script.
- Future illustrative budget envelope: BigQuery analysis USD 800; Vertex AI USD 500; storage/orchestration USD 300; contingency/validation USD 400 (total USD 2,000). These are not spending authorization.
- Record run ID, timestamp, phase, purpose, SQL file/hash, source snapshot, project/location, job ID, dry-run bytes, bytes processed/billed, slot-ms where relevant, actual/estimated charge, temporary storage, errors/status, cumulative budget and query outputs. For future AI: model, token usage, prompt version/hash, case counts, cache hits, retries and costs.
- No secret logging, remote file sharing, retention of credentials, or unrelated billing/project inspection.

## 7. Repository workflow and reporting

Existing repository conventions take precedence if compatible with these rules. Suggested layout:
- `AGENTS.md` — this operating contract.
- `CODEX_PROMPT.md` — Phase 0 kickoff and starter queries.
- `docs/architecture.md`, `docs/resolution-rules.md`, `docs/decisions.md`, `docs/quality-metrics.md`.
- `sql/00-discovery/` — numbered, reviewed, executable queries adapted to real schema. Later separate stages.
- `scripts/` — safe, parameterized runners (no credential material).
- `reports/phase-0/` — schema metadata, results, redacted/sample cases, run report, budget ledger.
- `tests/` — SQL assertions, data-quality/regression cases as available.

Do not override existing files or unrelated project state. Track query inputs and outputs, preserve raw diagnostics privately, and provide compact machine-readable results (CSV/JSON) plus a readable summary. Record which queries were executed, skipped, adapted or failed, why, and the total observed or estimated cost. Distinguish exact counts from approximate counts.

Each author-resolution run must include two private, searchable decision reports before handoff. The first shows additions to existing profiles. The second shows new profile creations and rejected proposals with explicit outcome labels. Use up to 100 stratified cases per report and include both reports even when one has no examples. Record the full outcome counts and the review lookup costs. Follow [the decision review report standard](docs/decision-review-reports.md).

**Current authorized task: Phase 0 only.** Follow CODEX_PROMPT.md; inspect metadata first, adapt queries, perform bounded 2026 diagnostics, write report and stop for review. Do not proceed to profile construction or Vertex AI without approval.
