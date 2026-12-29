WITH keys AS (
 SELECT id,ts,k,COUNT(*) copies FROM assignments GROUP BY id,ts,k
), grouped AS (
 SELECT a.proposal,a.status,COUNT(*) n,COUNT(DISTINCT a.id) distinct_works,
 COUNT(DISTINCT c.block) distinct_names,COUNT(DISTINCT c.compact) distinct_accounts,
 COUNTIF(c.status IS DISTINCT FROM 'eligible_account'
 OR a.status IS DISTINCT FROM g.status
 OR a.proposal IS DISTINCT FROM COALESCE(g.published_ref,
   TO_HEX(SHA256(TO_JSON_STRING(STRUCT('orcid-name-v2' AS policy,c.compact,c.block)))))
 OR f.name_or_work_conflict OR f.cross_year_doi OR f.reviewed_2025_flag OR f.multiple_orcid_hold) AS errors
 FROM assignments a LEFT JOIN classified_account c USING(id,ts,k)
 LEFT JOIN eligible_groups g ON c.compact=g.compact AND c.block=g.block
 LEFT JOIN joint_flags f ON c.compact=f.compact
 WHERE a.status IN ('matched_2025_orcid_name','matched_2026_orcid_name','proposed_orcid_name')
 GROUP BY a.proposal,a.status
), checked AS (
 SELECT COUNTIF(u.id IS NULL OR a.id IS NULL OR a.copies!=1) invalid_occurrences
 FROM universe u FULL JOIN keys a USING(id,ts,k)
)
SELECT invalid_occurrences+(SELECT COUNTIF(proposal IS NULL OR n!=distinct_works
  OR distinct_names!=1 OR distinct_accounts!=1 OR errors>0) FROM grouped)
 +(SELECT COUNTIF(n!=works OR n!=dois OR (origin_year IS NULL AND n<2)) FROM eligible_groups) AS errors,
 (SELECT COUNT(*) FROM assignments) occurrences,
 (SELECT COUNT(*) FROM grouped) proposed_groups
FROM checked
