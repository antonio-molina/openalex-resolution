WITH papers AS (
 SELECT e.w,e.ts,r.title,r.publication_date AS published
 FROM (SELECT DISTINCT w,ts FROM account_pilot_evidence) e
 JOIN `__RAW__` r ON r.id=CONCAT('https://openalex.org/W',CAST(e.w AS STRING)) AND r.updated_date=e.ts
), manual AS (
 SELECT ref FROM UNNEST(__MANUAL_REFS__) ref
 UNION DISTINCT SELECT profile_ref FROM `__BASE__.profile_redirects` WHERE previous_ref IN UNNEST(__MANUAL_REFS__)
), candidate_keys AS (
 SELECT i.ref,ARRAY_AGG(STRUCT(i.account,i.positions,i.guarded,i.name_keys) ORDER BY i.account) AS accounts
 FROM account_pilot_index i JOIN (SELECT DISTINCT ref FROM account_pilot_evidence) e USING(ref)
 GROUP BY i.ref
)
SELECT e.ref,ANY_VALUE(COALESCE(e.current_state,IF(e.profile_state='provisional','provisional',NULL))) AS state,
 MAX(e.profile_size) AS size,LOGICAL_OR(e.held OR e.multi_held OR m.ref IS NOT NULL
 OR (e.missing_profile AND e.profile_state!='provisional')) AS held,
 ANY_VALUE(c.accounts) AS index_entries,
 ARRAY_AGG(STRUCT(e.w,e.k,e.ts,e.y,e.doi,e.seed,e.account,e.block,e.corrected,e.repeated,e.explicit_hold,
                  e.raw_name,e.affiliations,p.title,p.published) ORDER BY p.published DESC,e.w,e.k) AS members
FROM account_pilot_evidence e LEFT JOIN papers p USING(w,ts)
LEFT JOIN manual m USING(ref) JOIN candidate_keys c USING(ref)
GROUP BY e.ref ORDER BY e.ref
