# Incremental author resolution pipeline

This is the implementation contract for adding publications to the profile catalog. The published review releases provide the initial evidence and reference lineage. The local pilot exercises candidate matching and saved decisions. The durable identity registry, automated adjudication, and end-to-end batch workflow still need implementation or validation. [Architecture](architecture.md) · [Resolution rules](resolution-rules.md) · [Decision log](decisions.md)

## What goes into a batch

- Pin the source snapshot, exact importer eligibility predicate, retraction index revision, prior validated profile release, and rule and code versions. Record the input manifest and content digests. Source access is read-only.
- Rank raw versions first and evaluate the exact pinned eligibility predicate on the latest version. Record exclusions, preserve earlier evidence at its own offsets, and distinguish newly seen works from revisions of previously processed works.
- Identify each authorship by work ID, exact raw version and original byline position. A revised version supersedes previous positions in the current view while keeping their decision history. Array offsets from two versions are separate evidence.

## What the resolver does

1. Recompute the affected accounts, name blocks and profile memberships from the new evidence and the pinned prior release. Include prior standalone positions when searching for compatible evidence. When an authorship has no usable raw ORCID, also retrieve candidate profiles that contain prior authorships reporting the same original OpenAlex author ID. On the full corpus, join the raw author ID to the approved profile reference by exact work ID, source version, and author offset. Keep competing references visible and count this retrieval reason separately in the rules-only pass. The original OpenAlex ID is a search hint. A candidate retrieved solely through it needs independent corroboration before entering AI adjudication or qualifying for assignment.
2. Compare each incoming authorship with existing candidates and compatible authorships in the batch. Apply the validated rules and heuristics first. Shared valid raw ORCID and a compatible name qualify under the proposed name policy, subject to whole-profile checks. For remaining cases, use the relevant available evidence, including documented aliases, public ORCID claims, affiliations, distinctive collaborators and publication context. Save which checks ran, which were unavailable, and which safeguards were triggered.
3. Use a validated, authorized AI adjudicator on the remaining cases where it can make a decision from available evidence. Supply only the necessary evidence and require an auditable recommendation to link, keep separate, or abstain. Check the recommendation against the same evidence, confidence and conflict gates as the rule-based proposals. Record the model and policy versions, evidence references, rationale and outcome. A failed or unavailable check contributes no evidence for a new identity.
4. Assign to a unique supported existing profile and reuse its reference. If no existing profile can be safely selected, create a separate profile by default. Mark it **new** when positive identity evidence and a complete candidate search support a new identity. Mark it **provisional, needs review** when evidence is sparse, candidates compete, search coverage is incomplete, a check failed materially, or a safeguard blocks assignment. Protect any conflicts and sensitive attribution with a hold. Keep provisional profiles out of automatic anchor and transitive matching until they have independent corroboration or a validated review decision. Keep unrelated provisional authorships separate even when their names match.
5. Send the remaining marked cases to human review. A later batch can supply evidence and resolve an ordinary provisional case through the same automated checks. Preserve holds that require human adjudication. Record merges, splits and reassignments with the affected occurrences and durable lineage. Protect prior validated releases through versioning.

A batch can create a profile that a later batch strengthens. A name change, corrected ORCID or new publication does not by itself change a confirmed profile ID. The registry must capture aliases, merge survivors, split descendants and crosswalks to existing review references. Historical or out-of-order batches follow the same rules as recent batches.

## Cross-ID history lookup for missing ORCID

`python3 -m pilot.missing_orcid_history batch.json proposals.jsonl` is a read-only proposal stage. Run it on remaining bylines after applying saved reviews and accepted ORCID rules. Pin the eligible-work snapshot and profile catalog before building the index. Supply terminal profile references after following redirects, and use one selected raw version per work. Use histories from before the batch so proposals in a batch cannot reinforce one another.

The JSON input contains `profiles` and `bylines` arrays. A profile has `profile_ref`, `state`, `hold`, and `works`. Each work is an assigned byline with `work_id`, `source_updated_at`, `author_offset`, `raw_name`, `raw_affiliations`, `raw_orcid`, `publication_date`, `title`, and `doi`. If a reviewed ORCID correction exists, supply `effective_orcid`, including explicit null for a cleared assignment. The incoming byline uses the same fields and includes its hold flag. Optional inputs are verified institution IDs in `institution_ids`, corpus-frequency collaborator records in `collaborators`, original byline count in `author_count`, `topic` and `topic_family`. Each collaborator supplies a full name in `block` or `name` and its corpus `frequency`. Supply full profile history to support conflict checks. Canonicalize work, institution and topic identifiers consistently across both arrays.

