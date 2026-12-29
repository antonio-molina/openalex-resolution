CREATE TEMP TABLE ct_group_candidates AS
WITH certified AS (
 SELECT source,COUNTIF(status='eligible' AND ARRAY_LENGTH(direct_proof)>0) AS direct_pairs,COUNT(*) AS tested
 FROM ct_rival_direct GROUP BY source
), complete AS (
 SELECT s.source,s.tied_count,ARRAY_AGG(s.target ORDER BY s.target) AS rivals,
  MAX(shared_collaborators) AS strength,MAX(supporting_papers) AS papers
 FROM ct_shortlist s JOIN certified c USING(source)
 WHERE s.tied_count BETWEEN 2 AND 8
   AND c.direct_pairs=s.tied_count*(s.tied_count-1)/2 AND c.direct_pairs=c.tested
 GROUP BY s.source,s.tied_count
), subsets AS (
 SELECT d.* FROM ct_rival_direct d LEFT JOIN complete c USING(source)
 WHERE c.source IS NULL AND d.status='eligible' AND ARRAY_LENGTH(d.direct_proof)>0
 QUALIFY ROW_NUMBER() OVER(PARTITION BY d.source ORDER BY ARRAY_LENGTH(d.direct_proof) DESC,d.a,d.b)=1
), unique_candidates AS (
 SELECT s.* FROM ct_shortlist s
 WHERE s.tied_count=1 AND NOT EXISTS (
   SELECT 1 FROM ct_ranked r WHERE r.source=s.source AND r.status='orcid_conflict'
   AND (r.shared_collaborators>s.shared_collaborators OR
        (r.shared_collaborators=s.shared_collaborators AND r.supporting_papers>=s.supporting_papers)))
)
SELECT CONCAT('complete:',source) AS bundle,source AS focal,ARRAY_CONCAT([source],rivals) AS members,
 'competing_profiles_joined_and_byline_added' AS rule,strength,papers FROM complete
UNION ALL
SELECT CONCAT('subset:',source),source,[a,b],'competing_supported_subset',2,ARRAY_LENGTH(direct_proof) FROM subsets
UNION ALL
SELECT CONCAT('unique:',target),target,ARRAY_CONCAT([target],ARRAY_AGG(source ORDER BY source)),
 'unique_recurring_team',MAX(shared_collaborators),MAX(supporting_papers)
FROM unique_candidates GROUP BY target
