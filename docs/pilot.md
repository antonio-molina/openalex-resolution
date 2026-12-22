# From work versions to reviewable authorship groups

## Trace one decision

Open the private `proposals/review.json` and choose a pair in `cross_seed`. Each endpoint is a triple of work ID, source update timestamp and zero-based original author offset. Look up both endpoints in `results/20context.json` and `24affiliations.json`. The latter contains exact strings and catalog candidates. Use `21versions.json` and `27large_history.json` to inspect the earlier version separately. Its offsets belong to that version.

Find the pair in `proposals/decisions.json` to see its support and any contradiction. Check `assignments.json` for holds and affiliation decisions. Follow the local proposal reference to `groups.json` and inspect **all** other member pairs. A compatible pair can remain separate because another pair failed. Group references are deterministic hashes of versioned membership for comparing runs. They can change when a work arrives. They are never published, reused as person identifiers or treated as OpenAlex IDs.

## Data flow

| Stage | Files | What happens |
|---|---|---|
| Version choice | pilot/sql/01–16 | Discover IDs with any direct match. Rejoin all raw versions including out-of-year alternatives, take greatest updated_date, then apply eligibility. Reject timestamp ties, more than two versions and count discrepancies. Preserve all original offsets. |
| Sampling | 17–19 | Group latest positions by strict NFKC case fold and collapsed whitespace. Use deterministic fingerprint rank within mutually exclusive strata. Select names first, then all their positions. Missing seeds are included. |
| Context | 20–28 | Compute global name frequency, compact account collisions and seed summary counts, then collect the sampled rows. Keep original strings, institution IDs, catalog names, ROR and geography where available. Retrieve earlier evidence including teams over 100 in a separate projection. Verify source metadata and array alignment. |
| Preparation | pilot/evidence.py | Reject duplicate keys, partial blocks and missing earlier evidence. Validate ISO 7064 MOD 11-2. Keep earlier data separate. Mark changed bylines, affiliation or institution arrays, prior eligibility changes, DOI changes and sensitive works. |
| Decisions | pilot/rules.py | Check contextual affiliations before comparing authors. Apply guards, require independent evidence and check every pair inside a proposed group. |
| Outputs | pilot/resolve.py, review.py, audit.py | Write assignments, proposals, review priorities, OpenAlex comparisons and a masked sensitivity analysis. Replay with reversed input order and verify cost and SQL records. |

### Population and sampling

Direct selection requires a non-null DOI, 2026 publication date, and either a retraction notice or an article/review with false paratext and a known non-repository source type. This proxy does not verify peer review. The mutable works table, historical backfills and separate DOI-list exceptions do not define this population. No author of a notice is attached to an original. Earlier versions supply review flags and provenance only. No raw fields are copied between versions.

Strata in order of precedence are singletons, 101–160 positions, 31–100, sensitive works, repeated names on a work, missing seeds, group-name cues, non-ASCII names, multiple compact accounts on one seed, a single compact account across seeds, small and medium. The sample intentionally overrepresents difficult cases. Global compact counts include malformed nonblank strings. Linkage checks the checksum separately. The name key is a blocking device and preserves punctuation and accents after normalization. No transliteration or across-name auto-linking. Names above 160 and unnamed positions are outside this pilot. They remain in the global evidence counts. No sample is truncated inside a block.

### Evidence and constraints

* For each raw affiliation string separately, check the existing institution candidates against unique catalog rows. Accept a provisional signal only when one candidate with ROR has a full normalized display name as a contiguous phrase of at least two words and 12 characters. Retain every ambiguous and unresolved string. The candidate list is inherited and may be incomplete. This is a conservative corroboration check, not an independently validated institution resolver. Hospitals and parent organizations are never collapsed. No affiliation carries to another work.
* Candidate generation covers every pair inside each bounded block. OpenAlex author IDs help select diagnostic strata and compare results. The decision function never scores seed agreement. No same-work or same-DOI links. Hold repeated names on the same work, group or short names, version conflicts, invalid accounts, globally repeated accounts on one work, account-name variation, retractions and notices. Retraction status is only a safety gate. The conservative full-name and group heuristics can disadvantage some scripts and naming traditions.
* A collaborator counts only when the team has at most 30 positions, the name passes the full-name check, differs from the focal name and has at most 16 positions in the eligible slice. The 16-position threshold came from Phase 0's approximate p99. All cutoffs are experimental. A recurring collaborator name can still refer to different people.
* A shared checksum-valid raw ORCID needs one corroborated institution or one distinctive collaborator. Otherwise require two distinctive collaborators plus a corroborated institution, or three plus the same non-null primary topic. Conflicting valid accounts always remain separate in this run. Strong independent support creates a multiple-account exception for manual review. No assumptions about ownership or intent. Same-account evidence outside the sampled name is guarded through global summaries. No unreviewed transitive propagation.
* Process compatible edges with shared-account evidence first, then decreasing shared collaborators, then lexical occurrence keys. Merge only when **every** cross-group pair is compatible. This is deterministic and conservative. Different tie policies can lead to different partitions. Unlinked positions have separate provisional references, preserving uncertainty. A partitioned seed is not proof of an incorrect OpenAlex profile.

### Interpretation and reuse

The masked run removes all account features, checks and account-derived byline-change holds from linkage, and never uses seed IDs to link. Sampling still depends partly on accounts. Derived upstream mappings may embed related information. The result is a sensitivity test, not a held-out truth benchmark. No accuracy or recall claim is justified without independent labels. Inspect group decisions, same-account omissions, same-seed conflicts, masked different-account joins and incomplete metadata across strata. Use the quality plan for future independent validation before any automatic acceptance.

For a new snapshot, refresh global features and rerun complete blocks. The old run and the new run remain separate, so retirement and regrouping are reversible. The current implementation is a full-input refresh of a small panel. It is neither streaming nor a durable identity registry. Worst-case comparisons within one 160-position block are 12,720. Larger populations require a separate blocking and validation design.
