# Established-profile subset resolution

The pass consolidates existing author profiles using the exact eligible work versions in the latest validated provisional release. An eligible provisional byline can reveal competing established profiles. The pass uses the current rules-only candidate index and the last competing-profile corpus candidate index. It rechecks historical candidate witnesses by work ID, version and byline offset, following published redirects. A historical witness must still belong to the resulting current profile. This is a pass over known candidates across 2014–2026. It cannot find profile pairs that neither index presented together.

## Decision rule

1. Read the complete current histories of all candidate profiles. Compare raw author names, raw affiliation strings and research topics. Retain the same compatible-name and normalized raw-affiliation rules as the competing-profile pass. Corroboration can use an exact primary topic, a shared topic among the top three at a score of at least 0.30 on both works, a shared primary research subfield, or a specific curated research theme.
2. Keep profiles separate when they have distinct valid ORCIDs, incompatible fuller byline names, a work or DOI collision, a repeated compatible author name on one work, or an active hold. Retraction and version flags are excluded from matching and do not by themselves prevent attribution. The selected source version is the journal-priority version already validated under the importer scope.
3. In each candidate set, find the largest subset in which every pair has a direct compatible comparison. Accept a proposal only if the largest subset is unique and contains at least two profiles. Missing evidence for another profile can leave that profile separate while the supported subset advances.
4. Reconcile proposals that share profiles. Compare directly across each connected set before merging. Accept disjoint largest cliques. Keep overlapping, equally large alternatives separate. Sets above 64 profiles or searches exceeding 50,000 recursive states are recorded and deferred. No transitive-only merge is permitted.
5. Keep an ORCID-bearing reference when available, then prefer the reference from the newer origin slice, then sort by reference. Move the retired profiles' bylines and give each moved byline one final explanation tied to the exact supporting authorships. Preserve the active hold tables and all pre-existing alias keys. If an alias targeted a retired profile, point it directly at the survivor while retaining its provenance.

This pass changes only assignments already on established profiles and their affected references. It preserves provisional memberships, including the bylines that surfaced competing candidates. The reviewed Kan Wang exclusion is a separate run input. The six-fragment case must pass the same merge checks as other cases, and the specified sixth profile remains separate. It is not a new identity hold.

## Run and artifacts

The cloud step uses existing private session inputs, validates pins, dry-runs each allowed query and stores SQL and receipts. The existing compact work archive can supply a work only when BigQuery confirms byte-for-byte equality with its current evidence payload. Archive receipts and the cost ledger accompany the local draft. The local scorer reads the immutable SQLite exports, scores publication years from newest to oldest in its result queue, and reconciles the graph once after every year.

```sh
export OPENALEX_COMPETING_RUN=reports/established-subsets-01
python3 -m pilot.established_subset_extract
python3 -m pilot.established_subset_archive
python3 -m pilot.established_subsets
python3 -m pilot.established_subset_reports
```

For a later run, provide a new private run directory and pass `--release`, `--followup` and `--historical` with that run’s compatible input receipts. Use `--no-archive-reuse` when the predecessor is unavailable. To resume, retain the pinned SQL and archives. The scorer reuses completed year shards only with the same input and rule hashes.

The draft database contains `groups`, `redirects`, `alias_updates`, `assignments` and `candidate_results`. The two standard HTML reports show a deterministic subset of decisions, with full totals in the report index. The SQL templates describe how to apply the assignment and alias overlays to a future separately approved release. The evidence rules and integrity checks do not measure identity precision on the corpus. Public sources and AI are excluded from the run.

## Publish an approved established-profile draft

After explicit publication approval, use `python3 -m pilot.publish_established_subsets` with the Scitility Cloud profile. The publication runner pins the approved local database and the immutable prior release, verifies load receipts, and creates a separate private dataset. It uses views for the full authorship population, the provisional catalog and historical holds. It stores the small assignment and redirect overlays and the combined rows for merged profiles. Every moved byline is checked against its exact approved key and final explanation. Before publishing the release marker, the runner verifies the corpus byline totals, profile aggregates, redirect graph and any named review constraint. The publication ledger and cost summary record the billed validation queries and estimated monthly storage.
