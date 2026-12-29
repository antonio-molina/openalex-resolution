CREATE TEMP TABLE context_group_inputs AS
WITH candidates AS (
 SELECT DISTINCT c.w,c.k,c.ts,c.seed,c.block,c.affiliation_key,c.topic,
        LOWER(TRIM(REGEXP_REPLACE(IFNULL(s.doi,''),r'^https?://(dx\.)?doi\.org/',''))) AS doi
 FROM context_positions c JOIN current_works s USING(w)
 LEFT JOIN established_delta d USING(w,k)
 WHERE c.profile_ref IS NULL AND d.w IS NULL
)
SELECT *,CAST(NULL AS STRING) AS collaborator_1,CAST(NULL AS STRING) AS collaborator_2
FROM candidates WHERE seed!=0
UNION ALL
SELECT c.* REPLACE(0 AS seed),t.collaborator_1,t.collaborator_2 FROM candidates c JOIN trusted_teams t USING(w)
