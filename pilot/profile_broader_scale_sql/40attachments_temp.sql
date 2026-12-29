CREATE TEMP TABLE os_attachments AS
WITH feasible AS (
 SELECT p.w,p.k,p.ts,p.source,p.target,p.witness_ref,p.rule,p.witnesses,p.score,
  CASE p.rule WHEN 'same_effective_orcid'
   THEN 'The byline has a compatible name and the same effective ORCID on a distinct paper.'
   WHEN 'openalex_id_with_context'
   THEN 'The compatible names share an OpenAlex author ID and published affiliation or distinctive coauthor evidence.'
   ELSE 'The compatible names are linked by recurring context or corroborating affiliation, coauthor and topic evidence on a distinct paper.'
  END || IF(p.witness_ref!=p.target,
     ' Direct history checks consolidated the competing established profiles before this placement.','') AS explanation
 FROM os_byline_paper_checks p
 LEFT JOIN os_joint_accounts a ON a.target=p.target
 LEFT JOIN os_joint_names n ON n.target=p.target
 LEFT JOIN os_attachment_separation s ON s.source=p.source AND s.target=p.target
 WHERE p.paper_result='eligible' AND a.target IS NULL AND s.source IS NULL
    AND (n.target IS NULL OR p.rule='same_effective_orcid')
), assignments AS (
 SELECT source,COUNT(*) AS moved,COUNT(DISTINCT target) AS distinct_targets FROM feasible GROUP BY source
), ranked AS (
 SELECT a.*,x.moved,x.distinct_targets,p.n,ROW_NUMBER() OVER(PARTITION BY a.source ORDER BY score,w,k,ts) AS weakest
 FROM feasible a JOIN assignments x USING(source) JOIN os_profiles p ON p.ref=a.source
)
SELECT * EXCEPT(moved,distinct_targets,n,weakest) FROM ranked
WHERE NOT (moved=n AND distinct_targets>1 AND weakest=1)