1. Index unordered pairs of full name tokens with either a specific institution signature or a distinctive coauthor. Recheck name compatibility against the actual recorded bylines. Normalization supports reordered names, diacritics, initial expansion and omitted middle or surname tokens. A possible spelling error alone is insufficient. The coauthor route currently uses names seen at most 64 times and excludes papers with more than 30 authors. The lookup works across OpenAlex IDs and defers if it finds more than 128 profiles.
2. Require the same distinctive coauthor on two separate prior publications, the same institution on two, or a coauthor link on one and an institution link on a different one. Collapse shared work IDs, DOIs and sufficiently specific identical titles. Exclude the incoming publication from its own evidence. A recurring collaborator can bridge an employer or topic change. The institution route can span department and topic changes.
3. Give three points per supporting publication up to two, four for a recurring coauthor, three for a recurring institution and two for independent coauthor and institution links. On corroborating papers, a shared topic adds two points or a shared topic family adds one. Publication dates within two calendar years add two points and dates within five add one. Other dates or topics carry zero ranking points. Require a three-point lead over the next plausible profile. A held or provisional leading profile cannot receive the byline. Conflicting accounts, incompatible names and a different byline already on the incoming work block a recipient.
4. Record the qualifying rule and exact source works, name comparisons, institution and collaborator keys, point breakdown and the lead where a rival was scored. A future release can expose the accepted explanation while retaining the other comparisons for audit. The current CLI produces proposals for review. Automatic attachment is gated on fresh validation against the current profile catalog.

[Archived replay, paired reports and costs](../reports/missing-orcid-history-index-01/README.md)

The context-first recheck applies coauthor and institution postings before the pilot profile-count limit. Once the required exact position is found, the same history scorer still validates the full names, counts separate publications, checks safeguards and requires a clear lead. The recheck is read-only and uses the existing 2014–2026 release as its anchor. [Context-first recheck evidence and cost](../reports/cross-id-context-recheck-01/README.md)

## Resolve competing profile references

Before routing an incoming authorship to human review for a competing-profile result, the proposed merge stage evaluates whether its existing candidates represent one person. It uses their previously assigned bylines and requires direct profile-to-profile corroboration. A validated merge preserves a surviving reference and redirects the retired ones. The incoming authorship is then checked against the merged profile and any remaining candidates. This stage is gated for shadow validation. [Competing profile merge design](competing-profile-merges.md)

## Human review of ambiguous authorships

The review screen presents one specific authorship at a time. Show the paper title, publication date, venue and available DOI or work link. Identify the author position and show the name, ORCID and affiliation strings as reported on the selected raw work version. Show missing fields explicitly. Keep any normalized names, resolved institutions and matching signals distinct from the original byline evidence.

Show **candidate profiles** alongside the authorship. For each candidate, show the display name, known aliases, recorded ORCID where available, and the evidence that brought the profile into consideration. List up to five of its most recent assigned works by publication date, newest first, with title, date and available work link. Break date ties consistently by work ID and identify unknown dates. List the profile's affiliations with observed dates and provenance when available. Distinguish paper-level affiliations from public profile claims. Show fewer than five works when that is all the profile has.

Show the provisional profile and the automated checks that explain why the authorship is in the queue. The target review actions are **Assign to this profile** or **Confirm as a separate profile**. Confirmation retains the provisional profile reference and records the review outcome. An open case remains provisional and reviewable. The current local pilot uses **Create a new profile** when no provisional profile has been registered yet.

Save the exact work version and author offset, the candidate profile IDs and revisions presented, the reviewer's choice and rationale, the evidence relied on, and reviewer and decision timestamps. Recheck the selected profile and protections against the current catalog before applying the decision. If the work or candidate evidence has changed materially, reopen the case with the updated evidence. Persist the approved decision and resulting profile reference so batch replays reuse the decision without minting another profile. Use the recorded rationale for the user-facing assignment explanation.

## What every run records

| Record | Required contents |
|---|---|
| Decision log | Date, decision, status, rationale, supporting evidence, alternatives considered, and superseded policy if applicable |
| Run manifest | Batch ID, input versions and digests, code and rule versions, eligibility and catalog pins, prior release, row counts, stage receipts, job and cost ledger references, run status, and output fingerprints |
| Authorship decision | Work version and byline offset, action, prior and current profile references, rule and reason, evidence provenance, automated checks and any AI recommendation, profile status, review reason, and a user-facing explanation |
| Profile change | Affected authorship keys, previous and current references, decision ID, and lineage needed for later replay or reversal |
| Validation receipt | Coverage, duplicate and orphan checks, unresolved and hold counts, exact reference reconciliation, replay result, and release approval |

Save machine-readable receipts beside the human-readable run report. Record failed or aborted stages and their costs. Keep researcher-level evidence and review feedback in the approved private location while checking in rules, schemas, runbooks and synthetic fixtures. A user should be able to follow a current assignment to the evidence and see when and why it changed.

## Replay and release gates

- Treat a retry of the same manifest and prior release as the same logical run. Reuse completed receipts and provisional references after checking their fingerprints. Deduplicate occurrences and decisions before publication and protect the registry against duplicate IDs on retry or concurrent execution.
- Stage a new version and reconcile every expected authorship to a profile reference, including provisional profiles for unresolved or held attribution. Validate the review marker, hold guard, and restriction on using an unverified profile as an automatic anchor. Check earlier persistent references, retained histories and measured quality gates before marking a release ready.
- Validate the end-to-end workflow on historical batches before operational use. Include an existing-profile attachment, a new researcher, a later revision, a newly discovered conflict, a resolved singleton, an out-of-order batch, an interrupted retry and a rollback. Compare incremental decisions with a clean replay using the same evidence and policy. Document any intended differences due to stable IDs or reviewed history.

