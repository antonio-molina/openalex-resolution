# Public ORCID evidence for author resolution

Use ORCID as a primary source for claims made on the record. Retain who asserted each claim, who deposited it, the public record link, the retrieval date, and any item identifier. An owner assertion, a university employment assertion, a publisher work assertion, and an item imported through a third party have different provenance. Check whether two sources derive from the same deposit before treating them as independent corroboration. [ORCID guidance on sources and assertion origin](https://support.orcid.org/hc/en-us/articles/360022948733-Where-can-I-see-the-source-of-information-on-my-record)

## Employment and affiliation

Store each public affiliation as an individual claim with organization, department, role and date bounds. Resolve a provided organization identifier against the institutional catalog. Preserve partial dates, missing dates and the original labels. Allow appointments to overlap. Missing end dates leave the end unknown. A college can be a unit of a university while its name and role remain distinct in the record.

The supplied Xin Xia example illustrates this distinction. Zhejiang University and its College of Computer Science and Technology can be compatible affiliations while the research assistant and professor entries remain separate role claims. Preserve the dates as recorded before inferring overlap. An employment claim can support identity at the relevant publication date. Attach a paper-level affiliation only when the paper's authorship evidence supports it. [ORCID employment fields](https://support.orcid.org/hc/en-us/articles/360006894834-Add-employment-information-to-your-ORCID-record)

## Works

Use an exact, normalized work identifier as direct support for the connection between an ORCID record and a work. For a DOI, require the identifier to refer to the work itself. Parent or version relationships need a separate check. Preserve all relevant sources for grouped work entries and distinguish author or contributor roles where available. To attach the claim to an OpenAlex author position, verify compatible byline evidence and route competing positions to review. Duplicated imports do not multiply evidence. Absence of a DOI or affiliation from the public record leaves the evidence unknown. [ORCID guidance on grouping works and identifier relationships](https://support.orcid.org/hc/en-us/articles/360022298153-Group-multiple-versions-of-the-same-work-together)

## Fixed-pilot validation

1. Start with the two group joins behind the 22 account-supported attempts and their ten unique blockers. Compare public work identifiers and date-compatible affiliations with each endpoint and its other group members. Test work identifiers and affiliations separately so their contributions are visible.
2. Keep the four different-account cases under review. Shared employer and collaborator evidence can arise for colleagues. Seek independent work-level evidence that distinguishes byline positions and resolves any competing claims, especially when both accounts claim the same work.
3. Record what each new claim resolves, which safeguards still apply and which cases remain unresolved. Keep the archived OpenAlex raw evidence and existing proposals intact. Report evidence coverage and changes on this fixed set before assessing any broader policy. Use independent labels before claiming accuracy.

For an approved enrichment run, retrieve only public employment and work assertions for accounts in scope. Store dated snapshots and review outputs under ignored reports/. The public documentation review used generic documentation only. No researcher record, private case evidence or production assignment was retrieved or changed.
