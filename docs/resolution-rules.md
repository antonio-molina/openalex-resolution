# Proposed rules for calibration

* Treat a seed as a search hint. Compare internal inconsistencies and external matches independently. Require compatible cluster evidence before propagating any link. Repeated positions on one work demand duplicate-deposit and group-author checks.
* Keep verbatim names. Start with strict NFKC case folding and whitespace normalization. Use compatible name variants as positive evidence when the bylines share a checksum-valid raw ORCID, under the policy below. Estimate ambiguity by script and block frequency. Route consortia separately.
* Keep raw and inferred ORCID evidence distinct. Validate format/checksum and provenance. Compatible raw agreement is strong support across seeds. Quarantine contradictions, including incompatible names on one account. Different valid accounts strongly oppose a merge, with a reviewed exception requiring independent evidence such as repeated distinctive collaborators plus time-compatible institutional evidence. Keep all accounts, provenance and trust labels. Publish a primary only with a uniquely best corroborated account and compatible schema. Never infer intent.
* Compare contextual raw links, dated aliases, ROR and geography before trusting existing institution assignments. Separate hospitals, universities and parent organizations. Test context-aware caching against string-only caching. Preserve unresolved strings and mappings for review. Absence and mobility alone give no contradiction.
* Downweight common collaborators and large teams. Bootstrap from independently validated anchors and distinctive names. Topic, source and time supply context. Avoid reusing correlated seed signals as independent votes.
* Require whole-cluster checks and independent review of attribution changes involving retracted works. Keep notices separate from originals. Retraction status never enters the match score. Contradictions or insufficient support leave separate provisional identities with reversible assignments.

## Next author rule under review

Two works with the same checksum-valid raw ORCID belong to the same author profile when their byline names are identical or compatible. Compatible forms include matching initials, omitted middle names, omitted parts of compound surnames, and documented alternative names. Compare names against the best supported fuller forms and aliases for that account. Record the exact rule and evidence used. A seed profile's display-name alternatives can suggest candidates and require supporting provenance before they qualify as aliases. Affiliation and collaborator evidence are optional for a compatible same-account match.

* **Merge.** `Antonio Jose Molina Gutierrez` and `Antonio J Molina` share the given name and a family name. The middle initial matches Jose, and the shorter byline omits Gutierrez. A shared valid raw ORCID makes these compatible.
* **Hold for a name conflict.** `Claudia Maria Gomez` and `Antonio Jose Molina` have clearly different given and family names in the absence of evidence linking them as aliases. Record the conflicting forms and review the reported account attribution before joining the works. An abbreviated name that fits two conflicting fuller names cannot bridge them.
* **Keep attribution unresolved when name evidence is missing or indeterminate.** Preserve the authorship under a separate provisional profile if the remaining checks cannot resolve it. Reserve the name-conflict hold for affirmative incompatibility. Work-level protections still apply independently, including ambiguous duplicate positions and sensitive attribution.

This is the next policy to validate. The published review releases use strict normalized name equality.

### Generic name comparison

Use the same comparison rules for every account. Preserve the original Unicode strings and compare derived views with case folding and normalization of whitespace, punctuation and hyphens. Keep diacritics-sensitive matches distinct from folded matches. Align tokens using evidence for initials, optional tokens, compound names and name order. Allow an order-insensitive comparison without assuming the last token is the surname. Compare documented aliases and transliterations with their recorded provenance. Use corroboration for aliases when the name components are otherwise unrelated.

Use Levenshtein distance on **aligned tokens** to find plausible spelling variants. The normalized similarity `1 − distance(a, b) / max(length(a), length(b))` lets the evaluator report both the edit count and its proportion. A one-letter edit in a short token can change the name entirely. Treat a close token as support only in the context of other compatible name evidence. A whole-string score can hide disagreement in an important token or penalize reordered names and omissions. Calibrate thresholds on independently reviewed cases by token length, language, script and ambiguity before using fuzzy scores to accept matches. Use shared validated raw ORCID and whole-profile consistency as gates throughout.

Use a reviewed test set that includes both matching and conflicting bylines on the same account. The examples below are synthetic behavior checks. They do not label real people or calibrate a threshold.

