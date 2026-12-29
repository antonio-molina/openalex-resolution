CREATE TEMP TABLE os_merges AS
WITH joint_block AS (
 SELECT DISTINCT a.source
 FROM os_merge_candidates a JOIN os_merge_candidates b ON a.target=b.target AND b.strength<a.strength
  AND a.strength<=128 AND b.strength<=128
 LEFT JOIN os_merge_scores p ON p.a=LEAST(a.source,b.source) AND p.b=GREATEST(a.source,b.source)
 WHERE p.a IS NULL OR p.decision NOT IN
 ('common_effective_orcid','recurring_affiliation_and_related_topics','recurring_distinctive_collaborators_and_related_topics')
)
SELECT a.*,
 CASE a.decision
 WHEN 'common_effective_orcid' THEN 'The established profiles share a valid effective ORCID on distinct papers and have compatible names.'
 WHEN 'recurring_affiliation_and_related_topics' THEN 'The established profiles have compatible names, recurring shared affiliation evidence on distinct papers, and related research topics.'
 ELSE 'The established profiles have compatible names, recurring distinctive coauthors on distinct papers, and related research topics.'
 END AS explanation
FROM os_merge_candidates a LEFT JOIN joint_block b USING(source)
WHERE b.source IS NULL AND a.strength<=128
