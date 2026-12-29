WITH keys AS (
 SELECT id,ts,k,COUNT(*) copies FROM assignments GROUP BY id,ts,k
), groups_check AS (
 SELECT a.proposal,COUNT(*) n,COUNT(DISTINCT a.id) distinct_works,
 COUNT(DISTINCT c.block) distinct_names,COUNT(DISTINCT c.compact) distinct_accounts,
 COUNTIF(c.status IS DISTINCT FROM 'eligible_account' OR c.sensitive OR c.account_conflict
 OR c.same_doi_2026 OR c.same_doi_2025) protected,
 COUNTIF(a.status='matched_2026_orcid_name' AND p.published_ref IS DISTINCT FROM a.proposal) wrong_anchor
 FROM assignments a LEFT JOIN classified_account c USING(id,ts,k)
 LEFT JOIN anchors p ON c.compact=p.compact AND c.block=p.block
 WHERE a.status IN ('matched_2026_orcid_name','proposed_orcid_name') GROUP BY a.proposal
), checked AS (
 SELECT COUNTIF(u.id IS NULL OR a.id IS NULL OR a.copies!=1) invalid_occurrences
 FROM universe u FULL JOIN keys a USING(id,ts,k)
)
SELECT invalid_occurrences,(SELECT COUNT(*) FROM assignments) occurrences,
 (SELECT COUNT(DISTINCT proposal) FROM assignments) unique_proposals,
 (SELECT COUNTIF(n!=distinct_works OR distinct_names!=1 OR distinct_accounts!=1
 OR protected!=0 OR wrong_anchor!=0) FROM groups_check) invalid_groups,
 (SELECT COUNTIF(n!=works OR n!=dois) FROM eligible_groups) duplicate_work_groups,
 (SELECT COUNT(*) FROM groups_check) proposed_groups
FROM checked
