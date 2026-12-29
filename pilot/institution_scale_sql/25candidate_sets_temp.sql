CREATE TEMP TABLE candidate_sets AS
WITH jobs AS (
 SELECT profile_ref,ARRAY_AGG(STRUCT(institution_id,label,owner_asserted,ror_asserted,latest_start,earliest_end)) AS affiliations
 FROM public_claims GROUP BY profile_ref
), rare_ror AS (
 SELECT c.work_num,c.author_offset,c.raw,ARRAY_CONCAT_AGG(r.ids) AS ids
 FROM affiliation_claims c
 CROSS JOIN UNNEST(c.raw_rors) hit
 JOIN ror_catalog r ON r.ror=hit
 GROUP BY c.work_num,c.author_offset,c.raw
), gathered AS (
 SELECT c.*,p.group_held,p.position_held,p.sensitive,p.publication_date,
 IFNULL(h.named,[]) AS named,IFNULL(h.exact,[]) AS exact,IFNULL(r.ids,[]) AS literal_ror,
 ARRAY(SELECT AS STRUCT j.*,
          STRPOS(CONCAT(' ',c.normalized,' '),CONCAT(' ',j.label,' '))>0
           AND LENGTH(j.label)>=8 AND STRPOS(j.label,' ')>0 AS literal_org
       FROM UNNEST(IFNULL(o.affiliations,[])) j) AS appointments
 FROM affiliation_claims c JOIN position_state p USING(work_num,author_offset)
 LEFT JOIN institution_name_hits h USING(normalized)
 LEFT JOIN rare_ror r USING(work_num,author_offset,raw)
 LEFT JOIN jobs o ON o.profile_ref=p.profile_ref
), timed AS (
 SELECT *,
 ARRAY(SELECT j.institution_id FROM UNNEST(appointments) j
  WHERE j.owner_asserted AND publication_date BETWEEN j.latest_start AND j.earliest_end
  AND (j.institution_id IN UNNEST(ARRAY_CONCAT(named,source_ids,literal_ror)) OR j.literal_org)) AS supported,
 ARRAY(SELECT j.institution_id FROM UNNEST(appointments) j
  WHERE j.owner_asserted AND publication_date BETWEEN j.latest_start AND j.earliest_end
  AND j.ror_asserted AND j.literal_org) AS bridges
 FROM gathered
)
SELECT * EXCEPT(appointments),ARRAY(
 SELECT DISTINCT i FROM UNNEST(ARRAY_CONCAT(named,literal_ror,source_ids,bridges)) i ORDER BY i) AS candidates
FROM timed
