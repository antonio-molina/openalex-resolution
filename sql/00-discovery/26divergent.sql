WITH pairs AS (
 SELECT validated_orcid,openalex_profile_count,works,
 name_examples[SAFE_OFFSET(0)] first_name,name_examples[SAFE_OFFSET(1)] second_name
 FROM orcid_profile_stats_2026 WHERE distinct_names=2 AND works>1
)
SELECT * FROM pairs
WHERE LEAST(LENGTH(first_name),LENGTH(second_name))>=6
 AND EDIT_DISTANCE(first_name,second_name)>=0.8*GREATEST(LENGTH(first_name),LENGTH(second_name))
QUALIFY ROW_NUMBER() OVER(PARTITION BY openalex_profile_count=1 ORDER BY works DESC,validated_orcid)<=25
ORDER BY openalex_profile_count,works DESC,validated_orcid
