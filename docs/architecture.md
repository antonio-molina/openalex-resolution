# Proposed architecture after discovery

## Source boundary

Freeze a manifest of input versions, schemas, partition settings and importer revision for each run. Resolve work provenance before assigning any person. A repeated work ID may have different dates, types, author counts or author order. Even a single row in works can join to two raw rows. Restore upstream file/version lineage where possible. Retain all variants with durable occurrence provenance, compare ordered evidence, route divergent versions to review and record selection rationale. A row number over tied IDs is unstable. Reserve (snapshot, canonical work, original offset) for verified unique records. Preserve placeholders separately from authorship occurrences. Reconcile backfills and absences before promising full coverage.

## Evidence and identities

After authorization, stage narrow date-partitioned evidence in a separate working dataset. Keep immutable source values including ordered arrays, nested affiliation links and corresponding-author references alongside normalized features. Cluster based on measured access by work, name and ORCID. Resolve contextual affiliation signatures first. Generate bounded candidates inside and across seed profiles, evaluate whole clusters, then retain, split, merge, reassign or abstain. Maintain evidence/rule versions, negative links, review history and replayable assignments. Start in 2026, integrate each prior year through 2014 into accumulated profiles, and reopen impacted clusters.

Mint immutable Scitility registry IDs only after checking consumer parsers for STRING URLs, collision risks and namespace choices. Never present these as genuine OpenAlex IDs. Keep IDs stable on enrichment. Record survivor aliases for merges, retain the appropriate ID on splits, issue new IDs for other branches and keep a many-to-many versioned crosswalk.

## Publication gates

Rebuild authors_raw and authors from accepted assignments and explicit provisional identities. Derive canonical names, aliases, trusted ORCID, counts by year, citations, topics and affiliation histories inside eligible scope. Document non-derivable lifetime measures, external URLs and h-index semantics. Regenerate works from cleaned works_raw with approved selection. Audit schema/mapping.json in the Phase 0 report for nested references, rebuild retraction and auxiliary tables consistently and copy unaffected references. Check field order, types, modes, partitioning, clustering, metadata, ID consumers, referential integrity and rollback before any release. No working dataset or publication was created in discovery.