| Name forms | Behavior to test |
|---|---|
| `María-Luisa Fernández` / `Maria Luisa Fernandez` | Recognize punctuation and diacritic variants across matching name components. |
| `Zhang Wei` / `Wei Zhang` | Recognize token order variation and check for competing fuller forms before linking. |
| `Amina N. Rahman` / `Amina Noor Rahman` | Recognize an initial alongside matching full tokens. |
| `Eleanor Thompson` / `Elenor Thompson` | Surface the likely spelling variation and the exact aligned-token edit. Validate such matches across a wider sample before automating this route. |
| `Алексей Иванов` / `Aleksei Ivanov` | Check transliteration or a documented alias. Script difference alone leaves the name comparison indeterminate. |
| `J. Lee` alongside `Jessica Lee` and `Jonathan Lee` | Preserve ambiguity and prevent the shorter form from joining competing fuller forms. |
| `Sarah Chen` / `Sarah Chan` | Check that edit distance alone does not establish a match for short differing tokens. |
| Unrelated given and family names with no documented alias bridge | Record an affirmative conflict and hold for review. |

Include mononyms, multiple initials, particles, reordered and compound names, surname changes, nicknames, transliteration, group names and short noisy forms in the independent evaluation. Separate development and validation by account or verified person. Compare exact normalization, token alignment, documented aliases and token edit distance as separate variants. Measure false links, missed links and unresolved cases by stratum. Include negative examples with high similarity and positives with low similarity so neither the original example nor a single score determines the rule.

## Automate first and review the remainder

Run applicable validated matching rules and heuristics, then send eligible uncertain cases to the validated, authorized AI adjudicator. Require a supported, unique match that passes the whole-profile checks before attaching the authorship. A model recommendation uses the supplied evidence and can abstain. Existing conflict and sensitive-attribution safeguards apply at every stage.

If no existing profile can be safely selected, give the authorship a separate profile reference. Evidence that supports a new identity earns a new-profile decision. Sparse information, competing candidates, incomplete candidate search, and conflicts produce a provisional profile marked for review. A protected attribution remains held on its provisional profile. Unverified provisional profiles supply no automatic merge or collaborator anchors. Later evidence can resolve the review flag, with prior profile references and decisions retained in the lineage.

Validate experimental rules and model decisions before enabling them for automatic assignment. Compare their additional correct matches, false links, profile fragmentation, review volume and cost against the existing policy. [Incremental pipeline](incremental-pipeline.md#what-the-resolver-does)

## Optimize for representative coverage

Select matching rules and candidate history depth by how many authorships they correctly attach on an independently verified sample of the eligible corpus. Sample across years, name frequency, ORCID availability, and evidence depth. Weight results by the sampled groups' share of the workload. Measure accepted-link precision, correct-match coverage, profile fragmentation, review volume and cost against the same baseline.

Same names, affiliations and collaborators are useful evidence for ordinary matches. Treat cases where different people share all three as diagnostic stress tests. Some errors in that rare class are acceptable. Let representative precision and coverage determine thresholds, prompts and rollout decisions. Preserve existing explicit identity-conflict and sensitive-attribution safeguards and keep assignments explainable and reversible.

## Explain every authorship assignment

Expose a plain-language explanation for each author position on each work, including standalone and held positions. Tie it to a structured decision record with:

* Work ID, exact raw version and original byline position, plus the verbatim byline name.
* Assigned profile reference, profile and review statuses, reason code, rule version, and whether the decision was automatic or reviewed.
* The evidence that determined the outcome, including the reported ORCID where publishable, the specific name variant or alias matched and its source, or the concrete conflict or missing evidence.
* A link to the current decision and its superseded decisions. For a merge, split or reassignment, retain the previous profile reference, changed positions and evidence for the change. Keep restricted evidence in the audit record and expose a suitable summary in the user view.

Example user-facing explanation. “This paper lists Antonio J Molina. It reports the same ORCID as papers by Antonio Jose Molina Gutierrez. The middle initial matches Jose, and the shorter byline omits the second surname.”

## Publication identity for subgroup corroboration

The DOI is the publication key when present, with the selected OpenAlex work ID as the fallback. Count repeated occurrences of the same normalized DOI once when tallying evidence. Keep distinct DOIs separate regardless of title, author list or date, including original publications and their associated notices. The separate same-work author-position safeguard still applies to assignment and merge decisions.

In the 2014–2026 subgroup draft, the first pass groups provisional profiles only when they share an identical normalized full name and OpenAlex author ID, plus a shared specific affiliation signature or distinctive collaborator. The common context determines the group before size limits apply. The selected group must have at least two source publications with that context. The next pass seeks an established profile with the same name and context on two independent publications and requires a unique eligible anchor. Preserve reviewed holds, potential ORCID conflicts and repeated-author safeguards. Account postings with multiple normalized full-name blocks remain outside this first deterministic subgroup pass. Review compatible aliases separately before treating those postings as genuine conflicts.
