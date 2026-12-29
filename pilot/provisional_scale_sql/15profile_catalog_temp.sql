CREATE TEMP TABLE profile_catalog AS
WITH members AS (
 SELECT profile_ref,COUNT(*) AS n,COUNTIF(profile_state!='grouped') AS held_members,
        COUNT(DISTINCT account) AS account_count,MIN(account) AS member_account,
        COUNT(DISTINCT IF(full_name,block,NULL)) AS name_count,
        ARRAY_AGG(DISTINCT IF(full_name,block,NULL) IGNORE NULLS ORDER BY IF(full_name,block,NULL) LIMIT 65) AS names
 FROM inventory WHERE profile_ref IS NOT NULL GROUP BY profile_ref
)
SELECT g.profile_ref,m.n,m.account_count,m.member_account,m.name_count,m.names,
       IFNULL(NULLIF(REPLACE(UPPER(TRIM(g.orcid)),'-',''),''),m.member_account) AS account,
       m.held_members=0 AND m.account_count<=1
       AND (NULLIF(REPLACE(UPPER(TRIM(g.orcid)),'-',''),'') IS NULL OR m.member_account IS NULL
            OR REPLACE(UPPER(TRIM(g.orcid)),'-','')=m.member_account)
       AND g.profile_state='grouped' AND IFNULL(g.replay_review_state,'') NOT IN ('held','hold_pending_indexed_doi_review')
       AS active
FROM `__BASE__.group_profiles` g JOIN members m USING(profile_ref)
