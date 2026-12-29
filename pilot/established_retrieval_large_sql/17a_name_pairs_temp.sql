CREATE TEMP TABLE ef_name_pairs AS
SELECT block,ablock,CASE WHEN block=ablock AND ARRAY_LENGTH(REGEXP_EXTRACT_ALL(block,r'[\p{L}]{2,}'))>=2
 THEN 'compatible' ELSE likely_name_guard(TO_JSON_STRING(STRUCT([block] AS a,[ablock] AS b))) END AS name_result
FROM (SELECT DISTINCT block,ablock FROM ef_hits WHERE block IS NOT NULL AND ablock IS NOT NULL)
