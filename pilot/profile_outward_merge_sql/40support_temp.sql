CREATE TEMP TABLE po_merge_support AS
WITH signals AS (
 SELECT p.a,p.b,a.w AS left_w,a.k AS left_k,a.ts AS left_ts,a.paper AS left_paper,a.doi AS left_doi,a.block AS left_name,
 b.w AS right_w,b.k AS right_k,b.ts AS right_ts,b.paper AS right_paper,b.doi AS right_doi,b.block AS right_name,
 IFNULL(a.topic=b.topic,FALSE) AS same_topic,IFNULL(a.subfield=b.subfield,FALSE) AS same_subfield,
 ARRAY(SELECT x FROM UNNEST(a.institutions) x WHERE x IN UNNEST(b.institutions)) AS affiliations,
 ARRAY(SELECT x FROM UNNEST(a.coauthors) x WHERE x IN UNNEST(b.coauthors)) AS collaborators,
 IFNULL(a.account=b.account,FALSE) AS same_account,
 IFNULL(a.seed=b.seed AND a.seed>0,FALSE) AS same_openalex_id
 FROM po_merge_guards p JOIN po_merge_history a ON a.ref=p.a JOIN po_merge_history b ON b.ref=p.b
 WHERE p.guard='eligible' AND a.w!=b.w AND a.paper!=b.paper
), supported AS (
 SELECT * FROM signals
 WHERE (same_account OR ((same_topic OR same_subfield)
  AND (ARRAY_LENGTH(affiliations)>0 OR ARRAY_LENGTH(collaborators)>0)))
 AND likely_name_guard(TO_JSON_STRING(STRUCT([left_name] AS a,[right_name] AS b)))='compatible'
), grouped AS (
 SELECT a,b,LOGICAL_OR(same_account) AS account_witness,
 COUNT(DISTINCT IF(ARRAY_LENGTH(affiliations)>0,left_paper,NULL)) AS left_affiliation_papers,
 COUNT(DISTINCT IF(ARRAY_LENGTH(affiliations)>0,right_paper,NULL)) AS right_affiliation_papers,
 COUNT(DISTINCT IF(ARRAY_LENGTH(collaborators)>0,left_paper,NULL)) AS left_collaborator_papers,
 COUNT(DISTINCT IF(ARRAY_LENGTH(collaborators)>0,right_paper,NULL)) AS right_collaborator_papers,
 ARRAY_AGG(STRUCT(left_w,left_k,left_ts,left_doi,left_name,right_w,right_k,right_ts,right_doi,right_name,
   same_topic,same_subfield,same_openalex_id,same_account,affiliations,collaborators)
   ORDER BY same_account DESC,ARRAY_LENGTH(collaborators) DESC,ARRAY_LENGTH(affiliations) DESC,same_topic DESC,
     left_w DESC,right_w DESC,left_k,right_k LIMIT 5) AS witnesses
 FROM supported GROUP BY a,b
)
SELECT p.*,g.witnesses,IFNULL(g.left_affiliation_papers,0) AS left_affiliation_papers,
 IFNULL(g.right_affiliation_papers,0) AS right_affiliation_papers,
 IFNULL(g.left_collaborator_papers,0) AS left_collaborator_papers,
 IFNULL(g.right_collaborator_papers,0) AS right_collaborator_papers,
 CASE WHEN p.guard!='eligible' THEN p.guard
 WHEN g.account_witness THEN 'common_effective_orcid'
 WHEN LEAST(g.left_affiliation_papers,g.right_affiliation_papers)>=2
   THEN 'recurring_affiliation_and_related_topics'
 WHEN LEAST(g.left_collaborator_papers,g.right_collaborator_papers)>=2
   THEN 'recurring_distinctive_collaborators_and_related_topics'
 ELSE 'insufficient_direct_profile_evidence' END AS decision
FROM po_merge_guards p LEFT JOIN grouped g USING(a,b)