Implementation order is to version the current code and run records, define the manifest and decision contracts, validate compatible-name rules independently, then build and test incremental matching and stable profile registration. Integrate with Argos after schema, review and release gates pass.

## Local review batch and decision contract

`python3 -m pilot.authorship_review --batch PATH` accepts a JSON evidence
batch. Use identifiers and byline metadata from the same pinned snapshot.
Supply each candidate's full list of assigned works with ISO publication
dates so the UI can sort and display the five latest. Use a missing date
only where it is genuinely unknown.

```json
{
  "schema_version": 1,
  "batch_id": "example-batch",
  "snapshot": "works-raw-snapshot-id",
  "catalog_revision": "validated-catalog-digest",
  "cases": [{
    "paper": {"work_id": "https://openalex.org/W123", "title": "Example paper",
      "date": "2026-03-16", "doi": null, "venue": "Example Journal"},
    "source_updated_at": "2026-04-02T10:01:02.123456Z",
    "author_offset": 0,
    "raw_author": {"name": "E. Example", "orcid": null, "seed": null},
    "raw_affiliations": ["Example University, Department of Statistics"],
    "review_flags": [],
    "candidates": [{
      "profile_ref": "existing-profile-reference",
      "name": "Eleanor Example",
      "orcid": null,
      "aliases": ["E. Example"],
      "state": "grouped",
      "reasons": ["Matching byline variant"],
      "works": [{"work_id": "https://openalex.org/W124", "title": "Previous paper",
        "date": "2025-11-03"}],
      "affiliations": [{"name": "Example University", "first_observed": "2025-11-03",
        "last_observed": "2025-11-03", "source": "Observed on assigned papers"}]
    }]
  }]
}
```

The SQLite store is append-only. An identical submission returns its existing
decision and profile reference. Evidence changes reopen the case and the next
save explicitly supersedes the earlier decision. New profiles receive local
references in the `scitility-local:` namespace. Re-review that confirms the
same new profile retains its reference. These references can be carried into
subsequent batches. They do not update a published profile or register a
production identity.

A batch consumer can call `prepare_batch(batch)` and
`decision_for(db, case)` from the review modules to retrieve decisions bound
to the exact occurrence and evidence. Missing decisions return `None`.
Changed evidence raises `DecisionConflict` and requires re-review. The
`--export` option emits the latest decision for each authorship, with
candidate revisions, rationale, local profile reference and the evidence
shown. Future batch integration must validate the current catalog and source
version before applying the saved decision.

## Replay a small local batch

Run `python3 -m pilot.incremental_pilot --output reports/incremental-pilot-NEW`
from the project root to select a small replay sample from the frozen
byline archive. To process a previously prepared batch, pass `--batch PATH`.
Keep the original batch and choose a fresh output directory for each replay.
The runner reads the review store, checks decision fingerprints, and writes a
private batch, assignment explanations, aggregate counts and pending review
queue. It does not publish profiles. A prepared pilot batch must include
`account_context` keyed by case ID for automatic decisions. This context
records which same-account evidence was checked and any known unresolved
name or repeat-position checks. Missing context prevents automatic matching.

The pilot accepts exact normalized names, diacritic or punctuation variants,
reordered tokens, and initials or omissions when two full tokens anchor
the comparison. Levenshtein evidence on a single aligned token routes to
review. Follow-up validation is needed for multilingual variants, directly
documented aliases across otherwise unrelated forms, and production-scale
candidate completeness. Pilot-generated profile IDs are provisional.

## Replay the automation-first pilot

`python3 -m pilot.automation_pilot --output reports/automation-first-pilot-01`
runs the bounded archived batch and uses the private, versioned AI receipts already saved in that run directory. The explicit `--vertex` flag permits live inference for uncached feature sets in an authorized pilot. The command writes the decisions, provisional references, explanations, and review batch. The review UI can confirm a provisional profile using its existing reference. The current workflow records AI recommendations and requires independent calibration on a representative corpus sample before context-only recommendations can attach an authorship automatically. [Validation policy](resolution-rules.md#optimize-for-representative-coverage) [Pilot results and costs](../reports/automation-first-pilot-01/README.md)

### Author comparison prompt v2

New local pilot runs use the [v3 Gemini prompt](../pilot/adjudication_citations.py). It requires an explicit name citation for each link. Profile citations contain a candidate index and signal. Paper citations also contain the index within that candidate’s peer list. The local adapter passes these citations to the original [grounding checks](../pilot/adjudication_prompt.py) and retains the validated pointers for audit. Earlier runs retain their pinned prompt and receipts. Run `python3 -m pilot.automation_pilot --output reports/adjudication-prompt-review-NEW --preview-prompts` to inspect the anonymous request bodies. [Paired retest and costs](../reports/adjudication-citation-retest-01/README.md)
