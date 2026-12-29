CREATE TEMP TABLE rule_profiles AS
SELECT FROM_HEX(profile_ref) AS profile,
 NULLIF(REGEXP_REPLACE(UPPER(TRIM(orcid)),r'[-\s]',''),'') AS account,
 profile_state='grouped' AND replay_review_state='no_additional_hold' AS active,
 ARRAY(SELECT DISTINCT name
 FROM UNNEST(ARRAY_CONCAT([canonical_name],ARRAY(SELECT JSON_VALUE(a,'$.name')
      FROM UNNEST(JSON_QUERY_ARRAY(aliases_json)) a))) raw,
 UNNEST([NULLIF(TRIM(REGEXP_REPLACE(NORMALIZE_AND_CASEFOLD(raw,NFKC),r'\s+',' ')),'')]) name
 WHERE name IS NOT NULL ORDER BY name) AS names
FROM `singular-ally-404614.openalex_resolution_sept26_replay_2014_2026_v1.group_profiles`
