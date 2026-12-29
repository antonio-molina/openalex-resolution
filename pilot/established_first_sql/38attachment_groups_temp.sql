CREATE TEMP TABLE first_attachment_groups AS
WITH picks AS (
 SELECT established_ref,ARRAY_AGG(provisional_ref ORDER BY provisional_ref LIMIT 65) AS children,
        COUNT(*) AS attachments,MIN(priority) AS priority
 FROM established_attachment_options WHERE competing_targets=1 GROUP BY established_ref
), membership AS (
 SELECT p.established_ref,p.attachments,p.priority,ref
 FROM picks p CROSS JOIN UNNEST(ARRAY_CONCAT([p.established_ref],p.children)) ref WHERE attachments<64
), evidence AS (
 SELECT m.established_ref,m.attachments,m.priority,ARRAY_AGG(m.ref ORDER BY m.ref) AS members,
  ARRAY_CONCAT_AGG(p.names) AS names,ARRAY_CONCAT_AGG(p.accounts) AS accounts,
  ARRAY_CONCAT_AGG(w.work_keys) AS works,ARRAY_CONCAT_AGG(w.doi_keys) AS dois
 FROM membership m JOIN corrected_profile_evidence p ON p.profile_ref=m.ref
 JOIN corrected_profile_work_keys w ON w.profile_ref=m.ref GROUP BY m.established_ref,m.attachments,m.priority
), compact AS (
 SELECT * EXCEPT(names,accounts,works,dois),
  ARRAY(SELECT DISTINCT name FROM UNNEST(names) name ORDER BY name LIMIT 65) AS names,
  (SELECT COUNT(DISTINCT a) FROM UNNEST(accounts) a) AS accounts,
  ARRAY_LENGTH(works)-(SELECT COUNT(DISTINCT w) FROM UNNEST(works) w) AS duplicate_works,
  ARRAY_LENGTH(dois)-(SELECT COUNT(DISTINCT d) FROM UNNEST(dois) d) AS duplicate_dois
 FROM evidence
)
SELECT * EXCEPT(names),CASE WHEN ARRAY_LENGTH(members)!=attachments+1 THEN 'incomplete_membership'
  WHEN accounts>1 THEN 'conflicting_effective_orcids'
  WHEN duplicate_works>0 OR duplicate_dois>0 THEN 'same_work_or_doi'
  WHEN ARRAY_LENGTH(names) NOT BETWEEN 1 AND 64 THEN 'profile_search_limit'
  WHEN ARRAY_LENGTH(names)=1 THEN 'supported'
  WHEN corrected_name_check(ARRAY(SELECT TO_JSON_STRING([n,n,NORMALIZE(n,NFD)]) FROM UNNEST(names) n),
    ARRAY(SELECT TO_JSON_STRING([n,n,NORMALIZE(n,NFD)]) FROM UNNEST(names) n),FALSE)='conflict' THEN 'incompatible_full_names'
  ELSE 'supported' END AS decision
FROM compact
