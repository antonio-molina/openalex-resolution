WITH keys AS (
 SELECT id,ts,k,COUNT(*) copies FROM assignments GROUP BY id,ts,k
), groups_check AS (
 SELECT a.proposal,COUNT(*) n,COUNT(DISTINCT a.id) distinct_works,
 COUNT(DISTINCT u.block) distinct_names,COUNT(DISTINCT c.compact) distinct_accounts,
 COUNTIF(c.status IS DISTINCT FROM 'eligible_account' OR c.sensitive OR c.account_conflict) protected
 FROM assignments a JOIN universe u USING(id,ts,k) LEFT JOIN classified_account c USING(id,ts,k)
 WHERE a.status='proposed_orcid_name' GROUP BY a.proposal
), checked AS (
 SELECT COUNTIF(u.id IS NULL OR a.id IS NULL OR a.copies!=1) invalid_occurrences
 FROM universe u FULL JOIN keys a USING(id,ts,k)
)
SELECT invalid_occurrences,
 (SELECT COUNT(*) FROM assignments) occurrences,
 (SELECT COUNT(DISTINCT proposal) FROM assignments) unique_proposals,
 (SELECT COUNTIF(n!=distinct_works OR distinct_names!=1 OR distinct_accounts!=1 OR protected!=0) FROM groups_check) invalid_groups,
 (SELECT COUNTIF(n!=works OR n!=dois) FROM eligible_groups) duplicate_work_groups,
 (SELECT COUNT(*) FROM groups_check) proposed_groups
FROM checked
