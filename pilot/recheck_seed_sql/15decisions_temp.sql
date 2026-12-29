CREATE TEMP TABLE seed_recheck_decisions AS
WITH histories AS (
 SELECT profile_ref,COUNT(*) AS n,COUNTIF(NOT exact_version) AS missing_versions,
        LOGICAL_OR(profile_state IN ('held','grouped_on_hold') OR explicit_hold) AS has_hold
 FROM seed_recheck_history GROUP BY profile_ref
), collisions AS (
 SELECT w,k,MAX(IF(blocker='work_already_in_survivor',1,0)) AS work_overlap,
        MAX(IF(blocker='doi_already_in_survivor',1,0)) AS doi_overlap
 FROM seed_recheck_existing_collisions GROUP BY w,k
), prior_checks AS (
 SELECT d.*,
        CASE
         WHEN d.initial_status!='eligible' THEN d.initial_status
         WHEN h.n IS DISTINCT FROM g.authorships OR h.missing_versions!=0 THEN 'incomplete_survivor_history'
         WHEN h.has_hold THEN 'survivor_membership_hold'
         WHEN c.work_overlap=1 THEN 'work_already_in_survivor'
         WHEN c.doi_overlap=1 THEN 'doi_already_in_survivor'
         ELSE 'eligible'
        END AS prior_status
 FROM seed_recheck_scope d LEFT JOIN histories h ON h.profile_ref=d.final_ref
 LEFT JOIN `__RELEASE__.group_profiles` g ON g.profile_ref=d.final_ref
 LEFT JOIN collisions c USING(w,k)
), duplicates AS (
 SELECT d.w,d.k,COUNT(*) OVER(PARTITION BY final_ref,w)>1 AS same_work,
        doi IS NOT NULL AND COUNT(*) OVER(PARTITION BY final_ref,doi)>1 AS same_doi
 FROM prior_checks d WHERE prior_status='eligible'
)
SELECT d.* EXCEPT(initial_status,prior_status,explanation),
       CASE WHEN d.prior_status!='eligible' THEN d.prior_status
            WHEN c.same_work THEN 'competing_incoming_positions_on_work'
            WHEN c.same_doi THEN 'competing_incoming_positions_on_doi'
            ELSE 'approved_draft' END AS decision,
       CONCAT(d.explanation,IF(d.final_ref!=d.profile_ref,
            ' That supporting byline now belongs to the surviving profile through its published redirect.','')) AS explanation
FROM prior_checks d LEFT JOIN duplicates c USING(w,k)
